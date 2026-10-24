"""0.3.3.2: pixel-player presentation only; native roll opt-in handled separately.
Run twice in fresh editor processes: interface declaration, then implementation.
Never rebuild the existing weapon, player base, test pawn, map or game mode.
"""
import json,sys,shutil,traceback,time
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/LocalPatch_0_3_3_2';O.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P/'Scripts/Player'));from blueprint_tools import *
import integrate_player_actions as integration
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=O
ROOT='/Game/Game/Objects/Characters/Player';PLAYER=ROOT+'/BP_Player_Pixel';IFACE=ROOT+'/Animation/BPI_PlayerPresentation';DUST=ROOT+'/FX/BP_PlayerGroundDust';ART='/Game/Game/Art/Characters/Player/GroundDust'
SOURCE=P.parent/'플레이어/검토중/Dust_v01_20261025';PACK=P/'ArtSource/Characters/Player/GroundDust_v01_20261025'
DIRS=['N','NE','E','SE','S','SW','W','NW'];FLIPS={}
def vec(g,x,y,z):return g.math('MakeVector',X=x,Y=y,Z=z)
def va(g,x,y):return g.math('TransformLocation',T=g.math('MakeTransform',Location=y,Rotation='0,0,0',Scale='1,1,1'),Location=x)
def vs(g,x,y):return va(g,x,g.math('NegateVector',A=y))
def vm(g,x,y):return g.math('TransformLocation',T=g.math('MakeTransform',Location='0,0,0',Rotation='0,0,0',Scale=vec(g,y,y,y)),Location=x)
# Avoid the editor API's vector/scalar promoted-operator crash. These are ordinary
# runtime transform nodes, with identical scale/add/subtract math and no editor dependency.
a.Graph.vadd=lambda g,x,y:va(g,x,y)
a.Graph.vsub=lambda g,x,y:vs(g,x,y)
a.Graph.vscale=lambda g,x,y:vm(g,x,y)
def loc(g,x):return V(g.engine('Actor.K2_GetActorLocation',self=x))
def selfv(g):return V(g.action('Variables|셀프레퍼런스가져오기'),'self')
def field(bp,name,typ,default='',edit=False):integration.field(bp,name,typ,default,edit)
def fn(bp,name,ins=None,outs=None):integration.function(bp,name,ins,outs)
def event_tail(bp,event,helper):
 ed=G.get_graph_editor(B.find_event_graph(bp));entry=ed.find_event_node(event);need(entry,'Event '+event)
 if any(helper in str(n.get_node_title()).replace(' ','') for n in ed.list_all_nodes()):return
 tail=pin(entry,'then',True);links=list(tail.list_connected_pins());seq=ed.create_node_from_name('Utilities|FlowControl|Sequence',unreal.Vector2D(0,0),[]) or ed.create_node_from_name('Utilities|FlowControl|시퀀스',unreal.Vector2D(0,0),[]);need(seq,'Sequence node');tail.break_pin_links()
 need(tail.try_create_connection(pin(seq,'execute')),'Sequence entry')
 for p in links:need(pin(seq,'then_0',True).try_create_connection(p),'Preserve old event')
 call=ed.add_call_function_node(B.generated_class(bp).get_path_name()+'.'+helper);need(pin(seq,'then_1',True).try_create_connection(pin(call,'execute')),'Presentation tail')
def prepend(bp,name,helper):integration.prepend(bp,name,helper)
def component(bp,name):
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary;handles=sub.k2_gather_subobject_data_for_blueprint(bp)
 for h in handles:
  if str(lib.get_variable_name(lib.get_data(h)))==name:return lib.get_associated_object(lib.get_data(h))
 h,error=sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0],new_class=unreal.PaperFlipbookComponent,blueprint_context=bp));need(not str(error),'Component '+str(error));sub.rename_subobject(h,name);return lib.get_associated_object(lib.get_data(h))
