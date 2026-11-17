"""Read-only audit: actual saved player and deprojected view centre, bounded/unbounded."""
from pathlib import Path
import unreal as u
import json,time,traceback,math
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/CameraDeadZoneAudit_20261116';OUT.mkdir(exist_ok=True)
u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'boot','wall':time.monotonic(),'cases':[],'samples':[],'index':0};callback=None
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def xy(v):return [v.x,v.y]
def centre():
 w,h=S['pc'].get_viewport_size();origin,direction=S['pc'].deproject_screen_position_to_world(w*.5,h*.5);z=S['player'].get_actor_location().z
 return origin+direction*((z-origin.z)/direction.z)
def finish(error=None):
 (OUT/'result.json').write_text(json.dumps(dict(success=not error,error=error,settings=S.get('settings'),cases=S['cases'],samples=S['samples'],assets_saved=False),ensure_ascii=False,indent=2,default=str),encoding='utf-8');S['phase']='done';u.unregister_slate_post_tick_callback(callback);u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if S['phase']=='done':return
  if time.monotonic()-S['wall']>90:raise RuntimeError('Timeout '+S['phase'])
  if S['phase']=='boot':u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S['phase']='startup';return
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=u.GameplayStatics.get_player_pawn(world,0)
   if not p:return
   c=p.get_top_down_camera();f=p.get_component_by_class(u.ARCameraFollowComponent);pc=u.GameplayStatics.get_player_controller(world,0);S.update(player=p,world=world,camera=c,follow=f,anchor=c.get_attach_parent(),pc=pc)
   S['settings']=dict(player=p.get_class().get_path_name(),deadzone=prop(f,'dead_zone_radius'),base_follow=prop(f,'base_follow_speed'),max_follow=prop(f,'maximum_follow_speed'),snap=prop(f,'snap_distance'),auto_ortho_planes=prop(c,'auto_calculate_ortho_planes'),update_ortho_planes=prop(c,'update_ortho_planes'),camera_height_as_view_target=prop(c,'use_camera_height_as_view_target'),mana_base=p.get_stats_component().get_base_stat(u.ARStatType.MAX_MANA),mana_regen_base=p.get_stats_component().get_base_stat(u.ARStatType.MANA_RECOVERY_PER_SECOND))
   p.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately();radius=float(prop(f,'dead_zone_radius'));S['tests']=[(bounded,label,x,y)for bounded in [False,True]for label,x,y in [('inside',radius*.4,radius*.4),('edge',radius*.8,radius*.6),('outside',radius*2,0)]];S.update(phase='settle',real=time.monotonic());return
  if S['phase']=='settle':
   if time.monotonic()-S['real']<.7:return
   S['phase']='reset';return
  if S['phase']=='reset':
   if S['index']>=len(S['tests']):finish();return
   bounded,label,x,y=S['tests'][S['index']];p=S['player'];f=S['follow'];z=p.get_actor_location().z;p.set_actor_location(u.Vector(0,0,z),False,False)
   if bounded:
    if 'bounds'not in S:S['bounds']=u.ARMapRuntimeTestLibrary.create_camera_bounds_probe(p);S['bounds'].set_box_extent(u.Vector(5000,5000,100),False);S['bounds'].set_world_location(u.Vector(0,0,0),False,False)
    f.set_camera_bounds(S['bounds'],True)
   else:f.set_camera_bounds(None,True)
   f.snap_to_target();S.update(phase='baseline',real=time.monotonic());return
  if S['phase']=='baseline':
   if time.monotonic()-S['real']<.3:return
   bounded,label,x,y=S['tests'][S['index']];S['baseline_anchor']=S['anchor'].get_world_location();S['baseline_view']=centre();p=S['player'];p.set_actor_location(u.Vector(x,y,p.get_actor_location().z),False,False);S.update(phase='observe',real=time.monotonic());return
  if S['phase']=='observe':
   elapsed=time.monotonic()-S['real'];a=S['anchor'].get_world_location();v=centre();p=S['player'].get_actor_location();bounded,label,x,y=S['tests'][S['index']];S['samples'].append(dict(case=S['index'],elapsed=elapsed,player=xy(p),anchor=xy(a),view=xy(v)))
   if elapsed<1.2:return
   da=a-S['baseline_anchor'];dv=v-S['baseline_view'];S['cases'].append(dict(bounded=bounded,condition=label,player_delta=[x,y],anchor_delta=xy(da),rendered_centre_delta=xy(dv),player_anchor_distance=math.hypot(p.x-a.x,p.y-a.y),player_rendered_distance=math.hypot(p.x-v.x,p.y-v.y)));S['index']+=1;S['phase']='reset'
 except Exception:finish(traceback.format_exc())
callback=u.register_slate_post_tick_callback(tick)
