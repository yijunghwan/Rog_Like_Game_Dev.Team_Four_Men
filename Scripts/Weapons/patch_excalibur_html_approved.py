"""Narrow visual-only import of approved HTML; never replay legacy generators."""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_HTMLApply_20261023';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
SRC=P/'ArtSource/Items/Weapons/Excalibur/03_HTML승인VFX_20261023';ART=a.ART+'/HTMLApproved'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def signature(gr):
 return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()))for p in n.list_all_pins())),sort_keys=True)for n in a.G.get_graph_editor(gr).list_all_nodes())
def finalizer(bp,fn,helper):
 ed=a.G.get_graph_editor_by_name(bp,fn);entry=ed.find_graph_entry_pin();links=list(entry.list_connected_pins());entry.break_pin_links()
 seq=ed.create_node_from_name('Utilities|FlowControl|시퀀스',unreal.Vector2D(),[]) or ed.create_node_from_name('Utilities|FlowControl|Sequence',unreal.Vector2D(),[])
 a.need(seq and entry.try_create_connection(seq.find_input_pin('execute')),'Finalizer '+fn)
 for old in links:a.need(seq.find_output_pin('then_0').try_create_connection(old),'Original '+fn)
 call=ed.add_call_function_node(a.function_path('Visual',helper));a.need(seq.find_output_pin('then_1').try_create_connection(call.find_input_pin('execute')),'Call '+helper)
def component(bp,name):
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary;hs=sub.k2_gather_subobject_data_for_blueprint(bp)
 h=next((h for h in hs if str(lib.get_variable_name(lib.get_data(h)))==name),None)
 if not h:
  root=next(h for h in hs if lib.is_root_component(lib.get_data(h)));h,error=sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root,new_class=unreal.PaperFlipbookComponent,blueprint_context=bp));a.need(lib.is_handle_valid(h),str(error));a.need(sub.rename_subobject(h,unreal.Text(name)),name)
 c=lib.get_associated_object(lib.get_data(h));c.set_mobility(unreal.ComponentMobility.MOVABLE);c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION);c.set_editor_property('cast_shadow',False);c.set_visibility(False);c.set_hidden_in_game(False);c.set_looping(False);c.stop();c.set_material(0,material);return c
def visibility(g,c,v):g.engine('SceneComponent.SetVisibility',self=c,bNewVisibility=v,bPropagateToChildren=False)
def camera_axes(g):
 camera=a.V(g.api('ARPlayerCharacter.GetTopDownCamera',self=g.owner()));rot=a.V(g.engine('SceneComponent.K2_GetComponentRotation',self=camera));right=g.math('GetRightVector',InRot=rot);up=g.math('GetUpVector',InRot=rot);facing=g.math('MakeRotFromXZ',X=right,Z=up);return right,up,facing
def place(g,c,clip,position,rotation,scale,age,sort=-1):
 g.engine('PaperFlipbookComponent.SetFlipbook',self=c,NewFlipbook=clip);g.engine('PaperFlipbookComponent.SetLooping',self=c,bNewLooping=False);g.engine('PaperFlipbookComponent.Stop',self=c)
 g.engine('PrimitiveComponent.SetMaterial',self=c,ElementIndex=0,Material=material)
 g.engine('SceneComponent.K2_SetWorldLocation',self=c,NewLocation=position,bSweep=False,bTeleport=True);g.engine('SceneComponent.K2_SetWorldRotation',self=c,NewRotation=rotation,bSweep=False,bTeleport=True)
 g.engine('SceneComponent.SetWorldScale3D',self=c,NewScale=g.math('MakeVector',X=scale,Y=scale,Z=scale));g.engine('PaperFlipbookComponent.SetPlaybackPosition',self=c,NewPosition=age,bFireEvents=False)
 g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=c,NewTranslucentSortPriority=sort);g.engine('PaperFlipbookComponent.SetSpriteColor',self=c,NewColor=g.math('MakeColor',R=1,G=1,B=1,A=1));visibility(g,c,True)
