"""Disposable real PIE: normal controls plus native Excalibur presentation requests.

No game assets, maps, defaults or gameplay rules are saved by this test.
Input is injected at Enhanced Input Action/native skill routing level, not OS keys.
"""
import json, math, time, traceback
from pathlib import Path
import unreal

P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/PlayerWeaponFacing_20261028'
B=unreal.BlueprintEditorLibrary
ROOT='/Game/Game/Objects/Characters/Player'
EX='/Game/Game/Objects/Items/Weapons/Excalibur'
CLS=B.generated_class(unreal.load_asset(ROOT+'/BP_Player_Pixel'))
GM=B.generated_class(unreal.load_asset('/Game/Game/Tests/Blueprints/BP_TestPlayer'))
MOVE=unreal.load_asset('/Game/Game/Tests/Player/Basic_Input/IA_Move')
ROLL=unreal.load_asset('/Game/Game/Tests/Player/Basic_Input/IA_Roll')
PROFILE=unreal.load_asset(EX+'/DA/DA_ExcaliburBodyAnimation')
DEPTH0333='CheckDepth0333' in unreal.SystemLibrary.get_command_line()
if DEPTH0333:OUT=P/'Saved/LocalPatch_0_3_3_3'
# Permit fixture presets in this process only; no BP/package is saved.
fixture_bp=unreal.load_asset(EX+'/RunTime/BP_Excalibur_W')
for fixture_var in ['Combo','ComboDeadline','Charges']:
    B.set_blueprint_variable_instance_editable(fixture_bp,fixture_var,True)
B.compile_blueprint(fixture_bp)
S={'phase':'startup','wall':time.monotonic(),'checks':[],'samples':[]};callback=None
if DEPTH0333:S.update(depthLayers={},depthFirstSeen={})
unreal.EditorPythonScripting.set_keep_python_script_alive(True)

def check(ok,label,detail=None):
    S['checks'].append(dict(name=label,passed=bool(ok),detail=detail))
    if not ok:raise RuntimeError(label+' '+str(detail))

def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def motion():return str(prop(S['p'],'VisualMotion'))
def vec(v):return [v.x,v.y,v.z]
def near(a,b):return (a-b).length()<.01
def inject(a,v):S['input'].inject_input_vector_for_action(a,v,[],[])

def verify_grip(p,v,d,label):
    rotation=p.get_top_down_camera().get_world_rotation();right=unreal.MathLibrary.get_right_vector(rotation);up=unreal.MathLibrary.get_up_vector(rotation)
    angle=math.degrees(math.atan2(-unreal.MathLibrary.dot_vector_vector(up,d),unreal.MathLibrary.dot_vector_vector(right,d)))
    expected=-157.5<=angle<22.5
    check(bool(prop(v,'IdleGripFront'))==expected,'Actual weapon front/back '+label,[angle,expected,prop(v,'IdleGripFront')])
    check(prop(p,'VisualDirection')==p.call_method('BodyDirectionIndex',(d,)),'Displayed body direction '+label)

def audit_depth0333():
    rules=json.loads((OUT/'patch.json').read_text())['layerRoles'];p=S['p'];origin,normal,up,facing,gap=p.call_method('GetPlayerVisualPlane')
    for role,names in rules.items():
        cls=B.generated_class(unreal.load_asset(EX+'/Actors/BP_Excalibur_'+role))
        for actor in unreal.GameplayStatics.get_all_actors_of_class(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(),cls):
            if prop(actor,'Player')!=p:continue
            first=S['depthFirstSeen'].setdefault(actor.get_path_name(),now())
            if now()-first<.03:continue
            for name,mode in names.items():
                c=prop(actor,name)
                if not c.is_visible():continue
                depth=unreal.MathLibrary.dot_vector_vector(c.get_world_location()-origin,normal);key=role+'.'+name
                S['depthLayers'][key]=S['depthLayers'].get(key,0)+1
                if mode<0:check(depth<-.5 and prop(c,'translucency_sort_priority')<0,'Natural rear VFX '+key,[depth,prop(c,'translucency_sort_priority')])
