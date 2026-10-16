"""Disposable PIE observations and heat regression. No assets/maps saved."""
import sys,json,time,traceback,hashlib,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'));import bp_authoring as a
OUT=P/'Saved/ExcaliburVfxFollowup_20261016';OUT.mkdir(parents=True,exist_ok=True);MODE='post' if (OUT/'patch.json').exists() else 'pre'
files=[p for base in ['Source','Config','Content'] for p in (P/base).rglob('*') if p.is_file()]+[P/'VERSION']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();before={str(p):sha(p) for p in files}
S={'phase':'startup','wall':time.monotonic(),'checks':0,'inputs':[],'timeline':[],'fields':{},'heat_matrix':[]};unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def check(ok,label):
 if not ok:raise RuntimeError(label)
 S['checks']+=1
def prop(o,n):return o.get_editor_property(n)
def put(o,n,v):o.call_method('VfxDiagSet'+n,(v,))
def valid(o):return bool(o) and unreal.SystemLibrary.is_valid(o)
def now(group=unreal.ARTimeGroup.PLAYER):return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],group)
def press(label,key,combo=None):
 rt=S['rt']
 if combo is not None:put(rt,'Combo',combo);put(rt,'ComboDeadline',now()+10)
 put(rt,'Charges',3)
 for skill in ['BasicAttack','KnightSwordsmanship','TorchLight']:rt.set_item_skill_cooldown(skill,0)
 tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+key+'")');status,_=S['p'].get_loadout_component().handle_skill_input(tag)
 S['inputs'].append({'label':label,'result':str(status.result)});check(status.result==unreal.ARRequestResult.SUCCESS,'Input '+label);S.update(phase=label,start=now())
