"""Verify batch-7 saved relics in one unsaved PIE world through public APIs."""
import json
from pathlib import Path
import re
import sys
import time
import traceback
import unreal

sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import create_relic_guard_batch as batch
state={'phase':'waiting','started':time.monotonic(),'checks':[],'done':set(),'instances':{}}
REPORT=Path(unreal.Paths.project_dir())/'Saved/Relics/batch7_pie.json'
KEYS=batch.IDS+['N037.cleanup','N055.cleanup','N104.cleanup','N100.empty','N115.cleanup','N006','N012']


def require(ok,label,detail=None):
    state['checks'].append({'check':label,'passed':bool(ok),'detail':detail})
    unreal.log('RELIC_GUARD_PIE '+label+' '+str(detail)+' '+str(ok))
    if not ok:raise RuntimeError(label+': '+str(detail))


def close(actual,expected,label):require(abs(actual-expected)<.003,label,[actual,expected])
def enum(name):return getattr(unreal.ARStatType,re.sub(r'(?<!^)(?=[A-Z])','_',name).upper())
def stat(a,name):return unreal.ARStatsBlueprintLibrary.get_final_stat(a,enum(name))
def hp(a):return a.get_health_component().get_current_health()
def sh(a):return a.get_health_component().get_current_shield()
def mana(a):return a.get_mana_component().get_current()
def stamina(a):return a.get_stamina_component().get_current()
def cc_component(a):return a.get_status_effect_component()
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state['a']['N071'],unreal.ARTimeGroup.WORLD)


def modifier(a,name,value,guaranteed=False):
    spec=unreal.ARStatModifierSpec(stat_type=enum(name),value=value)
    spec.set_editor_property('bGuaranteeEvasion',guaranteed)
    handle,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(a,spec)
    require(ok,'fixture modifier',name)
    return handle


def damage(attacker,target,amount=1,**extra):
    request=unreal.ARCombatDamageRequest()
    args={'attacker':attacker,'target':target,'base_damage':amount,'can_crit':False,'apply_absorption':False,
          'apply_evasion':False,'apply_amplification':False,'ignore_defense':True,'apply_on_hit_effects':True,'ignore_damage_name_interval':True}
    args.update(extra)
    for k,v in args.items():request.set_editor_property(k,v)
    result=unreal.ARCombatBlueprintLibrary.apply_combat_damage(attacker,request)
    require(result.outcome in (unreal.ARDamageOutcome.APPLIED,unreal.ARDamageOutcome.EVADED),'fixture combat outcome',str(result.outcome))
    return result


def acquire(a,key):
    pending=a.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(batch.base.definition_path(key)))
    instance,status=a.get_loadout_component().commit_loadout_acquisition(pending.token)
    require(instance is not None,key+' acquired',str(status))
    return instance


def shield(a,amount=5,duration=-1):
    handle,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a,unreal.ARShieldSpec(amount=amount,duration=duration))
    require(ok,'fixture shield')
    return handle


def consume(a,kind,amount):
    result=getattr(unreal.ARResourceBlueprintLibrary,'try_consume_'+kind)(a,amount,unreal.ARSourceInfo())
    require(result is not None,'fixture consume '+kind)


def cast(a,key):
    result,_=a.get_loadout_component().handle_active_relic_slot_input(1,1)
    require(result.result==unreal.ARRequestResult.SUCCESS,key+' native active use',str(result))
    close(a.get_action_component().get_active_action_count(),0,key+' ends action immediately')
    result,_=a.get_loadout_component().handle_active_relic_slot_input(1,1)
    require(result.result!=unreal.ARRequestResult.SUCCESS,key+' repeat blocked by cooldown')


def crowd(a,kind,duration):
    _,ok,reason,_=unreal.ARCombatBlueprintLibrary.apply_crowd_control(a,getattr(unreal.ARCrowdControlType,kind),duration,True,unreal.ARSourceInfo())
    return ok,reason


def detach(key):
    a=state['a'][key]
    a.get_loadout_component().destroy_component(a)
    require(not state['instances'][key].is_registered(),key+' loadout EndPlay unregisters')


