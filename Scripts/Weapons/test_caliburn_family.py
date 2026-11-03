"""Real loadout/input/combat/evolution in a transient PIE. Never saves game assets."""
import hashlib,json,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/CaliburnFamily_20261029'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
STAGES=[('SealedCaliburn',1,15,2),('Caliburn',2,30,2),('Excalibur',3,45,3)]
CASES=[('A',0,100),('AA',1,100),('AAA',2,100),('1S',0,100),('A1S',1,100),('AA1S',2,100),('AAA1S',3,100),('AAA',2,200),('1S',0,200)]
S={'phase':'startup','wall':time.monotonic(),'checks':[],'cases':[],'stage_i':-1,'case_i':-1};callback=None
DEBUG_TORCH='-CaliburnTorchDebug' in unreal.SystemLibrary.get_command_line()
DEBUG_HISTORY='-CaliburnTorchHistory' in unreal.SystemLibrary.get_command_line()
DETACHED_ONLY='-CaliburnDetachedOnly' in unreal.SystemLibrary.get_command_line()
if DEBUG_TORCH:S['stage_i']=0
before={str(q.relative_to(P)):hashlib.sha256(q.read_bytes()).hexdigest() for root in ['Content','Source','Config'] for q in (P/root).rglob('*') if q.is_file()}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)

def prop(o,n):return o.get_editor_property(n)
def put(o,n,v):o.set_editor_property(n,v)
def valid(o):return o is not None and unreal.SystemLibrary.is_valid(o)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def phase(name):
    S.update(phase=name,start=now())
    (OUT/'progress.json').write_text(json.dumps(dict(phase=name,stage=S.get('key'),cases=len(S['cases']),checks=len(S['checks'])),indent=2),encoding='utf8')
def check(ok,name,detail=None):
    S['checks'].append(dict(name=name,passed=bool(ok),detail=str(detail)))
    if not ok:raise RuntimeError(name+' '+str(detail))
def definition(key):return unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+key+'/DA/DA_'+key)
def stat(actor,key,value):
    for _ in range(10):
        delta=value-actor.get_stats_component().get_final_stat(key)
        if abs(delta)<.0001:return
        m=unreal.ARStatModifierSpec();put(m,'stat_type',key);put(m,'value',delta);put(m,'duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(actor,m)
def input(key,success=True):
    tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+key+'")');status,group=S['p'].get_loadout_component().handle_skill_input(tag)
    check((status.result==unreal.ARRequestResult.SUCCESS)==success,'Native input '+S.get('key','')+' '+key,status.result);return group
def restore():
    p=S['p'];p.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL)
    for fn in ['restore_health','restore_mana','restore_stamina']:getattr(unreal.ARResourceBlueprintLibrary,fn)(p,1000000,unreal.ARSourceInfo())
    if 'rt' in S:
        S['rt'].call_method('SetLightningStacks',(0,));S['rt'].call_method('ClearCombo');put(S['fx'],'TorchDeadline',0)
    unreal.ARStatsBlueprintLibrary.remove_stat_modifiers_by_source(p,unreal.ARModifierSourceCategory.WEAPON,'Excalibur.Torch.Buff')
    for e in S['enemies']:
        e.get_health_component().clear_shields();unreal.ARResourceBlueprintLibrary.restore_health(e,1000000,unreal.ARSourceInfo());e.set_actor_location(unreal.Vector(6000,0,100),False,True)
    p.set_actor_location(unreal.Vector(0,0,100),False,True);p.set_aim_world_location(unreal.Vector(2000,0,100))
def acquire(key):
    pending=S['p'].get_loadout_component().begin_loadout_acquisition(definition(key));rt,status=S['p'].get_loadout_component().commit_loadout_acquisition(pending.token)
    check(valid(rt) and rt.is_registered(),'Equip '+key,status);S.update(key=key,rt=rt,fx=prop(rt,'Effects'))
    check(prop(S['fx'],'Player')==S['p'],'Owner effects player retained '+key,dict(fx=str(S['fx']),player=str(prop(S['fx'],'Player')),runtime=str(prop(S['fx'],'Runtime')),rtplayer=str(prop(rt,'Player')),fxvalid=valid(S['fx'])))
    check(prop(S['fx'],'Runtime')==rt,'Owner effects handed to new runtime '+key,str(prop(S['fx'],'Runtime')))
