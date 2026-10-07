"""Verify saved resource relics in a disposable PIE map through native APIs."""
import json
from pathlib import Path
import re
import sys
import time
import traceback
import unreal

sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_resource_batch as batch

IDS = batch.IDS
state = {'phase':'waiting','started':time.monotonic(),'checks':[],'done':set(),'dead':set()}
REPORT = Path(unreal.Paths.project_dir()) / 'Saved/Relics/batch6_pie.json'


def require(ok, label, detail=None):
    state['checks'].append({'check':label,'passed':bool(ok),'detail':detail})
    unreal.log('RELIC_RESOURCE_PIE '+label+' '+str(detail)+' '+str(ok))
    if not ok: raise RuntimeError(label+': '+str(detail))


def close(actual, expected, label):
    require(abs(actual-expected)<.003, label, [actual,expected])


def enum(name):
    return getattr(unreal.ARStatType, re.sub(r'(?<!^)(?=[A-Z])','_',name).upper())


def stat(actor, name):
    return unreal.ARStatsBlueprintLibrary.get_final_stat(actor, enum(name))


def current(actor, resource):
    if resource=='Health':return actor.get_health_component().get_current_health()
    return getattr(actor, 'get_'+resource.lower()+'_component')().get_current()


def modifier(actor, name, value, guaranteed=False):
    spec=unreal.ARStatModifierSpec(stat_type=enum(name),value=value)
    spec.set_editor_property('bGuaranteeEvasion',guaranteed)
    handle,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(actor,spec)
    require(ok,'fixture modifier',name)
    return handle


def damage(attacker, target, amount=1, **extra):
    spec=unreal.ARCombatDamageRequest()
    options={'attacker':attacker,'target':target,'base_damage':amount,'can_crit':False,'apply_absorption':False,
             'apply_evasion':False,'apply_amplification':False,'ignore_defense':True,'apply_on_hit_effects':True,'ignore_damage_name_interval':True}
    options.update(extra)
    for k,v in options.items():spec.set_editor_property(k,v)
    result=unreal.ARCombatBlueprintLibrary.apply_combat_damage(attacker,spec)
    require(result.outcome in (unreal.ARDamageOutcome.APPLIED,unreal.ARDamageOutcome.EVADED),'fixture damage outcome',str(result.outcome))
    return result


def consume(actor, resource, amount):
    result=getattr(unreal.ARResourceBlueprintLibrary,'try_consume_'+resource.lower())(actor,amount,unreal.ARSourceInfo())
    require(result is not None,'fixture consumes '+resource)


def set_resource(actor, resource, wanted):
    delta=wanted-current(actor,resource)
    if delta>0:getattr(unreal.ARResourceBlueprintLibrary,'restore_'+resource.lower())(actor,delta,unreal.ARSourceInfo())
    elif delta<0:
        if resource=='Health':damage(state['actors']['N026.e'],actor,-delta,ignore_shield=True,apply_on_hit_effects=False)
        else:consume(actor,resource,-delta)
    close(current(actor,resource),wanted,'fixture '+resource)


def acquire(actor, key):
    loadout=actor.get_loadout_component()
    pending=loadout.begin_loadout_acquisition(unreal.load_asset(batch.base.definition_path(key)))
    instance,status=loadout.commit_loadout_acquisition(pending.token)
    require(instance is not None,key+' acquired',str(status))
    return instance


def shield(actor, amount=5, duration=-1):
    handle,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(actor,unreal.ARShieldSpec(amount=amount,duration=duration))
    require(ok,'fixture shield')
    return handle


def destroy(key, expected=()):
    p=state['actors'][key]
    if expected:
        # End the native loadout while stats are alive; destruction suppresses notifications.
        p.get_loadout_component().destroy_component(p)
        require(not state[key+'.instance'].is_registered(),key+' loadout EndPlay unregisters')
        for name,val in expected:close(stat(p,name),val,key+' cleanup preserves external '+name)
    p.destroy_actor()
    state['dead'].add(key)
    require(not state[key+'.instance'].is_registered(),key+' owner unregisters')


def now():
    return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state['actors']['N026'],unreal.ARTimeGroup.WORLD)


def active(actor, key):
    status,_=actor.get_loadout_component().handle_active_relic_slot_input(1,1)
    require(status.result==unreal.ARRequestResult.SUCCESS,key+' active use')
    close(actor.get_action_component().get_active_action_count(),0,key+' ends action')
    status,_=actor.get_loadout_component().handle_active_relic_slot_input(1,1)
    require(status.result!=unreal.ARRequestResult.SUCCESS,key+' cooldown blocks repeat')


