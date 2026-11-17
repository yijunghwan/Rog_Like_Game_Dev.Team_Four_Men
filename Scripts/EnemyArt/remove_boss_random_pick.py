"""Unreal Editor Python (editor closed): undo setup_boss_random_pick.py (2026-11-15, user '스킬 랜덤하게 하던 거 취소').
Removes the FindUsableAttack override from BP_BossBase (backup first) -> bosses use BP_EnemyBase.FindUsableAttack again
(first usable attack in array order; boss Attacks are kept sorted by cooldown, longest first). UsableAttackIdx var stays unused."""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/RemoveRandomPickBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.uasset', bk)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.BP_BossBase')
assert G.get_graph_editor_by_name(bp, 'FindUsableAttack'), 'no override found'
B.remove_function_graph(bp, 'FindUsableAttack')
B.compile_blueprint(bp)
assert not G.get_graph_editor_by_name(bp, 'FindUsableAttack'), 'still there'
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log_warning('[RandomPick] override removed')
