"""Create an isolated five-room boss test floor; never save original content."""
from pathlib import Path
import hashlib
import json
import traceback
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
OUT = P / 'Saved/BossCrossTest_20261117'
OUT.mkdir(parents=True, exist_ok=True)
ROOT = '/Game/Game/Tests'
DATA = ROOT + '/Data'
LAYOUT = ROOT + '/Blueprints/BP_Layout_BossCenter'
MAP = ROOT + '/Maps/L_BossCrossTest'
OWNED_PATHS = {LAYOUT, MAP, DATA + '/DA_Floor_BossCrossTest'} | {
    DATA + '/DA_Room_BossTest_' + name for name in ('Wolf', 'OrkLord', 'DungeonCore', 'Arthur')}
E, B, A = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.ARMapAuthoringLibrary
T = u.AssetToolsHelpers.get_asset_tools()
report = {'success': False, 'saved': []}
manifest = OUT / 'owned-assets.json'
owned = set(json.loads(manifest.read_text(encoding='utf-8'))) if manifest.exists() else set()

def own(path):
    assert path in OWNED_PATHS
    if E.does_asset_exist(path):
        assert path in owned, 'Existing user asset: ' + path
    else:
        owned.add(path)
        manifest.write_text(json.dumps(sorted(owned), indent=2), encoding='utf-8')

def save(asset):
    path = asset.get_path_name().split('.')[0]
    assert path in owned
    assert E.save_loaded_asset(asset, False), path
    report['saved'].append(path)

def data(cls, **values):
    obj = cls()
    for key, value in values.items():
        obj.set_editor_property(key, value)
    return obj

def copy(source, destination):
    own(destination)
    asset = u.load_asset(destination) if E.does_asset_exist(destination) else E.duplicate_asset(source, destination)
    assert asset, destination
    return asset