def move(a,x,y):a.set_actor_location(unreal.Vector(x,y,0),False,True)


def initial():
    a=state['a']
    for key in KEYS:
        state['instances'][key]=acquire(a[key],key.split('.')[0])
    for key in ['N037','N037.cleanup','N109']:
        damage(a[key+'.e0'],a[key],60 if key.startswith('N037') else 40,apply_on_hit_effects=False)
    for key in ['N037','N037.cleanup','N082','N104','N104.cleanup','N109']:
        cast(a[key],key.split('.')[0])
    close(mana(a['N037']),78,'N037 pays mana 22 once')
    close(stamina(a['N082']),90,'N082 pays stamina 10 once')
    close(mana(a['N104']),86,'N104 pays mana 14 once')
    close(mana(a['N109']),80,'N109 pays mana 20 once')
    close(hp(a['N109']),80,'N109 restores 20 percent without RecoveryPower multiplier')
    close(sh(a['N104']),25,'N104 grants max HP 25 percent shield')
    state['speed']=stat(a['N082'],'MoveSpeed')/1.2
    for key in ['N082','N109']:
        require(cc_component(a[key]).is_cc_immunity_active(),key+' CC immunity active')
        require(not crowd(a[key],'STUN',.4)[0],key+' rejects new stun')
        require(not crowd(a[key],'ROOT',.4)[0],key+' rejects new root')
    require(a['N104'].get_stagger_component().is_super_armor_active(),'N104 super armor active')
    require(not cc_component(a['N104']).is_cc_immunity_active(),'N104 does not grant CC immunity')
    require(crowd(a['N104'],'ROOT',.4)[0],'N104 still accepts root')
    consume(a['N027'],'mana',20)
    consume(a['N027'],'stamina',20)
    close(mana(a['N027']),80,'N027 mana inclusive boundary')
    close(stamina(a['N027']),80,'N027 stamina inclusive boundary')
    consume(a['N006'],'mana',30);consume(a['N006'],'stamina',30)
    close(stat(a['N071'],'DamageOverTimeReduction'),15,'N071 DA modifier active')
    for delivery,attribute,expected in [(unreal.ARDamageDelivery.DIRECT,unreal.ARDamageAttribute.PHYSICAL,20),
        (unreal.ARDamageDelivery.DAMAGE_OVER_TIME,unreal.ARDamageAttribute.PHYSICAL,17),
        (unreal.ARDamageDelivery.DAMAGE_OVER_TIME,unreal.ARDamageAttribute.FIRE,17),
        (unreal.ARDamageDelivery.DAMAGE_OVER_TIME,unreal.ARDamageAttribute.MAGIC,17),
        (unreal.ARDamageDelivery.DAMAGE_OVER_TIME,unreal.ARDamageAttribute.VOID,20)]:
        result=damage(a['N071.e0'],a['N071'],20,delivery=delivery,attribute=attribute)
        close(result.final_damage,expected,'N071 direct/DOT/void distinction')
    unreal.ARResourceBlueprintLibrary.restore_health(a['N071'],100,unreal.ARSourceInfo())
    request=unreal.ARCombatDamageRequest(attacker=a['N071.e0'],target=a['N071'],base_damage=20,can_crit=False,apply_evasion=False,apply_amplification=False,ignore_defense=True,apply_on_hit_effects=False)
    _,ok,_=unreal.ARCombatBlueprintLibrary.apply_damage_over_time(a['N071'],unreal.ARDamageOverTimeSpec(damage_request=request,duration=1,tick_interval=1))
    require(ok,'N071 actual DOT created')
    for key in ['N061','N112']:
        shield(a[key],5)
        damage(a[key+'.e0'],a[key],6)
    damage(a['N086'],a['N086.e0'])
    close(hp(a['N086.e1']),984,'N086 nearest other target damage 16')
    close(hp(a['N086.e2']),1000,'N086 only one secondary target')
    damage(a['N086'],a['N086.e0'])
    close(hp(a['N086.e1']),984,'N086 four second interval')
    modifier(a['N111'],'Evasion',100)
    result=damage(a['N111.e0'],a['N111'],apply_evasion=True)
    require(result.outcome==unreal.ARDamageOutcome.EVADED,'N111 fixture probability evasion')
    close(sh(a['N111']),0,'N111 wall blocks shield and counterattack')
    state['walls']['N111'].destroy_actor()
    damage(a['N111.e0'],a['N111'],apply_evasion=True)
    close(sh(a['N111']),15,'N111 eligible evasion grants shield 15')
    close(hp(a['N111.e0']),955,'N111 counterattack damage 45')
    damage(a['N111.e0'],a['N111'],apply_evasion=True)
    close(sh(a['N111']),15,'N111 no shield stacking during interval')


