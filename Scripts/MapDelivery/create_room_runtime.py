"""Create floor/room DAs and reversible legacy adapters. Never remove original BP nodes."""
import json
from pathlib import Path
import unreal

B, E, A = unreal.BlueprintEditorLibrary, unreal.EditorAssetLibrary, unreal.ARMapAuthoringLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
ROOT = '/Game/Game/Maps'
OUT = Path(unreal.Paths.project_saved_dir())/'MapImplementation_20261027'
report = {'saved': [], 'adapters': [], 'preserved_nodes': {}}

def save(asset):
    path = asset.get_path_name()
    assert path.startswith(ROOT+'/') or path in ['/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager', '/Game/Game/Maps/Rooms/BP_RoomBase_XY.BP_RoomBase_XY']
    assert E.save_loaded_asset(asset, False), path
    report['saved'].append(path)

def create(path, cls, factory):
    obj = unreal.load_asset(path) if E.does_asset_exist(path) else TOOLS.create_asset(path.rsplit('/',1)[1],path.rsplit('/',1)[0],cls,factory)
    assert isinstance(obj, cls), path
    return obj

def blueprint(path, parent):
    f = unreal.BlueprintFactory(); f.set_editor_property('parent_class', parent)
    bp = create(path, unreal.Blueprint, f)
    if path.startswith(ROOT+'/Layouts/'):
        B.reparent_blueprint(bp,parent)
    assert B.compile_blueprint(bp)
    return bp

def data(path, cls):
    f = unreal.DataAssetFactory(); f.set_editor_property('data_asset_class',cls)
    return create(path, cls, f)

def struct(cls, **kw):
    value = cls()
    for key, item in kw.items(): value.set_editor_property(key,item)
    return value

# Existing approved NPC art is reused; no original image imports or art edits.
travel = {}
source = unreal.get_default_object(B.generated_class(unreal.load_asset('/Game/Game/Maps/Facilities/BP_LakeFacility')))
for name, next_floor in [('Checkpoint',False), ('NextFloor',True)]:
    bp = blueprint(ROOT+'/System/BP_Travel_'+name, unreal.ARMapTravelNPC)
    cdo = unreal.get_default_object(B.generated_class(bp))
    for key in ['Idle','PromptHeightPixels','PromptFrames']:
        cdo.set_editor_property(key,source.get_editor_property(key))
    cdo.set_editor_property('bNextFloor',next_floor)
    save(bp); travel[name] = B.generated_class(bp)

layouts = {}
for name in ['Common','Boss','Checkpoint']:
    bp = blueprint(ROOT+'/Layouts/BP_Layout_'+name,unreal.ARMapLayoutActor)
    for i, (x,y) in enumerate([(-300,-250),(300,-250),(-300,250),(300,250)],1):
        comp = A.ensure_map_component(bp,unreal.ARMapSpawnPointComponent,'Spawn_'+str(i))
        assert comp
        comp.set_editor_property('MarkerId','Enemy_'+str(i).zfill(2))
        comp.set_editor_property('RuleId','Main')
        comp.set_editor_property('relative_location',unreal.Vector(x,y,110))
    reward = A.ensure_map_component(bp,unreal.ARMapSpawnPointComponent,'RewardMarker')
    reward.set_editor_property('MarkerId','Reward')
    reward.set_editor_property('relative_location',unreal.Vector(0,0,15))
    if name != 'Common':
        comp = A.ensure_map_component(bp,unreal.ARMapPlacementComponent,'TravelNPC')
        comp.set_editor_property('PlacementId','TravelNPC')
        comp.set_editor_property('ActorClass',travel['Checkpoint' if name=='Boss' else 'NextFloor'])
        comp.set_editor_property('Role',unreal.ARMapActorRole.NPC)
        comp.set_editor_property('relative_location',unreal.Vector(0,-220,15))
    assert A.attach_layout_markers_to_origin(bp)
    assert B.compile_blueprint(bp)
    save(bp); layouts[name] = B.generated_class(bp)

