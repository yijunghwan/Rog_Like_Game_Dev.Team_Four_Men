"""2026-12-15 user: Arthur P2 health bar looks empty while still alive.
Cause: EnemyHealthBar.PhaseProfile (DA_EnemyHealthBar_ArthurP2, 0~50%) set 12-12 (2b90d088e) was lost in merge cd5ef6ff8 (12-15),
so P2 kept the P1 profile (50~100%) -> bar shows 0 for the whole second half. Restore PhaseProfile only."""
import shutil, time
from pathlib import Path
import unreal as u
T = '[AP2]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurP2BarBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur')
src = Path(u.SystemLibrary.get_system_path(bp)); shutil.copy2(src, bk / src.name)
p2 = u.load_asset('/Game/Game/UI/Widgets/EnemyBars/DA_EnemyHealthBar_ArthurP2')
assert p2
u.log_warning(f'{T} P2 profile min={p2.get_editor_property("HealthDisplayMinPercent")} max={p2.get_editor_property("HealthDisplayMaxPercent")}')
SDS = u.get_engine_subsystem(u.SubobjectDataSubsystem); BFL = u.SubobjectDataBlueprintFunctionLibrary
n = 0
for h in SDS.k2_gather_subobject_data_for_blueprint(bp):
    o = BFL.get_object(BFL.get_data(h))
    if o and 'HealthBar' in o.get_class().get_name():
        assert o.get_editor_property('PhaseProfile') is None
        o.set_editor_property('PhaseProfile', p2); n += 1
if n == 0:
    cdo = u.get_default_object(u.BlueprintEditorLibrary.generated_class(bp))
    for c in cdo.get_components_by_class(u.ActorComponent):
        if 'HealthBar' in c.get_class().get_name():
            c.set_editor_property('PhaseProfile', p2); n += 1
assert n >= 1
u.BlueprintEditorLibrary.compile_blueprint(bp)
assert bp.get_editor_property('status') == u.BlueprintStatus.BS_UP_TO_DATE
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
cdo = u.get_default_object(u.BlueprintEditorLibrary.generated_class(bp))
for c in cdo.get_components_by_class(u.ActorComponent):
    if 'HealthBar' in c.get_class().get_name():
        u.log_warning(f'{T} check {c.get_editor_property("HealthBarProfile").get_name()} / {c.get_editor_property("PhaseProfile").get_name()}')
u.log_warning(f'{T} DONE set={n} backup {bk}')