def count():return prop(S['rt'],'Lightning')
def counter(source):return unreal.ARStatsBlueprintLibrary.get_stat_modifiers_by_source(S['p'],unreal.ARModifierSourceCategory.WEAPON,source).stack_count
def cleanup_swords():
    for sword in list(prop(S['rt'],'HeldSwords')):
        if valid(sword):sword.call_method('RemoveSword')
    put(S['rt'],'HeldSwords',[])
def next_stage():
    restore();S['stage_i']+=1
    if S['stage_i']==len(STAGES):start_evolution();return
    key,stage,cap,charges=STAGES[S['stage_i']];acquire(key);S.update(stage=stage,cap=cap,maxcharges=charges,case_i=-1)
    check(prop(S['rt'],'Charges')==0,'Initial empty charges '+key)
    check(prop(S['rt'],'MaximumLightning')==cap and prop(S['rt'],'MaximumCharges')==charges,'Stage configuration '+key)
    blade=prop(prop(S['rt'],'Visual'),'Blade').get_sprite();check(blade==prop(S['rt'],'FamilyBlade'),'Equipped stage art '+key,blade.get_path_name())
    skills=[str(x.get_editor_property('skill_id')) for x in definition(key).get_editor_property('skill_definitions')]
    check(('Liberation'in skills)==(stage==3) and ('SwordThrow'in skills)==(stage>=2),'Registered stage skills '+key,skills)
    if stage<3:input('X',False);S['rt'].call_method('GrantInheritanceUses',(9,));check(prop(S['rt'],'InheritanceUses')==0,'No inheritance allowance '+key)
    for _ in range(5):S['rt'].call_method('AdvanceCharge')
    check(prop(S['rt'],'Charges')==charges,'Recharge capacity '+key,prop(S['rt'],'Charges'))
    S['rt'].call_method('SetLightningStacks',(999,));check(count()==cap,'Lightning capacity '+key,count());S['rt'].call_method('SetLightningStacks',(0,))
    base={k:S['p'].get_stats_component().get_final_stat(getattr(unreal.ARStatType,k)) for k in ['ATTACK_SPEED','MOVE_SPEED','DEFENSE_PENETRATION']}
    for n in [14,15,29,30,44,45]:
        S['rt'].call_method('SetLightningStacks',(n,));actual=min(n,cap);pen=40 if actual>=45 else 30 if actual>=30 else 20 if actual>=15 else 0
        check(count()==actual and abs(S['p'].get_stats_component().get_final_stat(unreal.ARStatType.DEFENSE_PENETRATION)-base['DEFENSE_PENETRATION']-pen)<.01,'Penetration '+key+'/'+str(n))
    S['rt'].call_method('SetLightningStacks',(cap,));put(S['rt'],'LightningDeadline',now()-.01);S['rt'].call_method('TickWeapon');check(count()==max(0,cap-15),'Decay15 '+key)
    if DEBUG_TORCH:start_torch()
    elif DEBUG_HISTORY and S['stage']==1:start_torch()
    elif DEBUG_HISTORY and S['stage']==2:start_magic()
    else:next_case()