host_bp = unreal.load_asset('/Game/Game/Maps/Rooms/BP_RoomBase_XY')
manager_bp = unreal.load_asset('/Game/Game/Maps/System/BP_RoomManager')
assert A.ensure_map_component(host_bp,unreal.ARMapRoomHostComponent,'MapRoomHost')
assert A.ensure_map_component(host_bp,unreal.ARMapEncounterComponent,'MapEncounter')
assert A.ensure_map_component(manager_bp,unreal.ARMapRuntimeComponent,'MapRuntime')
assert B.compile_blueprint(manager_bp)
assert B.compile_blueprint(host_bp)
host_class = B.generated_class(host_bp)
enemy_class = B.generated_class(unreal.load_asset('/Game/Game/Objects/Characters/Enemies/Test_1/BP_TestEnemy'))

def rule(name,count,maximum=2):
    limit=struct(unreal.ARMapQuotaDefinition,bUseMaxAlive=True,MaxAlive=maximum)
    candidate=struct(unreal.ARMapEnemyCandidate,EnemyClass=enemy_class,Weight=1.0)
    return struct(unreal.ARMapSpawnRule,RuleId=name,MarkerIds=['Enemy_01','Enemy_02','Enemy_03','Enemy_04'],Candidates=[candidate],RequestedCount=count,MinimumCount=count,Limit=limit)

rooms = {}
entries = [('Normal','일반방',unreal.ARMapRoomKind.NORMAL),('Start','시작방',unreal.ARMapRoomKind.START),
           ('Treasure','보물방',unreal.ARMapRoomKind.TREASURE),('Shop','상점',unreal.ARMapRoomKind.SHOP),
           ('Boss','보스방',unreal.ARMapRoomKind.BOSS),('Trap','함정방',unreal.ARMapRoomKind.TRAP),
           ('Object','오브젝트방',unreal.ARMapRoomKind.OBJECT),('Evolution','진화소',unreal.ARMapRoomKind.EVOLUTION),
           ('Shrine','성소',unreal.ARMapRoomKind.SHRINE),('Checkpoint','중간 점검방(임시)',unreal.ARMapRoomKind.START)]
for name,label,kind in entries:
    obj = data(ROOT+'/Data/Rooms/DA_Room_'+name+'_01',unreal.ARMapRoomDefinition)
    obj.set_editor_property('VariantId',name+'_01'); obj.set_editor_property('DisplayName',label)
    obj.set_editor_property('RoomKind',kind); obj.set_editor_property('RoomHostClass',host_class)
    obj.set_editor_property('LayoutClass',layouts.get(name,layouts['Common']))
    obj.set_editor_property('bUseCombat',name in ['Normal','Boss'])
    if name in ['Normal','Boss']:
        rules=[rule('Main',3)] if name=='Normal' else [rule('Opening',2),rule('Reinforcement',1)]
        waves=[struct(unreal.ARMapWaveDefinition,WaveId='Wave_1',SpawnRuleIds=[rules[0].get_editor_property('RuleId')])]
        if name=='Boss':
            waves.append(struct(unreal.ARMapWaveDefinition,WaveId='Wave_2',StartCondition=unreal.ARMapWaveStart.PREVIOUS_WAVE,PreviousWaveId='Wave_1',DelaySeconds=0.5,SpawnRuleIds=['Reinforcement']))
        obj.set_editor_property('SpawnRules',rules);obj.set_editor_property('Waves',waves)
    failure = obj.validate_definition()
    assert failure is not None and str(failure.code)=='None', (name,str(failure))
    save(obj); rooms[name]=obj