def counter_hit(key, target='.e', expected=0, **options):
    p=state['actors'][key];enemy=state['actors'][key+target]
    before_hp=current(enemy,'Health');before_mana=current(p,'Mana')
    groggy=enemy.get_component_by_class(unreal.ARStaggerComponent)
    before_groggy=groggy.get_current_groggy()
    options.setdefault('can_crit',key=='N110')
    options.setdefault('guaranteed_critical',key=='N110')
    result=damage(p,enemy,**options)
    if key=='N051':delta=current(p,'Mana')-before_mana
    elif key=='N058':delta=before_groggy-groggy.get_current_groggy()
    else:delta=before_hp-current(enemy,'Health')-result.health_damage
    close(delta,expected,key+' counter effect')
    return result


def check_counters():
    amounts={'N051':5,'N058':7,'N085':21,'N110':48}
    for key in batch.COUNTERS:
        for _ in range(3):counter_hit(key,apply_on_hit_effects=False)
        for _ in range(3):counter_hit(key,delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME)
        if key=='N110':
            for _ in range(3):counter_hit(key,can_crit=False,guaranteed_critical=False)
        counter_hit(key)
        counter_hit(key,'.e2')
        counter_hit(key,expected=amounts[key])
        for _ in range(9):counter_hit(key)
        close(state[key+'.instance'].get_editor_property('HitCount'),0,key+' interval does not accumulate hits')


def initial():
    a=state['actors'];state['bases']={}
    for key in IDS+['N108.cleanup','N108.owner']:
        p=a[key]
        for resource,value in [('Health',70),('Mana',40),('Stamina',40)]:set_resource(p,resource,value)
        if key in batch.CONDITIONS:
            resource,fraction,above,name,operation,amount=batch.CONDITIONS[key]
            modifier(p,name,2)
            state['bases'][key]=stat(p,name)
            maximum=stat(p,'Max'+resource)
            set_resource(p,resource,maximum*fraction)
        else:
            for name in (['AttackSpeed','Evasion'] if key.startswith('N108') else ['Evasion'] if key=='N031' else ['MoveSpeed']):
                modifier(p,name,2)
                state['bases'][key+'.'+name]=stat(p,name)
        state[key+'.instance']=acquire(p,key.split('.')[0])
    for key,rule in batch.CONDITIONS.items():
        p=a[key];resource,fraction,above,name,operation,amount=rule
        base=state['bases'][key]
        boosted=base+amount if operation=='Flat' else base*(1+amount/100)
        threshold=stat(p,'Max'+resource)*fraction
        close(stat(p,name),boosted,key+' immediate boundary activation')
        for _ in range(3):
            set_resource(p,resource,threshold-1 if above else threshold+1)
            close(stat(p,name),base,key+' boundary deactivation')
            set_resource(p,resource,threshold)
            close(stat(p,name),boosted,key+' reactivation without stacking')
        maximum=modifier(p,'Max'+resource,20)
        close(stat(p,name),base if above else boosted,key+' maximum change recomputes ratio')
        unreal.ARStatsBlueprintLibrary.remove_stat_modifier(p,maximum)
        close(stat(p,name),boosted,key+' maximum restored')
        if key in ('N038','N091'):
            target=a[key+'.e']
            # Stay away from integer boundaries affected by native float rounding.
            result=damage(p,target,128,apply_amplification=True)
            close(result.health_damage,int(128*(1+boosted/100)),key+' direct damage amplification')
            result=damage(p,target,128,apply_amplification=True,delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME)
            close(result.health_damage,128,key+' DOT does not use direct amplification')
    p=a['N026']
    consume(p,'Mana',1)
    close(current(p,'Stamina'),45,'N026 mana consumption recovers stamina 5')
    consume(p,'Stamina',1)
    close(current(p,'Mana'),39,'N026 shared interval blocks reverse proc')
    unreal.ARResourceBlueprintLibrary.restore_mana(p,1,unreal.ARSourceInfo())
    consume(p,'Mana',0)
    close(current(p,'Stamina'),44,'N026 restore and zero consume excluded')
    require(unreal.ARResourceBlueprintLibrary.try_consume_mana(p,10000,unreal.ARSourceInfo()) is None,'fixture insufficient mana')
    modifier(p,'MaxMana',15)
    close(current(p,'Stamina'),44,'N026 failed consume and maximum change excluded')
    p=a['N029'];base=state['bases']['N029.MoveSpeed']
    damage(a['N029.e'],p,delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME)
    close(stat(p,'MoveSpeed'),base,'N029 DOT excluded')
    shield(p)
    damage(a['N029.e'],p)
    close(stat(p,'MoveSpeed'),base*1.15,'N029 direct shield damage grants move speed')
    damage(a['N029.e'],p)
    close(stat(p,'MoveSpeed'),base*1.15,'N029 interval prevents stacking')
    p=a['N031'];base=state['bases']['N031.Evasion']
    close(stat(p,'Evasion'),base+5,'N031 passive evasion 5 points')
    guaranteed=modifier(p,'Evasion',0,True)
    damage(a['N031.e'],p,apply_evasion=True)
    close(current(p,'Mana'),40,'N031 guaranteed evasion excluded')
    unreal.ARStatsBlueprintLibrary.remove_stat_modifier(p,guaranteed)
    state['evade_handle']=modifier(p,'Evasion',100)
    for _ in range(2):require(damage(a['N031.e'],p,apply_evasion=True).outcome==unreal.ARDamageOutcome.EVADED,'fixture probability evade')
    close(current(p,'Mana'),48,'N031 probability evade recovers 8 once')
    p=a['N090']
    handle=shield(p)
    unreal.ARResourceBlueprintLibrary.remove_shield(p,handle)
    close(current(p,'Stamina'),40,'N090 manual shield removal excluded')
    shield(p,duration=.2)
    for key in ('N108','N108.cleanup','N108.owner'):
        p=a[key];active(p,key)
        close(current(p,'Mana'),22,key+' mana 18 once')
        close(stat(p,'AttackSpeed'),state['bases'][key+'.AttackSpeed']*1.3,key+' attack speed 30 percent')
        close(stat(p,'Evasion'),state['bases'][key+'.Evasion']+10,key+' evasion 10 points')
        require(not p.get_stats_component().has_guaranteed_evasion(),key+' probability buff has no guarantee')
    destroy('N108.cleanup',[(name,state['bases']['N108.cleanup.'+name]) for name in ('AttackSpeed','Evasion')])
    destroy('N108.owner')
    check_counters()


