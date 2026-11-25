"""Unreal Editor Python (editor closed): wolf boss roar summons 3 wolves (2026-11-24, user '늑대 보스의 늑대 소환을 3마리로').
DA_WolfRoarSummon (enemy folder) rules WolfRoar_P1 / WolfRoar_P2 RequestedCount -> 3 (P2 was 5; the wolf boss fights in phase 2)."""
import shutil
import time
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfRoarCountBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/DA_WolfRoarSummon.uasset', bk)
da = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/DA_WolfRoarSummon')
rules = list(da.get_editor_property('rules'))
for r in rules:
    r.set_editor_property('requested_count', 3)
da.set_editor_property('rules', rules)
assert u.EditorAssetLibrary.save_loaded_asset(da, False)
da = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/DA_WolfRoarSummon')
u.log_warning('[WolfRoarCount] ' + str([(str(r.get_editor_property('rule_id')), r.get_editor_property('requested_count')) for r in da.get_editor_property('rules')]) + f' backup {bk}')