floor=data(ROOT+'/Data/Floors/DA_Floor_Example_01',unreal.ARMapFloorDefinition)
floor.set_editor_property('FloorId','Example_01');floor.set_editor_property('DisplayName','기본 층 예제')
floor.set_editor_property('TotalRoomCount',15);floor.set_editor_property('StartRoom',rooms['Start'])
floor.set_editor_property('CheckpointRoom',rooms['Checkpoint']);floor.set_editor_property('NextFloor',floor)
groups=[];requirements=[]
for name,weight,count in [('Normal',8,None),('Boss',1,1),('Treasure',2,2),('Shop',1,1),('Evolution',1,1),('Shrine',1,1)]:
    candidate=struct(unreal.ARMapRoomCandidate,Room=rooms[name],Weight=1.0)
    group=struct(unreal.ARMapGroupDefinition,GroupId=name,DisplayName=name,Weight=float(weight),Candidates=[candidate])
    if name=='Boss':
        group.set_editor_property('Distance',struct(unreal.ARMapDistanceRule,Minimum=2))
        group.set_editor_property('ConnectionRule',unreal.ARMapConnectionRule.LEAF)
    if count is not None:
        group.set_editor_property('bUseMaximum',True);group.set_editor_property('Maximum',count)
        requirements.append(struct(unreal.ARMapRequiredPlacement,RequirementId='Required_'+name,GroupId=name,Count=count))
    groups.append(group)
# Preserve the former default distribution. Trap/object are authored DAs, explicitly disabled candidates.
for name in ['Trap','Object']:
    groups.append(struct(unreal.ARMapGroupDefinition,GroupId=name,DisplayName=name,Weight=0.0,Candidates=[struct(unreal.ARMapRoomCandidate,Room=rooms[name],Weight=1.0)]))
floor.set_editor_property('Groups',groups);floor.set_editor_property('Requirements',requirements);save(floor)
runtime=A.ensure_map_component(manager_bp,unreal.ARMapRuntimeComponent,'MapRuntime')
runtime.set_editor_property('InitialFloor',floor)

def adapt(bp,graph,function='',inputs=None,result=''):
    original=B.find_graph(bp,graph)
    assert original,graph
    old={n.get_name() for n in unreal.BlueprintGraphEditor.get_graph_editor(original).list_all_nodes()}
    assert A.add_map_function_adapter(bp,graph,function,inputs or {},result),graph
    new={n.get_name() for n in unreal.BlueprintGraphEditor.get_graph_editor(original).list_all_nodes()}
    assert old <= new, 'Original nodes must all survive: '+graph
    report['preserved_nodes'][bp.get_name()+'.'+graph]=len(old)
    report['adapters'].append(bp.get_name()+'.'+graph)

for args in [('StartStage','LegacyStartStage',{},'Success'),('RequestMove','LegacyRequestMove',{'MoveDirection':'Direction'},''),
             ('LoadRoom','LegacyLoadRoom',{'TargetCoord':'TargetCoord'},''),('ConfigureRoomDoors','LegacyConfigureDoors',{},''),
             ('CalculateRoomDistances','LegacyDistances',{},'Distances'),('CountConnectedRooms','LegacyConnectionCount',{'Coord':'Coord'},'Count'),
             ('RequestStageExit','LegacyRequestStageExit',{},'Accepted')]: adapt(manager_bp,*args)
# Keep old debug paths and functions intact on the adapter's False branch, outside runtime authority.
for graph in ['RecordEncounterCleared','NotifyBossDefeated','ConfigureCurrentRoomStageExit','TryUnlockCurrentBossStageExit']:
    adapt(manager_bp,graph)
for graph in ['BeginEncounter','RegisterEnemy','EndEnemySpawn','NotifyEnemyDefeated','TryFinishEncounter']:
    adapt(host_bp,graph)

for bp in [manager_bp,host_bp]:
    assert B.compile_blueprint(bp)
    assert bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE
    save(bp)
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from create_start_weapon_reward import install_start_weapon_reward
report['start_weapon_reward']=install_start_weapon_reward()
(OUT/'asset_creation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
unreal.log('MAP_RUNTIME_ASSETS_OK '+str(len(report['saved'])))
