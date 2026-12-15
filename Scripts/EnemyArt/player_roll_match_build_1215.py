"""2026-12-15 user: match player stats to teammate's 1.0.0 demo build (cooked BP_Player_Pixel read from zip):
RollCooldown 500 -> 250, RollEvasionDuration 0.35 -> 0.4 (Money 99 / MaxPassive 8 already set)."""
import shutil, time
from pathlib import Path
import unreal as u
T='[PRM]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/PlayerRollMatchBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
bp = u.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel')
src = Path(u.SystemLibrary.get_system_path(bp)); shutil.copy2(src, bk / src.name)
SDS = u.get_engine_subsystem(u.SubobjectDataSubsystem); BFL = u.SubobjectDataBlueprintFunctionLibrary
n = 0
for h in SDS.k2_gather_subobject_data_for_blueprint(bp):
    o = BFL.get_object(BFL.get_data(h))
    if not o or o.get_name() != 'StatsComponent': continue
    d = dict(o.get_editor_property('BaseStats'))
    assert d[u.ARStatType.ROLL_COOLDOWN] == 500 and abs(d[u.ARStatType.ROLL_EVASION_DURATION] - 0.35) < 1e-4
    d[u.ARStatType.ROLL_COOLDOWN] = 250.0; d[u.ARStatType.ROLL_EVASION_DURATION] = 0.4
    o.set_editor_property('BaseStats', d); n += 1
assert n == 1
u.BlueprintEditorLibrary.compile_blueprint(bp)
assert bp.get_editor_property('status') == u.BlueprintStatus.BS_UP_TO_DATE
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
cdo = u.get_default_object(u.BlueprintEditorLibrary.generated_class(bp))
for c in cdo.get_components_by_class(u.ActorComponent):
    try: d = c.get_editor_property('BaseStats')
    except Exception: continue
    for k, v in sorted(d.items(), key=lambda kv: str(kv[0])):
        u.log_warning(f'{T} {str(k).split(".")[-1].split(":")[0]} = {round(v,3)}')
u.log_warning(f'{T} DONE backup {bk}')