try:
 a.need(not(OUT/'patch.json').exists(),'Patch receipt exists; inspect rather than repeat')
 assets={r:a.bp(r)for r in ['Attack','Visual','GroundField']};files={r:P/'Content'/Path(bp.get_path_name().split('.')[0].removeprefix('/Game/')).with_suffix('.uasset')for r,bp in assets.items()}
 if not(OUT/'before.json').exists():
  protected={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()and f not in files.values()and 'HTMLApproved'not in f.parts};protected['VERSION']=sha(P/'VERSION');protected['유물_작업검증.md']=sha(P/'유물_작업검증.md')
  for f in files.values():dest=OUT/'Before'/f.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dest)
  (OUT/'before.json').write_text(json.dumps(dict(protected=protected,targets={r:str(f.relative_to(P))for r,f in files.items()},targetHashes={r:sha(f)for r,f in files.items()},graphs={r:{gr.get_name():signature(gr)for gr in a.B.list_graphs(bp)}for r,bp in assets.items()}),ensure_ascii=False,indent=2),encoding='utf-8')
 before=json.loads((OUT/'before.json').read_text(encoding='utf-8'));material=unreal.load_asset(a.ART+'/Materials/M_Excalibur_PixelExposureStable');a.need(material,'Stable pixel material')
 manifest=json.loads((SRC/'project-clips.json').read_text(encoding='utf-8'));a.need({x['id']for x in manifest['clips']}=={'physical','charge','recovery','rush','slash','retreat','precracks','field'},'Complete8-clip manifest required before asset import');clips={};imports=[]
 for spec in manifest['clips']:
  keys=[]
  for i,row in enumerate(spec['frames']):
   source=SRC/row['file'];a.need(sha(source)==row['sha256'],'Approved PNG '+str(source));stem=spec['id']+'_'+str(i).zfill(3);tp=ART+'/Textures/T_'+stem;sp=ART+'/Sprites/S_'+stem
   if not a.A.does_asset_exist(tp):
    task=unreal.AssetImportTask()
    for k,v in dict(filename=str(source),destination_path=ART+'/Textures',destination_name='T_'+stem,automated=True,replace_existing=False,save=False).items():task.set_editor_property(k,v)
    a.TOOLS.import_asset_tasks([task])
   tex=unreal.load_asset(tp);a.need(tex,tp)
   for k,v in dict(filter=unreal.TextureFilter.TF_NEAREST,mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True).items():tex.set_editor_property(k,v)
   a.A.set_metadata_tag(tex,'ApprovedHTMLSourceSHA256',row['sha256']);a.save(tex)
   sprite=unreal.load_asset(sp)if a.A.does_asset_exist(sp)else a.TOOLS.create_asset('S_'+stem,ART+'/Sprites',unreal.PaperSprite,unreal.PaperSpriteFactory())
   for k,v in dict(source_texture=tex,source_uv=unreal.Vector2D(),source_dimension=unreal.Vector2D(spec['size'],spec['size']),pixels_per_unreal_unit=1,sprite_collision_domain=unreal.SpriteCollisionMode.NONE,default_material=material,pivot_mode=unreal.SpritePivotMode.CUSTOM,custom_pivot_point=unreal.Vector2D(*spec['pivot'])).items():sprite.set_editor_property(k,v)
   geom=sprite.get_editor_property('render_geometry');geom.set_editor_property('geometry_type',unreal.SpritePolygonMode.SOURCE_BOUNDING_BOX);sprite.set_editor_property('render_geometry',geom);a.save(sprite)
   key=unreal.PaperFlipbookKeyFrame();key.set_editor_property('sprite',sprite);key.set_editor_property('frame_run',1);keys.append(key);imports.append(dict(source=row['file'],sprite=sp,texture=tp,sha256=row['sha256']))
  name='FB_HTML_'+spec['id'];fp=ART+'/Flipbooks/'+name;fb=unreal.load_asset(fp)if a.A.does_asset_exist(fp)else a.TOOLS.create_asset(name,ART+'/Flipbooks',unreal.PaperFlipbook,unreal.PaperFlipbookFactory());fb.set_editor_property('key_frames',keys);fb.set_editor_property('frames_per_second',8 if spec['id']=='retreat'else spec['fps']);a.save(fb);clips[spec['id']]=fb
 visual=assets['Visual'];attack=assets['Attack'];field=assets['GroundField']
 for name in ['HTMLCharge','HTMLWind','HTMLCracks']:component(visual,name)
 for fn in ['UpdateApprovedHTML','InitializeHTMLRecovery']:a.declare(visual,fn)
 a.compile_bp(visual)
 # Replace only the old display layers, not HitAt, Radius, burn, clock or input.
 g=a.Graph(visual,'UpdateApprovedHTML')
 for name in ['HTMLCharge','HTMLWind','HTMLCracks']:visibility(g,g.get(name),False)
 g.branch(g.no(g.get('EffectOnly')));ex=g.get('Execution');g.branch(g.valid(ex));g.branch(g.eq(g.get('Kind',ex,'Attack'),14));visibility(g,g.get('Trail'),False)
 g.branch(g.no(g.get('Finished',ex,'Attack')));t=g.mul(g.sub(g.now(),g.get('StartTime',ex,'Attack')),g.get('TimeScale',ex,'Attack'));g.branch(g.yes(g.ge(t,.6),g.lt(t,1.5)))
 right,up,facing=camera_axes(g);origin=g.get('Origin',ex,'Attack');pixel=g.get('PixelSize');contact=g.vadd(origin,g.vadd(g.vscale(right,g.mul(pixel,8)),g.vscale(up,g.mul(pixel,-14))));age=g.sub(t,.6);branches=g.sequence(3)
 g.at(branches[0]);place(g,g.get('HTMLCharge'),clips['charge'],contact,facing,pixel,age)
 g.at(branches[1]).branch(g.lt(t,1));place(g,g.get('HTMLWind'),clips['physical'],contact,facing,g.div(g.get('Radius',ex,'Attack'),14),age)
 g.at(branches[2]);place(g,g.get('HTMLCracks'),clips['precracks'],origin,facing,g.div(g.get('Radius',ex,'Attack'),40),age,-2)
 finalizer(visual,'UpdateBlade','UpdateApprovedHTML')
 # The independent GroundField already owns World3s and its existing cleanup.
 # Its compiled192px canvas contains native32px layers at exact approved coords.
 g=a.Graph(field,'UpdateFieldVisuals');g.branch(g.valid(g.owner()));right,up,facing=camera_axes(g);age=g.sub(g.now('World'),g.get('StartTime'))
 place(g,g.get('FieldVisual'),clips['field'],g.actor_location(g.fn_self()),facing,g.div(g.get('Radius'),80),age,-2);g.method('GroundField','UpdateAAAGroundSurface')
 # Old procedural broad bursts/heat have been replaced, not layered underneath.
 g=a.Graph(visual,'InitializeAAA1SBurst');g.branch(g.get('EffectOnly'));g.branch(g.math('BooleanOR',A=g.eq(g.get('EffectKind'),15),B=g.eq(g.get('EffectKind'),16)));g.set('EffectLifetime',0);visibility(g,g.get('Trail'),False)
 # All resource recovery events retain their immediate numeric recovery.
 g=a.Graph(visual,'InitializeHTMLRecovery');g.branch(g.get('EffectOnly'));g.branch(g.eq(g.get('EffectKind'),4));g.set('EffectLifetime',.5);g.branch(g.valid(g.owner()));right,up,facing=camera_axes(g)
 place(g,g.get('Trail'),clips['recovery'],g.vadd(g.actor_location(g.owner()),g.vscale(up,g.mul(g.get('PixelSize'),-14))),facing,g.get('PixelSize'),0,6)
 finalizer(visual,'InitializeEffect','InitializeHTMLRecovery')
 g=a.Graph(visual,'UpdateAAAEarth');g.branch(g.get('EffectOnly'));g.branch(g.eq(g.get('EffectKind'),4));bad=g.branch(g.valid(g.owner()));right,up,facing=camera_axes(g)
 g.engine('SceneComponent.K2_SetWorldLocation',self=g.get('Trail'),NewLocation=g.vadd(g.actor_location(g.owner()),g.vscale(up,g.mul(g.get('PixelSize'),-14))),bSweep=False,bTeleport=True);g.at(bad);g.set('EffectLifetime',0);visibility(g,g.get('Trail'),False)
 # Preserve the basic attack wind but remove the extra1S gold thrust overlay.
 ed=a.G.get_graph_editor_by_name(visual,'UpdateThrustWind');literals=[n for n in ed.list_all_nodes()if str(n.get_node_title()).replace(' ','')=='MakeLiteralInt'and str(n.find_input_pin('Value').get_pin_value())=='11'];a.need(len(literals)==1,'Unique1S overlay gate');a.put(literals[0],'Value',-11)
 # The main ordinary-skill flipbooks now carry the HTML accent colors exactly.
 ed=a.G.get_graph_editor_by_name(attack,'UpdateVisual')
 for n in ed.list_all_nodes():
  pin=n.find_input_pin('NewFlipbook')
  if pin.is_valid():
   value=str(pin.get_pin_value())
   for name in ['rush','slash','retreat']:
    if '/FB_knight_'+name+'_v01.'in value:a.put(n,'NewFlipbook',clips[name])
  if n.get_name()=='K2Node_CallFunction_66':a.need(str(n.find_input_pin('Value').get_pin_value())=='75','Only1S scale divisor');a.put(n,'Value',80)
  if n.get_name()=='K2Node_CallFunction_104':n.find_input_pin('bNewVisibility').break_pin_links();a.put(n,'bNewVisibility',False)
 for name,kind in [('AA1SSlash','slash'),*[(f'RetreatPath{i}','retreat')for i in range(4)]]:component(visual,name).set_flipbook(clips[kind])
 allowed={'Visual':['UpdateBlade','UpdateApprovedHTML','InitializeHTMLRecovery','InitializeEffect','InitializeAAA1SBurst','UpdateAAAEarth','UpdateThrustWind'],'Attack':['UpdateVisual'],'GroundField':['UpdateFieldVisuals']}
 for role,bp in assets.items():
  a.compile_bp(bp)
  for gr in a.B.list_graphs(bp):
   if gr.get_name()in before['graphs'][role]and gr.get_name()not in allowed[role]:a.need(signature(gr)==before['graphs'][role][gr.get_name()],'Protected graph '+role+'.'+gr.get_name())
 for bp in assets.values():a.save(bp)
 a.need(all((P/k).exists()and sha(P/k)==v for k,v in before['protected'].items()),'Protected saved file changed')
 (OUT/'patch.json').write_text(json.dumps(dict(success=True,allowedGraphs=allowed,hashes={str(f.relative_to(P)):sha(f)for f in files.values()},protectedFiles=len(before['protected']),imports=imports,clips={k:v.get_path_name()for k,v in clips.items()},gameplayChanged=False,orbitChanged=False,sourceNativeCell=[32,32],compiledCompositeCell=[192,192]),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'patch_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
