"""Unreal Editor Python (editor closed): Arthur ApplyPhase2Art guarded by IsValid (2026-11-25, user runtime error 'Attempted to
access BP_ArthurCrescent_C_23 via property LastProjectile, but ... is not valid (pending kill or garbage)' at ApplyPhase2Art).
The crescent / sword can already be gone when Arthur tells it to use the phase-2 art (destroyed on spawn, or LastProjectile left
from an earlier shot when FireAtAngle spawned nothing). Every ApplyPhase2Art call in BP_Boss_Arthur:
  Branch(bPhase2).then -> IsValid(same target) -> Is Valid: ApplyPhase2Art ; Is Not Valid: the node after the call (join).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ApplyPhaseValid]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ApplyPhaseValidBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
calls = [n for n in ev.list_all_nodes() if bb.title(n).splitlines()[0].replace(' ', '') == 'ApplyPhase2Art']
need(calls, 'no ApplyPhase2Art calls')
n_fix = 0
for c in calls:
    ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(c, 'execute').list_connected_pins()]
    if any(x[0].get_class().get_name() == 'K2Node_MacroInstance' for x in ins):
        continue   # already guarded
    tgt = bb.pin(c, 'self').list_connected_pins()
    need(tgt, 'ApplyPhase2Art target')
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(c, 'then', True).list_connected_pins()]
    bb.pin(c, 'execute').break_pin_links()
    p = c.get_node_pos()
    g = GB(ev, p.x - 260, p.y + 200)
    iv = g.macro('IsValid')
    link(tgt[0].get_owning_node(), str(tgt[0].get_pin_name()), iv, 'InputObject')
    for n, pn in ins:
        link(n, pn, iv, 'exec')
    link(iv, 'Is Valid', c, 'execute')
    for n, pn in nxt:
        link(iv, 'Is Not Valid', n, pn)
    n_fix += 1
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[ApplyPhaseValid] guarded {n_fix} of {len(calls)} calls, backup {bk}')
