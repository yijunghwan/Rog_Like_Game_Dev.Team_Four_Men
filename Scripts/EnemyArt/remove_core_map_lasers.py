"""Unreal Editor Python (editor closed): dungeon core without the map-placed lasers (2026-11-18, user '코어의 맵에 배치되는 레이저는
없애줘' = DropLasers (circles from above) + LineLasers (lines across the arena), same as the 11-17 '맵에 소환되는 레이저').
BP_Boss_DungeonCore CDO only (backup): those two AttackIds removed from Attacks and from SkillIds / SkillFirstDelays /
SkillLocks. CastDrop / CastLineLasers / PrepDrop stay in the graph unused (rotating + converging lasers stay)."""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
DROP = ('DropLasers', 'LineLasers')
bk = P / ('Saved/CoreNoMapLaserBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
core = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.BP_Boss_DungeonCore')
cdo = u.get_default_object(B.generated_class(core))
attacks = [a for a in cdo.get_editor_property('Attacks') if str(a.get_editor_property('AttackId')) not in DROP]
cdo.set_editor_property('Attacks', attacks)
ids = [str(x) for x in cdo.get_editor_property('SkillIds')]
keep = [i for i, x in enumerate(ids) if x not in DROP]
for var in ('SkillIds', 'SkillFirstDelays', 'SkillLocks'):
    arr = list(cdo.get_editor_property(var))
    cdo.set_editor_property(var, [arr[i] for i in keep])
B.compile_blueprint(core)
assert u.EditorAssetLibrary.save_loaded_asset(core, False)
c2 = u.get_default_object(B.generated_class(core))
u.log_warning('[NoMapLaser] attacks=' + str([str(a.get_editor_property('AttackId')) for a in c2.get_editor_property('Attacks')])
              + ' skills=' + str([str(x) for x in c2.get_editor_property('SkillIds')]) + ' backup ' + str(bk))
