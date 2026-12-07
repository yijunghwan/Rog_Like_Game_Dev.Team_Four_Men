"""Unreal Editor Python (editor closed), 2026-12-03 second half of fix_arthur_whirl_spin_spike_x.py (separate process).
BP_Boss_Arthur Evt_WhirlHit: the spin picture is spawned only on the first slash, as a loop (LoopFB = the P1/P2 WhirlActiveWorld,
Life = WhirlHits x WhirlInterval, attached) instead of a one-shot restarted every slash.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WhirlSpinFX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/WhirlSpinFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


ev = G.get_graph_editor(B.find_event_graph(art))
wh = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_WhirlHit'][0]
sg = [q.get_owning_node() for q in bb.pin(wh, 'then', True).list_connected_pins()]
# Evt_WhirlHit -> (PhaseFB is pure or exec) -> SpawnGroundFX ; find the SpawnGroundFX reached first
first = sg[0]
fxn = first
steps = 0
while t(fxn) != 'SpawnGroundFX' and steps < 4:
    fxn = [q.get_owning_node() for q in bb.pin(fxn, 'then', True).list_connected_pins()][0]
    steps += 1
need(t(fxn) == 'SpawnGroundFX', 'whirl fx ' + t(fxn))
u.log_warning('[WhirlSpinFX] step A fx found')
g = GB(ev, fxn.get_node_pos().x, fxn.get_node_pos().y + 350)
cv = g.pure(KML + 'Conv_IntToDouble')
g.getv('WhirlHits', cv, 'InInt')
lf = g.pure(KML + 'Multiply_DoubleDouble')
link(cv, 'ReturnValue', lf, 'A')
g.getv('WhirlInterval', lf, 'B')
u.log_warning('[WhirlSpinFX] step B0 nodes')
link(lf, 'ReturnValue', fxn, 'Life')
u.log_warning('[WhirlSpinFX] step B1 life')
src = bb.pin(fxn, 'StartFB').list_connected_pins()
need(src, 'whirl fx StartFB source')
src_node, src_pin = src[0].get_owning_node(), str(src[0].get_pin_name())
bb.pin(fxn, 'StartFB').break_pin_links()
link(src_node, src_pin, fxn, 'LoopFB')
u.log_warning('[WhirlSpinFX] step C life')
# only the first slash spawns it: Evt_WhirlHit -> Branch(WhirlHit == 0) -> True: old chain ; False: the node after Attach
att = [q.get_owning_node() for q in bb.pin(fxn, 'then', True).list_connected_pins()]
need(len(att) == 1 and 'Attach' in t(att[0]), 'attach after fx ' + str([t(x) for x in att]))
after = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(att[0], 'then', True).list_connected_pins()]
need(len(after) == 1, 'after attach')
bb.pin(wh, 'then', True).break_pin_links()
u.log_warning('[WhirlSpinFX] step D attach ok')
g = GB(ev, wh.get_node_pos().x + 200, wh.get_node_pos().y - 300)
eq = g.pure(KML + 'EqualEqual_IntInt', B=0)
g.getv('WhirlHit', eq, 'A')
br = g.branch()
link(wh, 'then', br, 'execute')
link(eq, 'ReturnValue', br, 'Condition')
link(br, 'then', first, 'execute')
link(br, 'else', after[0][0], after[0][1])
u.log_warning('[WhirlSpinFX] step E branch')
done.append('whirl spin picture: one loop for the whole spin')

bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save')
u.log_warning('[WhirlSpinFX] ' + ' | '.join(done) + f' backup {bk}')
