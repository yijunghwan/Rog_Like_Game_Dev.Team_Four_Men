"""Create only new reward assets and an isolated example map. Never save the user's room/floor/layout."""
from pathlib import Path
import hashlib,json,os,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/AcquisitionUI_20261102';O.mkdir(exist_ok=True)
NAME=os.environ.get('AR_UI_RUN_NAME','WorldChestAssets');ROOT='/Game/Game/Maps/Rewards'
E,B,A=unreal.EditorAssetLibrary,unreal.BlueprintEditorLibrary,unreal.ARMapAuthoringLibrary
T=unreal.AssetToolsHelpers.get_asset_tools();R={'success':False,'created':[],'saved':[]}
receipt=O/'world_chest_owned_assets.json'
owned=set(json.loads(receipt.read_text(encoding='utf-8'))) if receipt.exists() else set()
def own(path):
    assert path.startswith(ROOT+'/'),path
    if E.does_asset_exist(path):assert path in owned,'Existing user asset: '+path
    else:owned.add(path);R['created'].append(path)
    receipt.write_text(json.dumps(sorted(owned),indent=2),encoding='utf-8')
def save(asset):
    path=asset.get_path_name().split('.')[0];assert path in owned and path.startswith(ROOT+'/'),path
    assert E.save_loaded_asset(asset,False),path;R['saved'].append(path)
def create(path,cls,factory):
    own(path)
    return E.load_asset(path) if E.does_asset_exist(path) else T.create_asset(path.rsplit('/',1)[1],path.rsplit('/',1)[0],cls,factory)
def copy(source,path):
    own(path)
    return E.load_asset(path) if E.does_asset_exist(path) else E.duplicate_asset(source,path)
def data(cls,**values):
    obj=cls()
    for k,v in values.items():obj.set_editor_property(k,v)
    return obj
def compile_save(bp):
    B.compile_blueprint(bp);assert bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE,bp.get_path_name();save(bp)
def bp(path,parent):
    f=unreal.BlueprintFactory();f.set_editor_property('parent_class',parent)
    obj=create(path,unreal.Blueprint,f);B.compile_blueprint(obj);return obj
def sprite(path,texture):
    obj=create(path,unreal.PaperSprite,unreal.PaperSpriteFactory())
    for k,v in {'source_texture':texture,'source_uv':unreal.Vector2D(0,0),'source_dimension':unreal.Vector2D(32,32),
                'pixels_per_unreal_unit':.32,'sprite_collision_domain':unreal.SpriteCollisionMode.NONE,
                'default_material':unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'),
                'pivot_mode':unreal.SpritePivotMode.CUSTOM,'custom_pivot_point':unreal.Vector2D(16,26)}.items():obj.set_editor_property(k,v)
    save(obj);return obj
def reward_settings(tier):
    # Editable examples, not final balance. Missing tier tags intentionally fall back to the group's gold.
    icon=unreal.load_asset('/Game/Game/UI/Art/T_service_stat')
    passive_tag=unreal.GameplayTag();assert passive_tag.import_text('(TagName="Item.Type.PassiveRelic")')
    groups=[data(unreal.ARRewardGroupDefinition,Selection=data(unreal.ARWeightedChoice,Id='Relic',Weight=1.),Kind=unreal.ARRewardKind.RELIC,
        RelicFilter=data(unreal.ARItemTagFilter,TypeFilter=passive_tag,Tags=['T'+str(tier)],MinimumMatches=1),
        Gold=data(unreal.ARMoneyRange,Minimum=5,Maximum=10))]
    for key,title,stat,value in [('Attack','공격력',unreal.ARStatType.ATTACK_POWER,5.),('Health','최대 체력',unreal.ARStatType.MAX_HEALTH,5.)]:
        modifier=data(unreal.ARStatModifierSpec,StatType=stat,Operation=unreal.ARStatModifierOperation.PERMANENT_FLAT,Value=value)
        groups.append(data(unreal.ARRewardGroupDefinition,Selection=data(unreal.ARWeightedChoice,Id=key,Weight=1.),Kind=unreal.ARRewardKind.STAT,
            Stat=data(unreal.ARRewardStatDefinition,RewardId='Example_'+key,Name='[예제] '+title+' +5',Description='이번 판에 유지되는 강화 예제입니다. 밸런스 확정값이 아닙니다.',Icon=icon,Modifier=modifier),
            Gold=data(unreal.ARMoneyRange,Minimum=5,Maximum=10)))
    return data(unreal.ARRewardChestSettings,Groups=groups,LuckPercentPerPoint=1.,LuckPerReroll=5.,SkipGold=data(unreal.ARMoneyRange,Minimum=10,Maximum=15))
sources=['Content/Game/Maps/Data/Rooms/DA_Room_Start_01.uasset','Content/Game/Maps/Data/Rooms/DA_Room_Normal_01.uasset',
         'Content/Game/Maps/Data/Floors/DA_Floor_Example_01.uasset','Content/Game/Maps/Layouts/BP_Layout_Start.uasset',
         'Content/Game/Maps/Layouts/BP_Layout_Common.uasset','Content/Game/Maps/Main/LevelTestXY.umap']
