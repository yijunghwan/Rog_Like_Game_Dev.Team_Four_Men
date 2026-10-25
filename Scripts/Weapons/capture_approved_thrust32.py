"""Actual GPU captures of saved detached winds and approved pixel player; no saves."""
import hashlib,json,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_Thrust32_20261025/GPU';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;S=dict(phase='startup',wall=time.monotonic(),i=-1,rows=[]);callback=None
CASES=[('AAA',100,'MouseLeft',2),('AAA',300,'MouseLeft',2),('1S',100,'MouseRight',0),('1S',300,'MouseRight',0),('A1S',300,'MouseRight',1),('AA1S',300,'MouseRight',2),('1SCharge',100,'MouseRight',0)]
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def winds():return [o for o in unreal.GameplayStatics.get_all_actors_of_class(S['w'],a.cls('Visual'))if unreal.SystemLibrary.is_valid(o)and prop(o,'DetachedWind')]
def speed(v):
 for _ in range(8):
  d=v-S['p'].get_stats_component().get_final_stat(unreal.ARStatType.ATTACK_SPEED)
  if abs(d)<.001:return
  m=unreal.ARStatModifierSpec();m.set_editor_property('stat_type',unreal.ARStatType.ATTACK_SPEED);m.set_editor_property('value',d);m.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(S['p'],m)
def next_case():
 S['i']+=1
 if S['i']>=len(CASES):finish();return
 name,rate,mode,combo=CASES[S['i']];S['p'].get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL)
 for o in winds():o.destroy_actor()
 rt=S['rt'];rt.call_method('ClearCombo');rt.set_editor_property('Combo',combo);rt.set_editor_property('ComboDeadline',now()+10);rt.set_editor_property('Charges',3);rt.set_item_skill_cooldown('KnightSwordsmanship',0);speed(rate);unreal.ARResourceBlueprintLibrary.restore_stamina(S['p'],10000,unreal.ARSourceInfo());tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+mode+'")');status,_=S['p'].get_loadout_component().handle_skill_input(tag);a.need(status.result==unreal.ARRequestResult.SUCCESS,'Native render input '+name);S.update(start=now(),phase='wait')
def finish(error=None):
 try:a.need(all((P/k).exists()and sha(P/k)==v for k,v in before.items()),'No saved data changed by capture')
 except Exception:error=(error or'')+traceback.format_exc()
 (OUT/'capture.json').write_text(json.dumps(dict(success=error is None,error=error,rows=S['rows'],diagnostic=S.get('diagnostic')),ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 if S.get('w'):unreal.GameplayStatics.set_game_paused(S['w'],False)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>240:raise RuntimeError('GPU timeout '+S['phase'])
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  if S['phase']=='startup':
   p=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARPlayerCharacter)[0];S.update(p=p,w=w);p.set_actor_tick_enabled(True);p.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE);p.set_aim_world_location(p.get_actor_location()+unreal.Vector(1000,0,0))
   pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);a.need(rt is not None,str(status));S['rt']=rt
   m=unreal.ARStatModifierSpec();m.set_editor_property('stat_type',unreal.ARStatType.RANGE);m.set_editor_property('value',100-p.get_stats_component().get_final_stat(unreal.ARStatType.RANGE));m.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,m)
   cam=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.SceneCapture2D)[0];cam.set_actor_location(p.get_actor_location()+unreal.Vector(0,0,1500),False,True);c=cam.get_component_by_class(unreal.SceneCaptureComponent2D);target=unreal.RenderingLibrary.create_render_target2d(w,512,512,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.05,.07,.09,1),False,False)
   for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=800,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=False,capture_on_movement=False,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():c.set_editor_property(k,v)
   flags=[]
   for name in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
    flag=unreal.EngineShowFlagsSetting();flag.set_editor_property('show_flag_name',name);flag.set_editor_property('enabled',False);flags.append(flag)
   c.set_editor_property('show_flag_settings',flags);S.update(capture=c,target=target,phase='warmup',warmup=now())
  elif S['phase']=='warmup':
   if now()-S['warmup']>=1:next_case()
  elif S['phase']=='between':
   if now()>=S['next_at']:next_case()
  elif S['phase']=='wait':
   active=winds();name,rate,_,_=CASES[S['i']];held=[o for o in active if (prop(o,'ApprovedThrust')and .4<prop(o,'ApprovedBase')<.65)if name=='1SCharge'] if name=='1SCharge'else[o for o in active if prop(o,'WindStage')==1 and prop(o,'WindFrames')==8];S['diagnostic']=dict(t=now()-S['start'],dead=S['p'].get_health_component().is_dead(),winds=[dict(name=o.get_name(),stage=prop(o,'WindStage'),frame=prop(o,'WindFrame'),age=prop(o,'WindAge'),frames=prop(o,'WindFrames'),player=str(prop(o,'Player')))for o in active],registered=S['rt'].is_registered(),execution=str(prop(S['rt'],'Execution')))
   if not held or(name=='A1S'and len(active)<2):
    if now()-S['start']>2:raise RuntimeError('No held wind '+name)
    return
   row=dict(name=name,speed=rate,t=now()-S['start'],winds=[])
   for o in active:
    c=prop(o,'ApprovedCharge'if name=='1SCharge'and prop(o,'ApprovedThrust')else'ApprovedCoreFront'if prop(o,'ApprovedThrust')else'ThrustWind'if prop(o,'WindSpriteMode')else'Trail');src=prop(o,'WindSourceComponent');row['winds'].append(dict(actor=o.get_name(),frame=prop(o,'WindFrame'),stage=prop(o,'WindStage'),material=c.get_material(0).get_path_name(),location=str(c.get_world_location()),scale=str(c.get_editor_property('relative_scale3d')),actorScale=str(o.get_actor_scale3d()),actorRotation=str(o.get_actor_rotation()),visible=c.is_visible(),color=str(c.get_editor_property('sprite_color')),sourceScale=str(src.get_editor_property('relative_scale3d')),sourceRotation=str(src.get_editor_property('relative_rotation'))))
   S['rows'].append(row);S['capture'].clear_show_only_components()
   for actor in [S['p'],prop(S['rt'],'Visual'),*active]:S['capture'].show_only_actor_components(actor)
   unreal.GameplayStatics.set_game_paused(w,True);S['capture'].capture_scene();S.update(phase='export',renders=0)
  elif S['phase']=='export':
   S['capture'].capture_scene();S['renders']+=1
   if S['renders']<5:return
   row=S['rows'][-1];name=str(S['i']).zfill(2)+'_'+row['name']+'_'+str(row['speed'])+'.png';unreal.RenderingLibrary.export_render_target(w,S['target'],str(OUT),name);row['capture']=name;unreal.GameplayStatics.set_game_paused(w,False);S.update(phase='between',next_at=now()+1.5)
 except Exception:finish(traceback.format_exc())
try:
 for role in ['Visual','Attack']:a.compile_bp(a.bp(role))
 for n in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),n,True)
 a.compile_bp(a.bp('Runtime'));unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);CLS=unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C');actors.spawn_actor_from_class(CLS,unreal.Vector(0,0,100));actors.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,1600),unreal.Rotator(pitch=-90,yaw=0));callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
