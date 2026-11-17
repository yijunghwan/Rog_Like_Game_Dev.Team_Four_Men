"""Unreal Editor Python (editor closed): bosses are not staggered by hits (2026-11-15, user '보스들이 공격받으면 경직 걸리는 거 안 걸리게').
BP_BossBase CDO StaggerComponent.bCanBeStaggered = false (children inherit). Groggy gauge / phase groggy are unaffected."""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/NoStaggerBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.uasset', bk)
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
bp = u.load_asset(R + 'Base/BP_BossBase.BP_BossBase')
cdo = u.get_default_object(B.generated_class(bp))
sc = cdo.get_editor_property('stagger_component')
sc.set_editor_property('bCanBeStaggered', False)
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
out = []
for rel in ('Base/BP_BossBase', 'Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur', 'Ch1/BP_Wolf'):
    b = u.load_asset(R + rel + '.' + rel.split('/')[-1])
    c = u.get_default_object(B.generated_class(b))
    out.append(f"{rel}={c.get_editor_property('stagger_component').get_editor_property('bCanBeStaggered')}")
u.log_warning('[NoStagger] ' + ' '.join(out))
