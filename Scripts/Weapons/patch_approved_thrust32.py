"""Approved AAA/1S pixel layers only. Preserves other skills and native action rules."""
import json,hashlib,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_Thrust32_20261025';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;SRC=P/'ArtSource/Items/Weapons/Excalibur/06_Thrust32_20261025';ART=a.ART+'/ApprovedThrust32'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def vis(g,c,v):g.engine('SceneComponent.SetVisibility',self=c,bNewVisibility=v,bPropagateToChildren=False)
def raw(role,fn):
 g=object.__new__(a.Graph);g.asset=a.bp(role);g.name=fn;g.ed=a.G.get_graph_editor_by_name(g.asset,fn);g.used_result=False;return g
def signature(gr):
 return [dict(name=n.get_name(),title=str(n.get_node_title()),type=n.get_class().get_name(),pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()])for p in n.list_all_pins()])for n in a.G.get_graph_editor(gr).list_all_nodes()]
def component(bp,name,sort):
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary;hs=sub.k2_gather_subobject_data_for_blueprint(bp);h=next((h for h in hs if str(lib.get_variable_name(lib.get_data(h)))==name),None)
 if not h:
  root=next(h for h in hs if lib.is_root_component(lib.get_data(h)));h,error=sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root,new_class=unreal.PaperFlipbookComponent,blueprint_context=bp));a.need(lib.is_handle_valid(h),str(error));a.need(sub.rename_subobject(h,unreal.Text(name)),name)
 c=lib.get_associated_object(lib.get_data(h));c.set_mobility(unreal.ComponentMobility.MOVABLE);c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION);c.set_editor_property('cast_shadow',False);c.set_visibility(False);c.set_hidden_in_game(False);c.set_looping(False);c.stop();c.set_material(0,material);c.set_editor_property('translucency_sort_priority',sort);return c