def import_dust():
 PACK.mkdir(parents=True,exist_ok=True)
 for folder in ['Frames','Atlases','Strips','Sources']:
  shutil.copytree(SOURCE/folder,PACK/folder,dirs_exist_ok=True)
 shutil.copy2(SOURCE/'manifest.json',PACK/'manifest.json');manifest=json.loads((PACK/'manifest.json').read_text());manifest.update(status='applied-local-0.3.3.2',runtimePivot='SourceUV + per-sequence logical pivot; disable grid snap before assigning',runtimeMaterial='TranslucentUnlitSpriteMaterial on flipbooks and component');(PACK/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');material=unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
 for mode in ['Run','Roll']:
  texpath=ART+'/Textures/T_Dust_'+mode;texture=A.load_asset(texpath)
  if not texture:
   task=unreal.AssetImportTask()
   for k,v in dict(filename=str(PACK/'Atlases'/f'{mode}_8Dir.png'),destination_path=ART+'/Textures',destination_name='T_Dust_'+mode,automated=True,replace_existing=False,save=False).items():task.set_editor_property(k,v)
   unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);texture=A.load_asset(texpath)
   for k,v in dict(filter=unreal.TextureFilter.TF_NEAREST,mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True,srgb=True).items():texture.set_editor_property(k,v)
   save(texture)
  FLIPS[mode]=[]
  for di,dr in enumerate(DIRS):
   seq=next(s for s in manifest['sequences'] if s['mode']==mode and s['direction']==dr);keys=[]
   for f in range(8):
    n=f'S_Dust_{mode}_{dr}_{f:02}';sp=A.load_asset(ART+'/Sprites/'+n)
    if not sp:
     sp=unreal.AssetToolsHelpers.get_asset_tools().create_asset(n,ART+'/Sprites',unreal.PaperSprite,unreal.PaperSpriteFactory())
     for k,v in dict(source_texture=texture,source_uv=unreal.Vector2D(f*32,di*32),source_dimension=unreal.Vector2D(32,32),pixels_per_unreal_unit=.32,sprite_collision_domain=unreal.SpriteCollisionMode.NONE,default_material=material,pivot_mode=unreal.SpritePivotMode.CUSTOM,bSnapPivotToPixelGrid=False,custom_pivot_point=unreal.Vector2D(f*32+seq['pivot'][0],di*32+seq['pivot'][1])).items():sp.set_editor_property(k,v)
     save(sp)
    key=unreal.PaperFlipbookKeyFrame();key.set_editor_property('sprite',sp);key.set_editor_property('frame_run',1);keys.append(key)
   n=f'FB_Dust_{mode}_{dr}';flip=A.load_asset(ART+'/Flipbooks/'+n)
   if not flip:
    flip=unreal.AssetToolsHelpers.get_asset_tools().create_asset(n,ART+'/Flipbooks',unreal.PaperFlipbook,unreal.PaperFlipbookFactory());flip.set_editor_property('key_frames',keys);flip.set_editor_property('frames_per_second',24. if mode=='Run' else 20.);save(flip)
   flip.set_editor_property('default_material',material);save(flip);FLIPS[mode].append(flip)
