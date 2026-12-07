"""Unreal Editor Python (headless), 2026-12-06 user '물기가 다음 공격에는 다시 타겟팅 해야지'.
Bite combo (BP_EnemyBase): ComboLand (hit N lands) -> if hits left, ShowSectorTelegraph(AttackDirection) for hit N+1 -> ComboInterval
-> ComboHit (if bComboReAim: AimAtTarget) -> lunge + hitbox.
 * before 12-06: bReAim true -> aim changed AFTER the telegraph (the bite left the warned sector).
 * wolf_bite_dash_ork_earth_windup_1206.py: bReAim false -> every bite in the first direction (no re-target).
Now (BP_Boss_Wolf only): ComboLand override = if ComboHitsLeft > 0 -> AimAtTarget, then the parent ComboLand -> the next bite's
telegraph is drawn toward the player's current position and the bite goes exactly there (bReAim stays false).
The first bite keeps the windup direction. BP_EnemyBase is unchanged."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfBiteReAim]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfBiteReAimBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
BASE = '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.BP_EnemyBase_C'

wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
need(not G.get_graph_editor_by_name(wolf, 'ComboLand'), 'wolf already overrides ComboLand')
ed, entry, parent = bb.override(wolf, 'ComboLand')
outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(entry, 'then', True).list_connected_pins()]
need(len(outs) == 1 and outs[0][0] == parent, 'entry -> parent')
bb.pin(entry, 'then', True).break_pin_links()
p = entry.get_node_pos()
g = GB(ed, p.x + 300, p.y)
br = g.branch()
chain(entry, br)
gt = g.pure('/Script/Engine.KismetMathLibrary.Greater_IntInt', B=0)
g.getv('ComboHitsLeft', gt, 'A')
link(gt, 'ReturnValue', br, 'Condition')
aim = g.call(BASE + '.AimAtTarget')
link(br, 'then', aim, 'execute')
link(aim, 'then', parent, 'execute')
link(br, 'else', parent, 'execute')
parent.set_node_pos(u.IntPoint(int(g.x), int(p.y)))
bb.check_pending()
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'wolf errors ' + str(bb.errors(wolf)))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save wolf')
sc = [n for n in bb.graph(wolf, 'OnAttackRelease').list_all_nodes() if t(n) == 'StartCombo']
u.log_warning('[WolfBiteReAim] DONE ComboLand override (hits left > 0 -> AimAtTarget -> parent), StartCombo bReAim '
              + str(bb.pin(sc[0], 'bReAim').get_pin_value()) + ', backup ' + str(bk))
