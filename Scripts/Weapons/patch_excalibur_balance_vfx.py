"""Import approved patch art and restore independent ordinary-1S gold accents."""
import ast,hashlib,json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_BalanceVFX_20261023'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
SRC=P/'ArtSource/Items/Weapons/Excalibur/04_BalanceVFX_20261023';ART=a.ART+'/BalanceVFX20261023'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def hook(role,fn,helper):
 ed=a.G.get_graph_editor_by_name(a.bp(role),fn);entry=ed.find_graph_entry_pin();old=list(entry.list_connected_pins());entry.break_pin_links()
 seq=ed.create_node_from_name('Utilities|FlowControl|시퀀스',unreal.Vector2D(),[]) or ed.create_node_from_name('Utilities|FlowControl|Sequence',unreal.Vector2D(),[])
 a.need(entry.try_create_connection(seq.find_input_pin('execute')),'Hook '+fn)
 for p in old:a.need(seq.find_output_pin('then_0').try_create_connection(p),'Original '+fn)
 call=ed.add_call_function_node(a.function_path(role,helper));a.need(seq.find_output_pin('then_1').try_create_connection(call.find_input_pin('execute')),'Helper '+helper)

try:
 a.need((OUT/'balance.json').exists()and not(OUT/'vfx.json').exists(),'Core patch required; do not replay')
 material=unreal.load_asset(a.ART+'/Materials/M_Excalibur_PixelExposureStable');a.need(material,'Stable pixel material')
 manifest=json.loads((SRC/'project-clips.json').read_text(encoding='utf-8'));clips={};imports=[]
 ids={'charge','precracks','field','goldRush','goldSlashFirst','goldSlashSecond','goldSlashAA'}
 for spec in manifest['clips']:
  if spec['id']not in ids:continue
  keys=[]
  for i,row in enumerate(spec['frames']):
   source=SRC/row['file'];a.need(sha(source)==row['sha256'],'PNG hash '+str(source));stem=spec['id']+'_'+str(i).zfill(3);tp=ART+'/Textures/T_'+stem;sp=ART+'/Sprites/S_'+stem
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
  name='FB_HTML_'+spec['id'];fp=ART+'/Flipbooks/'+name;fb=unreal.load_asset(fp)if a.A.does_asset_exist(fp)else a.TOOLS.create_asset(name,ART+'/Flipbooks',unreal.PaperFlipbook,unreal.PaperFlipbookFactory());fb.set_editor_property('key_frames',keys);fb.set_editor_property('frames_per_second',spec['fps']);a.save(fb);clips[spec['id']]=fb
 a.need(set(clips)==ids,'All seven clips imported')
 for role,fn,ids2 in [('Visual','UpdateApprovedHTML',['charge','precracks']),('GroundField','UpdateFieldVisuals',['field'])]:
  changed=[]
  for n in a.G.get_graph_editor_by_name(a.bp(role),fn).list_all_nodes():
   p=n.find_input_pin('NewFlipbook')
   if not p.is_valid():continue
   old=str(p.get_pin_value())
   for key in ids2:
    if '/HTMLApproved/Flipbooks/FB_HTML_'+key+'.' in old:a.put(n,'NewFlipbook',clips[key]);changed.append(key)
  a.need(set(changed)==set(ids2),'Expected references '+fn)
 visual=a.bp('Visual');attack=a.bp('Attack')
 a.variable(visual,'EffectPlaybackScale','real','1.0')
 a.declare(visual,'InitializeBalanceGold')
 for name in ['GoldFirstEmitted','GoldSecondEmitted']:a.variable(attack,name,'bool')
 a.declare(attack,'TickBalanceGold')
 a.compile_bp(visual);a.compile_bp(attack)
 g=a.Graph(visual,'InitializeBalanceGold');g.branch(g.get('EffectOnly'));g.branch(g.yes(g.ge(g.get('EffectKind'),17),g.le(g.get('EffectKind'),20)))
 g.set('EffectPlaybackScale',g.div(.5,g.math('FMax',A=g.get('EffectLifetime'),B=.001)))
 branches=g.sequence(4)
 for path,kind,key in zip(branches,range(17,21),['goldRush','goldSlashFirst','goldSlashSecond','goldSlashAA']):
  g.at(path).branch(g.eq(g.get('EffectKind'),kind));trail=g.get('Trail')
  g.engine('PaperFlipbookComponent.SetFlipbook',self=trail,NewFlipbook=clips[key]);g.engine('PaperFlipbookComponent.SetLooping',self=trail,bNewLooping=False);g.engine('PaperFlipbookComponent.Stop',self=trail)
  g.engine('SceneComponent.SetRelativeScale3D',self=trail,NewScale3D=g.math('MakeVector',X=g.get('EffectScale'),Y=g.get('EffectScale'),Z=g.get('EffectScale')))
  g.engine('PrimitiveComponent.SetMaterial',self=trail,ElementIndex=0,Material=material);g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=trail,NewTranslucentSortPriority=4)
  g.engine('SceneComponent.SetVisibility',self=trail,bNewVisibility=True,bPropagateToChildren=False)
 hook('Visual','InitializeEffect','InitializeBalanceGold')
 # Existing effects keep scale=1. Only the new independent clips use action speed.
 ed=a.G.get_graph_editor_by_name(visual,'TickVisual');n=next(n for n in ed.list_all_nodes()if n.get_name()=='K2Node_CallFunction_97');p=n.find_input_pin('NewPosition');links=list(p.list_connected_pins());a.need(len(links)==1,'Playback age wire');age=a.V(links[0].get_owning_node(),str(links[0].get_pin_name()));p.break_pin_links()
 g=object.__new__(a.Graph);g.asset=visual;g.name='TickVisual';g.ed=ed;g.used_result=False;g.cursor=None;a.put(n,'NewPosition',g.mul(age,g.get('EffectPlaybackScale')))
 g=a.Graph(attack,'TickBalanceGold');g.branch(g.no(g.get('Finished')));g.branch(g.valid(g.get('Effects')));t=g.mul(g.sub(g.now(),g.get('StartTime')),g.get('TimeScale'));paths=g.sequence(4)
 for path,kind,at,flag,effect,base in [(paths[0],11,None,'GoldFirstEmitted',17,150),(paths[1],12,.34,'GoldFirstEmitted',18,200),(paths[2],12,.63,'GoldSecondEmitted',19,200),(paths[3],13,.48,'GoldFirstEmitted',20,200)]:
  g.at(path).branch(g.yes(g.eq(g.get('Kind'),kind),g.no(g.get(flag))));g.branch(g.ge(t,g.get('HitUntil')if at is None else at));g.set(flag,True)
  scale=g.div(g.get('Radius'),80);g.method('OwnerEffects','EmitEffect',target=g.get('Effects'),Kind=effect,Location=g.actor_location(g.owner()),Direction=g.get('Aim'),Lifetime=g.div(.5,g.get('TimeScale')),Scale=scale,WorldClock=False)
 hook('Attack','TickMelee','TickBalanceGold')
 for role in ['Visual','Attack','GroundField']:a.compile_bp(a.bp(role));a.save(a.bp(role))
 (OUT/'vfx.json').write_text(json.dumps(dict(success=True,imports=imports,clips={k:v.get_path_name()for k,v in clips.items()},fieldQuarterSecondChangeDeferred=True,gold='four independent anchored clips; action-speed-scaled lifetime; existing effect defaults unchanged'),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'vfx-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