def apply(g,component,clip,frame,location,rotation,scale):g.method('Visual','ApplyApprovedThrustFrame',Component=g.get(component),Clip=clips[clip],Frame=frame,Location=location,Rotation=rotation,Scale=scale)
try:
 a.need((OUT/'inspect-ok.json').exists(),'Inspection required');a.need(not(OUT/'patch.json').exists(),'Patch already saved; never replay')
 baseline=json.loads((OUT/'inspect.json').read_text(encoding='utf-8'));protected=json.loads((OUT/'before-files.json').read_text(encoding='utf-8'));material=unreal.load_asset(a.ART+'/Materials/M_Excalibur_PixelExposureStable');a.need(material,'Transparent exposure-stable material')
 clips={};manifest=json.loads((SRC/'manifest.json').read_text(encoding='utf-8'));imports=[]
 for spec in manifest['clips']:
  keys=[]
  for i,row in enumerate(spec['frames']):
   file=SRC/row['file'];a.need(sha(file)==row['sha256'],'Approved source '+row['file']);stem=spec['id']+'_'+str(i).zfill(2);tp=ART+'/Textures/T_'+stem;sp=ART+'/Sprites/S_'+stem
   if not a.A.does_asset_exist(tp):
    task=unreal.AssetImportTask()
    for k,v in dict(filename=str(file),destination_path=ART+'/Textures',destination_name='T_'+stem,automated=True,replace_existing=False,save=False).items():task.set_editor_property(k,v)
    a.TOOLS.import_asset_tasks([task])
   tex=unreal.load_asset(tp);a.need(tex,tp)
   for k,v in dict(filter=unreal.TextureFilter.TF_NEAREST,mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True).items():tex.set_editor_property(k,v)
   a.A.set_metadata_tag(tex,'ApprovedThrustSourceSHA256',row['sha256']);a.save(tex)
   sprite=unreal.load_asset(sp)if a.A.does_asset_exist(sp)else a.TOOLS.create_asset('S_'+stem,ART+'/Sprites',unreal.PaperSprite,unreal.PaperSpriteFactory())
   for k,v in dict(source_texture=tex,source_uv=unreal.Vector2D(),source_dimension=unreal.Vector2D(32,32),pixels_per_unreal_unit=1,sprite_collision_domain=unreal.SpriteCollisionMode.NONE,default_material=material,pivot_mode=unreal.SpritePivotMode.CUSTOM,custom_pivot_point=unreal.Vector2D(*spec['pivot'])).items():sprite.set_editor_property(k,v)
   geo=sprite.get_editor_property('render_geometry');geo.set_editor_property('geometry_type',unreal.SpritePolygonMode.SOURCE_BOUNDING_BOX);sprite.set_editor_property('render_geometry',geo);a.save(sprite);key=unreal.PaperFlipbookKeyFrame();key.set_editor_property('sprite',sprite);key.set_editor_property('frame_run',1);keys.append(key);imports.append(dict(sprite=sp,texture=tp,sha256=row['sha256']))
  fp=ART+'/Flipbooks/FB_'+spec['id'];fb=unreal.load_asset(fp)if a.A.does_asset_exist(fp)else a.TOOLS.create_asset('FB_'+spec['id'],ART+'/Flipbooks',unreal.PaperFlipbook,unreal.PaperFlipbookFactory());fb.set_editor_property('key_frames',keys);fb.set_editor_property('frames_per_second',spec['fps']);a.save(fb);clips[spec['id']]=fb
 visual=a.bp('Visual');attack=a.bp('Attack');names={'ApprovedCoreBack':-1,'ApprovedCoreFront':12,'ApprovedWrapBack':-1,'ApprovedWrapFront':12,'ApprovedParticles':13,'ApprovedCharge':13}
 for name,sort in names.items():component(visual,name,sort)
 variables={'ApprovedThrust':'bool','ApprovedKind':'int','ApprovedCastStart':'real','ApprovedBase':'real','ApprovedCoreLocation':'vector','ApprovedCoreRotation':'rotator','ApprovedCoreScale':'real','ApprovedWrapLocation':'vector','ApprovedWrapRotation':'rotator','ApprovedWrapScale':'real','ApprovedUnitPixel':'real'}
 for n,t in variables.items():a.variable(visual,n,t)
 a.variable(attack,'ApprovedThrustEmitted','bool')
 a.declare(visual,'InitializeApprovedThrust',{'SourceVisual':'Visual','SourceExecution':'Attack','Kind':'int','Start':'real','Rate':'real'})
 for fn in ['TickApprovedThrust','UpdateApprovedThrustPose','EmitApprovedThrust']:a.declare(visual,fn)
 a.declare(visual,'ApplyApprovedThrustFrame',{'Component':unreal.PaperFlipbookComponent.static_class(),'Clip':unreal.PaperFlipbook.static_class(),'Frame':'int','Location':'vector','Rotation':'rotator','Scale':'real'})
 a.compile_bp(visual);a.compile_bp(attack)
 if not a.G.get_graph_editor_by_name(visual,'Read_PixelSize'):a.external_getters(visual,['PixelSize'])
 a.external_setters(visual,['ApprovedThrust'])
 g=a.Graph(visual,'ApplyApprovedThrustFrame');c=g.input('Component');g.engine('PaperFlipbookComponent.SetFlipbook',self=c,NewFlipbook=g.input('Clip'));g.engine('PaperFlipbookComponent.Stop',self=c);g.engine('SceneComponent.K2_SetWorldLocation',self=c,NewLocation=g.input('Location'),bSweep=False,bTeleport=True);g.engine('SceneComponent.K2_SetWorldRotation',self=c,NewRotation=g.input('Rotation'),bSweep=False,bTeleport=True);g.engine('SceneComponent.SetWorldScale3D',self=c,NewScale=g.math('MakeVector',X=g.input('Scale'),Y=g.input('Scale'),Z=g.input('Scale')));g.engine('PaperFlipbookComponent.SetPlaybackPositionInFrames',self=c,NewFramePosition=g.input('Frame'),bFireEvents=False);vis(g,c,True)
 g=a.Graph(visual,'InitializeApprovedThrust');g.set('ApprovedThrust',True);g.set('DetachedWind',True);g.set('EffectOnly',True)
 for target,pin in [('WindSourceVisual','SourceVisual'),('WindSourceExecution','SourceExecution'),('ApprovedKind','Kind'),('ApprovedCastStart','Start'),('WindRate','Rate')]:g.set(target,g.input(pin))
 g.set('Player',g.get('Player',g.input('SourceVisual'),'Visual'));g.set('Runtime',g.get('Runtime',g.input('SourceVisual'),'Visual'));g.set('ApprovedUnitPixel',g.get('PixelSize',g.input('SourceVisual'),'Visual'));g.set('WindSourceComponent',g.get('Blade',g.input('SourceVisual'),'Visual'));g.set('WindFrames',8);g.set('WindPeak',3);g.set('WindUnit',g.math('SelectFloat',A=.05,B=1/30,bPickA=g.eq(g.get('ApprovedKind'),11)));g.set('WindStart',g.add(g.input('Start'),g.div(.7,g.get('WindRate'))))
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary;hidden=set()
 for h in sub.k2_gather_subobject_data_for_blueprint(visual):
  c=lib.get_associated_object(lib.get_data(h));n=str(lib.get_variable_name(lib.get_data(h)))
  if isinstance(c,unreal.PrimitiveComponent)and n not in hidden:vis(g,g.get(n),False);hidden.add(n)
 g.engine('Actor.SetActorEnableCollision',bNewActorEnableCollision=False);g.engine('Actor.AddTickPrerequisiteActor',PrerequisiteActor=g.input('SourceVisual'));g.engine('Actor.AddTickPrerequisiteActor',PrerequisiteActor=g.input('SourceExecution'));g.method('Visual','UpdateApprovedThrustPose');g.method('Visual','TickApprovedThrust')
 g=a.Graph(visual,'UpdateApprovedThrustPose');source=g.get('WindSourceVisual');g.branch(g.valid(source));blade=g.get('Blade',source,'Visual');g.branch(g.valid(blade));camera=a.V(g.api('ARPlayerCharacter.GetTopDownCamera',self=g.owner()));rot=a.V(g.engine('SceneComponent.K2_GetComponentRotation',self=camera));up=g.math('GetUpVector',InRot=rot);normal=g.vscale(g.math('GetForwardVector',InRot=rot),-1);hand=a.V(g.engine('SceneComponent.K2_GetComponentLocation',self=blade));forward=g.vscale(a.V(g.engine('SceneComponent.GetUpVector',self=blade)),-1);ex=g.get('WindSourceExecution');aim=g.get('Aim',ex,'Attack');origin=g.actor_location(g.owner());reach=g.add(g.get('Radius',ex,'Attack'),g.div(g.get('Width',ex,'Attack'),2));projected=g.math('Dot_VectorVector',A=g.vsub(hand,origin),B=aim);dot=g.math('FMax',A=.1,B=g.math('Dot_VectorVector',A=forward,B=aim));length=g.math('FMax',A=1,B=g.div(g.sub(reach,projected),dot));g.set('ApprovedCoreLocation',hand);g.set('ApprovedCoreRotation',g.math('MakeRotFromXY',X=forward,Y=normal));g.set('ApprovedCoreScale',g.div(length,27));body=g.vadd(origin,g.vscale(up,g.mul(g.get('ApprovedUnitPixel'),-1.5)));tip=g.vadd(hand,g.vscale(forward,length));delta=g.vsub(tip,body);distance=g.math('FMax',A=1,B=g.math('VSize',A=delta));g.set('ApprovedWrapLocation',body);g.set('ApprovedWrapRotation',g.math('MakeRotFromXY',X=g.vscale(delta,g.div(1,distance)),Y=normal));g.set('ApprovedWrapScale',g.div(distance,23))
 g=a.Graph(visual,'TickApprovedThrust');g.branch(g.get('ApprovedThrust'))
 for obj in [g.owner(),g.get('Runtime'),g.get('WindSourceVisual')]:
  invalid=g.branch(g.valid(obj));g.at(invalid);g.destroy();g.at(a.V(invalid.node,'then'))
 health=a.V(g.api('ARBaseCharacter.GetHealthComponent',self=g.owner()));bad=g.branch(g.no(a.V(g.api('ARHealthComponent.IsDead',self=health))));g.at(bad);g.destroy();g.at(a.V(bad.node,'then'));bad=g.branch(a.V(g.api('ARLoadoutItemInstance.IsRegistered',self=g.get('Runtime'))));g.at(bad);g.destroy();g.at(a.V(bad.node,'then'))
 g.set('WindAge',g.sub(g.now(),g.get('WindStart')));g.set('ApprovedBase',g.mul(g.sub(g.now(),g.get('ApprovedCastStart')),g.get('WindRate')));age=g.get('WindAge');peak=g.div(g.mul(3,g.get('WindUnit')),g.get('WindRate'));fade=g.math('FMax',A=.04,B=g.div(g.get('WindUnit'),g.get('WindRate')));g.set('WindDuration',g.add(g.add(peak,.1),g.mul(4,fade)));bad=g.branch(g.lt(age,g.math('FMax',A=.4,B=g.get('WindDuration'))));g.at(bad);g.destroy();g.at(a.V(bad.node,'then'))
 for n in names:vis(g,g.get(n),False)
 paths=g.sequence(4)
 g.at(paths[0]);g.branch(g.le(g.get('ApprovedBase'),.9));g.branch(g.valid(g.get('WindSourceExecution')));g.branch(g.no(g.get('Finished',g.get('WindSourceExecution'),'Attack')));g.method('Visual','UpdateApprovedThrustPose')
 g.at(paths[1]);g.branch(g.yes(g.ge(age,0),g.lt(age,g.get('WindDuration'))));g.set('WindStage',0);g.set('WindFrame',g.math('FTrunc',A=g.div(g.mul(age,g.get('WindRate')),g.get('WindUnit'))));stages=g.sequence(2);g.at(stages[0]);g.branch(g.ge(age,peak));g.set('WindStage',1);g.set('WindFrame',3);g.branch(g.ge(age,g.add(peak,.1)));g.set('WindStage',2);g.set('WindFrame',g.math('Add_IntInt',A=4,B=g.math('FTrunc',A=g.div(g.sub(age,g.add(peak,.1)),fade))))
 g.at(stages[1]);cases=g.sequence(2)
 for path,kind,label in zip(cases,[3,11],['AAA','1S']):
  g.at(path);g.branch(g.eq(g.get('ApprovedKind'),kind))
  for layer in ['back','front']:apply(g,'ApprovedCore'+layer.title(),label+'_core_'+layer,g.get('WindFrame'),g.get('ApprovedCoreLocation'),g.get('ApprovedCoreRotation'),g.get('ApprovedCoreScale'))
  if kind==11:
   for layer in ['back','front']:apply(g,'ApprovedWrap'+layer.title(),'1S_wrap_'+layer,g.get('WindFrame'),g.get('ApprovedWrapLocation'),g.get('ApprovedWrapRotation'),g.get('ApprovedWrapScale'))
 g.at(paths[2]);g.branch(g.yes(g.ge(age,0),g.lt(age,.4)));particle=g.math('FTrunc',A=g.div(age,.025));cases=g.sequence(2)
 for path,kind,label in zip(cases,[3,11],['AAA','1S']):g.at(path);g.branch(g.eq(g.get('ApprovedKind'),kind));apply(g,'ApprovedParticles',label+'_particles',particle,g.get('ApprovedCoreLocation'),g.get('ApprovedCoreRotation'),g.get('ApprovedCoreScale'))
 g.at(paths[3]);g.branch(g.eq(g.get('ApprovedKind'),11));g.branch(g.yes(g.ge(g.get('ApprovedBase'),.28),g.lt(g.get('ApprovedBase'),.7)));frame=g.math('FTrunc',A=g.mul(g.div(g.sub(g.get('ApprovedBase'),.28),.42),12));apply(g,'ApprovedCharge','1S_charge',frame,g.get('ApprovedCoreLocation'),g.get('ApprovedCoreRotation'),g.mul(g.get('ApprovedUnitPixel'),1.5))
 g=a.Graph(visual,'EmitApprovedThrust');g.branch(g.no(g.get('EffectOnly')));ex=g.get('Execution');g.branch(g.valid(ex));g.branch(g.no(g.get('Finished',ex,'Attack')));kind=g.get('Kind',ex,'Attack');g.branch(g.math('BooleanOR',A=g.eq(kind,3),B=g.eq(kind,11)));g.branch(g.no(g.get('ApprovedThrustEmitted',ex,'Attack')));rate=g.get('TimeScale',ex,'Attack');start=g.get('StartTime',ex,'Attack');birth=g.math('SelectFloat',A=.28,B=.7,bPickA=g.eq(kind,11));g.branch(g.ge(g.mul(g.sub(g.now(),start),rate),birth));g.set('ApprovedThrustEmitted',True,ex,'Attack');new=g.spawn('Visual',g.actor_location(g.fn_self()),ApprovedThrust=True,DetachedWind=True,EffectOnly=True);g.branch(g.valid(new));g.method('Visual','InitializeApprovedThrust',target=new,SourceVisual=g.fn_self(),SourceExecution=ex,Kind=kind,Start=start,Rate=rate);g.array_add(g.get('DetachedWindChildren',ex,'Attack'),new)
 # Gate only the newly approved detached mode before the existing TickVisual.
 g=raw('Visual','TickVisual');entry=g.ed.find_graph_entry_pin();links=list(entry.list_connected_pins());entry.break_pin_links();g.cursor=a.V(entry.get_owning_node(),str(entry.get_pin_name()));normal=g.branch(g.get('ApprovedThrust'));g.method('Visual','TickApprovedThrust')
 for p in links:a.need(normal.handle().try_create_connection(p),'Keep original visual tick')
 # Route3/11 to the new layers; all other detached-wind branches remain intact.
 g=raw('Visual','EmitDetachedWinds');entry=g.ed.find_graph_entry_pin();links=list(entry.list_connected_pins());entry.break_pin_links();g.cursor=a.V(entry.get_owning_node(),str(entry.get_pin_name()));g.branch(g.valid(g.get('Execution')));kind=g.get('Kind',g.get('Execution'),'Attack');normal=g.branch(g.math('BooleanOR',A=g.eq(kind,3),B=g.eq(kind,11)));g.method('Visual','EmitApprovedThrust')
 for p in links:a.need(normal.handle().try_create_connection(p),'Keep other skills detached winds')
 # Only the two approved thrust lengths change; width, damage and action timing do not.
 ed=a.G.get_graph_editor_by_name(attack,'InitializeExecution');nodes={n.get_name():n for n in ed.list_all_nodes()}
 for name in ['K2Node_CallFunction_28','K2Node_CallFunction_32']:
  a.need(str(nodes[name].find_input_pin('Value').get_pin_value())=='150','Baseline radius '+name);a.put(nodes[name],'Value',200)
 allowed={'Visual':{'TickVisual','EmitDetachedWinds'},'Attack':{'InitializeExecution'}}
 for role in ['Visual','Attack']:
  a.compile_bp(a.bp(role))
  for gr in a.B.list_graphs(a.bp(role)):
   if gr.get_name()in baseline['graphs'][role]and gr.get_name()not in allowed[role]:a.need(signature(gr)==baseline['graphs'][role][gr.get_name()],'Protected graph '+role+'.'+gr.get_name())
 for role in ['Visual','Attack']:a.save(a.bp(role))
 targetfiles=[str((Path('Content')/Path(a.PATHS[r].removeprefix('/Game/'))).with_suffix('.uasset'))for r in ['Visual','Attack']];mismatches=[k for k,v in protected.items()if k not in targetfiles and(not(P/k).exists()or sha(P/k)!=v)];a.need(not mismatches,'Protected files '+str(mismatches[:10]))
 (OUT/'patch.json').write_text(json.dumps(dict(success=True,sourcePNGs=len(imports),sourceSize=[32,32],clips=list(clips),allowedGraphs={k:sorted(v)for k,v in allowed.items()},hashes={r:sha(P/'Content'/Path(a.PATHS[r].removeprefix('/Game/')).with_suffix('.uasset'))for r in ['Visual','Attack']},protectedFiles=len(protected)-2,gameplayChanges={'AAAForward':200,'1SForward':200,'width':75,'damageAndTimingUnchanged':True},approvedBodyWrap=True,openRearEnds=True,imports=imports),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'patch-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
