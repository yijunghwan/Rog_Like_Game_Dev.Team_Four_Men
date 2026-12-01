"""Unreal Editor Python (editor closed), 2026-11-28 user: replace the temporary warnings (core zone blast orange circles, red
mob telegraph lines / sectors) with art.
 1 BP_CoreBlast gets WarnVis (flipbook, same placement as RingVis): BeginPlay and Evt_Restart -> scale = Radius x 0.005 (the 128 px
   picture then covers the blast radius, same factor as the impact ring) -> FB_DungeonCore_ZoneWarningWorld, looping, play;
   Evt_Blast start -> WarnVis cleared. BP_Boss_DungeonCore zone drain: the ShowBossTele call (orange BP_BossTelegraph circle per
   dot) is bypassed.
 2 Regular / elite enemies: S_EnemyAttack bShowTelegraph -> False (red line / sector / circle telegraphs off; the windup body
   animation and the existing attack effects stay). Bosses are not touched here.
"""
import os
import re
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WarnArt]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
MOBS = ['Ch1/BP_Blue_Slime', 'Ch1/BP_Goblin', 'Ch1/BP_Goblin_Archer', 'Ch1/BP_Wolf', 'Ch2/BP_Green_Slime', 'Ch2/BP_Ork',
        'Ch2/BP_Ork_Archer', 'Ch2/BP_Ork_Shaman', 'Ch3/BP_GiantStoneGolem', 'Ch3/BP_Golem_Archer', 'Ch3/BP_purple_Slime',
        'Ch3/BP_StoneGolem']
bk = P / ('Saved/WarnArtBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ['Ch3/BP_CoreBlast', 'Ch3/BP_Boss_DungeonCore'] + MOBS:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
WARN = u.load_asset('/Game/Game/Art/Characters/Enemies/Ch3/DungeonCore/FX/FB_DungeonCore_ZoneWarningWorld')
need(WARN, 'warning art')
PFC = '/Script/Paper2D.PaperFlipbookComponent.'
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SD = u.SubobjectDataBlueprintFunctionLibrary
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def comps(bp):
    m = {}
    for h in sub.k2_gather_subobject_data_for_blueprint(bp):
        o = SD.get_object(SD.get_data(h))
        if o:
            m.setdefault(o.get_name().replace('_GEN_VARIABLE', ''), (h, o))
    return m


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


# ---- 1a CoreBlast WarnVis
cb = bb.load(BPS + 'Ch3/BP_CoreBlast')
m = comps(cb)
need('WarnVis' not in m, 'already built')
root = [k for k, (h, o) in m.items() if isinstance(o, u.SceneComponent) and not isinstance(o, u.PaperFlipbookComponent)]
h, fail = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=m[root[0]][0], new_class=u.PaperFlipbookComponent, blueprint_context=cb))
need(not str(fail), str(fail))
sub.rename_subobject(h, u.Text('WarnVis'))
wv = comps(cb)['WarnVis'][1]
wv.set_editor_property('relative_rotation', u.Rotator(roll=-90, pitch=0, yaw=90))
wv.set_editor_property('source_flipbook', None)
try:
    wv.set_collision_profile_name('NoCollision')
except Exception:
    pass
B.compile_blueprint(cb)
ev = G.get_graph_editor(B.find_event_graph(cb))


def start_warning(g, prev, prev_pin):
    mul = g.pure(KML + 'Multiply_DoubleDouble')
    g.getv('Radius', mul, 'A')
    bb.lit_later(mul, 'B', 0.005)
    mv = g.pure(KML + 'MakeVector')
    for ax in ('X', 'Y', 'Z'):
        link(mul, 'ReturnValue', mv, ax)
    rs = g.call('/Script/Engine.SceneComponent.SetRelativeScale3D')
    g.getv('WarnVis', rs, 'self')
    link(mv, 'ReturnValue', rs, 'NewScale3D')
    link(prev, prev_pin, rs, 'execute')
    sf = g.call(PFC + 'SetFlipbook')
    g.getv('WarnVis', sf, 'self')
    lit(sf, 'NewFlipbook', WARN)
    chain(rs, sf)
    lp = g.call(PFC + 'SetLooping', bNewLooping=True)
    g.getv('WarnVis', lp, 'self')
    chain(sf, lp)
    pl = g.call(PFC + 'PlayFromStart')
    g.getv('WarnVis', pl, 'self')
    chain(lp, pl)
    return pl


for evname in ('BeginPlay', 'Evt_Restart'):
    if evname == 'BeginPlay':
        e = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'BeginPlay' in t(n)][0]
    else:
        e = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_Restart'][0]
    # put the warning right before the blast timer (end of the chain for BeginPlay; before the timer for Restart)
    tm = None
    x, seen = e, set()
    while True:
        nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if x.find_output_pin('then').is_valid() else []
        if not nx or nx[0].get_path_name() in seen:
            break
        seen.add(nx[0].get_path_name())
        if 'SetTimerbyEvent' in t(nx[0]):
            tm = nx[0]
            break
        x = nx[0]
    need(tm, evname + ' blast timer')
    src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tm, 'execute').list_connected_pins()]
    bb.pin(tm, 'execute').break_pin_links()
    g = GB(ev, tm.get_node_pos().x - 200, tm.get_node_pos().y + 400)
    pl = start_warning(g, src[0][0], src[0][1])
    for o, op in src[1:]:
        link(o, op, [n for n in [pl]][0], 'execute')
    chain(pl, tm)
# Evt_Blast start: clear WarnVis
bl = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_Blast'][0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(bl, 'then', True).list_connected_pins()]
bb.pin(bl, 'then', True).break_pin_links()
g = GB(ev, bl.get_node_pos().x + 200, bl.get_node_pos().y - 300)
cw = g.call(PFC + 'SetFlipbook')
g.getv('WarnVis', cw, 'self')
link(bl, 'then', cw, 'execute')
for o, op in nxt:
    link(cw, 'then', o, op)
bb.check_pending()
save(cb)
done.append('core blast warning art')

# ---- 1b core: no ShowBossTele per dot
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
st = [n for n in ev.list_all_nodes() if t(n) == 'ShowBossTele' and n.get_class().get_name() == 'K2Node_CallFunction'
      and any(t(q.get_owning_node()) == 'ForLoop' for q in bb.pin(n, 'execute').list_connected_pins())]
need(len(st) == 1, f'drain ShowBossTele {len(st)}')
st = st[0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(st, 'execute').list_connected_pins()]
dst = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(st, 'then', True).list_connected_pins()]
ev.remove_nodes([st])
for o, op in src:
    for d, dp in dst:
        link(o, op, d, dp)
save(core)
done.append('core zone: no orange telegraph actor')

# ---- 2 mob telegraphs off
for rel in MOBS:
    bp = u.load_asset(BPS + rel)
    c = u.get_default_object(B.generated_class(bp))
    atks = c.get_editor_property('Attacks')
    new = []
    for a in atks:
        txt = a.export_text()
        txt2 = re.sub(r'(bShowTelegraph_[0-9A-F_]*=)True', r'\1False', txt)
        if txt2 != txt:
            a.import_text(txt2)
        new.append(a)
    c.set_editor_property('Attacks', new)
    save(bp)
    done.append(rel.split('/')[-1])
u.log_warning('[WarnArt] ' + ' | '.join(done) + f' backup {bk}')
