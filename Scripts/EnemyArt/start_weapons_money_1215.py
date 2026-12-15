"""2026-12-15 user: start rooms only stage weapons per floor (1F stage1, 2F stage2, 3F stage3), start money 99, start relic slots 8.
- Main mode start room DAs (all used BP_Layout_Start with 5 weapons) -> per-floor layouts already holding only that stage's weapons:
  F01 Linear_Start_F01 (sealed Caliburn + oak staff), F02 Linear_Start_F02 (Caliburn + crystal cave staff),
  F03 + F04 Linear_Start_F03 (Excalibur + Merlin staff; 4F unspecified -> same as 3F). Demo level already uses these.
- BP_Player_Pixel StatsComponent BaseStats: Money 9999 -> 99, MaxPassiveRelicCount 999 -> 8 (test values from 0.9.0 e815b8dc2)."""
import os, shutil, time
from pathlib import Path
import unreal as u
T = '[SWM]'
def need(c, m):
    if not c: raise RuntimeError(T + ' ' + m)
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/StartWeaponsMoneyBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
L = '/Game/Game/Maps/Layouts/Linear/BP_Layout_Linear_Start_F0%d.BP_Layout_Linear_Start_F0%d_C'
plan = {'DA_Floor_Example_01': 1, 'DA_Floor_Encounter_02': 2, 'DA_Floor_Encounter_03': 3, 'DA_Floor_Final_04': 3}
EAL = u.EditorAssetLibrary
for fl, stage in plan.items():
    f = u.load_asset('/Game/Game/Maps/Data/Floors/' + fl); need(f, fl)
    room = f.get_editor_property('StartRoom'); need(room, fl + ' start')
    old = room.get_editor_property('LayoutClass'); need(old and old.get_name() == 'BP_Layout_Start_C', f'{fl} unexpected layout {old}')
    src = Path(u.SystemLibrary.get_system_path(room)); shutil.copy2(src, bk / src.name)
    cls = u.load_class(None, L % (stage, stage)); need(cls, 'layout class')
    room.set_editor_property('LayoutClass', cls)
    need(EAL.save_loaded_asset(room, False), 'save ' + room.get_name())
    u.log_warning(f'{T} {fl} {room.get_name()} layout BP_Layout_Start -> {cls.get_name()}')
bp = u.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel')
src = Path(u.SystemLibrary.get_system_path(bp)); shutil.copy2(src, bk / src.name)
SDS = u.get_engine_subsystem(u.SubobjectDataSubsystem); BFL = u.SubobjectDataBlueprintFunctionLibrary
done = 0
for h in SDS.k2_gather_subobject_data_for_blueprint(bp):
    o = BFL.get_object(BFL.get_data(h))
    if not o or o.get_name() != 'StatsComponent': continue
    d = dict(o.get_editor_property('BaseStats'))
    need(d.get(u.ARStatType.MONEY) == 9999 and d.get(u.ARStatType.MAX_PASSIVE_RELIC_COUNT) == 999, f'unexpected {d.get(u.ARStatType.MONEY)} {d.get(u.ARStatType.MAX_PASSIVE_RELIC_COUNT)}')
    d[u.ARStatType.MONEY] = 99.0; d[u.ARStatType.MAX_PASSIVE_RELIC_COUNT] = 8.0
    o.set_editor_property('BaseStats', d); done += 1
need(done == 1, 'StatsComponent template not found')
u.BlueprintEditorLibrary.compile_blueprint(bp)
need(bp.get_editor_property('status') == u.BlueprintStatus.BS_UP_TO_DATE, 'player compile')
need(EAL.save_loaded_asset(bp, False), 'save player')
cdo = u.get_default_object(u.BlueprintEditorLibrary.generated_class(bp))
for c in cdo.get_components_by_class(u.ActorComponent):
    try: d = c.get_editor_property('BaseStats')
    except Exception: continue
    u.log_warning(f'{T} CDO check Money={d.get(u.ARStatType.MONEY)} MaxPassive={d.get(u.ARStatType.MAX_PASSIVE_RELIC_COUNT)}')
u.log_warning(f'{T} DONE backup {bk}')
