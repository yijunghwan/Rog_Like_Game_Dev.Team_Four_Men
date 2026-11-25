"""Unreal Editor Python (editor closed): Arthur rain sword art (2026-11-21 drop: swords A-E with Hover / Fall / Embedded / Break,
landing burst RainImpact). Run after import_enemy_fx_folder.py for Final/Arthur/Effects.

BP_ArthurRainSword:
  CDO Sprite rotation (0, 90, -90) like every enemy (it was 0,0,0) and Hover A as default picture.
  Vars RainHover / RainFall / RainEmbedded / RainBreak (flipbook arrays A..E), RainVariant, FallTime 0.28, ImpactFB, BreakTime 0.45.
  BeginPlay: no longer hidden -> RainVariant = random 0..4 -> Sprite = Hover[v] (the red circle warning runs as before)
    -> existing chain; extra timer max(Delay - FallTime, 0) -> Evt_Fall: Sprite = Fall[v], no loop, play from start.
  Evt_Land (after the damage): Sprite = Embedded[v]; Arthur.SpawnGroundFX(ImpactFB (flat WorldPlane), life 0.45) at the sword.
  On Character Death: no instant destroy -> collision off, Sprite = Break[v] once, SetLifeSpan(BreakTime).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[RainSwordArt]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
FX = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
bk = P / ('Saved/RainSwordArtBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurRainSword.uasset', bk)
PFC = '/Script/Paper2D.PaperFlipbookComponent.'
ACT = '/Script/Engine.Actor.'
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))


def fb(name):
    need(A.does_asset_exist(FX + name), 'missing ' + FX + name)
    return u.load_asset(FX + name)


sw = bb.load(BPS + 'Final/BP_ArthurRainSword')
ev = G.get_graph_editor(B.find_event_graph(sw))
FB_T = B.get_object_reference_type(u.PaperFlipbook)
ARR_T = B.get_array_type(FB_T)
for n, t, d in (('RainHover', ARR_T, ''), ('RainFall', ARR_T, ''), ('RainEmbedded', ARR_T, ''), ('RainBreak', ARR_T, ''),
                ('RainVariant', bb.T('int'), 0), ('FallTime', bb.T('real'), 0.28), ('ImpactFB', FB_T, ''), ('BreakTime', bb.T('real'), 0.45)):
    bb.add_var(sw, ev, n, t, d, 'RainSword', editable=n != 'RainVariant')
ev.add_custom_event_node('Evt_Fall')
B.compile_blueprint(sw)
ev = G.get_graph_editor(B.find_event_graph(sw))
nodes = ev.list_all_nodes()


def pick(arr, g):
    ag = g.pure(ARR + 'Array_Get')
    g.getv(arr, ag, 'TargetArray')
    g.getv('RainVariant', ag, 'Index')
    return (ag, bb.output_pins(ag)[0])


def set_fb(g, prev, prev_pin, arr=None, src=None, loop=None, play=False):
    s = g.call(PFC + 'SetFlipbook')
    link(prev, prev_pin, s, 'execute')
    g.getv('Sprite', s, 'self')
    a = src or pick(arr, g)
    link(a[0], a[1], s, 'NewFlipbook')
    last = s
    if loop is not None:
        lp = g.call(PFC + 'SetLooping', bNewLooping=loop)
        chain(last, lp)
        g.getv('Sprite', lp, 'self')
        last = lp
    if play:
        pf = g.call(PFC + 'PlayFromStart')
        chain(last, pf)
        g.getv('Sprite', pf, 'self')
        last = pf
    return last


# ---- BeginPlay: visible hover instead of hidden; fall timer
hid = [n for n in nodes if 'SetActorHiddenInGame' in bb.title(n).replace(' ', '') and str(n.find_input_pin('bNewHidden').get_pin_value()).lower() == 'true']
need(len(hid) == 1, 'hidden at BeginPlay')
hid = hid[0]
prevs = [(q.get_owning_node(), str(q.get_pin_name())) for q in hid.find_input_pin('execute').list_connected_pins()]
nexts = [(q.get_owning_node(), str(q.get_pin_name())) for q in hid.find_output_pin('then').list_connected_pins()]
for p in hid.list_all_pins():
    p.break_pin_links()
ev.remove_nodes([hid])
p0 = nexts[0][0].get_node_pos()
g = GB(ev, p0.x - 200, p0.y - 500)
sv = g.set('RainVariant')
for pn, pp in prevs:
    link(pn, pp, sv, 'execute')
link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=4), 'ReturnValue', sv, 'RainVariant')
last = set_fb(g, sv, 'then', 'RainHover', loop=True, play=True)
ft = g.call(KSL + 'K2_SetTimerDelegate')
chain(last, ft)
fall_ev = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith('Evt_Fall')][0]
link(fall_ev, 'OutputDelegate', ft, 'Delegate')
dt = g.pure(KML + 'Subtract_DoubleDouble')
g.getv('Delay', dt, 'A')
g.getv('FallTime', dt, 'B')
mx = g.pure(KML + 'FMax', B=0.01)
link(dt, 'ReturnValue', mx, 'A')
link(mx, 'ReturnValue', ft, 'Time')
for tn, tp in nexts:
    link(ft, 'then', tn, tp)
# Evt_Fall
g.row(0, 2600)
g._place(fall_ev, True)
set_fb(g, fall_ev, 'then', 'RainFall', loop=False, play=True)

# ---- Evt_Land: embedded + impact, after the damage call
ev = G.get_graph_editor(B.find_event_graph(sw))
dc = [n for n in ev.list_all_nodes() if 'DamageCircleAt' in bb.title(n).replace(' ', '')]
need(len(dc) == 1, 'DamageCircleAt')
dc = dc[0]
iv = [q.get_owning_node() for q in dc.find_input_pin('execute').list_connected_pins()][0]   # IsValid(Arthur)
p0 = dc.get_node_pos()
g = GB(ev, p0.x + 360, p0.y)
last = set_fb(g, dc, 'then', 'RainEmbedded', loop=True, play=True)
fxc = g.call(BASE + '.SpawnGroundFX', Life=0.45, Scale=1.0, StretchY=1.0, Direction='1,0,0')
chain(last, fxc)
g.getv('Arthur', fxc, 'self')
g.getv('ImpactFB', fxc, 'StartFB')
al = g.pure(ACT + 'K2_GetActorLocation')
link(g.self_(), 'self', al, 'self')
link(al, 'ReturnValue', fxc, 'Location')
# no Arthur (test) -> still show the embedded sword
ivn = [p for p in iv.list_all_pins() if str(p.get_pin_name()) == 'Is Not Valid'][0]
if not ivn.list_connected_pins():
    g.row(p0.x + 360, p0.y + 400)
    set_fb(g, iv, 'Is Not Valid', 'RainEmbedded', loop=True, play=True)

# ---- death: break animation
ev = G.get_graph_editor(B.find_event_graph(sw))
de = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'characterdeath' in bb.title(n).replace(' ', '').lower()][0]
dd = [q.get_owning_node() for q in de.find_output_pin('then').list_connected_pins()]
need(len(dd) == 1 and 'DestroyActor' in bb.title(dd[0]).replace(' ', ''), 'death destroy')
for p in dd[0].list_all_pins():
    p.break_pin_links()
ev.remove_nodes(dd)
p0 = de.get_node_pos()
g = GB(ev, p0.x + 320, p0.y)
co = g.call('/Script/Engine.PrimitiveComponent.SetCollisionEnabled', NewType='NoCollision')
link(de, 'then', co, 'execute')
g.getv('CapsuleComponent', co, 'self')
last = set_fb(g, co, 'then', 'RainBreak', loop=False, play=True)
ls = g.call(ACT + 'SetLifeSpan')
chain(last, ls)
g.getv('BreakTime', ls, 'InLifespan')
bb.check_pending()
B.compile_blueprint(sw)
need(not bb.errors(sw), 'sword errors ' + str(bb.errors(sw)))

cdo = u.get_default_object(B.generated_class(sw))
for var, st in (('RainHover', 'Hover'), ('RainFall', 'Fall'), ('RainEmbedded', 'Embedded'), ('RainBreak', 'Break')):
    cdo.set_editor_property(var, [fb(f'FB_Arthur_Rain{v}{st}') for v in 'ABCDE'])
cdo.set_editor_property('ImpactFB', fb('FB_Arthur_RainImpactWorld'))
spr = cdo.get_editor_property('sprite')
spr.set_editor_property('relative_rotation', u.Rotator(0.0, 90.0, -90.0) if False else u.Rotator(roll=-90.0, pitch=0.0, yaw=90.0))
spr.set_editor_property('source_flipbook', fb('FB_Arthur_RainAHover'))
need(A.save_loaded_asset(sw, False), 'save sword')
r = spr.get_editor_property('relative_rotation')
u.log_warning(f'[RainSwordArt] done rot=({r.pitch},{r.yaw},{r.roll}) backup {bk}')