def finish(ok):
 try:check(all(sha(Path(p))==h for p,h in before.items()),'No saved file changes')
 except Exception:S['error']=traceback.format_exc();ok=False
 report={k:v for k,v in S.items() if k in ['checks','inputs','timeline','fields','heat_matrix','error','damage','white_line_reproduced','field_start','torch_samples']};report.update(success=ok,mode=MODE,protected_files=len(before),method='Native NullRHI PIE state/real input, no GPU capture or asset save')
 (OUT/('runtime_'+MODE+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');unreal.log('EXCALIBUR_VFX_RUNTIME_'+('OK' if ok else 'FAILED'));unreal.unregister_slate_post_tick_callback(callback);unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def heat_matrix(v):
 fx=prop(S['rt'],'Effects');old=(prop(v,'MotionKind'),prop(v,'MotionTime'),prop(fx,'SwordHeat'))
 for buff in [False,True]:
  put(fx,'SwordHeat',buff)
  for kind in [0,3,14,21]:
   for t in [0,.25,.6,1,1.5,2.25,3]:
    put(v,'MotionKind',kind);put(v,'MotionTime',t);v.call_method('UpdateRunes');value=prop(v,'Heat')
    expected=(min(1,t/3) if MODE=='post' and kind==21 else max(float(buff),min(1,t) if kind in [14,21] else 0))
    check(abs(value-expected)<.002,'Heat contract '+str((kind,t,buff,value,expected)));S['heat_matrix'].append({'kind':kind,'t':t,'buff':buff,'heat':value})
 put(v,'MotionKind',old[0]);put(v,'MotionTime',old[1]);put(fx,'SwordHeat',old[2]);v.call_method('UpdateRunes')
def tick(dt):
 try:
  if time.monotonic()-S['wall']>110:raise RuntimeError('Timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   players=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter);enemies=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy)
   if not players or not enemies:return
   p,e=players[0],enemies[0];S.update(p=p,e=e)
   for actor in [p,e]:actor.set_actor_tick_enabled(False);actor.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
   for actor,stat,value in [(p,unreal.ARStatType.ATTACK_SPEED,100-p.get_stats_component().get_final_stat(unreal.ARStatType.ATTACK_SPEED)),(p,unreal.ARStatType.ATTACK_POWER,20),(p,unreal.ARStatType.SPELL_POWER,30),(p,unreal.ARStatType.RANGE,100),(e,unreal.ARStatType.MAX_HEALTH,10000)]:
    mod=unreal.ARStatModifierSpec();mod.set_editor_property('stat_type',stat);mod.set_editor_property('value',value);mod.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(actor,mod)
   unreal.ARResourceBlueprintLibrary.restore_health(e,20000,unreal.ARSourceInfo());p.set_aim_world_location(p.get_actor_location()+unreal.Vector(1000,0,0));e.set_actor_location(p.get_actor_location()+unreal.Vector(3000,0,0),False,False)
   pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);check(valid(rt),'Acquire');S['rt']=rt;prop(rt,'Effects').call_method('VfxDiagBind');press('third','MouseLeft',2);return
  rt=S['rt'];v=prop(rt,'Visual');ex=prop(rt,'Execution')
  if not valid(v):return
  kind=prop(v,'MotionKind');phase=S['phase'];t=now()-S['start'];trail=prop(v,'Trail')
  if phase=='third' and valid(ex) and prop(ex,'Kind')==3 and prop(ex,'Phase')>=1 and now()-prop(ex,'StartTime')>=1.08:
   S['pre_cancel']={'visible':trail.is_visible(),'flipbook':str(trail.get_flipbook()),'position':trail.get_playback_position()};press('AAA','MouseRight');S['aaa_start']=now();S['aaa_world']=now(unreal.ARTimeGroup.WORLD);S['e'].set_actor_location(S['p'].get_actor_location()+unreal.Vector(80,0,0),False,False);return
  if phase=='AAA':
   row={'t':t,'kind':kind,'trail_visible':trail.is_visible(),'trail':str(trail.get_flipbook()),'trail_position':trail.get_playback_position(),'thrust_wind_visible':prop(v,'ThrustWind').is_visible(),'heat':prop(v,'Heat'),'hp':S['e'].get_health_component().get_current_health()}
   if t<.58 and kind==14 and trail.is_visible() and 'basic_thrust' in row['trail']:S['white_line_reproduced']=True
   fields=unreal.GameplayStatics.get_all_actors_of_class(world,a.cls('GroundField'))
   for field in fields:
    name=field.get_name();part=prop(field,'FieldVisual');age=now(unreal.ARTimeGroup.WORLD)-prop(field,'StartTime')
    if name not in S['fields']:S['fields'][name]={'first_seen':t,'first_age':age};S.setdefault('field_start',prop(field,'StartTime'))
    row.setdefault('fields',[]).append({'name':name,'age':age,'phase':prop(field,'Phase'),'visible':part.is_visible(),'position':part.get_playback_position(),'flipbook':str(part.get_flipbook())})
   for actor in unreal.GameplayStatics.get_all_actors_of_class(world,v.get_class()):
    if prop(actor,'EffectOnly') and prop(actor,'EffectKind') in [1,2]:row.setdefault('hit_effects',[]).append({'kind':prop(actor,'EffectKind'),'age':now(unreal.ARTimeGroup.WORLD if prop(actor,'EffectWorldClock') else unreal.ARTimeGroup.PLAYER)-prop(actor,'EffectStart')})
   S['timeline'].append(row)
   if t>5.1:
    effects=prop(rt,'Effects');names=list(prop(effects,'VfxDiagSources'));times=list(prop(effects,'VfxDiagTimes'));S['damage']=[{'source':str(n),'t':tm-S['aaa_world']} for n,tm in zip(names,times)];check(len(S['fields'])>0,'Field spawned');check(any(r['source']=='Excalibur.Ground' for r in S['damage']),'Real field damage');check(S.get('white_line_reproduced',False),'Observe old thrust residual');S['e'].set_actor_location(S['p'].get_actor_location()+unreal.Vector(3000,0,0),False,False);press('torch','Shift');return
  if phase=='torch' and kind==21 and valid(ex):
   if not S.get('matrix_done'):heat_matrix(v);S['matrix_done']=True
   elapsed=now()-prop(ex,'StartTime');S.setdefault('torch_samples',[]).append({'t':elapsed,'heat':prop(v,'Heat')})
   if MODE=='post':check(abs(prop(v,'Heat')-min(1,prop(v,'MotionTime')/3))<.035,'Actual torch ramp')
  if phase=='torch' and t>3.6:check(S.get('matrix_done'), 'Heat matrix ran');finish(True)
 except Exception:S['error']=traceback.format_exc();unreal.log_error(S['error']);finish(False)
try:
 for role,fields in [('Visual',{'MotionKind':'int','MotionTime':'real'}),('Runtime',{'Combo':'int','ComboDeadline':'real','Charges':'int'}),('OwnerEffects',{'SwordHeat':'bool'})]:
  asset=a.bp(role)
  for name,kind in fields.items():a.declare(asset,'VfxDiagSet'+name,{'Value':kind})
  a.compile_bp(asset)
  for name in fields:g=a.Graph(asset,'VfxDiagSet'+name);g.set(name,g.input('Value'))
  a.compile_bp(asset)
 asset=a.bp('OwnerEffects');a.variable(asset,'VfxDiagSources','array:name');a.variable(asset,'VfxDiagTimes','array:real');a.declare(asset,'VfxDiagDamage',{'Subject':'Actor','Result':'ARCombatDamageResult'});a.declare(asset,'VfxDiagBind');a.compile_bp(asset)
 g=a.Graph(asset,'VfxDiagDamage');r=g.split('ARCombatDamageResult',g.input('Result'));ctx=g.split('ARDamageHitContext',r('HitContext'));src=g.split('ARSourceInfo',ctx('SourceSnapshot'));g.branch(g.same(ctx('Attacker'),g.owner()));g.array_add(g.get('VfxDiagSources'),src('SourceId'));g.array_add(g.get('VfxDiagTimes'),g.now('World'))
 g=a.Graph(asset,'VfxDiagBind');a.subscribe(g,'OnDamageReceived','VfxDiagDamage');a.compile_bp(asset)
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 floor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-100));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(100,100,1));floor.static_mesh_component.set_collision_profile_name('BlockAll')
 actors.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Tests/Player/BP_test_Player.BP_test_Player_C'),unreal.Vector(0,0,100));actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(3000,0,100))
 callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:
 (OUT/('setup_error_'+MODE+'.txt')).write_text(traceback.format_exc(),encoding='utf8');unreal.log_error(traceback.format_exc());unreal.SystemLibrary.quit_editor()
