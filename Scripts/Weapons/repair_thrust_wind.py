"""Bounded visual overlay for basic3 and 1S. Never rebuild other weapon graphs."""
import sys,json,shutil,hashlib,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir());sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
from bp_authoring import *
dest=P/'Saved/ExcaliburThrustWind_20261014';backup=P/'Saved/Excalibur032_20261014/Backup';backup.mkdir(parents=True,exist_ok=True)
file=P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset'
if not (backup/file.name).exists():shutil.copy2(file,backup/file.name)
protected=[p for root in [P/'Source',P/'Config',P/'Content/Game/Objects/Items/Weapons/Excalibur'] for p in root.rglob('*') if p.is_file() and p!=file]
protected += [P/q for q in ['Content/Game/Tests/Maps/Test_Level.umap','Content/Game/Tests/Player/BP_test_Player.uasset','Content/Game/Objects/Characters/Enemies/Test_1/BP_TestEnemy.uasset']]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
before_files={str(p):sha(p) for p in protected}
asset=bp('Visual')
def signature(gr):
 return sorted(json.dumps({'id':n.get_name(),'class':n.get_class().get_name(),'pins':sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(l.get_owning_node().get_name()+'.'+str(l.get_pin_name()) for l in p.list_connected_pins())) for p in n.list_all_pins())},sort_keys=True) for n in G.get_graph_editor(gr).list_all_nodes())
before={gr.get_name():signature(gr) for gr in B.list_graphs(asset)}
data=json.loads((dest/'Frames/manifest.json').read_text(encoding='utf-8'))
material=unreal.load_asset(ART+'/Materials/M_Excalibur_PixelExposureStable');need(material,'Existing exposure-stable material')
frames={}
for kind in ['basic','knight']:
 frames[kind]=[]
 for row in data[kind]:
  stem=kind+'_thrust_wind_v2_'+str(row['frame']);texture=unreal.load_asset(ART+'/Textures/T_'+stem)
  if not texture:
   task=unreal.AssetImportTask();task.set_editor_property('filename',row['file']);task.set_editor_property('destination_path',ART+'/Textures');task.set_editor_property('destination_name','T_'+stem);task.set_editor_property('automated',True);task.set_editor_property('save',False)
   TOOLS.import_asset_tasks([task]);texture=unreal.load_asset(ART+'/Textures/T_'+stem)
  need(texture,stem)
  for n,v in [('filter',unreal.TextureFilter.TF_NEAREST),('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS),('compression_settings',unreal.TextureCompressionSettings.TC_EDITOR_ICON),('lod_group',unreal.TextureGroup.TEXTUREGROUP_PIXELS2D),('never_stream',True)]:texture.set_editor_property(n,v)
  save(texture)
  sprite=unreal.load_asset(ART+'/Sprites/S_'+stem) or TOOLS.create_asset('S_'+stem,ART+'/Sprites',unreal.PaperSprite,unreal.PaperSpriteFactory())
  for n,v in [('source_texture',texture),('source_dimension',unreal.Vector2D(data['width'],data['height'])),('pixels_per_unreal_unit',1),('pivot_mode',unreal.SpritePivotMode.CUSTOM),('custom_pivot_point',unreal.Vector2D(*data['pivot'])),('sprite_collision_domain',unreal.SpriteCollisionMode.NONE),('default_material',material)]:sprite.set_editor_property(n,v)
  save(sprite);frames[kind].append(sprite)
sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
handles=sub.k2_gather_subobject_data_for_blueprint(asset);h=next((h for h in handles if str(lib.get_variable_name(lib.get_data(h)))=='ThrustWind'),None)
if not h:
 root=next(h for h in handles if lib.is_root_component(lib.get_data(h)))
 h,error=sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root,new_class=unreal.PaperSpriteComponent,blueprint_context=asset))
 need(lib.is_handle_valid(h),'Wind component '+str(error));need(sub.rename_subobject(h,unreal.Text('ThrustWind')),'Wind name')
c=lib.get_associated_object(lib.get_data(h));c.set_mobility(unreal.ComponentMobility.MOVABLE);c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION);c.set_editor_property('cast_shadow',False);c.set_editor_property('translucency_sort_priority',6);c.set_visibility(False);c.set_hidden_in_game(False);c.set_material(0,material)
for name in ['BasicThrustWindFrames','KnightThrustWindFrames']:variable(asset,name,'array:PaperSprite')
for name in ['UpdateThrustWind','ClearThrustWind']:
 if not any(gr.get_name()==name for gr in B.list_graphs(asset)):G.create_and_edit_function_graph(asset,name)