def refresh():S['p'].call_method('UpdateBodyPresentation')
def tag(name):t=unreal.GameplayTag();t.import_text('(TagName="Input.Skill.'+name+'")');return t
def setphase(name,**args):S.update(phase=name,start=now(),**args)
def request(h,m='Slash',duration=1,profile=PROFILE,source=None):
    return S['p'].call_method('RequestWeaponBodyAnimation',(source or S['rt'],profile,unreal.Name(m),unreal.Vector(0,1,0),duration,h,False))
def stop(h,serial,source=None):return S['p'].call_method('StopWeaponBodyAnimation',(source or S['rt'],h,serial))
def action():
    q=unreal.ARActionRequest();q.set_editor_property('time_group',unreal.ARTimeGroup.PLAYER)
    h,status=S['p'].get_action_component().try_start_action(q)
    check(status.result==unreal.ARRequestResult.SUCCESS,'Fixture native action accepted');return h
def native_input(key):
    p=S['p'];p.set_aim_world_location(p.get_actor_location()+unreal.Vector(0,1000,0))
    status,group=p.get_loadout_component().handle_skill_input(tag(key))
    check(status.result==unreal.ARRequestResult.SUCCESS,'Native skill input '+key,str(status));return group
def finish(error=None):
    if S['phase']=='done':return
    S['phase']='done'
    report=dict(success=error is None,error=error,checks=S['checks'],samples=S['samples'],depthLayers=S.get('depthLayers'),assetsSaved=False,
                scope='Real PlayerStart/possession/Enhanced Input movement and native loadout input; transient fixtures only, no OS-key/GPU verification')
    (OUT/'actions_pie.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    if callback:unreal.unregister_slate_post_tick_callback(callback)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play();unreal.SystemLibrary.quit_editor()

def start_case():
    # Combo stage and charge/cooldown presets are explicit disposable fixtures;
    # execution creation, costs, action handles and requests all use native routing.
    cases=[('MouseLeft',1,['Slash'],1.2),('MouseLeft',2,['ReverseSlash'],1.2),('MouseLeft',3,['Thrust'],1.7),
           ('MouseRight',11,['Thrust'],1.65),('MouseRight',12,['Slash','ReverseSlash'],1.2),
           ('MouseRight',13,['ReverseSlash'],1.2),('MouseRight',14,['Plant','Cast'],1.7),
           ('Shift',21,['Charge','Cast'],1.5),('Shift',21,['Charge','Cast'],3.5),
           ('Q',0,['Cast'],.45),('X',31,['Cast'],.5),('X',32,['Cast'],5.95)]
    key,kind,expected,wait=cases[S['case']];rt=S['rt'];p=S['p']
    for stat in ['mana','stamina']:
        if stat=='mana':unreal.ARResourceBlueprintLibrary.restore_mana(p,10000,unreal.ARSourceInfo())
        else:unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo())
    if key=='MouseLeft':rt.set_item_skill_cooldown('BasicAttack',0);rt.set_editor_property('Combo',kind-1);rt.set_editor_property('ComboDeadline',now()+10)
    if key=='MouseRight':
        rt.set_item_skill_cooldown('KnightSwordsmanship',0);rt.set_editor_property('Charges',3);rt.set_editor_property('Combo',kind-11);rt.set_editor_property('ComboDeadline',now()+10)
    if key=='Shift':rt.set_item_skill_cooldown('TorchLight',0)
    if key=='X'and kind==31:rt.call_method('GrantInheritanceUses',(1,))
    if key=='Q':rt.call_method('GrantHeldSword')
    group=native_input(key);refresh()
    check(motion()==expected[0],'Immediate body pose '+str(S['case']),motion())
    if kind:
        ex=prop(rt,'Execution');check(prop(ex,'Kind')==kind,'Expected weapon execution '+str(kind))
        check(near(prop(p,'RequestDirection'),prop(ex,'Aim')),'Weapon snapshot aim delivered '+str(kind))
        check(prop(p,'RequestSourceWeapon')==rt and prop(p,'RequestProfile')==PROFILE,'Weapon identity/profile delivered '+str(kind))
    setphase('case_wait',case_key=key,case_kind=kind,expected=expected,wait=wait,seen=set([motion()]),group=group,released=False,
             serial=prop(p,'WeaponRequestSerial'),aim=prop(p,'RequestDirection'),cancelled=False)