def step(t):
    a=state['actors'];done=state['done']
    if t>=.4 and 'break' not in done:
        p=a['N090'];base=state['bases']['N090.MoveSpeed']
        close(current(p,'Stamina'),40,'N090 timed shield expiry excluded')
        handle=shield(p);damage(a['N090.e'],p)
        close(current(p,'Stamina'),40,'N090 partial break excluded')
        unreal.ARResourceBlueprintLibrary.remove_shield(p,handle)
        shield(p);damage(a['N090.e'],p,5)
        close(current(p,'Stamina'),65,'N090 damage break restores 25')
        close(stat(p,'MoveSpeed'),base*1.15,'N090 damage break speed 15 percent')
        shield(p);damage(a['N090.e'],p,5)
        close(current(p,'Stamina'),65,'N090 shared proc interval')
        close(stat(p,'MoveSpeed'),base*1.15,'N090 interval prevents stacking')
        done.add('break')
    if t>=1.1 and 'pause' not in done:
        state.update(phase='paused',pause_start=time.monotonic(),pause_time=now())
        require(unreal.GameplayStatics.set_game_paused(a['N026'],True),'fixture pauses')
        done.add('pause')
    if t>=3.5 and 'expiry' not in done:
        for key in ('N029','N090'):close(stat(a[key],'MoveSpeed'),state['bases'][key+'.MoveSpeed'],key+' speed expires')
        done.add('expiry')
    if t>=4.3 and 'consume_mana' not in done:
        p=a['N026'];consume(p,'Mana',1)
        close(current(p,'Stamina'),49,'N026 interval ready mana direction')
        for key,amount in [('N051',5),('N058',7),('N085',21),('N110',48)]:
            counter_hit(key)
            counter_hit(key,'.e2')
            counter_hit(key,expected=amount)
            close(state[key+'.instance'].get_editor_property('HitCount'),0,key+' resets on third hit')
            counter_hit(key)
        done.add('consume_mana')
    if t>=5.3 and 'five' not in done:
        p=a['N108']
        for name in ('AttackSpeed','Evasion'):close(stat(p,name),state['bases']['N108.'+name],'N108 expires '+name)
        p=a['N031'];damage(a['N031.e'],p,apply_evasion=True)
        close(current(p,'Mana'),56,'N031 interval ready')
        unreal.ARStatsBlueprintLibrary.remove_stat_modifier(p,state['evade_handle'])
        close(stat(p,'Evasion'),state['bases']['N031.Evasion']+5,'N031 temporary fixture removed')
        destroy('N031',[('Evasion',state['bases']['N031.Evasion'])])
        done.add('five')
    if t>=6.3 and 'six' not in done:
        p=a['N029'];damage(a['N029.e'],p,1,ignore_shield=True)
        close(stat(p,'MoveSpeed'),state['bases']['N029.MoveSpeed']*1.15,'N029 interval ready')
        destroy('N029',[('MoveSpeed',state['bases']['N029.MoveSpeed'])])
        done.add('six')
    if t>=8.5 and 'reverse' not in done:
        p=a['N026'];before=current(p,'Mana');consume(p,'Stamina',1)
        close(current(p,'Mana'),before+5,'N026 interval ready stamina direction')
        done.add('reverse')
    if t>=10.6:
        p=a['N090'];shield(p);damage(a['N090.e'],p,5)
        close(current(p,'Stamina'),90,'N090 ten-second interval ready')
        destroy('N090',[('MoveSpeed',state['bases']['N090.MoveSpeed'])])
        for key in IDS:
            if key in state['dead']:continue
            expected=[]
            if key in batch.CONDITIONS:expected=[(batch.CONDITIONS[key][3],state['bases'][key])]
            destroy(key,expected)
            if key in batch.COUNTERS:close(state[key+'.instance'].get_editor_property('HitCount'),0,key+' clears counter on unregister')
        finish(True)


