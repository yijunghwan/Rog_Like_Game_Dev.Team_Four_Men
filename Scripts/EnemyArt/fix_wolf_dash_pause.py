"""Unreal Editor Python (editor closed): werewolf dash chain pauses with an aim line (2026-11-15, user
'돌진을 여러 번 하는 스킬은 잠깐 멈출 때 시간 조금 늘리고 조준선 다시 그리고 출발하면 조준선은 지우고').

BP_Boss_Wolf only (in place, backup). StopDash override was: ... -> AimAtTarget -> StartDash(DashAttack).
Now: ... -> AimAtTarget -> ShowBossTele(box from the wolf along AttackDirection, Length DashDistance,
Width DashAimWidth, Duration DashPause) -> Evt_ArmDashResume (event graph) -> timer Evt_DashResume (DashPause).
Evt_DashResume: IsActionActive(CurrentAttackHandle) -> StartDash(DashAttack) (same direction as the line; the
boss telegraph disappears by itself at that moment, Hold 0). A groggy/stun cancel ends the action, so no resume.
New vars (category Wolf): DashPause 0.5, DashAimWidth 160.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, BPS, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[DashPause]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfDashPauseBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
log('backup ' + str(bk))

base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
ACTIVE = '/Script/Action_RogueLike.ARActionComponent.IsActionActive'
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
WOLF = bb.cls_path(wolf)
ev = G.get_graph_editor(B.find_event_graph(wolf))
need('DashPause' not in [str(v) for v in B.list_member_variable_names(wolf)], 'already built')
bb.add_var(wolf, ev, 'DashPause', bb.T('real'), 0.5, 'Wolf', editable=True)
bb.add_var(wolf, ev, 'DashAimWidth', bb.T('real'), 160, 'Wolf', editable=True)
ev.add_custom_event_node('Evt_DashResume')
ev.add_custom_event_node('Evt_ArmDashResume')
B.compile_blueprint(wolf)
ev = G.get_graph_editor(B.find_event_graph(wolf))
resume = [n for n in ev.list_all_nodes() if bb.title(n).startswith('Evt_DashResume')][0]
arm = [n for n in ev.list_all_nodes() if bb.title(n).startswith('Evt_ArmDashResume')][0]

ed = bb.graph(wolf, 'StopDash')
sd = [n for n in ed.list_all_nodes() if bb.title(n).replace(' ', '') == 'StartDash']
need(len(sd) == 1, 'StopDash StartDash node')
sd = sd[0]
src = bb.pin(sd, 'execute').list_connected_pins()
need(len(src) == 1 and 'AimAtTarget' in bb.title(src[0].get_owning_node()).replace(' ', ''), 'AimAtTarget -> StartDash')
aim = src[0].get_owning_node()
pos = sd.get_node_pos()
ed.remove_nodes([sd] + [q.get_owning_node() for p in sd.list_all_pins() for q in p.list_connected_pins()
                        if q.get_owning_node().get_class().get_name() == 'K2Node_VariableGet'])
g = GB(ed, pos.x, pos.y)
loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', loc, 'self')
tele = bb.show_tele(g, aim, 'then', WOLF, 2, location=(loc, 'ReturnValue'), length='DashDistance', width='DashAimWidth',
                    facing='AttackDirection', duration='DashPause', hold=0.0, color='red')
chain(tele, g.call(WOLF + '.Evt_ArmDashResume'))   # timer delegates must be made in the event graph

g = GB(ev, 0, 4900)
g._place(arm, True)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(arm, tm)
link(resume, 'OutputDelegate', tm, 'Delegate')
g.getv('DashPause', tm, 'Time')

g = GB(ev, 0, 5200)
g._place(resume, True)
act = g.pure(ACTIVE)
g.getv('ActionComp', act, 'self')
g.getv('CurrentAttackHandle', act, 'Handle')
br = g.branch()
chain(resume, br)
link(act, 'ReturnValue', br, 'Condition')
st = g.call(BASE + '.StartDash')
link(br, 'then', st, 'execute')
g.getv('DashAttack', st, 'Attack')
bb.check_pending()

B.compile_blueprint(wolf)
err = bb.errors(wolf)
need(not err, 'compile errors: ' + str(err))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
log('done')
