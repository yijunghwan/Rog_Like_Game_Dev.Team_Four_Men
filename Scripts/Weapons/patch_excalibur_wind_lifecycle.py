"""Weapon-local detached visual actors; no damage/action/character/shared edits."""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_WindLifecycle_20261024';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def snapshot(role):
 return {gr.get_name():sorted(json.dumps(dict(name=n.get_name(),title=str(n.get_node_title()),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()))for p in n.list_all_pins())),ensure_ascii=False,sort_keys=True)for n in a.G.get_graph_editor(gr).list_all_nodes())for gr in a.B.list_graphs(a.bp(role))}
def raw(role,fn):
 g=object.__new__(a.Graph);g.asset=a.bp(role);g.name=fn;g.ed=a.G.get_graph_editor_by_name(g.asset,fn);g.cursor=None;g.used_result=False;return g
def hook(role,fn,helper):
 g=raw(role,fn);entry=g.ed.find_graph_entry_pin();old=list(entry.list_connected_pins());entry.break_pin_links();g.cursor=a.V(entry.get_owning_node(),str(entry.get_pin_name()));paths=g.sequence(2)
 for p in old:a.need(paths[0].handle().try_create_connection(p),'Keep '+fn)
 g.at(paths[1]);g.method('Visual','EmitDetachedWinds',target=g.get('Visual'))if role=='Attack'else g.method('Visual',helper)