def finish(ok,error=None):
    if state['phase']=='finished':return
    state['phase']='finished'
    unreal.unregister_slate_post_tick_callback(callback)
    REPORT.write_text(json.dumps({'success':ok,'error':error,'checks':state['checks']},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    unreal.log('RELIC_RESOURCE_PIE COMPLETE '+str(ok))
    unreal.EditorLevelLibrary.editor_end_play()
    unreal.SystemLibrary.quit_editor()


def tick(delta):
    try:
        if time.monotonic()-state['started']>120:raise RuntimeError('PIE timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:return
        if state['phase']=='waiting':
            state['actors']={str(p.tags[0]).removeprefix('resource_'):p for p in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseCharacter) if p.tags and str(p.tags[0]).startswith('resource_')}
            for p in state['actors'].values():
                p.set_actor_tick_enabled(False)
                movement=p.get_component_by_class(unreal.CharacterMovementComponent)
                movement.disable_movement();movement.set_component_tick_enabled(False)
                p.get_component_by_class(unreal.ARStaggerComponent).set_component_tick_enabled(False)
                if isinstance(p,unreal.ARPlayerCharacter):
                    p.get_mana_component().set_component_tick_enabled(False);p.get_stamina_component().set_component_tick_enabled(False)
                    modifier(p,'AttackPower',20);modifier(p,'SpellPower',30)
                else:
                    modifier(p,'MaxHealth',900)
                    unreal.ARResourceBlueprintLibrary.restore_health(p,1000,unreal.ARSourceInfo())
                    modifier(p,'MaxGroggy',100)
                    p.get_component_by_class(unreal.ARStaggerComponent).reset_groggy_gauge()
            initial();state.update(phase='running',start=now())
        elif state['phase']=='paused':
            if time.monotonic()-state['pause_start']>=.5:
                close(now(),state['pause_time'],'World time pauses')
                close(stat(state['actors']['N108'],'AttackSpeed'),state['bases']['N108.AttackSpeed']*1.3,'N108 buff survives Pause')
                unreal.GameplayStatics.set_game_paused(state['actors']['N026'],False);state['phase']='running'
        elif state['phase']=='running':step(now()-state['start'])
    except Exception:finish(False,traceback.format_exc())


callback=unreal.register_slate_post_tick_callback(tick)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    batch.base.CHECK_ONLY=True
    batch.main()
    import create_relic_reaction_batch as previous
    previous.main()
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for i,key in enumerate(IDS+['N108.cleanup','N108.owner']):
        for suffix,klass,offset in [('',unreal.ARPlayerCharacter,0),('.e',unreal.ARBaseEnemy,300),('.e2',unreal.ARBaseEnemy,600)]:
            p=level.spawn_actor_from_class(klass,unreal.Vector(300000+i*3000+offset,0,0))
            p.tags=['resource_'+key+suffix]
            p.get_stats_component().set_editor_property('MaxEvasion',100)
            if suffix:p.get_component_by_class(unreal.ARStaggerComponent).set_editor_property('bUseGroggyGauge',True)
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(False,traceback.format_exc())
