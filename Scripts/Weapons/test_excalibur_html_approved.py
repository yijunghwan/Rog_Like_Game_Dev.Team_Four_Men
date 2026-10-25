"""Native AAA1S damage vs red hit-VFX timeline; transient diagnostics, no saves."""
import hashlib,json,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/ExcaliburHitPresentation_20261021';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
MODE='post'if(OUT/'patch.json').exists()else'pre'
SPREAD='-AAASpreadRegression'in unreal.SystemLibrary.get_command_line()
PREVIEW='-AAABurnPreview'in unreal.SystemLibrary.get_command_line()
BURN='-AAABurnRegression'in unreal.SystemLibrary.get_command_line()or PREVIEW
CANCEL='-AAACancelPlant'in unreal.SystemLibrary.get_command_line()
EARTH='-AAAEarthRegression'in unreal.SystemLibrary.get_command_line()
SUBTLE='-AAASubtleRegression'in unreal.SystemLibrary.get_command_line()
EARTH=EARTH or SUBTLE
FAR='-AAAFarTarget'in unreal.SystemLibrary.get_command_line()
LATE='-AAALateEntry'in unreal.SystemLibrary.get_command_line()
DOUBLE_RANGE='-AAADoubleRange'in unreal.SystemLibrary.get_command_line()
if SPREAD:
 OUT=P/'Saved/AAA1SSpreadFix_20261021/HitRegression';OUT.mkdir(parents=True,exist_ok=True);a.OUT=OUT
if BURN:
 OUT=P/'Saved/AAA1SBurnTiming_20261021'/(('Memory'if PREVIEW else'')+('Cancelled'if CANCEL else'Normal'));OUT.mkdir(parents=True,exist_ok=True);a.OUT=OUT
if EARTH:
 OUT=P/('Saved/AAA1SEmbersRefine_20261021'if SUBTLE else'Saved/AAA1SEarthRework_20261021')/('Cancelled'if CANCEL else('LateEntryExit'if LATE else('DoubleRange'if DOUBLE_RANGE else('OuterRing'if FAR else'Normal'))));OUT.mkdir(parents=True,exist_ok=True);a.OUT=OUT
