"""Unreal Editor Python (editor closed): werewolf leap chain fix (2026-11-15, user '늑대 도약이 1번밖에 안 하고 후딜이 너무 길다',
'도약을 3번으로').

The wolf's LandLeap override has two Parent calls: Branch(bLeaping) true -> Parent -> Branch(bPhase2) -> shockwave loop,
false -> another Parent. fix_wolf_dash_leap_chain.py hooked the repeat / chain-end logic after the false-path Parent, which
never runs on a real landing, so the leap never repeated and the attack only ended at the RecoverySeconds safety limit.
Now: Branch(bPhase2).else and the shockwave ForLoop.Completed also go to the repeat logic, and the repeat no longer needs
phase 2 (AND's bPhase2 input -> true), LeapRepeatsP2 = 3 (= leaps in a row in both phases). BP_Boss_Wolf only (backup).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, log, need, link, lit  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfLeapPath]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfLeapPathBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
ed = bb.graph(wolf, 'LandLeap')
nodes = ed.list_all_nodes()
title = lambda n: str(n.get_node_title()).splitlines()[0]  # noqa: E731


def cond_var(br):
    c = bb.pin(br, 'Condition').list_connected_pins()
    return title(c[0].get_owning_node()) if c else ''


branches = [n for n in nodes if n.get_class().get_name() == 'K2Node_IfThenElse']
phase = [b for b in branches if cond_var(b) == 'Get bPhase2']
need(len(phase) == 1, 'bPhase2 branch: ' + str(len(phase)))
phase = phase[0]
rep = [b for b in branches if cond_var(b).startswith('AND')]
need(len(rep) == 1, 'repeat branch')
rep = rep[0]
loops = [q.get_owning_node() for q in bb.pin(phase, 'then', True).list_connected_pins()]
need(len(loops) == 1 and 'Loop' in title(loops[0]), 'shockwave loop')
need(not bb.pin(phase, 'else', True).list_connected_pins(), 'bPhase2 else free')
need(not bb.pin(loops[0], 'Completed', True).list_connected_pins(), 'loop Completed free')
link(phase, 'else', rep, 'execute')
link(loops[0], 'Completed', rep, 'execute')
# repeat in both phases: AND(bPhase2, LeapIndex + 1 < LeapRepeatsP2) -> A = true
andn = bb.pin(rep, 'Condition').list_connected_pins()[0].get_owning_node()
a_src = bb.pin(andn, 'A').list_connected_pins()
need(a_src and title(a_src[0].get_owning_node()) == 'Get bPhase2', 'AND A = bPhase2')
bb.pin(andn, 'A').break_pin_links()
lit(andn, 'A', True)
ed.remove_nodes([a_src[0].get_owning_node()])
B.compile_blueprint(wolf)
cdo = u.get_default_object(B.generated_class(wolf))
cdo.set_editor_property('LeapRepeatsP2', 3)
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors: ' + str(bb.errors(wolf)))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
log('done')