def next_case():
    S['case_i']+=1
    if S['case_i']==len(CASES):start_magic();return
    restore();cleanup_swords();name,combo,speed=CASES[S['case_i']];stat(S['p'],unreal.ARStatType.ATTACK_SPEED,speed);rt=S['rt']
    put(rt,'Charges',S['maxcharges']);put(rt,'ChargeDeadline',now()+100);put(rt,'Combo',combo);put(rt,'ComboDeadline',now()+100);put(rt,'LightningDeadline',now()+100)
    for key in ['BasicAttack','KnightSwordsmanship']:rt.set_item_skill_cooldown(key,0)
    S['enemies'][0].set_actor_location(unreal.Vector(80,0,100),False,True)
    input('MouseLeft' if name in ['A','AA','AAA'] else 'MouseRight');ex=prop(rt,'Execution');check(valid(ex),'Execution '+S['key']+'/'+name)
    row=dict(stage=S['key'],name=name,speed=speed,**{k:float(prop(ex,k)) for k in ['HitAt','HitUntil','EndTime','TimeScale','Radius','Width','SecondAt']})
    request=prop(ex,'Prototype');row.update(AP=float(prop(request,'AttackPowerCoefficient')),SP=float(prop(request,'SpellPowerCoefficient')));S['cases'].append(row)
    if name in ['AAA','1S']:check(abs(row['HitAt']-.7)<.001 and abs(row['EndTime']-1.2)<.001 and abs(row['TimeScale']-speed/100)<.001,'Current thrust timing '+S['key']+'/'+name+'/'+str(speed),row)
    if name=='AAA1S':check(abs(row['HitAt']-.5)<.001 and abs(row['SecondAt']-1.5)<.001 and abs(row['TimeScale']-1)<.001,'Current plant/burst timing '+S['key'])
    S.update(ex=ex,plant_checked=False);phase('case')
def start_magic():
    restore();cleanup_swords()
    for _ in range(4):S['rt'].call_method('GrantHeldSword')
    held=list(prop(S['rt'],'HeldSwords'));check(len(held)==(4 if S['stage']>=2 else 0),'Stage magic generation '+S['key'],len(held))
    if S['stage']==1:
        input('Q',False);S['rt'].call_method('BeginSwordOrbit');check(prop(S['rt'],'OrbitDeadline')<=now(),'Sealed has no orbit');start_torch();return
    for i,e in enumerate(S['enemies']):e.set_actor_location(unreal.Vector(150+i*180,0,100),False,True)
    S['magic_hp']=[e.get_health_component().get_current_health() for e in S['enemies']]
    held[0].set_actor_location(unreal.Vector(0,0,100),False,True);S['rt'].set_item_skill_cooldown('SwordThrow',0);put(S['rt'],'ThrowDeadline',0);input('Q');phase('magic')
def start_torch():
    restore();cleanup_swords();stat(S['p'],unreal.ARStatType.ATTACK_SPEED,100);S['rt'].set_item_skill_cooldown('TorchLight',0)
    S['enemies'][0].set_actor_location(unreal.Vector(80,0,100),False,True);S['torch_hp']=S['enemies'][0].get_health_component().get_current_health()
    spec=unreal.ARShieldSpec();put(spec,'amount',1000000);S['enemies'][0].get_health_component().apply_shield(spec)
    input('Shift');ex=prop(S['rt'],'Execution');S.update(ex=ex,protection_checked=False)
    check(prop(ex,'StageChargedTorch')==(S['stage']>=2) and prop(ex,'StageAdvancedTorch')==(S['stage']==3),'Charge stage snapshot '+S['key'])
    check(S['p'].get_stagger_component().is_super_armor_active()==(S['stage']==3) and S['p'].get_status_effect_component().is_cc_immunity_active()==(S['stage']==3),'Charge immunity '+S['key'])
    phase('torch')
def start_evolution():
    restore();acquire('SealedCaliburn');S['rt'].call_method('RecordAvalonKill');S['growth']=counter('Excalibur.Avalon.Count');check(S['growth']>0,'Avalon recorded before evolution',S['growth'])
    S['growth_stats']={k:S['p'].get_stats_component().get_final_stat(getattr(unreal.ARStatType,k)) for k in ['ATTACK_POWER','SPELL_POWER','MAX_MANA','MAX_STAMINA','PHYSICAL_DEFENSE','MAGIC_DEFENSE','FIRE_DEFENSE']}
    for key in ['Caliburn','Excalibur']:
        result=S['p'].get_loadout_component().request_weapon_evolution();check(result.status.result==unreal.ARRequestResult.SUCCESS and valid(result.evolved_instance),'Native automatic evolution '+key,result.status)
        S.update(key=key,rt=result.evolved_instance,fx=prop(result.evolved_instance,'Effects'))
        check(result.evolved_instance.get_class()==a.B.generated_class(unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+key+'/RunTime/BP_'+key+'_W')),'Evolution runtime '+key)
        check(counter('Excalibur.Avalon.Count')==S['growth'],'Avalon count preserved '+key)
        for k,v in S['growth_stats'].items():check(abs(S['p'].get_stats_component().get_final_stat(getattr(unreal.ARStatType,k))-v)<.001,'Permanent stat preserved '+key+'/'+k)
        check(prop(S['rt'],'Charges')==0 and count()==0,'Evolution temporary counters reset '+key)
    # Compare all primary attack snapshots against the same current parent, including AS200.
    for name,combo,speed in CASES:
        rows=[r for r in S['cases'] if r['name']==name and r['speed']==speed];ref=next(r for r in rows if r['stage']=='Excalibur')
        for row in rows:check(all(abs(row[k]-ref[k])<.001 for k in ['HitAt','HitUntil','EndTime','TimeScale','Radius','Width','SecondAt','AP','SP']),'Shared action snapshot '+row['stage']+'/'+name+'/'+str(speed))
    restore();S['rt'].call_method('GrantInheritanceUses',(1,));input('X');phase('cast')