compile_bp(asset)
g=Graph(asset,'ClearThrustWind');g.engine('SceneComponent.SetVisibility',self=g.get('ThrustWind'),bNewVisibility=False,bPropagateToChildren=False)
g=Graph(asset,'UpdateThrustWind');part=g.get('ThrustWind')
g.engine('SceneComponent.SetVisibility',self=part,bNewVisibility=False,bPropagateToChildren=False)
g.branch(g.no(g.get('EffectOnly')));ex=g.get('Execution');g.branch(g.valid(ex));g.branch(g.no(g.get('Finished',ex,'Attack')))
kind=g.get('Kind',ex,'Attack');basic=g.eq(kind,3);g.branch(g.math('BooleanOR',A=basic,B=g.eq(kind,11)))
t=g.mul(g.sub(g.now(),g.get('StartTime',ex,'Attack')),g.get('TimeScale',ex,'Attack'));age=g.sub(t,g.get('MoveStart',ex,'Attack'))
life=g.math('SelectFloat',A=.32,B=.48,bPickA=basic);g.branch(g.yes(g.ge(age,0),g.lt(age,life)))
knight=g.branch(basic)
index=g.math('FTrunc',A=g.math('FClamp',Value=g.mul(age,8),Min=0,Max=2));g.engine('PaperSpriteComponent.SetSprite',self=part,NewSprite=g.array_get(g.get('BasicThrustWindFrames'),index))
basic_end=g.cursor
g.at(knight);index=g.math('FTrunc',A=g.math('FClamp',Value=g.mul(age,8),Min=0,Max=3));g.engine('PaperSpriteComponent.SetSprite',self=part,NewSprite=g.array_get(g.get('KnightThrustWindFrames'),index))
knight_end=g.cursor
for cursor in [basic_end,knight_end]:
 g.at(cursor)
 aim=g.get('Aim',ex,'Attack');x,y,z=g.axes(aim)
 g.engine('SceneComponent.K2_SetWorldRotation',self=part,NewRotation=g.math('MakeRotator',Roll=-90,Yaw=g.math('DegAtan2',Y=y,X=x)),bSweep=False,bTeleport=True)
 # Artwork points along +X, anchored at the actual moving pawn; includes the
 # capsule's forward semicircle. Width is the real sweep width, not its radius.
 length=g.mul(g.get('Radius',ex,'Attack'),1.25)
 g.engine('SceneComponent.SetWorldScale3D',self=part,NewScale=g.math('MakeVector',X=g.div(length,72),Y=1,Z=g.get('PixelSize')))
 g.engine('SceneComponent.K2_SetWorldLocation',self=part,NewLocation=g.vadd(g.actor_location(g.owner()),g.math('MakeVector',Z=7)),bSweep=False,bTeleport=True)
 g.engine('PaperSpriteComponent.SetSpriteColor',self=part,NewColor=g.math('MakeColor',R=1,G=1,B=1,A=1))
 g.engine('SceneComponent.SetVisibility',self=part,bNewVisibility=True,bPropagateToChildren=False)
def finalizer(name,extra):
 ed=G.get_graph_editor_by_name(asset,name)
 if any(str(n.get_node_title()).replace(' ','').lower()==extra.lower() for n in ed.list_all_nodes()):return
 entry=ed.find_graph_entry_pin();old=list(entry.list_connected_pins());entry.break_pin_links()
 seq=ed.create_node_from_name('Utilities|FlowControl|시퀀스',unreal.Vector2D(),[]) or ed.create_node_from_name('Utilities|FlowControl|Sequence',unreal.Vector2D(),[])
 need(seq,'Finalizer sequence');need(entry.try_create_connection(seq.find_input_pin('execute')),'Finalizer entry')
 for p in old:need(seq.find_output_pin('then_0').try_create_connection(p),'Preserve existing finalizers')
 node=ed.add_call_function_node(function_path('Visual',extra));need(seq.find_output_pin('then_1').try_create_connection(node.find_input_pin('execute')),'Append wind')
finalizer('UpdateBlade','UpdateThrustWind');finalizer('BeginReturn','ClearThrustWind')
compile_bp(asset);cdo=unreal.get_default_object(cls('Visual'))
cdo.set_editor_property('BasicThrustWindFrames',frames['basic']);cdo.set_editor_property('KnightThrustWindFrames',frames['knight'])
allowed=['UpdateBlade','BeginReturn','UpdateThrustWind','ClearThrustWind'];unexpected=[gr.get_name() for gr in B.list_graphs(asset) if gr.get_name() in before and gr.get_name() not in allowed and signature(gr)!=before[gr.get_name()]]
need(not unexpected,'Unrelated graph changes '+str(unexpected));save(asset)
file_changes=[p for p,h in before_files.items() if sha(Path(p))!=h];need(not file_changes,'Protected file changes '+str(file_changes))
(P/'Saved/Excalibur032_20261014/wind_patch.json').write_text(json.dumps({'success':True,'changed_bp':asset.get_path_name(),'frames':{k:len(v) for k,v in frames.items()},'unchanged_old_graphs':sum(n not in allowed for n in before),'unexpected_graph_changes':unexpected,'protected_files_unchanged':len(before_files),'width':'PixelSize, independent of hit width/range','length':'Radius * 1.25 / 72','fps':8,'gameplay_unchanged':True},ensure_ascii=False,indent=2),encoding='utf-8')
unreal.log('THRUST_WIND_PATCH_OK')