OUT=P/'Saved/Excalibur_HTMLApply_20261023'/('Cancelled'if CANCEL else('LateEntryExit'if LATE else('DoubleRange'if DOUBLE_RANGE else'Normal')));OUT.mkdir(parents=True,exist_ok=True);a.OUT=OUT
GPU='-HitVfxGPU'in unreal.SystemLibrary.get_command_line()
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
S={'phase':'startup','wall':time.monotonic(),'checks':[],'samples':[],'input':[],'htmlSamples':[]};callback=None
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def check(ok,name,detail=None):
 S['checks'].append(dict(name=name,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def finish(error=None):
 try:check(all((P/k).exists()and sha(P/k)==v for k,v in before.items()),'No saved game/Source/Config changes')
 except Exception:error=(error or'')+traceback.format_exc()
 report={k:S[k]for k in ['checks','samples','input','htmlSamples']};report.update(success=error is None,error=error,mode=MODE,memoryPreview=PREVIEW,damage=S.get('damage'),effects=S.get('effects'),protectedFiles=len(before),assetsSaved=False,capture=S.get('capture_file'),scope='Actual native AAA1S input and damage/EmitEffect callbacks in unsaved native-player simulation; optional isolated D3D12 hit capture, not user map/OS keys')
 (OUT/('aaa_'+MODE+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>100:raise RuntimeError('Timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter)[0];e=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy)[0];S.update(p=p,e=e)
   for actor in[p,e]:actor.set_actor_tick_enabled(False);actor.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
   for actor,stat,value in[(p,unreal.ARStatType.ATTACK_SPEED,100),(p,unreal.ARStatType.ATTACK_POWER,20),(p,unreal.ARStatType.SPELL_POWER,30),(p,unreal.ARStatType.RANGE,200 if DOUBLE_RANGE else 100),(e,unreal.ARStatType.MAX_HEALTH,100000)]:
    spec=unreal.ARStatModifierSpec();spec.set_editor_property('stat_type',stat);spec.set_editor_property('value',value-actor.get_stats_component().get_final_stat(stat));spec.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(actor,spec)
   unreal.ARResourceBlueprintLibrary.restore_health(e,100000,unreal.ARSourceInfo());e.set_actor_location(p.get_actor_location()+unreal.Vector(500 if LATE else((400 if DOUBLE_RANGE else 200)if FAR else 80),0,0),False,True);p.set_aim_world_location(e.get_actor_location())
   pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);S.update(rt=rt,fx=prop(rt,'Effects'));check(rt is not None,'Excalibur acquired')
   S['fx'].call_method('HitPresentationAuditBind')
   if GPU:
    camera=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SceneCapture2D)[0];c=camera.get_component_by_class(unreal.SceneCaptureComponent2D)
    target=unreal.RenderingLibrary.create_render_target2d(world,512,512,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.03,.03,.03,1),False,False)
    for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=300,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=True,capture_on_movement=False,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():c.set_editor_property(k,v)
    flags=[]
    for name in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
     flag=unreal.EngineShowFlagsSetting();flag.set_editor_property('show_flag_name',name);flag.set_editor_property('enabled',False);flags.append(flag)
    c.set_editor_property('show_flag_settings',flags);S.update(camera=camera,capture=c,target=target)
   rt.set_editor_property('Combo',3);rt.set_editor_property('ComboDeadline',now()+10);rt.set_editor_property('Charges',3)
   tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.MouseRight")');status,_=p.get_loadout_component().handle_skill_input(tag);S['input'].append(str(status));check(status.result==unreal.ARRequestResult.SUCCESS,'Native AAA1S accepted')
   ex=prop(rt,'Execution');check(prop(ex,'Kind')==14,'AAA1S actual execution');S.update(phase='aaa',start=now())
   if EARTH:check(abs(prop(ex,'Radius')-(250 if DOUBLE_RANGE else 125))<.001,'Physical plant uses half radius with range scaling')
  elif S['phase']=='aaa':
   t=now()-S['start']
   if (BURN or EARTH)and CANCEL and t>=1 and not S.get('cancelled'):
    prop(S['rt'],'Execution').call_method('CancelExecution');S['cancelled']=t
   if EARTH and LATE:
    if t>=2 and not S.get('entered'):
     S['e'].set_actor_location(S['p'].get_actor_location()+unreal.Vector(200,0,0),False,True);S['entered']=t
    if t>=2.7 and not S.get('left'):
     S['e'].set_actor_location(S['p'].get_actor_location()+unreal.Vector(500,0,0),False,True);S['left']=t
   visual=prop(S['rt'],'Visual')
   if visual:
    S['htmlSamples'].append(dict(t=t,charge=prop(visual,'HTMLCharge').is_visible(),wind=prop(visual,'HTMLWind').is_visible(),cracks=prop(visual,'HTMLCracks').is_visible(),fields=[dict(frame=prop(x,'FieldVisual').get_playback_position_in_frames(),clip=prop(x,'FieldVisual').get_flipbook().get_name())for x in unreal.GameplayStatics.get_all_actors_of_class(world,a.cls('GroundField'))]))
   for actor in unreal.GameplayStatics.get_all_actors_of_class(world,a.cls('Visual')):
    if prop(actor,'EffectOnly')and prop(actor,'EffectKind')in[1,2,15,16]:
     trail=prop(actor,'Trail');S['samples'].append(dict(t=t,actor=actor.get_name(),kind=prop(actor,'EffectKind'),visible=trail.is_visible(),frame=trail.get_playback_position_in_frames(),flipbook=trail.get_flipbook().get_name()if trail.get_flipbook()else None))
     if GPU and not S.get('capture_at')and prop(actor,'EffectKind')==2 and 1.49<t<2.3 and trail.get_playback_position_in_frames()>0:
      S['camera'].set_actor_location(actor.get_actor_location()+unreal.Vector(0,0,1000),False,True);S['capture'].show_only_actor_components(actor,False);S['capture'].capture_scene();S['capture_at']=t+.06
   if GPU and S.get('capture_at')and not S.get('capture_file')and t>S['capture_at']:
    unreal.RenderingLibrary.export_render_target(world,S['target'],str(OUT),'aaa_burst_fire_hit.png');S['capture_file']='aaa_burst_fire_hit.png'
   if t<(7 if EARTH else 5.2):return
   fx=S['fx'];sources=list(prop(fx,'HitAuditSources'));times=list(prop(fx,'HitAuditTimes'));attrs=list(prop(fx,'HitAuditAttributes'));values=list(prop(fx,'HitAuditDamages'))
   S['damage']=[dict(source=str(src),t=tm-S['start'],attribute=attr,damage=val)for src,tm,attr,val in zip(sources,times,attrs,values)]
   kinds=list(prop(fx,'HitAuditKinds'));times=list(prop(fx,'HitAuditEmitTimes'))
   S['effects']=[dict(kind=k,t=tm-S['start'])for k,tm in zip(kinds,times)]
   primary=[r for r in S['damage']if r['source']=='Excalibur.Main'and r['attribute']==0];burst=[r for r in S['damage']if r['source']=='Excalibur.Main'and r['attribute']==2];ground=[r for r in S['damage']if r['source']=='Excalibur.Ground']
   if EARTH:
    burn=[r for r in S['damage']if r['source']=='Excalibur.Burn']
    check(len(primary)==int(not FAR and not LATE),'Only inner half-radius target takes physical plant',primary)
    check(not ground,'Field emits no direct damage events')
    check(not any(r['attribute']==1 and r['t']<1.49 for r in S['damage']),'No fire damage before detonation')
    if CANCEL:
     check(len(S['damage'])==1 and not burn and not burst,'Cancelled plant leaves physical hit only')
     check(not any(r['kind']in[1,2,15]for r in S['effects']),'Cancelled plant emits no fire/burst')
     check(not any(r['kind']==16 and r['t']>1.1 for r in S['samples']),'Ground preheat clears on cancellation')
    else:
     check(len(burst)==int(not LATE),'Full radius burst remains independent of plant',burst)
     check(burn and all(r['attribute']==1 and r['damage']==7 for r in burn),'Only original SP0.25 fire DOT damage',burn[:2])
     check(all(b['t']-a['t']>.20 for a,b in zip(burn,burn[1:])),'Nonstacking burn never deals overlapping ticks')
     if LATE:
      check(abs(burn[0]['t']-2.75)<.08,'Field applies burn to a new entrant without direct hit',burn[0])
      check(len(burn)==8 and 4.4<burn[-1]['t']<4.65,'Leaving field keeps one burn and prevents further refresh',burn[-1])
     else:
      check(abs(burn[0]['t']-1.75)<.08,'First burn tick occurs after eruption')
      check(16<=len(burn)<=20 and 6.3<burn[-1]['t']<6.7,'Field refreshes same burn through two seconds after last pulse',dict(count=len(burn),last=burn[-1]))
     check(sum(r['kind']==15 for r in S['effects'])==1,'One eruption at detonation')
     check(any(r['charge']and r['cracks']and .65<r['t']<1.49 for r in S['htmlSamples']),'Approved charge and connected cracks visible before eruption')
     check(any(r['fields']and r['fields'][0]['clip']=='FB_HTML_field'and 1.5<r['t']<1.95 for r in S['htmlSamples']),'Approved circular field and initial flare visible')
    check(any(r['wind']and .6<r['t']<.95 for r in S['htmlSamples']),'Approved plant wind visible')
    check(all(not r['wind']and not r['charge']and not r['cracks']for r in S['htmlSamples']if r['t']>1.6),'Action-bound layers cleanly end without overriding persistent field')
    check(all(not r['fields']for r in S['htmlSamples']if r['t']>4.7),'Independent field expires after World3s')
    finish();return
   check(len(primary)==1 and .59<primary[0]['t']<.75,'Primary physical plant remains at 0.6 seconds',primary)
   if BURN and CANCEL:
    check(bool(S.get('cancelled')),'Cancelled after plant before detonation',S.get('cancelled'))
    check(not burst and not ground,'Cancelled before burst has no detonation or field damage')
    check(len(S['damage'])==1,'Cancelled plant has physical damage only',S['damage'])
    check(not any(r['kind']in[1,2,15]for r in S['effects']),'Cancelled plant has no burn/fire-hit/wave effects',S['effects'])
    finish();return
   check(len(burst)==1 and 1.49<burst[0]['t']<1.7,'Magic burst remains at 1.5 seconds',burst)
   check(len(ground)==3,'Three ground damage pulses preserved',ground)
   red=[r for r in S['effects']if r['kind']==2]
   if MODE=='post':
    check(not any(r['t']<1.49 for r in red),'No red hit VFX during prepare/plant')
    check(sum(abs(r['t']-burst[0]['t'])<.001 for r in red)==1,'Exactly one red VFX at actual burst hit')
    check(all(sum(abs(r['t']-hit['t'])<.001 for r in red)==1 for hit in ground),'Each existing ground hit keeps one red VFX')
    check(any(r['kind']==2 and r['visible']and r['frame']>0 and r['t']<2.3 for r in S['samples']),'New burst fire-hit actor visible and animates before first DOT pulse')
   if SPREAD or BURN:
    wave=[r for r in S['effects']if r['kind']==15]
    check(len(wave)==1 and 1.49<wave[0]['t']<1.7,'Exactly one independent expansion at detonation',wave)
    samples=[r for r in S['samples']if r['kind']==15]
    check(any(r['visible']and r['frame']>=4 for r in samples),'Expansion visibly reaches outer frames',samples[-3:])
    check(all(1.49<r['t']<2.1 and r['flipbook']=='FB_AAA1SBurst'for r in samples),'Expansion limited to approved one-shot interval')
    baseline=json.loads((P/'Saved/ExcaliburHitPresentation_20261021/aaa_post.json').read_text(encoding='utf-8'))
    key=lambda rows:[(r['source'],r['attribute'],r['damage'])for r in rows]
    if BURN:
     nonburn=lambda rows:[r for r in rows if r['source']!='Excalibur.Burn']
     check(key(nonburn(S['damage']))==key(nonburn(baseline['damage'])),'Physical/burst/field damage values and order unchanged')
     burn=[r for r in S['damage']if r['source']=='Excalibur.Burn']
     check(len(burn)==8 and all(r['attribute']==1 and r['damage']==7 for r in burn),'Same eight fire DOT ticks and coefficients preserved',burn)
     check(abs(burn[0]['t']-burst[0]['t']-.25)<.05,'First burn tick begins 0.25 seconds after detonation',burn[0])
     check(not any(r['attribute']==1 and r['t']<burst[0]['t']for r in S['damage']),'No fire damage before detonation')
     check(not any(r['kind']in[1,2,15]and r['t']<burst[0]['t']-.001 for r in S['effects']),'No burn/fire-hit/expansion before detonation')
    else:check(key(S['damage'])==key(baseline['damage']),'Damage source/attribute/value/order identical to previous saved fix')
   finish()
 except Exception:finish(traceback.format_exc())
try:
 if PREVIEW:
  bp=a.bp('Attack')
  for graph,node_name,value in [('InitializeExecution','K2Node_VariableSet_201','false'),('StartSecondHit','K2Node_VariableSet_11','true')]:
   node=next(n for n in a.G.get_graph_editor_by_name(bp,graph).list_all_nodes()if n.get_name()==node_name)
   a.need(node.find_input_pin('Burn').set_pin_value(value),'Memory burn timing '+graph)
  a.compile_bp(bp)
 rt=a.bp('Runtime')
 for name in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(rt,name,True)
 a.compile_bp(rt)
 fx=a.bp('OwnerEffects')
 for name,typ in [('HitAuditSources','array:name'),('HitAuditTimes','array:real'),('HitAuditAttributes','array:int'),('HitAuditDamages','array:real'),('HitAuditKinds','array:int'),('HitAuditEmitTimes','array:real')]:a.variable(fx,name,typ)
 a.declare(fx,'HitPresentationAuditDamage',{'Subject':'Actor','Result':'ARCombatDamageResult'});a.declare(fx,'HitPresentationAuditBind');a.declare(fx,'HitPresentationAuditEmit',{'Kind':'int'});a.compile_bp(fx)
 g=a.Graph(fx,'HitPresentationAuditDamage');r=g.split('ARCombatDamageResult',g.input('Result'));ctx=g.split('ARDamageHitContext',r('HitContext'));src=g.split('ARSourceInfo',ctx('SourceSnapshot'));g.branch(g.same(ctx('Attacker'),g.owner()));g.branch(g.math('EqualEqual_ByteByte',A=r('Outcome'),B=2))
 g.array_add(g.get('HitAuditSources'),src('SourceId'));g.array_add(g.get('HitAuditTimes'),g.now());g.array_add(g.get('HitAuditAttributes'),g.math('Conv_ByteToInt',InByte=ctx('Attribute')));g.array_add(g.get('HitAuditDamages'),r('FinalDamage'))
 g=a.Graph(fx,'HitPresentationAuditBind');a.subscribe(g,'OnDamageReceived','HitPresentationAuditDamage')
 g=a.Graph(fx,'HitPresentationAuditEmit');g.array_add(g.get('HitAuditKinds'),g.input('Kind'));g.array_add(g.get('HitAuditEmitTimes'),g.now());a.compile_bp(fx)
 ed=a.G.get_graph_editor_by_name(fx,'EmitEffect');entry=ed.find_graph_entry_pin();old=list(entry.list_connected_pins());entry.break_pin_links();call=ed.add_call_function_node(a.function_path('OwnerEffects','HitPresentationAuditEmit'));fn=next(n for n in ed.list_all_nodes()if n.get_class().get_name()=='K2Node_FunctionEntry')
 a.need(fn.find_output_pin('Kind').try_create_connection(call.find_input_pin('Kind')),'Audit parameter');a.need(entry.try_create_connection(call.find_input_pin('execute')),'Audit entry')
 for p in old:a.need(call.find_output_pin('then').try_create_connection(p),'Original EmitEffect preserved')
 a.compile_bp(fx)
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);actors.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(0,0,100));actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(80,0,100))
 if GPU:actors.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(80,0,1100),unreal.Rotator(pitch=-90,yaw=0))
 callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