def step(t):
    a=state['a'];done=state['done']
    def due(name,after):
        if t>=after and name not in done:done.add(name);return True
        return False
    if due('early',.15):
        close(hp(a['N061.e0']),987,'N061 burst damage 13')
        close(hp(a['N061.e1']),987,'N061 includes radius 120 boundary')
        close(hp(a['N061.e2']),1000,'N061 excludes radius 121')
        close(hp(a['N112.e0']),931,'N112 deferred burst damage 69')
        require(cc_component(a['N112.e0']).has_status(state['stun']),'N112 successful burst stuns')
        close(hp(a['N112.e2']),1000,'N112 excludes radius 231')
        shield(a['N061'],5);damage(a['N061.e0'],a['N061'],5)
        close(hp(a['N061.e0']),987,'N061 interval prevents second burst')
        detach('N104.cleanup');close(sh(a['N104.cleanup']),0,'N104 own shield cleaned')
        require(not a['N104.cleanup'].get_stagger_component().is_super_armor_active(),'N104 armor cleaned')
    if due('one',1.2):
        close(hp(a['N037']),43,'N037 first pulse after one second')
        close(hp(a['N037.e0']),982,'N037 first pulse damage 18 at radius 220')
        close(hp(a['N037.e1']),1000,'N037 excludes radius 221')
        close(hp(a['N037.e2']),1000,'N037 wall blocks attack')
        close(hp(a['N071']),83,'N071 actual DOT tick reduces 20 to 17')
        require(not cc_component(a['N112.e0']).has_status(state['stun']),'N112 stun expires')
        detach('N037.cleanup');state['organ_cleanup_hp']=hp(a['N037.cleanup'])
    if due('two',2.2):
        close(hp(a['N037']),46,'N037 second pulse')
        require(not cc_component(a['N109']).is_cc_immunity_active(),'N109 immunity expires at 2 sec')
        close(hp(a['N037.cleanup']),state['organ_cleanup_hp'],'N037 unregister stops pulses')
        x=a['N037'].get_actor_location().x
        move(a['N037'],x,500);move(a['N037.e0'],x,720)
        damage(a['N037'],a['N037.e1'],apply_on_hit_effects=False)
        close(a['N037'].get_action_component().get_active_action_count(),0,'N037 aura leaves action group free')
    if due('three',3.2):
        close(stat(a['N082'],'MoveSpeed'),state['speed'],'N082 speed expires')
        require(not cc_component(a['N082']).is_cc_immunity_active(),'N082 immunity expires')
        require(not a['N104'].get_stagger_component().is_super_armor_active(),'N104 armor expires at 3 sec')
        close(sh(a['N104']),25,'N104 shield persists beyond armor')
    if due('organ_end',5.2):
        close(hp(a['N037']),55,'N037 total five heals of 3 percent')
        close(hp(a['N037.e0']),910,'N037 moving aura delivers five attacks')
        close(state['instances']['N037'].get_editor_property('PulseCount'),5,'N037 exactly five pulses')
        close(mana(a['N037']),78,'N037 no repeated resource costs')
        before=hp(a['N086.e1'])
        damage(a['N086'],a['N086.e0'],1000)
        close(before-hp(a['N086.e1']),16,'N086 lethal primary hit still chains')
    if due('mark',7.2):
        close(hp(a['N037']),55,'N037 no sixth heal')
        close(sh(a['N111']),0,'N111 shield expires at 6 sec')
        mark=state['instances']['N115'].get_editor_property('MarkLocation')
        close(mark.x,a['N115.e0'].get_actor_location().x,'N115 fixed mark X')
        move(a['N115.e0'],mark.x,1000)
        detach('N115.cleanup')
        state['pause_world']=now();state['pause_start']=time.monotonic();state['phase']='paused'
        unreal.GameplayStatics.set_game_paused(a['N071'],True)
    if due('detonation',7.9):
        close(hp(a['N115.e0']),1000,'N115 marked enemy can leave area')
        close(hp(a['N115.e1']),946,'N115 blasts fixed mark area for 54')
        close(hp(a['N115.cleanup.e0']),1000,'N115 unregister cancels pending blast')
    if due('eight',8.2):
        close(sh(a['N104']),0,'N104 shield expires at 8 sec')
        close(mana(a['N006']),76,'N006 fixed first pulse at 8 sec with enemy present')
        close(stamina(a['N006']),76,'N006 first stamina pulse at 8 sec')
        close(hp(a['N088.e0']),975,'N088 crowd pulse damage 25')
        close(hp(a['N088.e1']),975,'N088 includes radius 250 boundary')
        close(hp(a['N088.e2']),1000,'N088 excludes radius 251')
    if due('ten',10.2):
        close(sh(a['N027']),12,'N027 first pulse at 10 sec with both resources 80 percent')
        close(hp(a['N028.e0']),1000,'N028 nearer blocked enemy excluded')
        close(hp(a['N028.e1']),990,'N028 nearest visible enemy takes 10')
        close(hp(a['N028.e2']),1000,'N028 attacks only one target')
        shield(a['N061'],5);damage(a['N061.e0'],a['N061'],5)
        close(hp(a['N061.e0']),974,'N061 cooldown ends after 10 sec')
        detach('N055.cleanup')
        close(state['combat'].get_active_damage_over_time_count(a['N055.cleanup.e0']),0,'N055 unregister removes own DOT')
    if due('eleven',11.2):
        close(hp(a['N055.e0']),996,'N055 first actual fire DOT tick')
        require(crowd(a['N100'],'ROOT',3)[0],'N100 fixture existing root')
    if due('twelve',12.2):
        close(sh(a['N012']),15,'N012 fixed first shield at 12 sec with enemy present')
        require(cc_component(a['N100']).is_cc_immunity_active(),'N100 first immunity pulse at 12 sec')
        require(cc_component(a['N100']).has_status(state['root']),'N100 keeps existing root')
        require(not crowd(a['N100'],'STUN',.4)[0],'N100 blocks new stun')
        require(not cc_component(a['N100.empty']).is_cc_immunity_active(),'N100 skips period without enemy')
    if due('thirteen',13.3):
        close(hp(a['N055.e0']),988,'N055 exactly three ticks of 4 damage')
        close(state['combat'].get_active_damage_over_time_count(a['N055.e0']),0,'N055 DOT expires')
    if due('fourteen',14.3):
        require(not cc_component(a['N100']).is_cc_immunity_active(),'N100 immunity expires')
    if due('sixteen',16.3):
        close(sh(a['N027']),0,'N027 shield expires after six seconds')
        close(hp(a['N088.e0']),950,'N088 second period repeats once')
        consume(a['N027'],'mana',1)
    if due('finish',20.3):
        close(sh(a['N027']),0,'N027 below threshold skips second period')
        modifier(a['N071'],'DamageOverTimeReduction',5)
        detach('N071');close(stat(a['N071'],'DamageOverTimeReduction'),5,'N071 cleanup preserves external stat')
        for key,instance in state['instances'].items():
            a[key].destroy_actor();require(not instance.is_registered(),key+' owner unregister')
        finish(True)