def visibility(g,c,value):g.engine('SceneComponent.SetVisibility',self=c,bNewVisibility=value,bPropagateToChildren=False)
try:
 a.need(not(OUT/'patch.json').exists(),'Saved patch receipt exists; do not replay')
 visual=a.bp('Visual');attack=a.bp('Attack');files={r:P/'Content'/Path(a.PATHS[r].removeprefix('/Game/')).with_suffix('.uasset')for r in ['Visual','Attack']}
 before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()};before['VERSION']=sha(P/'VERSION');graphs={r:snapshot(r)for r in files}
 for f in files.values():dest=OUT/'Before'/f.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True);a.need(not dest.exists()or sha(dest)==sha(f),'Backup mismatch');shutil.copy2(f,dest)
 (OUT/'before.json').write_text(json.dumps(dict(files=before,graphs=graphs),ensure_ascii=False,indent=2),encoding='utf-8')
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary;primitives={}
 for h in sub.k2_gather_subobject_data_for_blueprint(visual):
  c=lib.get_associated_object(lib.get_data(h));name=str(lib.get_variable_name(lib.get_data(h)))
  if isinstance(c,unreal.PrimitiveComponent):primitives[name]=c
 component_type=unreal.PaperFlipbookComponent.static_class()
 variables={'DetachedWind':'bool','WindSpriteMode':'bool','WindStart':'real','WindRate':'real','WindUnit':'real','WindPeak':'int','WindFrames':'int','WindAge':'real','WindFrame':'int','WindStage':'int','WindDuration':'real','WindSourceComponent':unreal.SceneComponent.static_class(),'WindSourceVisual':'Visual','WindSourceExecution':'Attack'}
 for n,k in variables.items():a.variable(visual,n,k)
 flags=['DetachedMainEmitted','DetachedSecondEmitted','DetachedThrustEmitted','DetachedAAEmitted']
 for n in flags:a.variable(attack,n,'bool')
 a.variable(attack,'DetachedWindChildren','array:Visual')
 a.declare(visual,'InitializeDetachedWind',{'Component':component_type,'SpriteComponent':unreal.PaperSpriteComponent.static_class(),'SpriteMode':'bool','SourceVisual':'Visual','SourceExecution':'Attack','Start':'real','Rate':'real','SortPriority':'int'})
 for fn in ['TickDetachedWind','EmitDetachedWinds']:a.declare(visual,fn)
 a.declare(attack,'ClearDetachedWinds');a.compile_bp(attack);a.compile_bp(visual)
 # Same-class peer access needs explicit public BP functions in this editor API.
 getters=[n for n in ['Player','Runtime','Execution']if not a.G.get_graph_editor_by_name(visual,'Read_'+n)]
 setters=[n for n in ['DetachedWind','EffectOnly']if not a.G.get_graph_editor_by_name(visual,'Write_'+n)]
 if getters:a.external_getters(visual,getters)
 if setters:a.external_setters(visual,setters)
 material=unreal.load_asset(a.ART+'/Materials/M_Excalibur_PixelExposureStable');a.need(material,'Stable translucent material')
 g=a.Graph(visual,'InitializeDetachedWind')
 g.set('DetachedWind',True);g.set('EffectOnly',True);g.set('Player',g.get('Player',g.input('SourceVisual'),'Visual'));g.set('Runtime',g.get('Runtime',g.input('SourceVisual'),'Visual'))
 for key,pin in [('WindSpriteMode','SpriteMode'),('WindSourceVisual','SourceVisual'),('WindSourceExecution','SourceExecution'),('WindStart','Start'),('WindRate','Rate')]:g.set(key,g.input(pin))
 g.set('WindRate',g.math('FMax',A=.001,B=g.get('WindRate')))
 for name in primitives:visibility(g,g.get(name),False)
 paths=g.sequence(3)
 g.at(paths[0]);sprite_else=g.branch(g.input('SpriteMode'));g.set('WindSourceComponent',g.input('SpriteComponent'));g.set('WindFrames',3);g.set('WindUnit',.34/3);g.set('WindPeak',1)
 g.at(sprite_else);src=g.input('Component');g.branch(g.valid(src));g.set('WindSourceComponent',src);trail=g.get('Trail');fb=a.V(g.engine('PaperFlipbookComponent.GetFlipbook',self=src));g.engine('PaperFlipbookComponent.SetFlipbook',self=trail,NewFlipbook=fb);g.engine('PaperFlipbookComponent.Stop',self=trail);g.engine('PaperFlipbookComponent.SetLooping',self=trail,bNewLooping=False)
 g.set('WindFrames',a.V(g.engine('PaperFlipbookComponent.GetFlipbookLengthInFrames',self=src)));g.branch(g.gt(g.get('WindFrames'),1));g.set('WindUnit',g.div(a.V(g.engine('PaperFlipbookComponent.GetFlipbookLength',self=src)),g.get('WindFrames')));g.set('WindPeak',g.math('Min',A=3,B=g.math('Subtract_IntInt',A=g.get('WindFrames'),B=2)))
 g.at(paths[1]);g.engine('Actor.K2_SetActorTransform',NewTransform=a.V(g.engine('SceneComponent.K2_GetComponentToWorld',self=g.get('WindSourceComponent'))),bSweep=False,bTeleport=True)
 for name in ['Trail','ThrustWind']:
  trail=g.get(name);g.engine('SceneComponent.K2_SetRelativeTransform',self=trail,NewTransform=g.math('MakeTransform',Location='0,0,0',Rotation='0,0,0',Scale='1,1,1'),bSweep=False,bTeleport=True);g.engine('PrimitiveComponent.SetMaterial',self=trail,ElementIndex=0,Material=material);g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=trail,NewTranslucentSortPriority=g.input('SortPriority'))
 g.engine('Actor.SetActorEnableCollision',bNewActorEnableCollision=False)
 g.at(paths[2]);g.method('Visual','TickDetachedWind')
 g=a.Graph(visual,'TickDetachedWind');g.branch(g.valid(g.fn_self()));g.branch(g.get('DetachedWind'))
 valid=g.branch(g.valid(g.owner()));g.at(valid);g.destroy();g.at(a.V(valid.node,'then'))
 health=a.V(g.api('ARBaseCharacter.GetHealthComponent',self=g.owner()));dead=g.branch(g.no(a.V(g.api('ARHealthComponent.IsDead',self=health))));g.at(dead);g.destroy();g.at(a.V(dead.node,'then'))
 alive=g.branch(g.valid(g.get('WindSourceVisual')));g.at(alive);g.destroy();g.at(a.V(alive.node,'then'))
 registered=g.branch(g.valid(g.get('Runtime')));g.at(registered);g.destroy();g.at(a.V(registered.node,'then'))
 registered=g.branch(a.V(g.api('ARLoadoutItemInstance.IsRegistered',self=g.get('Runtime'))));g.at(registered);g.destroy();g.at(a.V(registered.node,'then'))
 g.set('WindAge',g.sub(g.now(),g.get('WindStart')));age=g.get('WindAge');rate=g.get('WindRate');unit=g.get('WindUnit');peak=g.get('WindPeak');peakAt=g.div(g.mul(peak,unit),rate);fade=g.math('FMax',A=.04,B=g.div(unit,rate))
 g.set('WindDuration',g.add(g.add(peakAt,.1),g.mul(g.math('Subtract_IntInt',A=g.math('Subtract_IntInt',A=g.get('WindFrames'),B=peak),B=1),fade)))
 ended=g.branch(g.lt(age,g.get('WindDuration')));g.at(ended);g.destroy();g.at(a.V(ended.node,'then'))
 future=g.branch(g.ge(age,0));g.at(future);visibility(g,g.get('Trail'),False);visibility(g,g.get('ThrustWind'),False);g.at(a.V(future.node,'then'))
 g.set('WindStage',0);g.set('WindFrame',g.math('FTrunc',A=g.div(g.mul(age,rate),unit)))
 branches=g.sequence(3)
 g.at(branches[0]);g.branch(g.ge(age,peakAt));g.set('WindStage',1);g.set('WindFrame',peak);fadeBranch=g.branch(g.ge(age,g.add(peakAt,.1)));g.set('WindStage',2);g.set('WindFrame',g.math('Add_IntInt',A=g.math('Add_IntInt',A=peak,B=1),B=g.math('FTrunc',A=g.div(g.sub(age,g.add(peakAt,.1)),fade))))
 g.at(branches[1]);ex=g.get('WindSourceExecution');g.branch(g.valid(ex));g.branch(g.no(g.get('Finished',ex,'Attack')));g.branch(g.same(g.get('Execution',g.get('WindSourceVisual'),'Visual'),ex));src=g.get('WindSourceComponent');g.branch(g.valid(src));g.engine('Actor.K2_SetActorTransform',NewTransform=a.V(g.engine('SceneComponent.K2_GetComponentToWorld',self=src)),bSweep=False,bTeleport=True)
 g.at(branches[2]);fp=g.branch(g.get('WindSpriteMode'));spritepaths=g.sequence(3)
 for path,i in zip(spritepaths,range(3)):
  g.at(path);g.branch(g.eq(g.get('WindFrame'),i));g.engine('PaperSpriteComponent.SetSprite',self=g.get('ThrustWind'),NewSprite=unreal.load_asset(a.ART+'/Sprites/S_basic_thrust_wind_v1_'+str(i)));visibility(g,g.get('ThrustWind'),True)
 g.at(fp);g.engine('PaperFlipbookComponent.SetPlaybackPositionInFrames',self=g.get('Trail'),NewFramePosition=g.get('WindFrame'),bFireEvents=False);visibility(g,g.get('Trail'),True)
 g=a.Graph(visual,'EmitDetachedWinds');g.branch(g.valid(g.fn_self()));g.branch(g.no(g.get('EffectOnly')));ex=g.get('Execution');g.branch(g.valid(ex));g.branch(g.no(g.get('Finished',ex,'Attack')))
 kind=g.get('Kind',ex,'Attack');rate=g.get('TimeScale',ex,'Attack');start=g.get('StartTime',ex,'Attack');t=g.mul(g.sub(g.now(),start),rate);paths=g.sequence(4)
 configurations=[('Trail','DetachedMainEmitted',[1,2,3,11,12],None),('SecondTrail','DetachedSecondEmitted',[12],.43),('ThrustWind','DetachedThrustEmitted',[3],.7),('AA1SSlash','DetachedAAEmitted',[13],.21)]
 for path,(comp,flag,kinds,at)in zip(paths,configurations):
  g.at(path);condition=g.eq(kind,kinds[0])
  for k in kinds[1:]:condition=g.math('BooleanOR',A=condition,B=g.eq(kind,k))
  g.branch(condition);g.branch(g.no(g.get(flag,ex,'Attack')));birth=g.get('HitAt',ex,'Attack')if at is None else at;g.branch(g.ge(t,birth));part=g.get(comp);g.branch(g.valid(part))
  if comp!='ThrustWind':g.branch(g.valid(a.V(g.engine('PaperFlipbookComponent.GetFlipbook',self=part))))
  if comp=='Trail':
   expected={1:a.ART+'/Flipbooks/FB_basic_slash_v03',2:a.ART+'/Flipbooks/FB_basic_slash_v03',3:a.ART+'/Flipbooks/FB_basic_thrust_v03',11:a.ART+'/HTMLApproved/Flipbooks/FB_HTML_rush',12:a.ART+'/HTMLApproved/Flipbooks/FB_HTML_slash'};match=None
   for k,path2 in expected.items():
    test=g.yes(g.eq(kind,k),g.same(a.V(g.engine('PaperFlipbookComponent.GetFlipbook',self=part)),unreal.load_asset(path2)));match=test if match is None else g.math('BooleanOR',A=match,B=test)
   g.branch(match)
  g.set(flag,True,ex,'Attack');new=g.spawn('Visual',g.actor_location(g.fn_self()),DetachedWind=True,EffectOnly=True)
  g.branch(g.valid(new));g.method('Visual','InitializeDetachedWind',target=new,**({'SpriteComponent':part}if comp=='ThrustWind'else{'Component':part}),SpriteMode=comp=='ThrustWind',SourceVisual=g.fn_self(),SourceExecution=ex,Start=g.add(start,g.div(birth,rate)),Rate=rate,SortPriority=primitives[comp].get_editor_property('translucency_sort_priority'));g.array_add(g.get('DetachedWindChildren',ex,'Attack'),new)
 g=a.Graph(attack,'ClearDetachedWinds');item,done=g.loop(g.get('DetachedWindChildren'));g.branch(g.valid(item));g.engine('Actor.K2_DestroyActor',self=item);g.at(done);g.array_clear(g.get('DetachedWindChildren'))
 # Gate cloned visual actors before ANY original visual/execution logic.
 g=raw('Visual','TickVisual');entry=g.ed.find_graph_entry_pin();old=list(entry.list_connected_pins());entry.break_pin_links();g.cursor=a.V(entry.get_owning_node(),str(entry.get_pin_name()));normal=g.branch(g.get('DetachedWind'));g.method('Visual','TickDetachedWind')
 for p in old:a.need(normal.handle().try_create_connection(p),'Keep original TickVisual')
 # Disable only the old wind displays. Do not change their geometry/clip logic.
 disabled=[]
 for role,fn,names in [('Attack','UpdateVisual',['K2Node_CallFunction_38','K2Node_CallFunction_47','K2Node_CallFunction_56','K2Node_CallFunction_65','K2Node_CallFunction_86','K2Node_CallFunction_115']),('Visual','UpdateThrustWind',['K2Node_CallFunction_30','K2Node_CallFunction_44']),('Visual','UpdateAA1SSlash',['K2Node_CallFunction_30'])]:
  ed=a.G.get_graph_editor_by_name(a.bp(role),fn);ns={n.get_name():n for n in ed.list_all_nodes()}
  for name in names:p=ns[name].find_input_pin('bNewVisibility');a.need(p.is_valid(),'Visibility '+name);p.break_pin_links();a.put(ns[name],'bNewVisibility',False);disabled.append(role+'.'+fn+'.'+name)
 hook('Visual','TickVisual','EmitDetachedWinds');hook('Attack','UpdateVisual','EmitDetachedWinds')
 g=raw('Attack','CancelExecution');entry=g.ed.find_graph_entry_pin();old=list(entry.list_connected_pins());entry.break_pin_links();g.cursor=a.V(entry.get_owning_node(),str(entry.get_pin_name()));g.method('Attack','ClearDetachedWinds')
 for p in old:a.need(g.cursor.handle().try_create_connection(p),'Keep original cancellation')
 allowed={'Visual':['TickVisual','UpdateThrustWind','UpdateAA1SSlash'],'Attack':['UpdateVisual','CancelExecution']}
 for role in files:
  a.compile_bp(a.bp(role));after=snapshot(role)
  for fn,rows in graphs[role].items():
   if fn not in allowed[role]:a.need(after[fn]==rows,'Protected graph '+role+'.'+fn)
 for role in files:a.save(a.bp(role))
 protected=[k for k in before if k not in [str(f.relative_to(P))for f in files.values()]];a.need(all((P/k).exists()and sha(P/k)==before[k]for k in protected),'Protected saved files')
 (OUT/'patch.json').write_text(json.dumps(dict(success=True,peakSeconds=.1,minimumDecayFrameSeconds=.04,detachedVisualActors=True,damageOrActionTimingChanged=False,allowedGraphs=allowed,disabledOldWindNodes=disabled,protectedFiles=len(protected),hashes={r:sha(f)for r,f in files.items()},nativeGenerationPreserved=True),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'patch-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
