"""Unreal Editor Python (editor closed): add the missing windup routes for GroundSlam / ClawFrenzy on BP_Boss_Wolf.

OnAttackWindupStart Switch Default -> Branch(AttackId == GroundSlam) -> ShowCircleTelegraph(self, SlamRadius)
                                   -> Branch(AttackId == ClawFrenzy) -> ShowSectorTelegraph -> else Parent.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, A, KML, BPS, log, need, link, pin, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfWindup]'
P = Path(u.Paths.project_dir()).resolve()
WOLF = BPS + 'Ch1/BP_Boss_Wolf'
bk = P / ('Saved/WolfWindupBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / ('Content' + WOLF[len('/Game'):] + '.uasset'), bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
wolf = bb.load(WOLF)
ed = bb.graph(wolf, 'OnAttackWindupStart')
nodes = ed.list_all_nodes()
need(not any(n.find_input_pin('B').is_valid() and str(n.find_input_pin('B').get_pin_value()) in ('GroundSlam', 'ClawFrenzy')
             for n in nodes if n.get_class().get_name() == 'K2Node_CallFunction'), 'already routed')
sw = [n for n in nodes if n.get_class().get_name() == 'K2Node_SwitchName'][0]
brk = [n for n in nodes if n.get_class().get_name() == 'K2Node_BreakStruct'][0]
idp = [p for p in bb.output_pins(brk) if p.startswith('AttackId')][0]
entry = bb.entry_of(ed)
parent = [n for n in nodes if n.get_class().get_name() == 'K2Node_CallParentFunction'][0]
pin(sw, 'Default', True).break_pin_links()
g = GB(ed, sw.get_node_pos().x + 320, 1200)
prev = (sw, 'Default')
for aid in ('GroundSlam', 'ClawFrenzy'):
    eq = g.pure(KML + 'EqualEqual_NameName', B=aid)
    link(brk, idp, eq, 'A')
    b = g.branch()
    link(prev[0], prev[1], b, 'execute')
    link(eq, 'ReturnValue', b, 'Condition')
    g2 = GB(ed, b.get_node_pos().x + 320, b.get_node_pos().y + 300)
    if aid == 'GroundSlam':
        c = g2.call(BASE + '.ShowCircleTelegraph')
        al = g2.pure('/Script/Engine.Actor.K2_GetActorLocation')
        link(g2.self_(), 'self', al, 'self')
        link(al, 'ReturnValue', c, 'Location')
        g2.getv('SlamRadius', c, 'Radius')
    else:
        c = g2.call(BASE + '.ShowSectorTelegraph')
    link(b, 'then', c, 'execute')
    link(entry, 'Attack', c, 'Attack')
    prev = (b, 'else')
link(prev[0], prev[1], parent, 'execute')
bb.check_pending()
B.compile_blueprint(wolf)
errs = bb.errors(wolf)
need(not errs, 'errors ' + str(errs))
need(A.save_loaded_asset(wolf, False), 'save')
log('windup routes added, saved')
