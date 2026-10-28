"""Approved A idle rig only. Preserve player, gameplay, attack curves and return blend."""
import json, math, sys, shutil, hashlib, traceback, unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
from bp_authoring import *
DEST=P/'Saved/ExcaliburIdleA_20261016'
DEST.mkdir(parents=True,exist_ok=True)
TARGET=P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset'
TEXTURE=ART+'/Textures/T_excalibur_idle_hand_4x4'
SPRITE=ART+'/Sprites/S_excalibur_idle_hand_4x4'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def signature(gr):
 return sorted(json.dumps({'id':n.get_name(),'class':n.get_class().get_name(),'pins':sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(l.get_owning_node().get_name()+'.'+str(l.get_pin_name()) for l in p.list_connected_pins())) for p in n.list_all_pins())},sort_keys=True) for n in G.get_graph_editor(gr).list_all_nodes())
def main():
 need((DEST/'before_audit.json').exists(),'Read-only audit required before patch')
 backup=DEST/'Before';backup.mkdir(exist_ok=True)
 if not (backup/TARGET.name).exists():shutil.copy2(TARGET,backup/TARGET.name)
 allowed={TARGET,P/'Content/Game/Art/Items/Weapons/Excalibur/Textures/T_excalibur_idle_hand_4x4.uasset',P/'Content/Game/Art/Items/Weapons/Excalibur/Sprites/S_excalibur_idle_hand_4x4.uasset'}
 protected=[p for d in ['Source','Config','Content'] for p in (P/d).rglob('*') if p.is_file() and p not in allowed]
 before_files={str(p):sha(p) for p in protected}
 asset=bp('Visual');need(asset,'Visual BP');before={gr.get_name():signature(gr) for gr in B.list_graphs(asset)}
 material=unreal.load_asset(ART+'/Materials/M_Excalibur_PixelExposureStable');need(material,'Existing stable material')
 hand_source=P.parent/'Player_Design_Gallery/dist/reviews/excalibur-idle-mouse-v02/assets/hand.png';need(hand_source.exists(),'Approved separate hand input')
 texture=unreal.load_asset(TEXTURE)
 if not texture:
  task=unreal.AssetImportTask();task.set_editor_property('filename',str(hand_source));task.set_editor_property('destination_path',ART+'/Textures');task.set_editor_property('destination_name','T_excalibur_idle_hand_4x4');task.set_editor_property('automated',True);task.set_editor_property('save',False);TOOLS.import_asset_tasks([task]);texture=unreal.load_asset(TEXTURE)
 need(texture,'Hand texture import')
 for n,v in [('filter',unreal.TextureFilter.TF_NEAREST),('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS),('compression_settings',unreal.TextureCompressionSettings.TC_EDITOR_ICON),('lod_group',unreal.TextureGroup.TEXTUREGROUP_PIXELS2D),('never_stream',True)]:texture.set_editor_property(n,v)
 save(texture)
 sprite=unreal.load_asset(SPRITE) or TOOLS.create_asset('S_excalibur_idle_hand_4x4',ART+'/Sprites',unreal.PaperSprite,unreal.PaperSpriteFactory())
 for n,v in [('source_texture',texture),('source_dimension',unreal.Vector2D(4,4)),('pixels_per_unreal_unit',1),('pivot_mode',unreal.SpritePivotMode.CUSTOM),('custom_pivot_point',unreal.Vector2D(1.5,1.5)),('sprite_collision_domain',unreal.SpriteCollisionMode.NONE),('default_material',material)]:sprite.set_editor_property(n,v)
 save(sprite)
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
 handles=sub.k2_gather_subobject_data_for_blueprint(asset);h=next((h for h in handles if str(lib.get_variable_name(lib.get_data(h)))=='IdleGripHand'),None)
 if not h:
  root=next(h for h in handles if lib.is_root_component(lib.get_data(h)))
  h,error=sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root,new_class=unreal.PaperSpriteComponent,blueprint_context=asset));need(lib.is_handle_valid(h),str(error));need(sub.rename_subobject(h,unreal.Text('IdleGripHand')),'Hand component name')
 part=lib.get_associated_object(lib.get_data(h));part.set_sprite(sprite);part.set_material(0,material);part.set_mobility(unreal.ComponentMobility.MOVABLE);part.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION);part.set_editor_property('cast_shadow',False);part.set_editor_property('translucency_sort_priority',11);part.set_visibility(False);part.set_hidden_in_game(False)
 variable(asset,'IdleGripFront','bool','false');declare(asset,'UpdateIdleGripHand');compile_bp(asset)
 # Derive image-down -> screen angle from UE's actual Euler convention, never guess its roll sign.
 up=unreal.MathLibrary.get_up_vector(unreal.Rotator(roll=-90,yaw=0))
 base_angle=math.degrees(math.atan2(up.x,-up.y))
 g=Graph(asset,'ResetIdle')
 for c in ['GiantBlade','Trail','SecondTrail']:g.engine('SceneComponent.SetVisibility',self=g.get(c),bNewVisibility=False,bPropagateToChildren=False)
 cam=V(g.api('ARPlayerCharacter.GetTopDownCamera',self=g.owner()));rot=V(g.engine('SceneComponent.K2_GetComponentRotation',self=cam))
 right=g.math('GetRightVector',InRot=rot);cup=g.math('GetUpVector',InRot=rot)
 aim=g.vsub(V(g.api('ARPlayerCharacter.GetAimWorldLocation',self=g.owner())),g.actor_location(g.owner()))
 sx=g.math('Dot_VectorVector',A=right,B=aim);sy=g.mul(g.math('Dot_VectorVector',A=cup,B=aim),-1)
 angle=g.math('SelectFloat',A=g.math('DegAtan2',Y=sy,X=sx),B=90,bPickA=g.gt(g.add(g.mul(sx,sx),g.mul(sy,sy)),.000001))
 delta=g.sub(angle,90);c=g.math('DegCos',A=delta);s=g.math('DegSin',A=delta)
 clock_frame=g.math('FTrunc',A=g.mul(g.now(),8));w=g.math('DegSin',A=g.mul(clock_frame,15))
 bx=g.sub(-10,g.mul(.3,w));by=g.add(6,g.mul(.5,w))
 x=g.sub(g.mul(c,bx),g.mul(s,by));y=g.add(g.mul(s,bx),g.mul(c,by))
 g.set('HandOffset',g.math('MakeVector',X=g.mul(y,-1),Y=x,Z=2))
 tilt=g.add(-60,g.mul(.018*180/math.pi,w))
 g.set('SwordAngle',g.add(g.sub(g.add(tilt,delta),base_angle),90))
 g.set('IdleGripFront',g.yes(g.ge(angle,-157.5),g.lt(angle,22.5)))
 # Only the new idle hand finalizer touches depth. Attack priorities are restored at entry.
 g=Graph(asset,'UpdateIdleGripHand');hand=g.get('IdleGripHand')
 g.engine('SceneComponent.SetVisibility',self=hand,bNewVisibility=False,bPropagateToChildren=False)
 for name,priority in [('Blade',10),('RuneMotes',11),('BladeParticles',11)]:g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=g.get(name),NewTranslucentSortPriority=priority)
 g.branch(g.no(g.get('EffectOnly')));g.branch(g.valid(g.owner()));g.branch(g.eq(g.get('MotionKind'),0))
 for name,priority in [('Blade',10),('RuneMotes',11),('BladeParticles',11)]:g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=g.get(name),NewTranslucentSortPriority=g.math('SelectInt',A=priority,B=-1,bPickA=g.get('IdleGripFront')))
 g.branch(g.no(g.get('Returning')))
 blade=g.get('Blade');g.branch(V(g.engine('SceneComponent.IsVisible',self=blade)))
 g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=hand,NewTranslucentSortPriority=g.math('SelectInt',A=11,B=-1,bPickA=g.get('IdleGripFront')))
 g.engine('SceneComponent.K2_SetWorldLocation',self=hand,NewLocation=g.vadd(V(g.engine('SceneComponent.K2_GetComponentLocation',self=blade)),g.math('MakeVector',Z=.05)),bSweep=False,bTeleport=True)
 g.engine('SceneComponent.K2_SetWorldRotation',self=hand,NewRotation=V(g.engine('SceneComponent.K2_GetComponentRotation',self=blade)),bSweep=False,bTeleport=True)
 g.engine('SceneComponent.SetWorldScale3D',self=hand,NewScale=V(g.engine('SceneComponent.K2_GetComponentScale',self=blade)))
 g.engine('SceneComponent.SetVisibility',self=hand,bNewVisibility=True,bPropagateToChildren=False)
 ed=G.get_graph_editor_by_name(asset,'UpdateBlade')
 if not any('UpdateIdleGripHand' in str(n.get_node_title()).replace(' ','') for n in ed.list_all_nodes()):
  entry=ed.find_graph_entry_pin();links=list(entry.list_connected_pins());entry.break_pin_links()
  seq=ed.create_node_from_name('Utilities|FlowControl|Sequence',unreal.Vector2D(),[]) or ed.create_node_from_name('Utilities|FlowControl|시퀀스',unreal.Vector2D(),[])
  need(entry.try_create_connection(seq.find_input_pin('execute')),'Preserve blade entry')
  for p in links:need(seq.find_output_pin('then_0').try_create_connection(p),'Preserve all blade and VFX work')
  call=ed.add_call_function_node(function_path('Visual','UpdateIdleGripHand'));need(seq.find_output_pin('then_1').try_create_connection(call.find_input_pin('execute')),'Append hand after final pose blend')
 compile_bp(asset)
 allowed_graphs=['ResetIdle','UpdateBlade','UpdateIdleGripHand']
 unexpected=[gr.get_name() for gr in B.list_graphs(asset) if gr.get_name() in before and gr.get_name() not in allowed_graphs and signature(gr)!=before[gr.get_name()]]
 need(not unexpected,'Unexpected graph changes '+str(unexpected));save(asset)
 changed=[p for p,h in before_files.items() if sha(Path(p))!=h];need(not changed,'Protected files changed '+str(changed))
 (DEST/'patch.json').write_text(json.dumps({'success':True,'mode':'A relative idle tilt','image_down_screen_base_degrees':base_angle,'changed_graphs':allowed_graphs,'unchanged_old_graphs':sum(k not in allowed_graphs for k in before),'unexpected_graph_changes':unexpected,'protected_files_unchanged':len(before_files),'before_files':before_files,'changed_assets':[str(p.relative_to(P)) for p in allowed],'hand_source':str(hand_source),'hand_source_sha256':sha(hand_source),'player_unchanged':True,'attack_graphs_unchanged':True,'PIE_tested':False},ensure_ascii=False,indent=2),encoding='utf-8')
 unreal.log('EXCALIBUR_IDLE_A_PATCH_OK')
try:main()
except Exception:
 (DEST/'patch_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