def start_detached_full():
    restore();acquire('Caliburn');S['rt'].set_item_skill_cooldown('TorchLight',0)
    S['enemies'][0].set_actor_location(unreal.Vector(80,0,100),False,True);S['detached_hp']=S['enemies'][0].get_health_component().get_current_health()
    spec=unreal.ARShieldSpec();put(spec,'amount',1000000);S['enemies'][0].get_health_component().apply_shield(spec)
    S['old_rt']=S['rt'];input('Shift');S['swapped']=False;phase('detached_full')
def start_detached_sword():
    restore();acquire('Caliburn');S['rt'].call_method('GrantHeldSword');held=list(prop(S['rt'],'HeldSwords'));check(len(held)==1,'Detached test sword created')
    for i,e in enumerate(S['enemies']):e.set_actor_location(unreal.Vector(150+i*180,0,100),False,True)
    S['magic_hp']=[e.get_health_component().get_current_health() for e in S['enemies']];held[0].set_actor_location(unreal.Vector(0,0,100),False,True)
    S['rt'].set_item_skill_cooldown('SwordThrow',0);put(S['rt'],'ThrowDeadline',0);input('Q');check(prop(held[0],'StageHitLimit')==2,'Projectile snapshots Caliburn limit2')
    acquire('Excalibur');phase('detached_sword')
def finish(error=None):
    if S['phase']=='done':return
    try:check(all(hashlib.sha256((P/q).read_bytes()).hexdigest()==sha for q,sha in before.items()),'No game/source/config saved during tests')
    except Exception:error=(error or'')+traceback.format_exc()
    S['phase']='done';(OUT/('detached.json' if DETACHED_ONLY else 'torch_debug.json' if DEBUG_TORCH else 'gameplay.json')).write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],cases=S['cases'],torch_samples=S.get('torch_samples',[])),ensure_ascii=False,indent=2),encoding='utf8')
    if callback:unreal.unregister_slate_post_tick_callback(callback)
    if 'p' in S:unreal.ARTimeBlueprintLibrary.set_time_group_rate(S['p'],unreal.ARTimeGroup.WORLD,1)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play();S['shutdown_start']=time.monotonic()
    def shutdown(dt):
        if time.monotonic()-S['shutdown_start']<.6:return
        unreal.unregister_slate_post_tick_callback(S['shutdown']);unreal.SystemLibrary.quit_editor()
    S['shutdown']=unreal.register_slate_post_tick_callback(shutdown)