def fingerprint():
    # Protect every existing game source/config/package, including the four bosses.
    result = {}
    owned_files = {P / 'Content' / (path.removeprefix('/Game/') +
        ('.umap' if path == MAP else '.uasset')) for path in OWNED_PATHS}
    for directory in ('Source', 'Config', 'Content'):
        for path in (P / directory).rglob('*'):
            if path.is_file() and path not in owned_files:
                result[str(path.relative_to(P))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result

before = fingerprint()
try:
    layout_path = LAYOUT
    # Copy the already rooted layout and move its first marker; inherited roots
    # and component attachments stay intact without changing authoring helpers.
    layout = copy('/Game/Game/Maps/Layouts/BP_Layout_Boss', layout_path)
    subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    library = u.SubobjectDataBlueprintFunctionLibrary
    templates = {str(library.get_variable_name(library.get_data(handle))):
        library.get_object_for_blueprint(library.get_data(handle), layout)
        for handle in subsystem.k2_gather_subobject_data_for_blueprint(layout)}
    marker = templates['Spawn_1']
    assert isinstance(marker, u.ARMapSpawnPointComponent)
    for key, value in {'MarkerId': 'BossCenter', 'RuleId': 'Boss',
                       'relative_location': u.Vector(0, 0, 110)}.items():
        marker.set_editor_property(key, value)
    B.compile_blueprint(layout)
    u.get_default_object(B.generated_class(layout)).set_editor_property(
        'ExcludedSpawnPointIds', ['Enemy_02', 'Enemy_03', 'Enemy_04'])
    B.compile_blueprint(layout)
    assert layout.get_editor_property('status') == u.BlueprintStatus.BS_UP_TO_DATE
    save(layout)
    groups, requirements = [], []
    definitions = []
    for ident, title, class_path in (
        ('Wolf', '늑대 우두머리', 'Ch1/BP_Boss_Wolf'),
        ('OrkLord', '오크 로드', 'Ch2/BP_Boss_OrkLord'),
        ('DungeonCore', '던전 코어', 'Ch3/BP_Boss_DungeonCore'),
        ('Arthur', '아서', 'Final/BP_Boss_Arthur'),
    ):
        enemy_path = '/Game/Game/Objects/Characters/Enemies/Blueprints/' + class_path
        enemy = u.load_class(None, enemy_path + '.' + class_path.rsplit('/', 1)[1] + '_C')
        assert enemy, enemy_path
        distance = data(u.ARMapDistanceRule, Minimum=1, bUseMaximum=True, Maximum=1)
        room = copy('/Game/Game/Maps/Data/Rooms/DA_Room_Boss_01', DATA + '/DA_Room_BossTest_' + ident)
        rule = data(u.ARMapSpawnRule, RuleId='Boss', MarkerIds=['BossCenter'],
            Candidates=[data(u.ARMapEnemyCandidate, EnemyClass=enemy, Weight=1.)],
            SpawnChance=1., bChancePerMarker=False, RequestedCount=1, MinimumCount=1,
            bBlocksClear=True, Safety=data(u.ARMapPlacementSafety, bAdjustNearby=False))
        wave = data(u.ARMapWaveDefinition, WaveId='Boss', SpawnRuleIds=['Boss'])
        for key, value in {'VariantId': 'BossTest_' + ident, 'DisplayName': title + ' 테스트방',
            'AllowedDistance': distance, 'MinimumWhenSelected': 1, 'bUseMaximum': True,
            'Maximum': 1, 'AllowedEntrances': 15, 'LayoutClass': B.generated_class(layout),
            'bUseCombat': True, 'SpawnRules': [rule], 'SharedPatterns': [], 'Quotas': [],
            'Waves': [wave], 'ClearReward': u.ARMapRewardDefinition()}.items():
            room.set_editor_property(key, value)
        validation = room.validate_definition()
        assert validation[0] if isinstance(validation, tuple) else validation, str(validation)
        save(room)
        group_id = 'BossTest_' + ident
        groups.append(data(u.ARMapGroupDefinition, GroupId=group_id, DisplayName=title,
            Distance=distance, ConnectionRule=u.ARMapConnectionRule.LEAF, bUseMaximum=True,
            Maximum=1, Candidates=[data(u.ARMapRoomCandidate, Room=room, Weight=1.)]))
        requirements.append(data(u.ARMapRequiredPlacement, RequirementId=group_id, GroupId=group_id,
                                  Count=1, ExactRoom=room))
        definitions.append({'boss': title, 'room': room.get_path_name(), 'class': enemy.get_path_name()})
    floor = copy('/Game/Game/Maps/Data/Floors/DA_Floor_Example_01', DATA + '/DA_Floor_BossCrossTest')
    settings = floor.get_editor_property('Generation')
    settings.set_editor_property('ExtraConnectionChance', 0.)
    settings.set_editor_property('MaxExtraEdges', 0)
    for key, value in {'FloorId': 'BossCrossTest', 'DisplayName': '4보스 거리1 테스트',
        'TotalRoomCount': 5, 'StartRoom': u.load_asset('/Game/Game/Maps/Data/Rooms/DA_Room_Start_01'),
        'Groups': groups, 'Requirements': requirements, 'CheckpointRoom': None,
        'NextFloor': None, 'Generation': settings}.items():
        floor.set_editor_property(key, value)
    save(floor)
    map_path = MAP
    own(map_path)
    level = u.get_editor_subsystem(u.LevelEditorSubsystem)
    assert level.load_level(map_path) if E.does_asset_exist(map_path) else level.new_level_from_template(map_path, '/Game/Game/Maps/Main/LevelTestXY')
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    managers = [actor for actor in actors if actor.get_component_by_class(u.ARMapRuntimeComponent)]
    assert len(managers) == 1
    runtime = managers[0].get_component_by_class(u.ARMapRuntimeComponent)
    runtime.set_editor_property('InitialFloor', floor)
    runtime.set_editor_property('InitialSeed', 1)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    assert u.EditorLoadingAndSavingUtils.save_map(world, map_path)
    report['saved'].append(map_path)
    report.update(map=map_path, bosses=definitions, protected_files=len(before))
    assert fingerprint() == before, 'An existing source/config/content file changed'
    report.update(success=True, existing_files_unchanged=True)
except Exception:
    report['error'] = traceback.format_exc()
finally:
    (OUT / 'create.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    if not report['success']:
        raise RuntimeError(report['error'])
