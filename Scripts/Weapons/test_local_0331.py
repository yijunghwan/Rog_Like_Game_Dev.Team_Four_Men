"""Reloaded0.3.3.1 timing/alignment/cleanup tests, no frame-clock instrumentation or saves."""
import json,hashlib,sys,time,traceback,math
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/LocalPatch_0_3_3_1';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;S=dict(phase='startup',wall=time.monotonic(),i=-1,cases=[]);callback=None
CASES=[(name,speed,mode,combo)for name,mode,combo,speeds in [('AAA','MouseLeft',2,[100,200,300]),('1S','MouseRight',0,[100,200,300]),('A','MouseLeft',0,[100,300]),('AA','MouseLeft',1,[100,300]),('A1S','MouseRight',1,[100,300]),('AA1S','MouseRight',2,[100])]for speed in speeds]+[('Overlap',1000,'MouseLeft',0),('Cancel',300,'MouseRight',0),('Drop',300,'MouseRight',0),('Death',300,'MouseRight',0)]
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n,default=None):
 try:return o.get_editor_property(n)
 except Exception:return default
def valid(o):return bool(o and unreal.SystemLibrary.is_valid(o))
def vec(v):return [v.x,v.y,v.z]
def screen_plane_error(delta):
 # Front/back layering intentionally offsets along the camera normal. Compare the visible center in the screen plane.
 normal=unreal.MathLibrary.get_forward_vector(S['p'].get_top_down_camera().get_world_rotation())
 return (delta-normal*unreal.MathLibrary.dot_vector_vector(delta,normal)).length()
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def winds():return [o for o in unreal.GameplayStatics.get_all_actors_of_class(S['w'],a.cls('Visual'))if valid(o)and prop(o,'DetachedWind')]
def next_case():
 S['i']+=1
 if S['i']>=len(CASES):finish();return
 name,speed,mode,combo=CASES[S['i']];p=S['p'];p.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL)
 for o in winds():o.destroy_actor()
 rt=S['rt']
 if not rt.is_registered():
  pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);S['rt']=rt
 rt.call_method('ClearCombo');rt.set_editor_property('Combo',combo);rt.set_editor_property('ComboDeadline',now()+10);rt.set_editor_property('Charges',3);rt.set_item_skill_cooldown('KnightSwordsmanship',0)
 for _ in range(8):
  delta=speed-p.get_stats_component().get_final_stat(unreal.ARStatType.ATTACK_SPEED)
  if abs(delta)<.001:break
  spec=unreal.ARStatModifierSpec();spec.set_editor_property('stat_type',unreal.ARStatType.ATTACK_SPEED);spec.set_editor_property('value',delta);spec.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
 unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo());tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+mode+'")');status,_=p.get_loadout_component().handle_skill_input(tag)
 if status.result!=unreal.ARRequestResult.SUCCESS:raise RuntimeError('Input failed '+name+' '+str(status))
 ex=prop(rt,'Execution');S['ex']=ex;S['source']=prop(rt,'Visual');S['start']=prop(ex,'StartTime');S['rate']=prop(ex,'TimeScale');S['caseEnd']=prop(ex,'EndTime')/S['rate']+.65;S['captured']=set();S['phase']='case';S['triggered']=False;S['last_input']=now()
 if name=='Overlap':S['caseEnd']=1.5
 S['cases'].append(dict(name=name,speed=speed,rate=S['rate'],hitAt=prop(ex,'HitAt'),hitUntil=prop(ex,'HitUntil'),end=prop(ex,'EndTime'),rows=[],captures=[]))