def finish(ok,error=None):
    if state['phase']=='finished':return
    state['phase']='finished'
    unreal.unregister_slate_post_tick_callback(callback)
    REPORT.write_text(json.dumps({'success':ok,'error':error,'checks':state['checks']},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    unreal.log('RELIC_GUARD_PIE COMPLETE '+str(ok))
    unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()


def tick(delta):
    try:
        if time.monotonic()-state['started']>100:raise RuntimeError('PIE timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['phase']=='waiting':
            if unreal.GameplayStatics.get_time_seconds(world)<2.0:return
            state['a']={str(a.tags[0]).removeprefix('guard_'):a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseCharacter) if a.tags and str(a.tags[0]).startswith('guard_')}
            state['walls']={str(a.tags[0]).removeprefix('guard_wall_'):a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.StaticMeshActor) if a.tags and str(a.tags[0]).startswith('guard_wall_')}
            for a in state['a'].values():
                a.set_actor_tick_enabled(False)
                movement=a.get_component_by_class(unreal.CharacterMovementComponent);movement.disable_movement();movement.set_component_tick_enabled(False)
                for name in ['PhysicalDefense','MagicDefense','FireDefense']:modifier(a,name,-stat(a,name))
                if isinstance(a,unreal.ARPlayerCharacter):
                    a.get_mana_component().set_component_tick_enabled(False);a.get_stamina_component().set_component_tick_enabled(False)
                    modifier(a,'AttackPower',30-stat(a,'AttackPower'));modifier(a,'SpellPower',30-stat(a,'SpellPower'))
                    modifier(a,'RecoveryPower',100)
                else:
                    modifier(a,'MaxHealth',1000-stat(a,'MaxHealth'))
                    unreal.ARResourceBlueprintLibrary.restore_health(a,1000,unreal.ARSourceInfo())
            state['combat']=next(s for s in unreal.ObjectIterator(unreal.ARCombatSubsystem) if s.get_outer()==world)
            for name in ('root','stun'):
                tag=unreal.GameplayTag();require(tag.import_text('(TagName="Status.'+name.title()+'")'),'fixture '+name+' tag');state[name]=tag
            initial();state.update(phase='running',start_world=now())
        elif state['phase']=='paused':
            if time.monotonic()-state['pause_start']>=.5:
                close(now(),state['pause_world'],'World time pauses')
                close(hp(state['a']['N115.e1']),1000,'N115 pending blast pauses')
                unreal.GameplayStatics.set_game_paused(state['a']['N071'],False);state['phase']='running'
        elif state['phase']=='running':step(now()-state['start_world'])
    except Exception:finish(False,traceback.format_exc())


callback=unreal.register_slate_post_tick_callback(tick)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    batch.base.CHECK_ONLY=True;batch.main()
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for i,key in enumerate(KEYS):
        x=300000+i*4000
        p=level.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(x,0,0));p.tags=['guard_'+key]
        p.get_stats_component().set_editor_property('MaxEvasion',100)
        positions=[(80,0),(120,0),(230,0),(600,0)]
        if key=='N037':positions=[(0,220),(0,221),(100,0),(0,-200)]
        if key=='N061':positions=[(80,0),(0,120),(0,121),(600,0)]
        if key=='N112':positions=[(80,0),(0,230),(0,231),(600,0)]
        if key=='N088':positions=[(80,0),(0,250),(0,251),(600,0)]
        if key=='N028':positions=[(100,0),(0,200),(0,600),(0,601)]
        if key=='N115':positions=[(200,0),(380,0),(600,0),(900,0)]
        if key=='N100.empty':positions=[(900,0),(1000,0),(1100,0),(1200,0)]
        for j,(dx,dy) in enumerate(positions):
            e=level.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(x+dx,dy,0));e.tags=['guard_'+key+'.e'+str(j)]
        if key in ['N028','N037','N111']:
            w=level.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x+50,0,0));w.tags=['guard_wall_'+key]
            w.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'))
            w.static_mesh_component.set_collision_profile_name('BlockAll')
            w.static_mesh_component.set_collision_object_type(unreal.CollisionChannel.cast(20))
            w.set_actor_scale3d(unreal.Vector(.2,.2,2))
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(False,traceback.format_exc())