before={f:hashlib.sha256((P/f).read_bytes()).hexdigest() for f in sources}
try:
    material=unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial');assert material
    prompts=[unreal.load_asset('/Game/Game/Maps/Facilities/UI/T_F_Key_'+str(i).zfill(2)) for i in range(8)];assert all(prompts)
    classes={}
    for name,prefix,tier in [('Wood','wood_iron',3),('Silver','silver',2),('Gold','gold',1)]:
        tex='/Game/Game/UI/Art/T_chest_'+prefix
        closed=sprite(ROOT+'/Art/S_Chest_'+name+'_Closed',unreal.load_asset(tex+'_closed'))
        opened=sprite(ROOT+'/Art/S_Chest_'+name+'_Opened',unreal.load_asset(tex+'_open'))
        frames=[sprite(ROOT+'/Art/S_Chest_'+name+'_Opening_'+str(i),unreal.load_asset(tex+'_opening_'+str(i))) for i in range(8)]
        animation=create(ROOT+'/Art/FB_Chest_'+name+'_Opening',unreal.PaperFlipbook,unreal.PaperFlipbookFactory())
        animation.set_editor_property('frames_per_second',16.)
        animation.set_editor_property('key_frames',[data(unreal.PaperFlipbookKeyFrame,Sprite=s,FrameRun=1) for s in frames]);save(animation)
        chest=bp(ROOT+'/BP_RewardChest_'+name,unreal.ARRewardChest);cdo=unreal.get_default_object(B.generated_class(chest))
        for k,v in {'ClosedSprite':closed,'OpenedSprite':opened,'OpeningAnimation':animation,'VisualMaterial':material,'PromptFrames':prompts}.items():cdo.set_editor_property(k,v)
        cdo.get_editor_property('RewardSession').set_editor_property('Settings',reward_settings(tier));compile_save(chest);classes[name]=B.generated_class(chest)
    selector=bp(ROOT+'/BP_ChestSelector_Example',unreal.ARChestSelector);cdo=unreal.get_default_object(B.generated_class(selector))
    cdo.set_editor_property('Candidates',[data(unreal.ARChestCandidate,Selection=data(unreal.ARWeightedChoice,Id=name,Weight=weight,bLuckEnhanced=name=='Gold'),ChestClass=classes[name]) for name,weight in [('Wood',79.),('Silver',20.),('Gold',1.)]])
    cdo.set_editor_property('LuckPercentPerPoint',1.);compile_save(selector)
    # Three directly placed stateful chests in a separate start layout.
    start_layout=copy('/Game/Game/Maps/Layouts/BP_Layout_Start',ROOT+'/Examples/BP_Layout_ChestPreviewStart')
    for name,x in [('Wood',-160),('Silver',0),('Gold',160)]:
        comp=A.ensure_map_component(start_layout,unreal.ARMapPlacementComponent,'RewardPreview_'+name);assert comp
        for k,v in {'PlacementId':'ChestPreview_'+name,'ActorClass':classes[name],'Role':unreal.ARMapActorRole.REWARD,'bPersistentState':True,'relative_location':unreal.Vector(x,260,15)}.items():comp.set_editor_property(k,v)
    assert A.attach_layout_markers_to_origin(start_layout);compile_save(start_layout)
    start=copy('/Game/Game/Maps/Data/Rooms/DA_Room_Start_01',ROOT+'/Examples/DA_Room_ChestPreviewStart')
    start.set_editor_property('VariantId','ChestPreviewStart');start.set_editor_property('DisplayName','보상 상자 확인용 시작방');start.set_editor_property('LayoutClass',B.generated_class(start_layout));save(start)
    normal=copy('/Game/Game/Maps/Data/Rooms/DA_Room_Normal_01',ROOT+'/Examples/DA_Room_ChestPreviewCombat')
    reward=data(unreal.ARMapRewardDefinition,ActorClass=B.generated_class(selector),SpawnChance=1.,MarkerId='Reward')
    for k,v in {'VariantId':'ChestPreviewCombat','DisplayName':'상자 클리어 보상 확인용 전투방','ClearReward':reward,
                'MinimumWhenSelected':1,'bUseMaximum':False,'AllowedDistance':unreal.ARMapDistanceRule(),'AllowedEntrances':15}.items():normal.set_editor_property(k,v)
    save(normal)
    floor=copy('/Game/Game/Maps/Data/Floors/DA_Floor_Example_01',ROOT+'/Examples/DA_Floor_ChestPreview')
    candidate=data(unreal.ARMapRoomCandidate,Room=normal,Weight=1.)
    group=data(unreal.ARMapGroupDefinition,GroupId='ChestCombat',DisplayName='보상 검증 전투방',Weight=1.,Candidates=[candidate])
    for k,v in {'FloorId':'ChestPreview','DisplayName':'보상 상자 검증 층','TotalRoomCount':2,'StartRoom':start,'Groups':[group],'Requirements':[],'NextFloor':floor}.items():floor.set_editor_property(k,v)
    save(floor)
    # Duplicate the small runtime entry level; original map/manager/floor assets are never saved.
    map_path=ROOT+'/Examples/L_RewardChestPreview';own(map_path)
    level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    # Do not preload a UWorld through EditorAssetLibrary: its standalone flag prevents map GC.
    if E.does_asset_exist(map_path):assert level.load_level(map_path)
    else:assert level.new_level_from_template(map_path,'/Game/Game/Maps/Main/LevelTestXY')
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    managers=[a for a in actors.get_all_level_actors() if a.get_component_by_class(unreal.ARMapRuntimeComponent)]
    assert len(managers)==1
    managers[0].get_component_by_class(unreal.ARMapRuntimeComponent).set_editor_property('InitialFloor',floor)
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    assert unreal.EditorLoadingAndSavingUtils.save_map(world,map_path)
    R['saved'].append(map_path);R.update(success=True,preview_level=map_path,chest_classes={k:v.get_path_name() for k,v in classes.items()},selector=selector.get_path_name())
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    R['originals_unchanged']=all(hashlib.sha256((P/f).read_bytes()).hexdigest()==h for f,h in before.items())
    R['success']=R['success'] and R['originals_unchanged'];R['source_hashes']=before
    (O/(NAME+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('WORLD_CHEST_ASSETS '+str(R['success']))