def build_dust():
 bp=A.load_asset(DUST) or B.create_blueprint_asset_with_parent(DUST,unreal.Actor);need(bp,'Dust actor')
 c=component(bp,'DustSprite');c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION);c.set_editor_property('translucency_sort_priority',-10);c.set_editor_property('cast_shadow',False)
 for name,typ,default in [('DustStarted','real','0'),('DustFPS','real','24'),('DustReady','bool','false')]:field(bp,name,typ,default)
 fn(bp,'InitializeDust',{'Clip':'flipbook','FacingRotation':'rotator','FPS':'real'});compile_bp(bp)
 g=Graph(bp,'InitializeDust');g.engine('PaperFlipbookComponent.SetFlipbook',self=g.get('DustSprite'),NewFlipbook=g.input('Clip'));g.engine('PaperFlipbookComponent.Stop',self=g.get('DustSprite'));g.engine('PaperFlipbookComponent.SetLooping',self=g.get('DustSprite'),bNewLooping=False);g.engine('SceneComponent.K2_SetWorldRotation',self=g.get('DustSprite'),NewRotation=g.input('FacingRotation'),bSweep=False,bTeleport=True);g.set('DustFPS',g.input('FPS'));g.set('DustStarted',g.now());g.set('DustReady',True);g.engine('PaperFlipbookComponent.SetPlaybackPositionInFrames',self=g.get('DustSprite'),NewFramePosition=0,bFireEvents=False);g.result()
 g=Graph(bp,'ReceiveTick',True);g.branch(g.get('DustReady'));age=g.sub(g.now(),g.get('DustStarted'));other=g.branch(g.ge(age,g.div(8,g.get('DustFPS'))));g.engine('Actor.K2_DestroyActor');g.at(other);g.engine('PaperFlipbookComponent.SetPlaybackPositionInFrames',self=g.get('DustSprite'),NewFramePosition=g.math('FFloor',A=g.mul(age,g.get('DustFPS'))),bFireEvents=False)
 # Flipbook/component defaults otherwise keep the opaque-mask Paper2D material.
 # Dust alpha must remain fractional throughout its fade.
 ed=G.get_graph_editor(B.find_graph(bp,'InitializeDust'));entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry');g=object.__new__(Graph);g.bp=bp;g.name='DustMaterial';g.ed=ed;g.cursor=None
 call=g.engine('PrimitiveComponent.SetMaterial',self=g.get('DustSprite'),ElementIndex=0,Material=unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'));integration.insert_after(g,entry,call)
 compile_bp(bp);unreal.get_default_object(B.generated_class(bp)).set_actor_enable_collision(False);save(bp);return bp
def declare_stage(player):
 inter=A.load_asset(IFACE)
 if not inter:
  inter=unreal.AssetToolsHelpers.get_asset_tools().create_asset('BPI_PlayerPresentation',ROOT+'/Animation',unreal.Blueprint,unreal.BlueprintInterfaceFactory())
  for gr in list(B.list_graphs(inter)):B.remove_graph(inter,gr)
  declare(inter,'GetPlayerVisualPlane',{}, {'Origin':'vector','TowardCamera':'vector','ScreenUp':'vector','Facing':'vector','Gap':'real'})
  compile_bp(inter);save(inter)
 need(unreal.ARPlayerPixelAuthoringLibrary.implement_body_animation_interface(player,inter),'Implement presentation interface')
 for name,typ,default,edit in [('RunStrideDistance','real','75',True),('RunTravel','real','0',False),('LastGroundLocation','vector','',False),('GroundInitialized','bool','false',False),('GroundStep','real','0',False),('DustDistance','real','0',False),('DustWasRolling','bool','false',False),('DustSide','real','1',False),('GroundDustEnabled','bool','true',True),('RunDustFrames','array:flipbook','',False),('RollDustFrames','array:flipbook','',False)]:field(player,name,typ,default,edit)
 for name,ins,outs in [('UpdateGroundTravel',{},{}),('UpdateGroundDust',{},{}),('EmitGroundDust',{'Rolling':'bool'},{}),('SamplePlayerDepth',{'Component':B.get_object_reference_type(unreal.PrimitiveComponent),'Layer':'int'}, {})]:fn(player,name,ins,outs)
 compile_bp(player);save(player);(O/'interface-stage.json').write_text(json.dumps({'success':True,'freshProcessRequired':True}),encoding='utf-8');return inter
def implement_player(bp,inter,dust):
 need(B.find_graph(bp,'GetPlayerVisualPlane') or B.add_function_override(bp,'GetPlayerVisualPlane'),'Override visual plane');compile_bp(bp)
 g=Graph(bp,'GetPlayerVisualPlane');r=V(g.engine('SceneComponent.K2_GetComponentRotation',self=g.camera()));g.result(Origin=V(g.engine('SceneComponent.K2_GetComponentLocation',self=g.sprite())),TowardCamera=vm(g,g.math('GetForwardVector',InRot=r),-1),ScreenUp=g.math('GetUpVector',InRot=r),Facing=V(g.own('GetBodyFacingDirection'),'Direction'),Gap=2.)
 g=Graph(bp,'UpdateGroundTravel');current=loc(g,selfv(g));other=g.branch(g.get('GroundInitialized'));g.set('GroundStep',g.math('VSizeXY',A=vs(g,current,g.get('LastGroundLocation'))));g.set('LastGroundLocation',current);valid=g.branch(g.lt(g.get('GroundStep'),200));run=g.branch(g.nameeq(g.get('VisualMotion'),'Run'));g.set('RunTravel',g.add(g.get('RunTravel'),g.get('GroundStep')));g.result();g.at(run);g.result();g.at(valid);g.set('GroundStep',0);g.result();g.at(other);g.set('GroundInitialized',True);g.set('LastGroundLocation',current);g.set('GroundStep',0);g.result()
 # Rebuild only this dispatcher: repeated authoring must not consume movement twice.
 g=Graph(bp,'UpdateBodyPresentation');g.own('UpdateGroundTravel');g.own('UpdateMovementFacing');g.own('ResolveBodyPresentation');g.result()
 # Distance phase avoids frame jumps when speed changes; no minimum playback speed at rest.
 ed=G.get_graph_editor(B.find_graph(bp,'ResolveBodyPresentation'));targets=[n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_CallFunction' and 'PresentBodyMotion' in str(n.get_node_title()).replace(' ','') and pin(n,'Motion').get_pin_value()=='Run'];need(len(targets)==1,'One Run presentation node')
 g=object.__new__(Graph);g.bp=bp;g.name='RunDistance';g.ed=ed;g.cursor=None
 for key,value in [('Elapsed',g.get('RunTravel')),('Duration',g.math('FMax',A=g.get('RunStrideDistance'),B=1))]:pin(targets[0],key).break_pin_links();put(targets[0],key,value)
 # Roll pose reads the exact native root-motion progress, including Player time scaling.
 g=Graph(bp,'BodyRollFrame');progress=g.math('FClamp',Value=g.div(g.input('Elapsed'),g.math('FMax',A=g.input('Duration'),B=.0001)),Min=0,Max=1);g.result(Frame=g.math('Clamp',Value=g.math('FFloor',A=g.mul(progress,12)),Min=0,Max=11))
 ed=G.get_graph_editor(B.find_graph(bp,'ResolveBodyPresentation'));rollnode=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_CallFunction' and 'BodyRollFrame' in str(n.get_node_title()).replace(' ',''));g=object.__new__(Graph);g.bp=bp;g.name='RollProgress';g.ed=ed;g.cursor=None;progress=V(g.api('ARPlayerCharacter.GetActiveRollProgress'))
 for key,value in [('Elapsed',progress),('Duration',1.)]:pin(rollnode,key).break_pin_links();put(rollnode,key,value)
 g=Graph(bp,'EmitGroundDust');rolling=g.input('Rolling');di=g.direction(g.get('RollDirection'));other=g.branch(rolling)
 def spawn(g,clips,index,fps):
  r=V(g.engine('SceneComponent.K2_GetComponentRotation',self=g.camera()));up=g.math('GetUpVector',InRot=r);normal=vm(g,g.math('GetForwardVector',InRot=r),-1);rot=g.math('MakeRotFromXZ',X=g.math('GetRightVector',InRot=r),Z=up);base=V(g.engine('SceneComponent.K2_GetComponentLocation',self=g.sprite()));base=vs(g,base,vm(g,up,13/.32));base=vs(g,base,vm(g,normal,4));direction=g.get('RollDirection') if fps==20 else g.get('MovementFacing');base=vs(g,base,vm(g,direction,3/.32 if fps==20 else 1.5/.32));perp=g.math('Cross_VectorVector',A=normal,B=direction);base=va(g,base,vm(g,perp,g.mul(4,g.get('DustSide'))));g.set('DustSide',g.mul(g.get('DustSide'),-1));tr=g.math('MakeTransform',Location=base,Rotation='0,0,0',Scale='1,1,1');actor=V(g.action('Game|SpawnActorfromClass',Class=B.generated_class(dust),SpawnTransform=tr,CollisionHandlingOverride='AlwaysSpawn'));g.call(B.generated_class(dust).get_path_name()+'.InitializeDust',self=actor,Clip=g.arrayget(g.get(clips),index),FacingRotation=rot,FPS=fps);g.result()
 spawn(g,'RollDustFrames',di,20);g.at(other);spawn(g,'RunDustFrames',g.direction(g.get('MovementFacing')),24)
 g=Graph(bp,'UpdateGroundDust');ok=g.yes(g.get('GroundDustEnabled'),g.no(g.get('BodyDead')));blocked=g.branch(ok);rolling=V(g.api('ARPlayerCharacter.IsRolling'));other=g.branch(rolling);new=g.branch(g.no(g.get('DustWasRolling')));g.set('DustWasRolling',True);g.set('DustDistance',0);g.own('EmitGroundDust',Rolling=True);g.result();g.at(new);g.set('DustDistance',g.add(g.get('DustDistance'),g.get('GroundStep')));due=g.branch(g.ge(g.get('DustDistance'),90));g.set('DustDistance',0);g.own('EmitGroundDust',Rolling=True);g.result();g.at(due);g.result();g.at(other);g.set('DustWasRolling',False);run=g.branch(g.nameeq(g.get('VisualMotion'),'Run'));g.set('DustDistance',g.add(g.get('DustDistance'),g.get('GroundStep')));due=g.branch(g.ge(g.get('DustDistance'),g.div(g.math('FMax',A=1,B=g.get('RunStrideDistance')),2)));g.set('DustDistance',0);g.own('EmitGroundDust',Rolling=False);g.result();g.at(due);g.result();g.at(run);g.set('DustDistance',0);g.result();g.at(blocked);g.set('DustWasRolling',False);g.set('DustDistance',0);g.result()
 event_tail(bp,'ReceiveTick','UpdateGroundDust')
 unused=B.find_graph(bp,'SamplePlayerDepth')
 if unused:B.remove_graph(bp,unused)
 for name in ['UpdateGroundTravel','UpdateGroundDust','EmitGroundDust','GetPlayerVisualPlane','BodyRollFrame']:
  ed=G.get_graph_editor(B.find_graph(bp,name))
  for i,n in enumerate(ed.list_all_nodes()):n.set_node_pos(unreal.IntPoint((i//4)*420,(i%4)*240))
 compile_bp(bp);cdo=unreal.get_default_object(B.generated_class(bp));cdo.set_editor_property('bUseRollSpeedStat',True)
 stats=cdo.get_stats_component();base=dict(stats.get_editor_property('base_stats'));base[unreal.ARStatType.ROLL_SPEED]=700.;base[unreal.ARStatType.ROLL_EVASION_DURATION]=.35;stats.set_editor_property('base_stats',base)
 cdo.set_editor_property('RunDustFrames',FLIPS['Run']);cdo.set_editor_property('RollDustFrames',FLIPS['Roll']);cdo.set_editor_property('RunStrideDistance',75.);A.set_metadata_tag(bp,'LocalPlayerPatch','0.3.3.2');compile_bp(bp);save(bp)
def weapon_depth(inter):
 bp=a.bp('Visual');a.declare(bp,'ApplyPlayerDepthLayer',{'Component':unreal.PrimitiveComponent.static_class(),'Layer':'int'});a.declare(bp,'UpdatePlayerDepthLayers');a.compile_bp(bp)
 g=a.Graph(bp,'ApplyPlayerDepthLayer');c=g.input('Component');g.branch(g.yes(g.valid(c),g.valid(g.owner())));g.branch(a.V(g.engine('KismetSystemLibrary.DoesImplementInterface',TestObject=g.owner(),Interface=B.generated_class(inter))))
 n=unreal.ARPlayerPixelAuthoringLibrary.add_body_animation_message(bp,'ApplyPlayerDepthLayer',inter,'GetPlayerVisualPlane');g.node(n,self=g.owner());origin=a.V(n,'Origin');normal=a.V(n,'TowardCamera');up=a.V(n,'ScreenUp');facing=a.V(n,'Facing');gap=a.V(n,'Gap')
 world=a.V(g.engine('SceneComponent.K2_GetComponentLocation',self=c));bounds=g.engine('KismetSystemLibrary.GetComponentBounds',Component=c);screen=g.math('Dot_VectorVector',A=g.vsub(a.V(bounds,'Origin'),origin),B=up);fallback=g.math('Dot_VectorVector',A=facing,B=up)
 depthsign=g.math('SelectFloat',A=-1,B=1,bPickA=g.gt(g.math('SelectFloat',A=fallback,B=screen,bPickA=g.lt(g.math('Abs',A=screen),1)),0));facingSign=g.math('SelectFloat',A=-1,B=1,bPickA=g.gt(fallback,.001))
 automatic=g.math('SelectFloat',A=facingSign,B=depthsign,bPickA=g.eq(g.input('Layer'),2));dynamic=g.math('BooleanOR',A=g.eq(g.input('Layer'),0),B=g.eq(g.input('Layer'),2));layer=g.math('SelectFloat',A=automatic,B=g.input('Layer'),bPickA=dynamic)
 hand=g.same(c,g.get('IdleGripHand'));offset=g.add(g.mul(gap,layer),g.math('SelectFloat',A=.05,B=0,bPickA=hand));distance=g.math('Dot_VectorVector',A=g.vsub(world,origin),B=normal);new=g.vadd(world,g.vscale(normal,g.sub(offset,distance)));g.engine('SceneComponent.K2_SetWorldLocation',self=c,NewLocation=new,bSweep=False,bTeleport=True);priority=g.math('SelectInt',A=g.math('SelectInt',A=-4,B=-5,bPickA=hand),B=g.math('SelectInt',A=6,B=5,bPickA=hand),bPickA=g.lt(layer,0));g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=c,NewTranslucentSortPriority=priority);g.result()
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary;names=sorted({str(lib.get_variable_name(lib.get_data(h))) for h in sub.k2_gather_subobject_data_for_blueprint(bp) if isinstance(lib.get_associated_object(lib.get_data(h)),(unreal.PaperSpriteComponent,unreal.PaperFlipbookComponent))});(O/'visual-components.json').write_text(json.dumps(names,indent=2),encoding='utf-8')
 g=a.Graph(bp,'UpdatePlayerDepthLayers');selected=[]
 for name in names:
  # Ground fields/charge ground marks retain their XY ground placement.
  if name in ['Blade','IdleGripHand','Hand','HandBack','HandFront','Trail','SecondTrail','AA1SSlash','ThrustWind','ApprovedCoreBack','ApprovedCoreFront','ApprovedWrapBack','ApprovedWrapFront','ApprovedParticles','ApprovedCharge']:
   layer=-1 if name.endswith('Back') else 1 if name.endswith('Front') else 2 if name in ['Blade','IdleGripHand','Hand'] else 0;g.method('Visual','ApplyPlayerDepthLayer',Component=g.get(name),Layer=layer);selected.append(name)
 g.result();a.compile_bp(bp);event_tail(bp,'ReceiveTick','UpdatePlayerDepthLayers');a.compile_bp(bp);A.set_metadata_tag(bp,'LocalDepthPatch','0.3.3.2');a.save(bp);return selected
def main():
 player=A.load_asset(PLAYER);need(player,'Existing pixel player');import_dust();dust=build_dust()
 if not (O/'interface-stage.json').exists():declare_stage(player);return
 inter=A.load_asset(IFACE);implement_player(player,inter,dust);components=weapon_depth(inter)
 (O/'patch.json').write_text(json.dumps({'success':True,'version':'0.3.3.2','player':PLAYER,'interface':IFACE,'dust':DUST,'dustFrames':128,'dustFlipbooks':16,'rollSpeed':700,'rollDistance':350,'rollDuration':.5,'evasionDuration':.35,'strideCm':75,'depthComponents':components,'stage':'saved-and-compiled; runtime validation follows'},ensure_ascii=False,indent=2),encoding='utf-8');unreal.log('LOCAL_0332_SAVED')
if __name__=='__main__':
 started=time.monotonic();callback=None;unreal.EditorPythonScripting.set_keep_python_script_alive(True)
 def tick(dt):
  global callback
  if time.monotonic()-started<3:return
  unreal.unregister_slate_post_tick_callback(callback)
  try:main()
  except Exception:(O/'patch-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
  unreal.SystemLibrary.quit_editor()
 callback=unreal.register_slate_post_tick_callback(tick)