def tick(dt):
    try:
        if S['phase']=='done':return
        if time.monotonic()-S['wall']>240:raise RuntimeError('Timeout '+S['phase'])
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if S['phase']=='startup':
            p=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter)[0];enemies=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy);S.update(p=p,enemies=enemies)
            for actor in [p]+list(enemies):
                actor.set_actor_tick_enabled(False);actor.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
                stat(actor,unreal.ARStatType.MAX_HEALTH,1000000);stat(actor,unreal.ARStatType.EVASION,0);unreal.ARResourceBlueprintLibrary.restore_health(actor,1000000,unreal.ARSourceInfo())
            for key,value in [(unreal.ARStatType.ATTACK_SPEED,100),(unreal.ARStatType.ATTACK_POWER,20),(unreal.ARStatType.SPELL_POWER,30),(unreal.ARStatType.RANGE,100),(unreal.ARStatType.MAX_MANA,1000)]:stat(p,key,value)
            if DETACHED_ONLY:start_detached_full()
            else:next_stage()
            return
        t=now()-S['start']
        if S['phase']=='detached_full':
            if t>3.05 and not S['swapped']:
                actors=unreal.GameplayStatics.get_all_actors_of_class(world,a.cls('Attack'));full=next(x for x in actors if prop(x,'Kind')==22 and not prop(x,'Finished'))
                check(prop(full,'StageConfigReady') and not prop(full,'StageAdvancedTorch'),'Committed attack snapshots stage2 before replacement');acquire('Excalibur');check(not S['old_rt'].is_registered(),'Old Caliburn unregistered after commit');S['swapped']=True
            if t<3.65:return
            e=S['enemies'][0];check(e.get_health_component().get_current_health()==S['detached_hp'] and 0<e.get_health_component().get_current_shield()<1000000,'Committed Caliburn does not borrow Excalibur shield bypass')
            check(prop(S['fx'],'TorchDeadline')>now(),'Committed buff survives replacement');remaining=S['p'].get_loadout_component().get_remembered_item_skill_cooldown(definition('Caliburn'),'TorchLight')[-2];check(18<remaining<=20,'Original DA retains detonation cooldown after replacement',remaining);start_detached_sword();return
        if S['phase']=='detached_sword':
            if t<.7:return
            hits=[i for i,e in enumerate(S['enemies']) if e.get_health_component().get_current_health()<S['magic_hp'][i]-.01]
            check(hits==[0,1],'Flying Caliburn sword keeps2 targets after Excalibur equip',hits);finish();return
        if S['phase']=='case':
            name,combo,speed=CASES[S['case_i']]
            if name=='AAA1S' and t>.75 and not S['plant_checked']:check(count()==3,'AAA1S plant only '+S['key'],count());S['plant_checked']=True
            if t<(1.9 if name=='AAA1S' else 1.3):return
            wanted=1 if name in ['A','AA','AAA'] else 6 if name=='A1S' else 3;check(count()==wanted,'Actual hit stacks '+S['key']+'/'+name,count())
            if S['stage']==1:check(len(prop(S['rt'],'HeldSwords'))==0,'No sealed magic swords '+name)
            next_case();return
        if S['phase']=='magic' and t>.7:
            hits=[i for i,e in enumerate(S['enemies']) if e.get_health_component().get_current_health()<S['magic_hp'][i]-.01];wanted=2 if S['stage']==2 else 3
            check(hits==list(range(wanted)),'Actual projectile target limit '+S['key'],hits);start_torch();return
        if S['phase']=='torch':
            if not S.get('torch_samples') or now()-S['torch_samples'][-1]['time']>.12:
                fields=['Kind','Committed','Finished','Released','StageConfigReady','StageChargedTorch','StageAdvancedTorch','StartTime']
                actors=unreal.GameplayStatics.get_all_actors_of_class(world,a.cls('Attack'))
                S.setdefault('torch_samples',[]).append(dict(stage=S['key'],time=now(),active=S['p'].get_action_component().is_action_active(prop(S['ex'],'ActionHandle')) if valid(S['ex']) else False,player_hp=S['p'].get_health_component().get_current_health(),player_dead=S['p'].get_health_component().is_dead(),equipped=str(S['p'].get_loadout_component().get_equipped_weapon()),runtime=str(S['rt']),fx=str(S['fx']),allfx=[dict(name=str(f),player=str(prop(f,'Player')),runtime=str(prop(f,'Runtime')),deadline=prop(f,'TorchDeadline')) for f in unreal.GameplayStatics.get_all_actors_of_class(world,a.cls('OwnerEffects'))],attacks=[dict(**{k:str(prop(x,k)) for k in fields},effects=str(prop(x,'Effects'))) for x in actors],torch=str(prop(S['fx'],'TorchDeadline')),pending=str(prop(S['rt'],'TorchCooldownPending'))))
            if t<(1.8 if S['stage']==1 else 3.6):return
            check(not S['p'].get_stagger_component().is_super_armor_active() and not S['p'].get_status_effect_component().is_cc_immunity_active(),'Charge protection cleaned '+S['key'])
            hp=S['enemies'][0].get_health_component().get_current_health();shield=S['enemies'][0].get_health_component().get_current_shield()
            check((hp<S['torch_hp'])==(S['stage']==3),'Full shield bypass stage '+S['key'],dict(hp=hp,shield=shield))
            check((shield==0)==(S['stage']==3),'Shield removal stage '+S['key'],shield)
            check(prop(S['fx'],'TorchDeadline')>now(),'Normal/full buff applied '+S['key'])
            check(prop(S['rt'],'TorchCooldownPending')==False,'Cooldown started after actual burst '+S['key'])
            if DEBUG_TORCH or (DEBUG_HISTORY and S['stage']==2):finish()
            else:next_stage()
            return
        if S['phase']=='cast' and prop(S['fx'],'Inherited'):
            remaining=prop(S['fx'],'InheritanceDeadline')-now();check(9.8<remaining<=10,'Inheritance10 Player seconds',remaining);check(prop(S['rt'],'Charges')==3 and count()==45,'X full charges and lightning')
            check(S['p'].get_stagger_component().is_super_armor_active() and S['p'].get_status_effect_component().is_cc_immunity_active(),'X protection starts')
            S['inherit_start']=now();S['late_checked']=False;phase('inheritance');return
        if S['phase']=='inheritance':
            if t>7.5 and not S['late_checked']:
                check(prop(S['fx'],'Inherited'),'Inheritance continues beyond old7 seconds');check(S['p'].get_stagger_component().is_super_armor_active() and S['p'].get_status_effect_component().is_cc_immunity_active(),'Protection continues beyond old7 seconds')
                wings=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ExcaliburDragonWings);check(len(wings)==1,'Wings continue beyond old7 seconds');S['late_checked']=True
                S['rt'].call_method('PublishUIState');states=S['rt'].get_item_ui_states();check(any(abs(float(prop(s,'MaximumValue'))-10)<.001 for s in states),'UI duration maximum10')
            if t<10.25:return
            check(not prop(S['fx'],'Inherited'),'Inheritance ends at10');check(not S['p'].get_stagger_component().is_super_armor_active() and not S['p'].get_status_effect_component().is_cc_immunity_active(),'X protection ends at10')
            check(9.5<prop(S['fx'],'RecoilDeadline')-now()<=10,'Recoil lasts10 seconds');check(abs(unreal.ARTimeBlueprintLibrary.get_time_group_rate(S['p'],unreal.ARTimeGroup.WORLD)-1)<.001,'World rate restored')
            check(len(unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ExcaliburDragonWings))==0,'Wings removed at inheritance end');finish();return
    except Exception:finish(traceback.format_exc())
try:
    if '-SkipOldUnregister' in unreal.SystemLibrary.get_command_line():
        test_ed=a.G.get_graph_editor_by_name(a.bp('Runtime'),'UnregisterWeapon');next(n for n in test_ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry').find_output_pin('then').break_pin_links();a.compile_bp(a.bp('Runtime'))
    for name in ['Combo','ComboDeadline','Charges','ChargeDeadline','LightningDeadline','HeldSwords','ThrowDeadline']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),name,True)
    a.B.set_blueprint_variable_instance_editable(a.bp('OwnerEffects'),'TorchDeadline',True)
    for role in a.PATHS:a.compile_bp(a.bp(role));check(True,'Reload compile '+role)
    for key,stage,cap,charges in STAGES[:2]:
        for sub in ['/RunTime/BP_'+key+'_W','/BP_'+key+'_Pickup']:a.compile_bp(unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+key+sub));check(True,'Reload compile '+key+sub)
    check(not unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog(),'Unique catalog and evolution definitions')
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);actors.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(0,0,100))
    for i in range(4):actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(6000,i*100,100))
    callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