def finish(error=None):
 checks=[]
 def ck(ok,label):
  checks.append(dict(passed=bool(ok),name=label))
  if not ok:raise RuntimeError(label)
 try:
  if not error:
   for c in S['cases']:
    seen={}
    for r in c['rows']:
     for w in r['winds']:
      seen.setdefault(w['actor'],[]).append((r,w))
    ck(bool(seen),'Wind emitted '+c['name']+' '+str(c['speed']))
    if c['name'] in ['AAA','1S']:
     active=[(r,w)for v in seen.values()for r,w in v if w['coreVisible'] and r['base']<=.9]
     ck(bool(active)and max(w['centerError']for r,w in active)<.001,'Actual pixel center alignment '+c['name']+' '+str(c['speed']))
     released=[w for v in seen.values()for r,w in v if r['base']>.9 and w['coreVisible']]
     ck(any(w['alpha']<.99 for w in released),'Residual handoff '+c['name']+' '+str(c['speed']))
     if c['name']=='1S':ck(any(w['wrapAlpha']<.1 for w in released),'Body wrap release '+str(c['speed']))
    if c['name']in ['A','AA']:
     first=min(r['base']for v in seen.values()for r,w in v if w['coreVisible'])
     ck(.169<=first<.27,'Early visual0.17 '+c['name']+' '+str(c['speed']))
     ck(abs(c['hitAt']-.24)<.0001,'Damage timing unchanged '+c['name'])
    for values in seen.values():
     w=values[0][1]
     if w['approved']:continue
     peakAt=w['peak']*w['unit']/w['rate'];hold=.08 if w['firstA1S']else .1;fade=.03 if w['firstA1S']else max(.04,w['unit']/w['rate'])
     ck(abs(w['duration']-(peakAt+hold+(w['frames']-w['peak']-1)*fade))<.0001,'Independent lifetime '+w['actor'])
     ck(all(0<=x['frame']<x['frames']for r,x in values),'Valid frames '+w['actor'])
    if c['name']=='A1S':
     flags={w['firstA1S']for v in seen.values()for r,w in v}
     ck(flags=={True,False},'A1S only first shortened '+str(c['speed']))
     for v in seen.values():
      full=[r['t']for r,w in v if w['stage']==1]
      ck(bool(full)and max(full)-min(full)<(.085 if v[0][1]['firstA1S']else .105),'Observed A1S peak length')
    if c['name']=='Overlap':ck(max(len(r['winds'])for r in c['rows'])>=2,'Multiple independent winds')
    ck(not c['rows'][-1]['winds'],'No stranded actors '+c['name'])
 except Exception:error=(error or'')+traceback.format_exc()
 changed=[k for k,v in before.items()if not(P/k).exists()or sha(P/k)!=v]
 if changed:error=(error or'')+' Saved files unexpectedly changed '+str(changed)
 (OUT/'native.json').write_text(json.dumps(dict(success=error is None,error=error,changedSavedFiles=changed,checks=checks,cases=S['cases']),ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>240:raise RuntimeError('Diagnostic timeout '+S['phase'])
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  if S['phase']=='startup':
   p=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARPlayerCharacter)[0];S.update(w=w,p=p);p.set_actor_tick_enabled(True);p.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE);p.set_aim_world_location(p.get_actor_location()+unreal.Vector(1000,0,0))
   pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token)
   if not rt:raise RuntimeError('Acquire '+str(status))
   S['rt']=rt;spec=unreal.ARStatModifierSpec();spec.set_editor_property('stat_type',unreal.ARStatType.RANGE);spec.set_editor_property('value',100-p.get_stats_component().get_final_stat(unreal.ARStatType.RANGE));spec.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
   camera=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.SceneCapture2D)[0];camera.set_actor_location(p.get_actor_location()+unreal.Vector(0,0,1600),False,True);capture=camera.get_component_by_class(unreal.SceneCaptureComponent2D);target=unreal.RenderingLibrary.create_render_target2d(w,640,640,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.05,.07,.09,1),False,False)
   for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=650,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=False,capture_on_movement=False,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():capture.set_editor_property(k,v)
   flags=[]
   for name in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
    flag=unreal.EngineShowFlagsSetting();flag.set_editor_property('show_flag_name',name);flag.set_editor_property('enabled',False);flags.append(flag)
   capture.set_editor_property('show_flag_settings',flags);S.update(capture=capture,target=target,warm=now(),phase='warmup');return
  if S['phase']=='warmup':
   if now()-S['warm']>=1:next_case()
   return
  row=S['cases'][-1];elapsed=now()-S['start'];base=elapsed*S['rate'];source=S['source'];blade=prop(source,'Blade');hand=blade.get_world_location()if valid(blade)else S['p'].get_actor_location();axis=blade.get_up_vector()*-1 if valid(blade)else unreal.Vector(1,0,0);axis=axis/axis.length();samples=[]
  for o in winds():
   approved=prop(o,'ApprovedThrust');c=prop(o,'ApprovedCoreFront'if approved else'ThrustWind'if prop(o,'WindSpriteMode')else'Trail');location=c.get_world_location();delta=location-hand
   samples.append(dict(actor=o.get_name(),approved=approved,frame=prop(o,'WindFrame'),stage=prop(o,'WindStage'),age=prop(o,'WindAge'),windStart=prop(o,'WindStart'),approvedBase=prop(o,'ApprovedBase'),core=vec(location),axis=vec(c.get_forward_vector()),scale=vec(c.get_world_scale()),coreVisible=c.is_visible(),clip=str(c.get_flipbook())if isinstance(c,unreal.PaperFlipbookComponent)else str(c.get_sprite()),handDelta=vec(delta),perpendicularDelta=vec(delta-axis*unreal.MathLibrary.dot_vector_vector(delta,axis)),firstA1S=prop(o,'WindFirstA1S',False),unit=prop(o,'WindUnit'),rate=prop(o,'WindRate'),peak=prop(o,'WindPeak'),frames=prop(o,'WindFrames'),duration=prop(o,'WindDuration'),alpha=prop(c,'sprite_color').a,wrapAlpha=prop(prop(o,'ApprovedWrapFront'),'sprite_color').a if approved else 1,centerError=screen_plane_error((location-c.get_up_vector()*(.5*c.get_world_scale().x))-(hand+blade.get_forward_vector()*(.5*prop(o,'ApprovedUnitPixel'))))if approved and valid(blade)else 0))
  sample=dict(t=elapsed,base=base,player=vec(S['p'].get_actor_location()),hand=vec(hand),bladeAxis=vec(axis),bladeScale=vec(blade.get_world_scale())if valid(blade)else None,winds=samples,sourceFinished=prop(S['ex'],'Finished'))
  row['rows'].append(sample)
  if row['name']=='AAA'and row['speed']==100:
   targets=[.71,.80,.89,.93,1.02]
   for n,v in enumerate(targets):
    if base>=v and n not in S['captured']:
     S['captured'].add(n);S['capture'].clear_show_only_components()
     for actor in [S['p'],source,*winds()]:S['capture'].show_only_actor_components(actor)
     S['capture'].capture_scene();name='GPU_AAA_'+str(n)+'.png';unreal.RenderingLibrary.export_render_target(w,S['target'],str(OUT),name);row['captures'].append(dict(file=name,row=len(row['rows'])-1));break
  active=winds()
  if row['name']=='Overlap'and elapsed<.7 and now()-S['last_input']>.035:
   tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.MouseLeft")');S['p'].get_loadout_component().handle_skill_input(tag);S['last_input']=now()
  if row['name']in ['Cancel','Drop','Death']and base>=.85 and active and not S['triggered']:
   S['triggered']=True;S['caseEnd']=elapsed+.25
   if row['name']=='Cancel':S['p'].get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL)
   elif row['name']=='Drop':
    pending=S['p'].get_loadout_component().begin_loadout_acquisition(unreal.load_asset('/Game/Game/Tests/Weapons/Excalibur/DA_ReplacementFixture'));S['p'].get_loadout_component().commit_loadout_acquisition(pending.token)
   else:
    enemy=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARBaseEnemy)[0];r=unreal.ARCombatDamageRequest();r.set_editor_property('attacker',enemy);r.set_editor_property('target',S['p']);r.set_editor_property('attribute',unreal.ARDamageAttribute.VOID);r.set_editor_property('base_damage',100000);r.set_editor_property('bIgnoreShield',True);r.set_editor_property('bGuaranteedHit',True);r.set_editor_property('bCanCrit',False);unreal.ARCombatBlueprintLibrary.apply_combat_damage(S['p'],r)
  if elapsed>=S['caseEnd']:next_case()
 except Exception:finish(traceback.format_exc())
try:
 # Test setup only, in-memory editable flags. No pose/frame setters or source graph instrumentation.
 for n in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),n,True)
 a.compile_bp(a.bp('Runtime'));unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);actors.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C'),unreal.Vector(0,0,100));actors.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,1600),unreal.Rotator(pitch=-90,yaw=0));actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(10000,0,100));callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
