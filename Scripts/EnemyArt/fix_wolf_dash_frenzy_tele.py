"""Unreal Editor Python (editor closed): werewolf fixes (2026-11-15, user '늑대 돌진이 전조 길이만큼 가지 않고 중간에 끊겨',
'늑대 할퀴어서 20개 날리는 거 전조를 직사각형으로').

BP_Boss_Wolf only, in place (backup).
  * Dash: BP_EnemyBase Evt_DashStep stops at DashDistance OR after DashMaxSeconds; the boss's DashMaxSeconds was shorter
    than DashDistance / DashSpeed, so the dash ended before the end of the line. DashMaxSeconds = DashDistance / DashSpeed + 0.3.
  * ClawFrenzy windup: ShowSectorTelegraph -> ShowBossTele box from the wolf along AttackDirection
    (FrenzyTeleLength 900, FrenzyTeleWidth 220, Duration = Scaled windup).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, log, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfFix]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfDashTeleBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
WOLF = bb.cls_path(wolf)
ev = G.get_graph_editor(B.find_event_graph(wolf))
names = [str(v) for v in B.list_member_variable_names(wolf)]
for n, d in (('FrenzyTeleLength', 900), ('FrenzyTeleWidth', 220)):
    if n not in names:
        bb.add_var(wolf, ev, n, bb.T('real'), d, 'Wolf', editable=True)
B.compile_blueprint(wolf)

ed = bb.graph(wolf, 'OnAttackWindupStart')
eqs = [n for n in ed.list_all_nodes() if bb.has_pin(n, 'B') and str(n.find_input_pin('B').get_pin_value()) == 'ClawFrenzy']
need(len(eqs) == 1, 'ClawFrenzy compare')
br = bb.pin(eqs[0], 'ReturnValue', True).list_connected_pins()[0].get_owning_node()
old = [q.get_owning_node() for q in bb.pin(br, 'then', True).list_connected_pins()]
need(len(old) == 1 and 'Sector' in bb.title(old[0]), 'ClawFrenzy telegraph node: ' + str([bb.title(o) for o in old]))
p = old[0].get_node_pos()
ed.remove_nodes(old)
entry = bb.entry_of(ed)
g = GB(ed, p.x, p.y)
loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', loc, 'self')
bb.show_tele(g, br, 'then', WOLF, 2, location=(loc, 'ReturnValue'), length='FrenzyTeleLength', width='FrenzyTeleWidth',
             facing='AttackDirection', duration=(bb.windup_time(g, entry, 'Attack', BASE), 'Result'), color='red')
bb.check_pending()
B.compile_blueprint(wolf)

cdo = u.get_default_object(B.generated_class(wolf))
dist, spd, mx = (float(cdo.get_editor_property(n)) for n in ('DashDistance', 'DashSpeed', 'DashMaxSeconds'))
new = round(dist / max(spd, 1.0) + 0.3, 2)
cdo.set_editor_property('DashMaxSeconds', new)
log(f'dash distance {dist} speed {spd} max seconds {mx} -> {new}')
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors: ' + str(bb.errors(wolf)))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
u.log_warning(f'[WolfFix] dash {dist}/{spd}: DashMaxSeconds {mx} -> {new}')