def tick(dt):
    try:
        if S['phase']=='done':return
        if time.monotonic()-S['wall']>180:raise RuntimeError('Timeout '+S['phase'])
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        phase=S['phase']
        if phase=='startup':
            p=unreal.GameplayStatics.get_player_pawn(world,0)
            if not p:return
            check(p.get_class()==CLS,'PlayerStart automatically spawns new pawn')
            check(p.get_controller()==unreal.GameplayStatics.get_player_controller(world,0),'Normal controller possession')
            systems=[o for o in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem)if not o.get_name().startswith('Default__')]
            check(len(systems)==1,'Enhanced Input local player available')
            S.update(p=p,input=systems[0]);setphase('settle')
        elif phase=='settle':
            if now()-S['start']<.35:return
            pending=S['p'].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(EX+'/DA/DA_Excalibur'));rt,status=S['p'].get_loadout_component().commit_loadout_acquisition(pending.token);check(rt is not None and rt.is_registered(),'Equip Excalibur for facing test');S['earlyrt']=rt;setphase('move',index=0,origin=S['p'].get_actor_location(),run=False)
        elif phase=='move':
            p=S['p'];i=S['index'];angle=i*math.pi/4;raw=unreal.Vector(math.sin(angle),math.cos(angle),0);direction=unreal.Vector(raw.y,raw.x,0)
            inject(MOVE,raw);p.set_aim_direction(direction*-1);S['run']|=motion()=='Run'
            if now()-S['start']<.4:return
            refresh();check((p.get_actor_location()-S['origin']).length()>20,'Actual WASD displacement '+str(i))
            check(S['run']and motion()=='Run','Run animation '+str(i),motion())
            check(near(prop(p,'MovementFacing'),direction),'Body follows movement not opposing mouse '+str(i),vec(prop(p,'MovementFacing')));v=prop(S['earlyrt'],'Visual');v.call_method('ResetIdle');check(near(prop(v,'BodyIdleFacing'),direction),'Weapon follows actual movement '+str(i),vec(prop(v,'BodyIdleFacing')));verify_grip(p,v,direction,'moving '+str(i))
            setphase('stop',facing=direction,di=prop(p,'VisualDirection'))
        elif phase=='stop':
            p=S['p'];p.set_aim_direction(S['facing']*-1)
            if now()-S['start']<.3:return
            refresh();check(motion()=='Idle' and prop(p,'VisualDirection')==p.call_method('BodyDirectionIndex',(p.get_aim_direction(),)),'Idle follows mouse direction '+str(S['index']));v=prop(S['earlyrt'],'Visual');v.call_method('ResetIdle');check(near(prop(v,'BodyIdleFacing'),p.get_aim_direction()),'Weapon follows mouse when stationary '+str(S['index']));verify_grip(p,v,p.get_aim_direction(),'idle '+str(S['index']))
            if S['index']<7:setphase('move',index=S['index']+1,origin=p.get_actor_location(),run=False)
            else:
                # Mapping remains reusable; the live roll supplies native motion progress.
                duration=p.get_calculated_roll_duration();frames=set()
                for n in range(240):frames.add(p.call_method('BodyRollFrame',(duration*(n+.5)/240,duration)))
                check(frames==set(range(12)),'Default short roll maps the complete 12-frame cycle',sorted(frames))
                setphase('roll_press',moving=False)
        elif phase=='roll_press':
            p=S['p'];p.set_aim_world_location(p.get_actor_location()+unreal.Vector(1000,0,0))
            if S['moving']:inject(MOVE,unreal.Vector(1,0,0))
            inject(ROLL,unreal.Vector(1,0,0));setphase('rolling',observed=False,roll_samples=[],origin=p.get_actor_location())
        elif phase=='rolling':
            p=S['p'];active=bool(prop(p,'RollVisualActive'))
            if active:
                if not S['observed']:
                    S.update(observed=True,roll_direction=prop(p,'RollDirection'))
                    expected=unreal.Vector(0,1,0)if S['moving']else p.get_aim_direction()
                    check(near(prop(p,'RollDirection'),expected),'Roll direction uses '+('WASD'if S['moving']else 'existing stationary mouse rule'))
                inject(MOVE,unreal.Vector(-1,0,0));p.set_aim_direction(unreal.Vector(-1,0,0));refresh()
                check(motion()=='Roll','Roll not overwritten by run/aim')
                check(near(prop(p,'RollDirection'),S['roll_direction']),'Roll snapshot direction stays fixed');v=prop(S['earlyrt'],'Visual');v.call_method('ResetIdle');check(near(prop(v,'BodyIdleFacing'),S['roll_direction']),'Weapon shares locked roll direction')
                S['roll_samples'].append(prop(p,'VisualFrame'))
            if now()-S['start']<p.get_calculated_roll_duration()+.08:return
            check(S['observed']and len(S['roll_samples'])>=3,'Roll was observed across actual duration',S['roll_samples'])
            check((p.get_actor_location()-S['origin']).length()>50,'Roll physically travels')
            check(not active and motion()!='Roll','Roll ends normally')
            S['samples'].append(dict(rollMoving=S['moving'],frames=S['roll_samples']))
            setphase('roll_cooldown')
        elif phase=='roll_cooldown':
            if now()-S['start']<.5:return
            if not S['moving']:setphase('roll_press',moving=True)
            else:
                rt=S['earlyrt']
                status='equipped'
                check(rt is not None and rt.is_registered(),'Native Excalibur acquisition/registration')
                S.update(rt=rt,case=0);setphase('case_start')
        elif phase=='case_start':start_case()
        elif phase=='case_wait':
            p=S['p'];elapsed=now()-S['start'];inject(MOVE,unreal.Vector(-1,0,0));p.set_aim_direction(unreal.Vector(-1,0,0))
            if DEPTH0333:audit_depth0333()
            S['seen'].add(motion())
            if prop(p,'RequestActive'):
                check(motion()not in ['Run','Idle'],'Locomotion cannot replace active weapon pose '+str(S['case']))
                check(near(prop(p,'RequestDirection'),S['aim']),'Mouse changes do not rotate attack '+str(S['case']));v=prop(S['rt'],'Visual');v.call_method('RefreshBodyIdleFacing');check(near(prop(v,'BodyIdleFacing'),S['aim']),'Weapon shares locked action direction '+str(S['case']))
            if S['case']==7 and elapsed>.15 and not S['released']:
                p.get_loadout_component().release_skill_input(S['group']);S['released']=True
            if elapsed<S['wait']:return
            check(all(x in S['seen']for x in S['expected']),'All body phases delivered '+str(S['case']),sorted(S['seen']))
            check(not prop(p,'RequestActive'),'Body request finishes without sticking '+str(S['case']))
            S['samples'].append(dict(case=S['case'],key=S['case_key'],kind=S['case_kind'],seen=sorted(S['seen'])))
            S['case']+=1
            if S['case']<12:setphase('case_start')
            else:setphase('tokens')
        elif phase=='tokens':
            p=S['p'];h=action();accepted,first=request(h);check(accepted,'Profile request accepted')
            accepted,second=request(h,'Charge');check(accepted and second>first,'Same action new request has new serial')
            check(not stop(h,first)and prop(p,'RequestActive'),'Old same-action stop cannot cancel new request')
            other=unreal.new_object(unreal.ARLoadoutItemInstance,outer=p)
            check(not stop(h,second,other),'Foreign weapon stop rejected')
            check(not request(h,source=other)[0],'Unregistered/foreign source request rejected')
            check(stop(h,second),'Exact weapon/action/serial stop accepted')
            check(p.get_action_component().is_action_active(h),'Visual stop does not end gameplay action')
            cls=B.generated_class(unreal.load_asset(ROOT+'/Animation/BP_BodyAnimationProfile'))
            custom=unreal.new_object(cls,outer=p);custom.set_editor_property('Frames_Slash',PROFILE.get_editor_property('Frames_Thrust'))
            accepted,serial=request(h,duration=0,profile=custom)
            check(accepted,'Different weapon profile accepted')
            expected=custom.get_editor_property('Frames_Slash')[prop(p,'VisualDirection')]
            check(prop(p,'sprite').get_flipbook()==expected,'Selected weapon profile controls actual flipbook')
            check(abs(prop(p,'RequestDuration')-expected.get_total_duration())<.001,'Duration zero uses profile clip duration')
            check(stop(h,serial),'Custom profile matching stop');p.get_action_component().end_action(h)
            # Short cast survives normal end, never cancellation or roll.
            h=action();accepted,serial=request(h,'Cast',.3);p.get_action_component().end_action(h);refresh()
            check(accepted and prop(p,'RequestActive')and motion()=='Cast','Short cast tail survives immediate normal end')
            check(p.try_start_roll(False),'Native roll during detached tail');refresh()
            check(motion()=='Roll'and not prop(p,'RequestActive'),'Roll replaces and clears old cast tail')
            setphase('cancel_test')
        elif phase=='cancel_test':
            if prop(S['p'],'RollVisualActive'):return
            h=action();request(h,'Cast',.3);S['p'].get_action_component().cancel_action(h,unreal.ARActionCancelReason.MANUAL);refresh()
            check(not prop(S['p'],'RequestActive'),'Cancellation clears short cast immediately')
            h=action();request(h,'Charge');result=unreal.ARCombatBlueprintLibrary.apply_crowd_control(S['p'],unreal.ARCrowdControlType.STUN,.2,False,unreal.ARSourceInfo());refresh()
            check(result[1]and motion()=='Stagger','Stun overrides weapon pose and locomotion')
            check(not prop(S['p'],'RequestActive'),'Stun cancels matching body request')
            setphase('unequip')
        elif phase=='unequip':
            if now()-S['start']<.3:return
            h=action();request(h,'Cast',.3);S['p'].get_action_component().end_action(h)
            loadout=S['p'].get_loadout_component()
            pending=loadout.begin_loadout_acquisition(unreal.load_asset('/Game/Game/Tests/Weapons/Excalibur/DA_ReplacementFixture'))
            replacement,status=loadout.commit_loadout_acquisition(pending.token);refresh()
            check(replacement is not None and not S['rt'].is_registered(),'Native weapon replacement unregisters source',str(status))
            check(not prop(S['p'],'RequestActive'),'Unequip clears detached pose')
            # Old test player has no BPI; real message nodes must be harmless.
            oldcls=unreal.load_class(None,'/Game/Game/Tests/Player/BP_test_Player.BP_test_Player_C')
            old=unreal.GameplayStatics.get_all_actors_of_class(world,oldcls)[0]
            check(old is not None,'Old test pawn fixture available')
            pending=old.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(EX+'/DA/DA_Excalibur'))
            rt,status=old.get_loadout_component().commit_loadout_acquisition(pending.token)
            old.set_aim_world_location(old.get_actor_location()+unreal.Vector(1000,0,0))
            status,group=old.get_loadout_component().handle_skill_input(tag('MouseLeft'))
            check(status.result==unreal.ARRequestResult.SUCCESS,'Original test pawn can still attack without BPI')
            visual=prop(rt,'Visual');visual.call_method('RefreshBodyIdleFacing')
            check(near(prop(visual,'BodyIdleFacing'),old.get_aim_direction()),'Old test pawn keeps original weapon mouse aim')
            enemy=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy)[0]
            req=unreal.ARCombatDamageRequest();req.set_editor_property('attacker',enemy);req.set_editor_property('target',S['p']);req.set_editor_property('base_damage',999999);req.set_editor_property('bApplyEvasion',False);req.set_editor_property('bApplyOnHitEffects',False);req.set_editor_property('bApplyGroggyDamage',False)
            result=unreal.ARCombatBlueprintLibrary.apply_combat_damage(S['p'],req);refresh()
            check(prop(S['p'],'BodyDead')and motion()=='Death','Real enemy damage death overrides all body motions',str(result))
            setphase('death')
        elif phase=='death':
            if now()-S['start']<3.1:return
            check(motion()=='Death'and prop(S['p'],'VisualFrame')==35,'Common death holds final frame')
            finish()
    except Exception:finish(traceback.format_exc())

callback=unreal.register_slate_post_tick_callback(tick)
try:
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    floor=level.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-50));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(1000,1000,1))
    level.spawn_actor_from_class(unreal.PlayerStart,unreal.Vector(0,0,98))
    old_fixture=level.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Tests/Player/BP_test_Player.BP_test_Player_C'),unreal.Vector(5000,0,98))
    old_fixture.set_editor_property('auto_possess_player',unreal.AutoReceiveInput.DISABLED)
    level.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(6000,0,98))
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    unreal.GameplayStatics.get_all_actors_of_class(world,unreal.WorldSettings)[0].set_editor_property('default_game_mode',GM)
    unreal.SystemLibrary.execute_console_command(world,'t.MaxFPS 60')
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()
except Exception:finish(traceback.format_exc())
