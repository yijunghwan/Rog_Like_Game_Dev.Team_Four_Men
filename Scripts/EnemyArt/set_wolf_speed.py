"""Unreal Editor Python (editor closed): werewolf faster (2026-11-15, user '늑대는 전조랑 스킬 속도, 이속 등 속도 관련으로 더 높이자',
'늑대 대시 전조 라인이 실제 거리에 비해 맞지 않아'). BP_Boss_Wolf CDO only (backup): base movement-skill variables that are not
in the balance sheet. DashMaxSeconds is raised so the dash always stops by distance (= the telegraph line length)."""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfSpeedBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.BP_Boss_Wolf')
cdo = u.get_default_object(B.generated_class(bp))
out = []
for name, val in (('DashSpeed', 2600.0), ('DashMaxSeconds', 3.0), ('LeapDuration', 0.28), ('ComboLungeSpeed', 900.0)):
    old = cdo.get_editor_property(name)
    cdo.set_editor_property(name, val)
    out.append(f'{name} {old}->{val}')
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log_warning('[WolfSpeed] ' + ', '.join(out))
