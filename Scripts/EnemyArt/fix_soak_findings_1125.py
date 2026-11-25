"""Unreal Editor Python (editor closed): fixes from the 2026-11-25 rendered boss soak (Saved/BossSoak/render1/shots).
 1 Head marks were drawn under the feet (core wave mark under the boosted enemies): in the flat sprite plane the local +Z the mark
   used points down on screen -> ShowStatusMark puts the mark at Z = -HeadZ.
 2 Arthur passive sword rain piled up over the whole room (8 swords every 2 s that stay until broken): a landed sword now breaks by
   itself after RainSwordLife (6 s): Evt_RainExpire -> collision off -> Break picture (RainBreak[RainVariant], once) -> life span
   BreakTime (same look as when it is destroyed).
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

bb.TAG[0] = '[SoakFix]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/SoakFixBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Base/BP_EnemyBase', 'Final/BP_ArthurRainSword'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


# 1 mark sign
eb = bb.load(BPS + 'Base/BP_EnemyBase')
ed = bb.graph(eb, 'ShowStatusMark')
mv = [n for n in ed.list_all_nodes() if t(n) == 'MakeVector']
need(len(mv) == 1, 'MakeVector')
src = bb.pin(mv[0], 'Z').list_connected_pins()[0]
if 'Multiply' not in t(src.get_owning_node()):
    bb.pin(mv[0], 'Z').break_pin_links()
    g = GB(ed, mv[0].get_node_pos().x - 200, mv[0].get_node_pos().y + 200)
    ng = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
    link(src.get_owning_node(), str(src.get_pin_name()), ng, 'A')
    link(ng, 'ReturnValue', mv[0], 'Z')
    B.compile_blueprint(eb)
    need(not bb.errors(eb) and A.save_loaded_asset(eb, False), 'enemy base')
    done.append('mark above the head')

# 2 rain sword life
rs = bb.load(BPS + 'Final/BP_ArthurRainSword')
ev = G.get_graph_editor(B.find_event_graph(rs))
need('RainSwordLife' not in [str(v) for v in B.list_member_variable_names(rs)], 'already built')
bb.add_var(rs, ev, 'RainSwordLife', bb.T('real'), 6.0, 'RainSword', editable=True)
ev.add_custom_event_node('Evt_RainExpire')
B.compile_blueprint(rs)
ev = G.get_graph_editor(B.find_event_graph(rs))


def evx(name):
    m = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name]
    need(len(m) == 1, name)
    return m[0]


# timer next to the contact timer (end of Evt_Land)
ct = [n for n in ev.list_all_nodes() if 'SetTimerbyEvent' in t(n) and any('Evt_RainContact' in bb.title(q.get_owning_node())
      for q in bb.pin(n, 'Delegate').list_connected_pins())]
need(len(ct) == 1, 'contact timer')
g = GB(ev, ct[0].get_node_pos().x + 320, ct[0].get_node_pos().y)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(ct[0], tm)
link(evx('Evt_RainExpire'), 'OutputDelegate', tm, 'Delegate')
g.getv('RainSwordLife', tm, 'Time')
ex = evx('Evt_RainExpire')
g = GB(ev, 0, 42000)
g._place(ex, True)
ce = g.call('/Script/Engine.Actor.SetActorEnableCollision', bNewActorEnableCollision=False)
chain(ex, ce)
ag = g.pure(ARR + 'Array_Get')
g.getv('RainBreak', ag, 'TargetArray')
g.getv('RainVariant', ag, 'Index')
sf = g.call('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook')
g.getv('Sprite', sf, 'self')
link(ag, bb.output_pins(ag)[0], sf, 'NewFlipbook')
chain(ce, sf)
lp = g.call('/Script/Paper2D.PaperFlipbookComponent.SetLooping', bNewLooping=False)
g.getv('Sprite', lp, 'self')
chain(sf, lp)
pl = g.call('/Script/Paper2D.PaperFlipbookComponent.PlayFromStart')
g.getv('Sprite', pl, 'self')
chain(lp, pl)
ls = g.call('/Script/Engine.Actor.SetLifeSpan')
g.getv('BreakTime', ls, 'InLifespan')
chain(pl, ls)
bb.check_pending()
B.compile_blueprint(rs)
need(not bb.errors(rs), 'rain sword errors ' + str(bb.errors(rs)))
need(A.save_loaded_asset(rs, False), 'save rain sword')
done.append('rain sword breaks after 6 s')
u.log_warning('[SoakFix] ' + ' | '.join(done) + f' backup {bk}')
