"""Exercise batch 8 in one unsaved PIE world using public AR APIs."""
import json,re,sys,time,traceback
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import create_relic_response_batch as batch
state={'phase':'waiting','checks':[],'done':set(),'instances':{},'started':time.monotonic()}
REPORT=Path(unreal.Paths.project_dir())/'Saved/Relics/batch8_pie.json'
KEYS=batch.IDS+['N041.low','N114.low','N041.dead','N114.dead','N076.expire','N076.empty','N094.empty','N113.wall','N019.cleanup']
BATCH14='--batch14' in sys.argv
BATCH13='--batch13' in sys.argv
BATCH12='--batch12' in sys.argv
BATCH11='--batch11' in sys.argv
BATCH10='--batch10' in sys.argv
BATCH9='--batch9' in sys.argv
if BATCH9:
    KEYS=batch.BATCH9_IDS+['N093.expire','N116.cleanup','N118.hold','N118.cleanup']
    REPORT=Path(unreal.Paths.project_dir())/'Saved/Relics/batch9_pie.json'

if BATCH10:
    KEYS=batch.BATCH10_IDS+['N022.cleanup','N022.pending','N072.empty','N072.cleanup']
    REPORT=Path(unreal.Paths.project_dir())/'Saved/Relics/batch10_pie.json'

if BATCH11:
    KEYS=batch.BATCH11_IDS+['N123.wall','N123.dead','N125.once','N125.cleanup','N126.empty','N126.wall','N126.guaranteed','N128.manual','N128.expire','N128.cleanup','N129.cleanup','N132.empty','N132.wall']
    REPORT=Path(unreal.Paths.project_dir())/'Saved/Relics/batch11_pie.json'

if BATCH12:
    KEYS=batch.BATCH12_READY_IDS+['N057.guaranteed','N057.wall','N057.combine','N098.guaranteed','N098.wall','N119.cancel','N119.cleanup','N119.dead']
    REPORT=Path(unreal.Paths.project_dir())/'Saved/Relics/batch12_pie.json'

if BATCH13:
    KEYS=batch.BATCH13_IDS+['N083.wall','N106.wall','N127.wall','N083.cleanup','N127.cleanup','N106.noaim','N083.noaim','N127.noaim','N106.inside','N127.inside']
    REPORT=Path(unreal.Paths.project_dir())/'Saved/Relics/batch13_pie.json'

if BATCH14:
    import create_relic_projectile_batch as batch
    KEYS=batch.IDS+['N009.wall','N015.cleanup','N023.wall','N023.cleanup','N030.cleanup','N032.single','N059.dodge','N079.cleanup','N102.wall','N103.cleanup','N105.empty','N120.kill','N120.wall','N131.miss','N131.cleanup','N105.turn','N105.lost','N105.dead','N131.wall','N023.range','N023.channel']
    REPORT=Path(unreal.Paths.project_dir())/'Saved/Relics/batch14_pie.json'


def require(ok,label,detail=None):
    state['checks'].append({'check':label,'passed':bool(ok),'detail':detail})
    if not ok:raise RuntimeError(label+': '+str(detail))


def close(actual,expected,label):require(abs(actual-expected)<.003,label,[actual,expected])
def enum(name):return getattr(unreal.ARStatType,re.sub(r'(?<!^)(?=[A-Z])','_',name).upper())
def stat(a,name):return unreal.ARStatsBlueprintLibrary.get_final_stat(a,enum(name))
def hp(a):return a.get_health_component().get_current_health()
def sh(a):return a.get_health_component().get_current_shield()
def mana(a):return a.get_mana_component().get_current()
def stamina(a):return a.get_stamina_component().get_current()
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state['a'][KEYS[0]],unreal.ARTimeGroup.WORLD)
def groggy(a):return a.get_component_by_class(unreal.ARStaggerComponent).get_current_groggy()


def modifier(a,name,amount,operation=unreal.ARStatModifierOperation.FLAT):
    _,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(a,unreal.ARStatModifierSpec(stat_type=enum(name),operation=operation,value=amount))
    assert ok,'fixture modifier '+name


def damage(attacker,target,amount=1,**kw):
    r=unreal.ARCombatDamageRequest()
    data={'attacker':attacker,'target':target,'base_damage':amount,'can_crit':False,'apply_absorption':False,'apply_evasion':False,'apply_amplification':False,'ignore_defense':True,'apply_on_hit_effects':True,'ignore_damage_name_interval':True}
    data.update(kw)
    for k,v in data.items():r.set_editor_property(k,v)
    result=unreal.ARCombatBlueprintLibrary.apply_combat_damage(attacker,r)
    assert result.outcome in (unreal.ARDamageOutcome.APPLIED,unreal.ARDamageOutcome.EVADED),'fixture combat outcome '+str(result.outcome)
    return result


def heal(a,amount=1000):unreal.ARResourceBlueprintLibrary.restore_health(a,amount,unreal.ARSourceInfo())
def consume(a,kind,amount):getattr(unreal.ARResourceBlueprintLibrary,'try_consume_'+kind)(a,amount,unreal.ARSourceInfo())
def move(a,position):a.set_actor_location(unreal.Vector(*position),False,True)
def enemy(key,i=0):return state['a'][key+'.e'+str(i)]


def hit(key,bonus=0,i=0,**kw):
    a=state['a'][key];e=enemy(key,i);before=hp(e);damage(a,e,**kw);close(hp(e),before-1-bonus,key+' direct hit bonus')


def detach(key):
    a=state['a'][key];a.get_loadout_component().destroy_component(a);require(not state['instances'][key].is_registered(),key+' unregister')


def initial():
    a=state['a']
    for key in ['N041.low','N114.low']:damage(enemy(key),a[key],66 if key.startswith('N041') else 71,apply_on_hit_effects=False)
    for key in KEYS:
        pending=a[key].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(batch.base.definition_path(key.split('.')[0])))
        instance,result=a[key].get_loadout_component().commit_loadout_acquisition(pending.token)
        require(instance is not None,key+' acquired',str(result));state['instances'][key]=instance
    close(stat(a['N020'],'MoveSpeed'),state['speed']*1.1,'N020 initial 150cm condition includes wall')
    hit('N021',7);hit('N021');hit('N021',7,1)
    damage(a['N021'],enemy('N021',2),1,apply_on_hit_effects=False);hit('N021',7,2)
    hit('N054',10);hit('N054')
    damage(a['N054'],enemy('N054',1),20,apply_on_hit_effects=False);hit('N054',0,1);heal(enemy('N054',1));hit('N054',10,1);heal(enemy('N054',1));hit('N054',0,1)
    consume(a['N066'],'stamina',30)
    damage(a['N066'],enemy('N066'),20,apply_on_hit_effects=False);hit('N066');close(stamina(a['N066']),70,'N066 damaged target leaves opportunity')
    heal(enemy('N066'));hit('N066');close(stamina(a['N066']),75,'N066 restored full target qualifies')
    heal(enemy('N066'));hit('N066');close(stamina(a['N066']),75,'N066 only one bonus per target')
    _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(enemy('N066',1),unreal.ARShieldSpec(amount=5,duration=-1));assert ok
    damage(a['N066'],enemy('N066',1));close(hp(enemy('N066',1)),1000,'N066 shield absorbs primary damage');close(stamina(a['N066']),80,'N066 full HP with shield qualifies')
    consume(a['N036'],'mana',9);hit('N036');consume(a['N036'],'mana',10);hit('N036',18);hit('N036');consume(a['N036'],'mana',10);hit('N036')
    modifier(enemy('N096'),'MagicDefense',25);modifier(enemy('N096',1),'MagicDefense',25)
    damage(enemy('N096'),a['N096'],5,attribute=unreal.ARDamageAttribute.FIRE,apply_on_hit_effects=False)
    damage(enemy('N096'),a['N096'],7,attribute=unreal.ARDamageAttribute.MAGIC,apply_on_hit_effects=False)
    probe=damage(a['N096'],enemy('N096',1),27,attribute=unreal.ARDamageAttribute.MAGIC,apply_on_hit_effects=False,ignore_defense=False,apply_amplification=True)
    require(probe.health_damage<27,'N096 attribute probe distinguishes magic from physical',probe.health_damage);hit('N096',probe.health_damage)
    damage(enemy('N096'),a['N096'],2,attribute=unreal.ARDamageAttribute.FIRE,apply_on_hit_effects=False);hit('N096')
    damage(enemy('N041'),a['N041'],66,apply_on_hit_effects=False);close(hp(a['N041']),34,'N041 threshold HP');close(sh(a['N041']),15,'N041 15 percent shield')
    damage(enemy('N041'),a['N041'],2,apply_on_hit_effects=False);close(sh(a['N041']),13,'N041 no repeat while low')
    heal(a['N041'],10);damage(enemy('N041'),a['N041'],15,ignore_shield=True,apply_on_hit_effects=False);close(sh(a['N041']),13,'N041 reentry blocked during cooldown')
    damage(enemy('N114'),a['N114'],71,apply_on_hit_effects=False);close(hp(a['N114']),39,'N114 heals 10 percent without RecoveryPower');close(sh(a['N114']),30,'N114 shield 30 percent')
    heal(a['N114']);damage(enemy('N114'),a['N114'],71,ignore_shield=True,apply_on_hit_effects=False);close(hp(a['N114']),29,'N114 cooldown stops extra healing')
    close(sh(a['N041.low']),15,'N041 acquired below threshold');close(sh(a['N114.low']),30,'N114 acquired below threshold');close(hp(a['N114.low']),39,'N114 acquired low heals')
    for key in ['N041.dead','N114.dead']:
        damage(enemy(key),a[key],1000,apply_on_hit_effects=False);close(hp(a[key]),0,key+' no resurrection');close(sh(a[key]),0,key+' no shield on death')
    consume(a['N064'],'mana',30)
    for _ in range(3):damage(a['N019'],enemy('N019'))
    damage(a['N019'],enemy('N019'),delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME)
    damage(a['N019'],enemy('N019'),apply_on_hit_effects=False)
    close(hp(enemy('N019',1)),1000,'N019 first three hits and excluded hits do not burst');damage(a['N019'],enemy('N019'))
    for _ in range(4):damage(a['N019.cleanup'],enemy('N019.cleanup'))
    detach('N019.cleanup')
    damage(a['N113'],enemy('N113'),1000);close(hp(enemy('N113')),0,'N113 primary lethal hit');close(hp(enemy('N113',1)),970,'N113 closest chain');close(hp(enemy('N113',2)),970,'N113 second closest chain');close(hp(enemy('N113',3)),1000,'N113 at most two recipients')
    hit('N113.wall');close(hp(enemy('N113.wall',1)),1000,'N113 chain blocked by wall')


def step(t):
    a=state['a']
    def due(label,at):
        if t>=at and label not in state['done']:state['done'].add(label);return True
        return False
    if due('early',.3):
        close(hp(enemy('N019',1)),973,'N019 90 percent burst at 220cm');close(hp(enemy('N019',2)),1000,'N019 excludes 221cm');close(groggy(enemy('N019',1)),90,'N019 extra groggy 10');close(hp(enemy('N019.cleanup',1)),1000,'N019 pending burst cancelled on unregister')
        for _ in range(9):damage(a['N019'],enemy('N019'))
        state['walls']['N113.wall'].destroy_actor();damage(a['N113.wall'],enemy('N113.wall'));close(hp(enemy('N113.wall',1)),970,'N113 blocked path did not consume interval');close(hp(enemy('N113.wall',2)),970,'N113 later clear second recipient')
        damage(a['N113.wall'],enemy('N113.wall'));close(hp(enemy('N113.wall',1)),970,'N113 shared proc interval')
        move(enemy('N020'),(state['x']['N020']+151,0,0))
    if due('one',1):
        close(stat(a['N020'],'MoveSpeed'),state['speed'],'N020 exits at 151cm');move(enemy('N020'),(state['x']['N020']+150,0,0))
    if due('two',2):close(stat(a['N020'],'MoveSpeed'),state['speed']*1.1,'N020 boundary reentry without stacking')
    if due('five',5.3):consume(a['N036'],'mana',10);hit('N036',18)
    if due('six',6.4):
        close(sh(a['N041']),0,'N041 shield six-second expiry')
        for _ in range(3):damage(a['N019'],enemy('N019'))
        close(hp(enemy('N019',1)),973,'N019 cooldown hits were not accumulated')
    if due('seven',7.2):
        damage(a['N019'],enemy('N019'))
        damage(enemy('N064'),a['N064'],1,apply_on_hit_effects=False)
        damage(enemy('N094'),a['N094'],1,apply_on_hit_effects=False)
        damage(enemy('N096'),a['N096'],1,attribute=unreal.ARDamageAttribute.FIRE,apply_on_hit_effects=False)
    if due('eight',8.4):
        close(hp(enemy('N019',1)),946,'N019 requires new fourth hit after cooldown');close(groggy(enemy('N019',1)),80,'N019 repeat groggy');close(sh(a['N094']),0,'N094 recent direct hit blocks first eight-second pulse');close(sh(a['N094.empty']),0,'N094 no nearby enemy skips pulse')
    if due('ten',10.4):
        close(mana(a['N064']),70,'N064 recent direct hit blocks ten-second pulse')
        hit('N076',12);hit('N076');hit('N076.empty')
    if due('eleven',11.5):consume(a['N036'],'mana',10)
    if due('twelve',12.5):
        for i in range(5):move(enemy('N076.expire',i),(state['x']['N076.expire']+800+i*80,0,0))
        modifier(a['N020'],'MoveSpeed',20,unreal.ARStatModifierOperation.ADDITIVE_PERCENT);detach('N020');close(stat(a['N020'],'MoveSpeed'),state['speed']*1.2,'N020 cleanup preserves external modifier')
    if due('fourteen',14.1):hit('N096')
    if due('fifteen',15):
        consume(a['N036'],'mana',10)
        damage(enemy('N064'),a['N064'],1,delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME,apply_on_hit_effects=False)
        damage(enemy('N094'),a['N094'],1,delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME,apply_on_hit_effects=False)
    if due('sixteen',16.4):close(sh(a['N094']),15,'N094 DOT does not reset no-direct-hit window; wall enemy counted')
    if due('eighteen',18.1):hit('N036',18)
    if due('twentyone',21.3):
        close(mana(a['N064']),80,'N064 wall enemy counted and DOT does not reset window')
        hit('N076.expire');hit('N076',12)
        close(sh(a['N041']),0,'N041 stays low after cooldown without automatic shield')
        damage(enemy('N041'),a['N041'],1,ignore_shield=True,apply_on_hit_effects=False);close(sh(a['N041']),0,'N041 low-to-low change does not retrigger')
        heal(a['N041'],20);damage(enemy('N041'),a['N041'],20,ignore_shield=True,apply_on_hit_effects=False);close(sh(a['N041']),15,'N041 recrossing after twenty-second interval triggers')
        for i in range(5):move(enemy('N094',i),(state['x']['N094']+800+i*80,0,0))
    if due('twentyfour',24.3):
        close(sh(a['N094']),0,'N094 expires and absent enemy prevents next pulse')
        consume(a['N036'],'mana',10)
    if due('twentyeight',28):
        _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N064'],unreal.ARShieldSpec(amount=5,duration=-1));assert ok
        damage(enemy('N064'),a['N064'],3,apply_on_hit_effects=False)
    if due('thirty',30.4):
        hit('N036');close(mana(a['N064']),80,'N064 shield-absorbed direct hit resets no-hit window')
        close(sh(a['N114']),0,'N114 low condition does not auto-retrigger after interval')
    if due('final',31.4):
        damage(enemy('N114'),a['N114'],1,ignore_shield=True,apply_on_hit_effects=False);close(sh(a['N114']),0,'N114 still-low HP event does not retrigger')
        heal(a['N114'],20);damage(enemy('N114'),a['N114'],20,ignore_shield=True,apply_on_hit_effects=False);close(sh(a['N114']),30,'N114 new entry after thirty-second interval triggers');close(hp(a['N114']),38,'N114 repeat heal')
        for key in ['N041','N114','N094']:
            _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a[key],unreal.ARShieldSpec(amount=5,duration=-1));assert ok
            detach(key);close(sh(a[key]),5,key+' cleanup preserves external shield')
        for key,instance in state['instances'].items():
            a[key].destroy_actor();require(not instance.is_registered(),key+' owner shutdown cleanup')
        finish(True)


def finish(ok,error=None):
    if state['phase']=='finished':return
    state['phase']='finished';unreal.unregister_slate_post_tick_callback(callback)
    REPORT.write_text(json.dumps({'success':ok,'error':error,'checks':state['checks']},ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('RELIC_RESPONSE_PIE COMPLETE '+str(ok));unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()


def tick(delta):
    try:
        if time.monotonic()-state['started']>110:raise RuntimeError('PIE timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['phase']=='waiting':
            if unreal.GameplayStatics.get_time_seconds(world)<2:return
            state['a']={str(a.tags[0]).removeprefix('response_'):a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseCharacter) if a.tags and str(a.tags[0]).startswith('response_')}
            state['walls']={str(a.tags[0]).removeprefix('response_wall_'):a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.StaticMeshActor) if a.tags and str(a.tags[0]).startswith('response_wall_')}
            for a in state['a'].values():
                a.set_actor_tick_enabled(False);movement=a.get_component_by_class(unreal.CharacterMovementComponent);movement.disable_movement();movement.set_component_tick_enabled(False)
                for name in ['PhysicalDefense','MagicDefense','FireDefense']:modifier(a,name,-stat(a,name))
                modifier(a,'MaxHealth',(100 if isinstance(a,unreal.ARPlayerCharacter) else 1000)-stat(a,'MaxHealth'));heal(a)
                if isinstance(a,unreal.ARPlayerCharacter):
                    a.get_mana_component().set_component_tick_enabled(False);a.get_stamina_component().set_component_tick_enabled(False)
                    modifier(a,'AttackPower',30-stat(a,'AttackPower'));modifier(a,'SpellPower',30-stat(a,'SpellPower'));modifier(a,'RecoveryPower',100)
                else:
                    a.get_component_by_class(unreal.ARStaggerComponent).set_editor_property('bUseGroggyGauge',True);modifier(a,'MaxGroggy',100-stat(a,'MaxGroggy'));a.get_component_by_class(unreal.ARStaggerComponent).reset_groggy_gauge()

            if not (BATCH9 or BATCH10 or BATCH11 or BATCH12 or BATCH13 or BATCH14):state['speed']=stat(state['a']['N020'],'MoveSpeed')
            (initial14 if BATCH14 else initial13 if BATCH13 else initial12 if BATCH12 else initial11 if BATCH11 else initial10 if BATCH10 else initial9 if BATCH9 else initial)();state.update(phase='running',start_world=now())
        elif state['phase']=='running':(step14 if BATCH14 else step13 if BATCH13 else step12 if BATCH12 else step11 if BATCH11 else step10 if BATCH10 else step9 if BATCH9 else step)(now()-state['start_world'])
    except Exception:finish(False,traceback.format_exc())



def initial9():
    a=state['a']
    for key in KEYS:
        pending=a[key].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(batch.base.definition_path(key.split('.')[0])))
        instance,result=a[key].get_loadout_component().commit_loadout_acquisition(pending.token)
        require(instance is not None,key+' acquired',str(result));state['instances'][key]=instance
    for key,bonus in [('N093',36),('N130',90)]:
        hit(key);hit(key);hit(key,i=1);hit(key,bonus)
        for _ in range(6):hit(key,i=1)
    close(groggy(enemy('N130')),75,'N130 extra groggy 25')
    hit('N093.expire')
    for key in ['N116','N116.cleanup']:
        consume(a[key],'mana',50);consume(a[key],'stamina',39);close(mana(a[key]),50,key+' below forty no proc')
        consume(a[key],'stamina',1);close(mana(a[key]),70,key+' forty restores mana twenty');close(sh(a[key]),10,key+' ten percent shield')
        consume(a[key],'stamina',40);close(mana(a[key]),70,key+' cooldown holds single charge')
    for key in ['N118','N118.hold','N118.cleanup']:
        damage(enemy(key),a[key],60,apply_on_hit_effects=False)
        heal(a[key],19)
        if key=='N118':close(hp(enemy(key)),1000,'N118 nineteen percent does not burst')
        heal(a[key],1);heal(a[key],40);heal(a[key],1000)
    close(hp(enemy('N118')),946,'N118 actual twenty percent healing bursts')
    close(hp(enemy('N118',1)),946,'N118 includes 220cm');close(hp(enemy('N118',2)),1000,'N118 excludes 221cm')
    close(hp(enemy('N118.hold')),1000,'N118 without enemy stores charge')
    detach('N118.cleanup')
    for i in range(4):damage(a['N117'],enemy('N117',i),1000)
    close(stat(a['N117'],'AttackSpeed'),120,'N117 four additive five-percent stacks');close(sh(a['N117']),15,'N117 fourth stack grants shield once')
    modifier(enemy('N122'),'PhysicalDefense',25);hit('N122',54)
    modifier(enemy('N122',1),'PhysicalDefense',25);modifier(enemy('N122',1),'OverallDamageReduction',50)
    hit('N122',i=1)
    a['N124'].get_stats_component().set_editor_property('MaxEvasion',100)
    close(stat(a['N124'],'Evasion'),12,'N124 owned evasion twelve percentage points')
    modifier(a['N124'],'Evasion',88);consume(a['N124'],'stamina',40)
    result=damage(enemy('N124'),a['N124'],apply_evasion=True,apply_on_hit_effects=False)
    require(result.outcome==unreal.ARDamageOutcome.EVADED,'N124 probabilistic evasion fixture')
    close(stamina(a['N124']),80,'N124 evasion restores twenty stamina');close(stat(a['N124'],'DirectDamageAmplification'),30,'N124 evasion grants thirty damage amplification')
    damage(enemy('N124'),a['N124'],apply_evasion=True,apply_on_hit_effects=False);close(stamina(a['N124']),80,'N124 five-second interval')


def step9(t):
    a=state['a']
    def due(label,at):
        if t>=at and label not in state['done']:state['done'].add(label);return True
        return False
    if due('three',3.3):
        hit('N122',27,i=1)
        damage(a['N117'],enemy('N117',4),1000);close(stat(a['N117'],'AttackSpeed'),120,'N117 capped at four');close(sh(a['N117']),15,'N117 refresh does not duplicate shield')
        move(enemy('N118.hold'),(state['x']['N118.hold']+220,0,0))
    if due('four',4.5):
        close(stat(a['N124'],'DirectDamageAmplification'),0,'N124 four-second buff expires')
        close(hp(enemy('N118.hold')),1000,'N118 blocked enemy does not discharge')
        state['walls']['N118.hold'].destroy_actor()
        _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N116.cleanup'],unreal.ARShieldSpec(amount=5,duration=-1));assert ok
        detach('N116.cleanup');close(sh(a['N116.cleanup']),5,'N116 cleanup preserves external shield')
    if due('five',5.5):
        close(mana(a['N116']),90,'N116 stored charge auto-procs after five seconds')
        close(hp(enemy('N118.hold')),946,'N118 stored charge releases when visible enemy arrives')
        damage(enemy('N124'),a['N124'],apply_evasion=True,apply_on_hit_effects=False);close(stamina(a['N124']),100,'N124 ready after five-second interval')
        close(hp(enemy('N118.cleanup')),946,'N118 cleanup cancels pending charge')
    if due('six',6.4):
        for key,bonus in [('N093',36),('N130',90)]:
            hit(key,i=1);hit(key,i=1);hit(key,bonus,i=1)
        hit('N093.expire');hit('N093.expire')
        close(sh(a['N117']),0,'N117 first shield expires even when speed was refreshed')
        close(stat(a['N117'],'AttackSpeed'),120,'N117 last kill refreshes speed duration')
    if due('seven',7):hit('N093.expire',36)
    if due('ten',10):
        close(stat(a['N117'],'AttackSpeed'),100,'N117 speed stacks end after last kill plus six seconds')
        for i in range(5,9):damage(a['N117'],enemy('N117',i),1000)
        close(stat(a['N117'],'AttackSpeed'),120,'N117 new stack period');close(sh(a['N117']),15,'N117 shield may trigger again after stacks end')
    if due('eleven',11.6):
        close(hp(enemy('N118')),892,'N118 stored one-charge cooldown auto-discharge')
        heal(a['N118'],1000)
        consume(a['N116'],'mana',50);unreal.ARResourceBlueprintLibrary.restore_stamina(a['N116'],100,unreal.ARSourceInfo());consume(a['N116'],'stamina',85)
        close(mana(a['N116']),60,'N116 large consumption procs once immediately')
        consume(a['N124'],'stamina',20)
        spec=unreal.ARStatModifierSpec(stat_type=enum('Evasion'),value=0);spec.set_editor_property('bGuaranteeEvasion',True)
        _,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(a['N124'],spec);assert ok
        damage(enemy('N124'),a['N124'],apply_evasion=True,apply_on_hit_effects=False)
        close(stamina(a['N124']),80,'N124 guaranteed evasion excluded');close(stat(a['N124'],'DirectDamageAmplification'),0,'N124 guaranteed evasion grants no buff')
    if due('thirteen',13):
        for key in ['N093','N130']:hit(key)
        modifier(a['N117'],'AttackSpeed',10,unreal.ARStatModifierOperation.ADDITIVE_PERCENT)
        _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N117'],unreal.ARShieldSpec(amount=5,duration=-1));assert ok
        detach('N117');close(stat(a['N117'],'AttackSpeed'),110,'N117 cleanup preserves external attack speed');close(sh(a['N117']),5,'N117 cleanup preserves external shield')
    if due('seventeen',17.3):
        for key in ['N093','N130']:hit(key)
        close(mana(a['N116']),80,'N116 excess capped to one held forty-charge')
        close(hp(enemy('N118.hold')),946,'N118 absent-enemy excess was discarded after storing one charge')
    if due('final',21.5):
        hit('N093',36);hit('N130',90)
        close(hp(enemy('N118')),892,'N118 overheal does not add charge')
        modifier(a['N124'],'Evasion',3)
        detach('N124');close(stat(a['N124'],'Evasion'),91,'N124 removal preserves external evasion modifiers')
        for key,instance in state['instances'].items():a[key].destroy_actor();require(not instance.is_registered(),key+' owner cleanup')
        finish(True)


def initial10():
    a=state['a']
    for key in KEYS:
        modifier(a[key],'DirectDamageAmplification',-stat(a[key],'DirectDamageAmplification'))
        if key.startswith('N072'):
            modifier(a[key],'MaxMana',100-stat(a[key],'MaxMana'));unreal.ARResourceBlueprintLibrary.restore_mana(a[key],1000,unreal.ARSourceInfo());consume(a[key],'mana',50)
        pending=a[key].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(batch.base.definition_path(key.split('.')[0])))
        instance,result=a[key].get_loadout_component().commit_loadout_acquisition(pending.token)
        require(instance is not None,key+' acquired',str(result));state['instances'][key]=instance
    close(stat(a['N022'],'DirectDamageAmplification'),0,'N022 acquisition waits three seconds')
    modifier(a['N022.cleanup'],'DirectDamageAmplification',7);modifier(a['N022.pending'],'DirectDamageAmplification',7);detach('N022.pending')


def step10(t):
    a=state['a']
    def due(label,at):
        if t>=at and label not in state['done']:state['done'].add(label);return True
        return False
    if due('two',2.3):
        close(mana(a['N072']),53,'N072 at exactly 50 percent and 600cm includes enemy behind wall')
        close(mana(a['N072.empty']),50,'N072 enemy 601cm away excluded')
        close(mana(a['N072.cleanup']),53,'N072 first pulse');detach('N072.cleanup')
        consume(a['N072'],'mana',2)
        damage(enemy('N022'),a['N022'],delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME,apply_on_hit_effects=False)
    if due('before_three',2.8):close(stat(a['N022'],'DirectDamageAmplification'),0,'N022 not early')
    if due('three',3.3):
        close(stat(a['N022'],'DirectDamageAmplification'),15,'N022 active after three seconds; DOT does not reset')
        close(stat(a['N022.pending'],'DirectDamageAmplification'),7,'N022 unregister cancels pending application')
        close(stat(a['N022.cleanup'],'DirectDamageAmplification'),22,'N022 boost coexists with external modifier')
        detach('N022.cleanup');close(stat(a['N022.cleanup'],'DirectDamageAmplification'),7,'N022 removal preserves external modifier')
        damage(enemy('N022'),a['N022'],apply_on_hit_effects=False);close(stat(a['N022'],'DirectDamageAmplification'),0,'N022 direct hit removes boost immediately')
    if due('four',4.3):
        close(mana(a['N072']),51,'N072 above half mana does not heal');consume(a['N072'],'mana',1)
        move(a['N072'],(state['x']['N072']+300,0,0));move(enemy('N072.empty'),(state['x']['N072.empty']+600,0,0))
        _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N022'],unreal.ARShieldSpec(amount=10,duration=-1));assert ok
        damage(enemy('N022'),a['N022'],2,apply_on_hit_effects=False);close(sh(a['N022']),8,'N022 shield-only direct damage resets pending timer')
    if due('six',6.4):
        close(stat(a['N022'],'DirectDamageAmplification'),0,'N022 repeated direct hit replaces timer')
        close(mana(a['N072']),53,'N072 moving still allows recovery')
        close(mana(a['N072.empty']),53,'N072 moving enemy from 601 to 600 enables recovery')
        close(mana(a['N072.cleanup']),53,'N072 unregister cancels future recovery')
        consume(a['N072'],'mana',5)
        for i in range(5):move(enemy('N072',i),(state['x']['N072']+1500+i*100,0,0))
    if due('seven',7.6):
        close(stat(a['N022'],'DirectDamageAmplification'),15,'N022 re-enables three seconds after most recent direct hit')
        r=damage(a['N022'],enemy('N022'),100,apply_on_hit_effects=False,apply_amplification=True);close(r.health_damage,115,'N022 actual direct damage gains fifteen percent')
        r=damage(a['N022'],enemy('N022'),100,delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME,apply_on_hit_effects=False,apply_amplification=True);close(r.health_damage,100,'N022 direct bonus does not amplify DOT')
        damage(enemy('N022'),a['N022'],delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME,apply_on_hit_effects=False);close(stat(a['N022'],'DirectDamageAmplification'),15,'N022 received DOT keeps active boost')
    if due('eight',8.4):
        close(mana(a['N072']),48,'N072 no nearby enemy prevents recovery')
        move(enemy('N072'),(state['x']['N072']+900,0,0))
    if due('ten',10.4):
        close(mana(a['N072']),51,'N072 recovery may cross above half then stops')
        damage(a['N072'],enemy('N072'),1000,apply_on_hit_effects=False);consume(a['N072'],'mana',5)
        damage(enemy('N022.cleanup'),a['N022.cleanup'],apply_on_hit_effects=False);close(stat(a['N022.cleanup'],'DirectDamageAmplification'),7,'N022 unbound handler leaves external modifier alone')
    if due('final',12.4):
        close(mana(a['N072']),46,'N072 dead nearby enemy does not count')
        close(stat(a['N022'],'DirectDamageAmplification'),15,'N022 long active period does not stack')
        for key,instance in state['instances'].items():a[key].destroy_actor();require(not instance.is_registered(),key+' owner cleanup')
        finish(True)


def initial11():
    a=state['a']
    for key in KEYS:
        pending=a[key].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(batch.base.definition_path(key.split('.')[0])))
        instance,result=a[key].get_loadout_component().commit_loadout_acquisition(pending.token)
        require(instance is not None,key+' acquired',str(result));state['instances'][key]=instance
    damage(enemy('N123'),a['N123']);close(sh(a['N123']),25,'N123 quarter HP shield');close(hp(enemy('N123')),955,'N123 magic counter')
    damage(enemy('N123'),a['N123']);close(sh(a['N123']),24,'N123 shield-only hit does not retrigger')
    damage(enemy('N123'),a['N123'],5,ignore_shield=True,delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME);close(sh(a['N123']),24,'N123 DOT excludes counter')
    damage(enemy('N123.wall'),a['N123.wall']);close(sh(a['N123.wall']),0,'N123 blocked counter gives no shield');close(hp(enemy('N123.wall')),1000,'N123 wall blocks counter')
    state['walls']['N123.wall'].destroy_actor();damage(enemy('N123.wall'),a['N123.wall']);close(sh(a['N123.wall']),25,'N123 impossible counter does not consume cooldown')
    damage(enemy('N123.dead'),a['N123.dead'],1000);close(hp(a['N123.dead']),0,'N123 lethal hit');close(sh(a['N123.dead']),0,'N123 no protection after death');close(hp(enemy('N123.dead')),1000,'N123 no counter after death')
    close(stat(a['N125'],'OverallDamageReduction'),20,'N125 independent twenty reduction')
    for key in ['N126','N126.empty','N126.wall','N126.guaranteed']:
        close(stat(a[key],'Evasion'),10,key+' owned evasion ten');damage(enemy(key),a[key],40,apply_on_hit_effects=False)
        a[key].get_stats_component().set_editor_property('MaxEvasion',100);modifier(a[key],'Evasion',90)
    spec=unreal.ARStatModifierSpec(stat_type=enum('Evasion'));spec.set_editor_property('bGuaranteeEvasion',True);_,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(a['N126.guaranteed'],spec);assert ok
    for key in ['N126','N126.empty','N126.wall','N126.guaranteed']:damage(enemy(key),a[key],apply_evasion=True,apply_on_hit_effects=False)
    close(hp(a['N126']),70,'N126 healing ten percent without RecoveryPower multiplier');close(hp(enemy('N126',1)),949,'N126 chooses nearest different enemy');close(hp(enemy('N126')),1000,'N126 does not force attacker as target')
    for key in ['N126.empty','N126.wall','N126.guaranteed']:close(hp(a[key]),60,key+' impossible or guaranteed counter gives no heal')
    damage(enemy('N126'),a['N126'],apply_evasion=True,apply_on_hit_effects=False);close(hp(a['N126']),70,'N126 six-second interval')
    for key in ['N128','N128.manual','N128.expire','N128.cleanup']:close(sh(a[key]),35,key+' immediate acquisition shield')
    _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N128'],unreal.ARShieldSpec(amount=5,duration=-1));assert ok
    damage(enemy('N128'),a['N128'],35);close(sh(a['N128']),5,'N128 remaining external shield prevents explosion');close(hp(enemy('N128')),1000,'N128 total shield has not broken')
    damage(enemy('N128'),a['N128'],5);close(hp(enemy('N128')),934,'N128 shield damage break wave');close(hp(enemy('N128',1)),934,'N128 260cm included');close(hp(enemy('N128',2)),1000,'N128 261cm excluded')
    _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N128'],unreal.ARShieldSpec(amount=5,duration=-1));assert ok;damage(enemy('N128'),a['N128'],5);close(hp(enemy('N128')),934,'N128 twelve-second interval')
    unreal.ARResourceBlueprintLibrary.remove_shield(a['N128.manual'],state['instances']['N128.manual'].get_editor_property('LatestShield'));close(hp(enemy('N128.manual')),1000,'N128 manual removal does not explode')
    _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N128.cleanup'],unreal.ARShieldSpec(amount=5,duration=-1));assert ok;detach('N128.cleanup');close(sh(a['N128.cleanup']),5,'N128 cleanup preserves external shield')
    for key in ['N129','N129.cleanup']:
        consume(a[key],'mana',40);consume(a[key],'stamina',40)
        for _ in range(3):damage(a[key],enemy(key))
    detach('N129.cleanup')
    for key in ['N132','N132.empty','N132.wall']:consume(a[key],'stamina',40)
    damage(a['N132'],enemy('N132',1),950,apply_on_hit_effects=False);damage(a['N132'],enemy('N132'),1000)
    close(hp(enemy('N132',1)),0,'N132 wave kills other enemy');close(hp(enemy('N132',2)),1000,'N132 wave kill does not chain');close(hp(enemy('N132',3)),1000,'N132 261cm from kill excluded');close(stamina(a['N132']),60,'N132 enemy presence checked before wave kills it')
    damage(a['N132.empty'],enemy('N132.empty'),1000);close(stamina(a['N132.empty']),85,'N132 isolated kill restores twenty-five stamina')
    damage(a['N132.wall'],enemy('N132.wall'),1000);close(stamina(a['N132.wall']),60,'N132 enemy behind wall still prevents isolated reward');close(hp(enemy('N132.wall',1)),1000,'N132 wave damage respects wall')
    damage(a['N132.empty'],enemy('N132.empty',1),1000);close(stamina(a['N132.empty']),85,'N132 four-second interval')


def step11(t):
    a=state['a']
    def due(label,at):
        if t>=at and label not in state['done']:state['done'].add(label);return True
        return False
    if due('counter',.4):
        close(hp(enemy('N129')),931,'N129 three hits plus magic wave');close(hp(enemy('N129',1)),934,'N129 center is third struck enemy and 240cm included');close(hp(enemy('N129',2)),1000,'N129 241cm excluded')
        close(mana(a['N129']),75,'N129 mana recovery fifteen');close(stamina(a['N129']),75,'N129 stamina recovery fifteen')
        close(hp(enemy('N129.cleanup')),997,'N129 unregister cancels pending wave');close(mana(a['N129.cleanup']),60,'N129 unregister cancels pending recovery')
        for _ in range(3):damage(a['N129'],enemy('N129'))
        damage(a['N129'],enemy('N129'),delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME);damage(a['N129'],enemy('N129'),apply_on_hit_effects=False)
    if due('five',5.5):
        damage(a['N129'],enemy('N129'));close(mana(a['N129']),75,'N129 cooldown hits were not counted')
        damage(a['N129'],enemy('N129'));damage(a['N129'],enemy('N129'))
        damage(a['N132.empty'],enemy('N132.empty',2),1000);close(stamina(a['N132.empty']),100,'N132 new isolated kill after interval')
    if due('six',6.4):
        close(mana(a['N129']),90,'N129 new three-hit cycle');close(hp(enemy('N129',1)),868,'N129 second wave')
        for key in ['N126.empty','N126.wall']:
            if key=='N126.empty':move(enemy(key),(state['x'][key]+600,0,0))
            else:state['walls'][key].destroy_actor()
            damage(enemy(key),a[key],apply_evasion=True,apply_on_hit_effects=False);close(hp(a[key]),70,key+' first valid counter was not put on cooldown');close(hp(enemy(key)),949,key+' valid nearest counter')
        damage(enemy('N126'),a['N126'],10,apply_on_hit_effects=False);damage(enemy('N126'),a['N126'],apply_evasion=True,apply_on_hit_effects=False);close(hp(a['N126']),70,'N126 can proc again after six seconds')
    if due('before_eight',7.7):close(sh(a['N125']),0,'N125 no early shield')
    if due('eight',8.4):
        for key in ['N125','N125.once','N125.cleanup']:close(sh(a[key]),35,key+' shield after eight seconds')
        damage(enemy('N125'),a['N125'],10);close(sh(a['N125']),27,'N125 shield-only direct damage rearms')
        damage(enemy('N125.once'),a['N125.once'],5,ignore_shield=True,delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME)
        _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N125.cleanup'],unreal.ARShieldSpec(amount=5,duration=-1));assert ok
        modifier(a['N125.cleanup'],'OverallDamageReduction',10);close(stat(a['N125.cleanup'],'OverallDamageReduction'),28,'N125 independent layer multiplies external reduction')
        detach('N125.cleanup');close(sh(a['N125.cleanup']),5,'N125 cleanup preserves external shield');close(stat(a['N125.cleanup'],'OverallDamageReduction'),10,'N125 cleanup preserves external reduction')
        damage(enemy('N125.cleanup'),a['N125.cleanup'],10,ignore_shield=True);close(hp(a['N125.cleanup']),91,'N125 native reduction removal')
    if due('ten',10.5):
        _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N123'],unreal.ARShieldSpec(amount=5,duration=-1));assert ok
        damage(enemy('N123'),a['N123'],1,ignore_shield=True);close(sh(a['N123']),30,'N123 ten-second interval reopens')
        modifier(a['N126'],'Evasion',3);detach('N126');close(stat(a['N126'],'Evasion'),93,'N126 cleanup preserves external evasion')
    if due('twelve',12.5):
        close(sh(a['N128.expire']),0,'N128 shield expires at twelve seconds');close(hp(enemy('N128.expire')),1000,'N128 expiration does not explode')
        _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N128'],unreal.ARShieldSpec(amount=5,duration=-1));assert ok;damage(enemy('N128'),a['N128'],5);close(hp(enemy('N128')),868,'N128 second break after twelve seconds')
    if due('fifteen',15):damage(enemy('N125'),a['N125'],10,ignore_shield=True)
    if due('nineteen',19):
        close(sh(a['N125']),27,'N125 no shield while interval is active')
        _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N128'],unreal.ARShieldSpec(amount=5,duration=-1));assert ok
    if due('twenty',20.5):
        close(sh(a['N128']),40,'N128 twenty-second renewal preserves external shield');close(sh(a['N128.manual']),35,'N128 manual removal does not stop periodic renewal');close(sh(a['N128.cleanup']),5,'N128 unregister cancels periodic renewal')
        close(sh(a['N125.once']),0,'N125 first shield expired')
    if due('before_twentyfour',23.6):close(sh(a['N125']),0,'N125 respects full sixteen-second interval')
    if due('final',24.8):
        close(sh(a['N125']),35,'N125 new direct hit rearms after both gates');close(sh(a['N125.once']),0,'N125 no repeat without new direct hit; DOT does not rearm');close(sh(a['N125.cleanup']),5,'N125 unregister stops pending shield')
        for key in ['N123','N128']:
            if key=='N128':close(sh(a[key]),40,key+' before cleanup')
            detach(key);close(sh(a[key]),5,key+' owned shield cleanup preserves external shield')
        for key,instance in state['instances'].items():a[key].destroy_actor();require(not instance.is_registered(),key+' owner cleanup')
        finish(True)


def cast12(key):
    a=state['a'][key];before=mana(a);status,_=a.get_loadout_component().handle_active_relic_slot_input(1,1)
    require(status.result==unreal.ARRequestResult.SUCCESS,key+' native active cast',str(status));close(mana(a),before-28,key+' mana cost paid once')
    close(a.get_action_component().get_active_action_count(),1,key+' five-second action kept active');require(not a.get_action_component().is_basic_movement_blocked(),key+' basic movement allowed')
    status,_=a.get_loadout_component().handle_active_relic_slot_input(1,1);require(status.result!=unreal.ARRequestResult.SUCCESS,key+' repeated cast blocked');close(mana(a),before-28,key+' blocked cast does not pay cost')


def initial12():
    a=state['a'];state['speeds']={key:stat(enemy(key),'MoveSpeed') for key in KEYS}
    state['stun']=unreal.GameplayTag();require(state['stun'].import_text('(TagName="Status.Stun")'),'Stun tag')
    for key in KEYS:
        pending=a[key].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(batch.base.definition_path(key.split('.')[0])));instance,result=a[key].get_loadout_component().commit_loadout_acquisition(pending.token)
        require(instance is not None,key+' acquired',str(result));state['instances'][key]=instance
        if key.startswith(('N057','N098')):
            a[key].get_stats_component().set_editor_property('MaxEvasion',100);modifier(a[key],'Evasion',100-stat(a[key],'Evasion'))
        else:cast12(key)
    pending=a['N057.combine'].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(batch.base.definition_path('N098')));instance,result=a['N057.combine'].get_loadout_component().commit_loadout_acquisition(pending.token);require(instance is not None,'Combined N098 acquired');state['combined_instance']=instance
    for key in ['N057.guaranteed','N098.guaranteed']:
        spec=unreal.ARStatModifierSpec(stat_type=enum('Evasion'));spec.set_editor_property('bGuaranteeEvasion',True);_,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(a[key],spec);assert ok
    for key in [k for k in KEYS if k.startswith(('N057','N098'))]:damage(enemy(key),a[key],apply_evasion=True,apply_on_hit_effects=False)
    close(stat(enemy('N057'),'MoveSpeed'),state['speeds']['N057']*.9,'N057 ten percent slow on attacker')
    close(stat(enemy('N057',1),'MoveSpeed'),state['speeds']['N057'],'N057 excludes other nearby enemy')
    close(stat(enemy('N098'),'MoveSpeed'),state['speeds']['N098']*.85,'N098 fifteen percent slow')
    close(stat(enemy('N098',1),'MoveSpeed'),state['speeds']['N098']*.85,'N098 180cm included');close(stat(enemy('N098',2),'MoveSpeed'),state['speeds']['N098'],'N098 181cm excluded')
    close(stat(enemy('N057.combine'),'MoveSpeed'),state['speeds']['N057.combine']*.75,'Different slow relics add to twenty-five percent')
    for key in ['N057.guaranteed','N098.guaranteed','N057.wall','N098.wall']:close(stat(enemy(key),'MoveSpeed'),state['speeds'][key],key+' guaranteed evasion or wall excluded')
    for key in ['N057','N098']:damage(enemy(key),a[key],apply_evasion=True,apply_on_hit_effects=False)
    close(stat(enemy('N057'),'MoveSpeed'),state['speeds']['N057']*.9,'N057 no stacking during interval')
    for key in ['N119','N119.cancel','N119.cleanup','N119.dead']:close(hp(enemy(key)),1000,key+' first wave delayed one second')


def step12(t):
    a=state['a']
    def due(label,at):
        if t>=at and label not in state['done']:state['done'].add(label);return True
        return False
    if due('first',1.3):
        for key in ['N119','N119.cancel','N119.cleanup','N119.dead']:close(hp(enemy(key)),973,key+' first wave damage');require(enemy(key).get_status_effect_component().has_status(state['stun']),key+' first wave stuns')
        close(hp(enemy('N119',1)),973,'N119 250cm included');close(hp(enemy('N119',2)),1000,'N119 251cm excluded')
        move(a['N119'],(state['x']['N119']+400,0,0))
        a['N119.cancel'].get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL);close(a['N119.cancel'].get_action_component().get_active_action_count(),0,'N119 cancellation ends action')
        detach('N119.cleanup');damage(enemy('N119.dead'),a['N119.dead'],1000,apply_on_hit_effects=False);close(a['N119.dead'].get_action_component().get_active_action_count(),0,'N119 owner death cancels action')
        modifier(enemy('N057.combine'),'MoveSpeed',-20,unreal.ARStatModifierOperation.ADDITIVE_PERCENT);detach('N057.combine');close(stat(enemy('N057.combine'),'MoveSpeed'),state['speeds']['N057.combine']*.8,'Slow cleanup preserves external modifier')
        for key in ['N057.wall','N098.wall']:
            state['walls'][key].destroy_actor();damage(enemy(key),a[key],apply_evasion=True,apply_on_hit_effects=False);close(stat(enemy(key),'MoveSpeed'),state['speeds'][key]*(.9 if key.startswith('N057') else .85),key+' invalid target did not consume interval')
    if due('second',2.3):
        close(hp(enemy('N119')),973,'N119 follows moving owner and leaves old area');close(hp(enemy('N119',1)),946,'N119 second wave damage');close(hp(enemy('N119',2)),973,'N119 newly nearby enemy enters wave')
        require(not enemy('N119',1).get_status_effect_component().has_status(state['stun']),'N119 later waves do not stun')
        for key in ['N057','N098']:close(stat(enemy(key),'MoveSpeed'),state['speeds'][key],key+' two-second slow expires')
    if due('third',3.5):
        for key in ['N057.wall','N098.wall']:close(stat(enemy(key),'MoveSpeed'),state['speeds'][key],key+' delayed slow expires')
        for key in ['N057','N098']:damage(enemy(key),a[key],apply_evasion=True,apply_on_hit_effects=False);close(stat(enemy(key),'MoveSpeed'),state['speeds'][key],key+' interval still blocks after slow expiry')
    if due('five',5.5):
        damage(enemy('N057'),a['N057'],apply_evasion=True,apply_on_hit_effects=False);close(stat(enemy('N057'),'MoveSpeed'),state['speeds']['N057']*.9,'N057 reactivates after five seconds')
        close(hp(enemy('N119',1)),865,'N119 exactly five waves');close(hp(enemy('N119',2)),892,'N119 four waves after entering area');close(a['N119'].get_action_component().get_active_action_count(),0,'N119 fifth wave ends action normally')
        for key in ['N119.cancel','N119.cleanup','N119.dead']:close(hp(enemy(key)),973,key+' no wave after cancellation or shutdown')
    if due('six',6.5):
        damage(enemy('N098'),a['N098'],apply_evasion=True,apply_on_hit_effects=False);close(stat(enemy('N098'),'MoveSpeed'),state['speeds']['N098']*.85,'N098 reactivates after six seconds')
        detach('N057');close(stat(enemy('N057'),'MoveSpeed'),state['speeds']['N057'],'N057 cleanup removes own active slow');detach('N098');close(stat(enemy('N098'),'MoveSpeed'),state['speeds']['N098'],'N098 cleanup removes own area slows')
    if due('final',7):
        close(hp(enemy('N119',1)),865,'N119 no sixth wave')
        for key,instance in state['instances'].items():a[key].destroy_actor();require(not instance.is_registered(),key+' owner cleanup')
        require(not state['combined_instance'].is_registered(),'Combined item owner cleanup');finish(True)


def cast13(key):
    a=state['a'][key];typ=key.split('.')[0];m=mana(a);st=stamina(a)
    result,_=a.get_loadout_component().handle_active_relic_slot_input(1,1);require(result.result==unreal.ARRequestResult.SUCCESS,key+' native active cast',str(result))
    close(mana(a),m-batch.BATCH12_ACTIVE[typ][2],key+' mana paid once');close(stamina(a),st-batch.BATCH12_ACTIVE[typ][3],key+' stamina paid once')
    close(a.get_action_component().get_active_action_count(),0,key+' action ends immediately');require(not a.get_action_component().is_basic_movement_blocked(),key+' movement allowed')
    result,_=a.get_loadout_component().handle_active_relic_slot_input(1,1);require(result.result!=unreal.ARRequestResult.SUCCESS,key+' repeat blocked by cooldown');close(mana(a),m-batch.BATCH12_ACTIVE[typ][2],key+' blocked cast mana unchanged')


def initial13():
    a=state['a'];state['root']=unreal.GameplayTag();require(state['root'].import_text('(TagName="Status.Root")'),'Root tag')
    modifier(enemy('N083'),'DamageOverTimeReduction',50);modifier(enemy('N083'),'DirectDamageReduction',90)
    modifier(enemy('N106',1),'Tenacity',50);modifier(enemy('N106',3),'DirectDamageReduction',100)
    for key in KEYS:
        modifier(a[key],'MaxMana',100-stat(a[key],'MaxMana'));unreal.ARResourceBlueprintLibrary.restore_mana(a[key],1000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_stamina(a[key],1000,unreal.ARSourceInfo())
        pending=a[key].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(batch.base.definition_path(key.split('.')[0])));instance,result=a[key].get_loadout_component().commit_loadout_acquisition(pending.token);require(instance is not None,key+' acquired',str(result));state['instances'][key]=instance
        if key.endswith('.noaim'):
            a[key].clear_aim_world_location();m=mana(a[key]);st=stamina(a[key]);result,_=a[key].get_loadout_component().handle_active_relic_slot_input(1,1)
            require(result.result!=unreal.ARRequestResult.SUCCESS,key+' unavailable aim blocks before transaction');close(mana(a[key]),m,key+' no aim keeps mana');close(stamina(a[key]),st,key+' no aim keeps stamina');close(a[key].get_action_component().get_active_action_count(),0,key+' no leaked action')
        aim=250 if key.endswith('.inside') else 1200;require(a[key].set_aim_world_location(unreal.Vector(state['x'][key]+aim,0,0)),key+' aim setter')
        cast13(key);point=instance.get_editor_property('AreaCenter');expected=290 if key.endswith('.wall') else 250 if key.endswith('.inside') else 600 if key.startswith('N127') else 450
        close(point.x,state['x'][key]+expected,key+' placement honors aim, range and first wall');close(point.y,0,key+' placement XY plane')
        if key.endswith('.wall'):close(instance.get_editor_property('AreaTraceOrigin').x,state['x'][key]+289.5,key+' LOS starts outside wall while range center remains at impact')
    close(hp(enemy('N106')),979,'N106 immediate physical seventy-percent damage');close(hp(enemy('N106',1)),979,'N106 200cm included');close(hp(enemy('N106',2)),1000,'N106 201cm excluded');close(hp(enemy('N106',3)),1000,'N106 blocked damage')
    require(enemy('N106').get_status_effect_component().has_status(state['root']),'N106 roots applied damage');require(not enemy('N106',3).get_status_effect_component().has_status(state['root']),'N106 blocked damage does not root')
    close(hp(enemy('N106.wall')),979,'N106 front side of wall can be hit');close(hp(enemy('N106.wall',1)),1000,'N106 cannot damage through wall');close(hp(enemy('N106.wall',2)),979,'N106 wall-centered 200cm included');close(hp(enemy('N106.wall',3)),1000,'N106 wall-centered 201cm excluded')
    for key in ['N083','N127']:close(hp(enemy(key)),1000,key+' first tick waits one second')


def step13(t):
    a=state['a']
    def due(label,at):
        if t>=at and label not in state['done']:state['done'].add(label);return True
        return False
    if state.get('pause_started'):
        if time.monotonic()-state['pause_started']<.3:return
        close(now(),state['pause_world'],'World clock and item timers pause');require(unreal.GameplayStatics.set_game_paused(a['N083'],False),'Unpause');state['pause_started']=None
    if due('pause',.4):
        state['pause_world']=now();state['pause_started']=time.monotonic();require(unreal.GameplayStatics.set_game_paused(a['N083'],True),'Pause');return
    if due('first',1.3):
        close(hp(enemy('N083')),996,'N083 fire DOT uses DOT reduction, not direct reduction');close(hp(enemy('N083',1)),991,'N083 150cm included');close(hp(enemy('N083',2)),1000,'N083 151cm excluded')
        close(hp(enemy('N127')),961,'N127 magic one-hundred-thirty-percent first tick');close(hp(enemy('N127',1)),961,'N127 300cm included');close(hp(enemy('N127',2)),1000,'N127 301cm excluded')
        require(enemy('N127').get_status_effect_component().has_status(state['root']),'N127 first tick roots')
        require(enemy('N106').get_status_effect_component().has_status(state['root']),'N106 two-second root still active');require(not enemy('N106',1).get_status_effect_component().has_status(state['root']),'N106 tenacity halves duration')
        for typ,amount in [('N083',9),('N127',39)]:
            key=typ+'.wall';close(hp(enemy(key)),1000-amount,key+' front-side wall damage');close(hp(enemy(key,1)),1000,key+' back side blocked');close(hp(enemy(key,2)),1000-amount,key+' exact wall-centered radius');close(hp(enemy(key,3)),1000,key+' outside wall-centered radius')
            key=typ+'.cleanup';close(hp(enemy(key)),1000-amount,key+' first tick');detach(key)
        move(enemy('N083',1),(state['x']['N083']+1000,0,0));modifier(enemy('N083'),'DamageOverTimeReduction',50)
        for key in ['N083','N127']:move(a[key],(state['x'][key]+1400,0,0));a[key].set_aim_world_location(unreal.Vector(state['x'][key]+1800,300,0))
    if due('second',2.3):
        close(hp(enemy('N083')),996,'N083 reads current DOT reduction each tick');close(hp(enemy('N083',1)),991,'N083 exiting field stops damage')
        close(hp(enemy('N127')),922,'N127 fixed area survives owner movement and new aim');require(not enemy('N106').get_status_effect_component().has_status(state['root']),'N106 root expires')
        modifier(enemy('N083'),'DamageOverTimeReduction',-50);move(enemy('N083',1),(state['x']['N083']+600,0,0))
    if due('after_root',2.8):require(not enemy('N127').get_status_effect_component().has_status(state['root']),'N127 later ticks do not refresh root')
    if due('third',3.4):
        close(hp(enemy('N083')),992,'N083 exactly three DOT ticks');close(hp(enemy('N083',1)),982,'N083 reentering field allows later tick');close(hp(enemy('N127')),883,'N127 third magic tick')
        for key,amount in [('N083.cleanup',9),('N127.cleanup',39)]:close(hp(enemy(key)),1000-amount,key+' unregistration cancels future ticks')
    if due('final',4.6):
        close(hp(enemy('N083')),992,'N083 no fourth DOT tick');close(hp(enemy('N127')),844,'N127 exactly four magic ticks');require(not enemy('N127').get_status_effect_component().has_status(state['root']),'N127 root only on first tick')
        for key in ['N083','N127']:
            close(state['instances'][key].get_editor_property('AreaCenter').x,state['x'][key]+(600 if key=='N127' else 450),key+' area remains at cast position')
        for key,instance in state['instances'].items():a[key].destroy_actor();require(not instance.is_registered(),key+' owner shutdown')
        finish(True)


def cast14(key,success=True):
    a=state['a'][key];typ=key.split('.')[0];m=mana(a);st=stamina(a);result,_=a.get_loadout_component().handle_active_relic_slot_input(1,1)
    require((result.result==unreal.ARRequestResult.SUCCESS)==success,key+' native cast result',str(result))
    close(a.get_action_component().get_active_action_count(),0,key+' immediate action end')
    if success:
        close(mana(a),m-batch.ACTIVE[typ][1]+(15 if key=='N120.kill' else 0),key+' mana paid once');close(stamina(a),st-batch.ACTIVE[typ][2]+(20 if key=='N120.kill' else 0),key+' stamina paid once')
        result,_=a.get_loadout_component().handle_active_relic_slot_input(1,1);require(result.result!=unreal.ARRequestResult.SUCCESS,key+' repeat blocked')
    else:close(mana(a),m,key+' blocked mana unchanged');close(stamina(a),st,key+' blocked stamina unchanged')


def initial14():
    a=state['a'];state['root']=unreal.GameplayTag();require(state['root'].import_text('(TagName="Status.Root")'),'Root tag');state['speeds']={k:stat(enemy(k),'MoveSpeed') for k in KEYS}
    for key in KEYS:
        modifier(a[key],'MaxMana',100-stat(a[key],'MaxMana'));unreal.ARResourceBlueprintLibrary.restore_mana(a[key],1000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_stamina(a[key],1000,unreal.ARSourceInfo());a[key].set_aim_direction(unreal.Vector(1,0,0));a[key].set_aim_world_location(unreal.Vector(state['x'][key]+300,0,0))
        if key.startswith('N131'):damage(enemy(key),a[key],20,apply_on_hit_effects=False)
        if key=='N023.channel':enemy(key).get_component_by_class(unreal.CapsuleComponent).set_collision_object_type(unreal.CollisionChannel.cast(15))
        if key.startswith('N120'):consume(a[key],'stamina',30)
        if key=='N120.kill':damage(a[key],enemy(key),999,apply_on_hit_effects=False);modifier(enemy(key),'OverallDamageReduction',95);modifier(enemy(key),'DirectDamageReduction',95)
        if key=='N102':damage(a[key],enemy(key),980,apply_on_hit_effects=False)
        pending=a[key].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(batch.base.definition_path(key.split('.')[0])));instance,result=a[key].get_loadout_component().commit_loadout_acquisition(pending.token);require(instance is not None,key+' acquired',str(result));state['instances'][key]=instance
        if key.split('.')[0] in batch.ACTIVE:cast14(key,key!='N105.empty')
    close(hp(enemy('N009')),946,'N009 instant ray damage');close(hp(enemy('N009',1)),946,'N009 penetrates multiple enemies');close(groggy(enemy('N009')),88,'N009 groggy twelve');close(hp(enemy('N009',2)),1000,'N009 lateral outside width')
    close(hp(enemy('N102')),0,'N102 primary kill');close(hp(enemy('N102',1)),973,'N102 first nearest chain after kill');close(hp(enemy('N102',2)),973,'N102 second chain');close(hp(enemy('N102',3)),973,'N102 third chain');close(hp(enemy('N102',4)),1000,'N102 at most four unique targets')
    close(hp(enemy('N120')),904,'N120 own void hit');close(mana(a['N120']),75,'N120 nonlethal no mana reward');close(stamina(a['N120']),70,'N120 nonlethal no stamina reward')
    close(hp(enemy('N120.kill')),0,'N120 void kill ignores reductions');close(mana(a['N120.kill']),90,'N120 own kill mana reward');close(stamina(a['N120.kill']),90,'N120 own kill stamina reward')
    for key in ['N009.wall','N102.wall','N120.wall']:close(hp(enemy(key)),1000,key+' wall blocks instant hit')
    for key in ['N131','N131.miss','N131.cleanup','N131.wall']:close(hp(a[key]),95,key+' heals fifteen percent even without hit')
    for key in ['N030','N030.cleanup']:damage(a[key],enemy(key),1000)
    damage(a['N087'],enemy('N087'),can_crit=True,guaranteed_critical=True)
    for key in ['N023.cleanup','N030.cleanup']:detach(key)


def step14(t):
    a=state['a']
    def due(label,at):
        if t>=at and label not in state['done']:state['done'].add(label);return True
        return False
    if state.get('pause_started'):
        if time.monotonic()-state['pause_started']<.3:return
        close(now(),state['pause_world'],'Projectile World clock paused')
        shot=state['pause_shot'];close((shot.get_actor_location()-state['pause_position']).length(),0,'Projectile stays still during Pause')
        require(unreal.GameplayStatics.set_game_paused(a['N023'],False),'Projectile Unpause');state['pause_started']=None
    if due('pause',.25):
        state['pause_shot']=next(x for x in state['instances']['N023'].get_editor_property('OwnedActors') if unreal.SystemLibrary.is_valid(x))
        state['pause_position']=state['pause_shot'].get_actor_location();state['pause_world']=now();state['pause_started']=time.monotonic();require(unreal.GameplayStatics.set_game_paused(a['N023'],True),'Projectile Pause');return
    if due('early',.15):
        close(hp(enemy('N023')),1000,'N023 not instantaneous')
        move(enemy('N105.turn'),(state['x']['N105.turn']+500,200,0))
        state['lost_shots']=list(state['instances']['N105.lost'].get_editor_property('OwnedActors'));enemy('N105.lost').destroy_actor()
        state['dead_shots']=list(state['instances']['N105.dead'].get_editor_property('OwnedActors'));a['N105.dead'].destroy_actor();require(not state['instances']['N105.dead'].is_registered(),'N105 in-flight owner shutdown')
        close(stat(enemy('N015'),'MoveSpeed'),state['speeds']['N015']*.85,'N015 aura fifteen percent');close(stat(enemy('N015',1),'MoveSpeed'),state['speeds']['N015']*.85,'N015 radius 200 included');close(stat(enemy('N015',2),'MoveSpeed'),state['speeds']['N015'],'N015 radius 201 excluded')
        move(enemy('N015',1),(state['x']['N015']+900,0,0))
    if due('impact',.85):
        close(hp(enemy('N023')),940,'N023 physical two-hundred-percent first impact');close(hp(enemy('N023',1)),1000,'N023 nonpiercing');require(enemy('N023').get_status_effect_component().has_status(state['root']),'N023 root two seconds')
        close(hp(enemy('N023.wall')),1000,'N023 projectile stops at wall');close(hp(enemy('N023.cleanup')),1000,'N023 cleanup cancels flight');close(hp(enemy('N030',1)),981,'N030 corpse-origin ghost reaches selected enemy');close(hp(enemy('N030.cleanup',1)),1000,'N030 cleanup cancels ghost')
        for i in range(3):close(hp(enemy('N077',i)),990,'N077 three fan stones '+str(i))
        close(hp(enemy('N079')),970,'N079 magic impact');close(stat(enemy('N079'),'MoveSpeed'),state['speeds']['N079']*.9,'N079 ten percent slow')
        close(hp(enemy('N087',1)),987,'N087 positive split');close(hp(enemy('N087',2)),987,'N087 negative split')
        for i in range(5):close(hp(enemy('N101',i)),976,'N101 piercing fan '+str(i))
        close(hp(enemy('N103')),982,'N103 direct sixty-percent impact')
        for i in range(3):close(hp(enemy('N105',i)),958,'N105 nearest distinct star target '+str(i))
        close(hp(enemy('N105',3)),1000,'N105 at most three targets')
        for i in range(2):close(hp(enemy('N121',i)),892,'N121 penetrating spear '+str(i));close(groggy(enemy('N121',i)),75,'N121 groggy twenty-five '+str(i))
        require(enemy('N121').get_status_effect_component().has_status(state['root']),'N121 root one second')
        for i in range(2):close(hp(enemy('N131',i)),925,'N131 penetrating initial damage '+str(i))
        close(stat(enemy('N015',1),'MoveSpeed'),state['speeds']['N015'],'N015 exiting removes aura immediately')
        detach('N079.cleanup');close(stat(enemy('N079.cleanup'),'MoveSpeed'),state['speeds']['N079.cleanup'],'N079 cleanup removes applied slow');detach('N103.cleanup');detach('N131.cleanup')
    if due('one',1.4):
        close(hp(enemy('N105.turn')),958,'N105 homes toward moved target')
        require(all(not unreal.SystemLibrary.is_valid(x) for x in state['lost_shots']),'N105 lost target destroys shots')
        require(all(not unreal.SystemLibrary.is_valid(x) for x in state['dead_shots']),'N105 owner shutdown destroys shots')
        for key in ['N023.range','N131.wall']:close(hp(enemy(key)),1000,key+' range or wall stops projectile')
        close(hp(enemy('N023.channel')),940,'N023 AREnemy object channel also works')
        close(hp(enemy('N015')),988,'N015 first DOT tick');detach('N015.cleanup');close(stat(enemy('N015.cleanup'),'MoveSpeed'),state['speeds']['N015.cleanup'],'N015 cleanup removes aura')
        close(hp(enemy('N103')),970,'N103 first DOT tick');close(hp(enemy('N103.cleanup')),982,'N103 cleanup removes future DOT');close(hp(enemy('N131.cleanup')),925,'N131 cleanup removes future DOT')
        require(not enemy('N121').get_status_effect_component().has_status(state['root']),'N121 root expires')
    if due('two',2.9):require(not enemy('N023').get_status_effect_component().has_status(state['root']),'N023 root expires')
    if due('four',4.5):
        close(hp(enemy('N015')),952,'N015 exactly four DOT ticks');close(stat(enemy('N015'),'MoveSpeed'),state['speeds']['N015'],'N015 field end removes slow');close(stat(enemy('N079'),'MoveSpeed'),state['speeds']['N079'],'N079 slow expires')
        for i in range(2):close(hp(enemy('N131',i)),841,'N131 four physical DOT ticks '+str(i))
    if due('five',5.5):close(hp(enemy('N103')),922,'N103 exactly five physical DOT ticks')
    if due('six',6.9):
        close(hp(enemy('N032')),978,'N032 first distinct ghost');close(hp(enemy('N032',1)),978,'N032 second distinct ghost');close(hp(enemy('N032.single')),956,'N032 both bolts may hit single target')
        close(hp(enemy('N015')),952,'N015 no fifth tick')
    if due('dodge',9.3):move(enemy('N059.dodge'),(state['x']['N059.dodge']+500,200,0));close(hp(enemy('N059')),987,'N059 slow stone first periodic impact')
    if due('final',11):
        close(hp(enemy('N059.dodge')),1000,'N059 fixed-direction stone may be dodged');close(hp(enemy('N103')),922,'N103 DOT finishes');close(hp(enemy('N131')),841,'N131 DOT finishes')
        for key,instance in state['instances'].items():
            if unreal.SystemLibrary.is_valid(a[key]):a[key].destroy_actor()
            require(not instance.is_registered(),key+' owner shutdown')
        finish(True)


callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    batch.base.CHECK_ONLY=True;(batch.main13 if BATCH13 else batch.main12 if BATCH12 else batch.main11 if BATCH11 else batch.main10 if BATCH10 else batch.main9 if BATCH9 else batch.main)();unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);state['x']={}
    for j,key in enumerate(KEYS):
        x=500000+j*4000;state['x'][key]=x
        a=level.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(x,0,0));a.tags=['response_'+key]
        positions=[(100,0),(200,0),(600,0),(800,0),(900,0)]
        if key=='N020':positions=[(150,0),(800,0),(900,0),(1000,0),(1100,0)]
        if key.startswith('N019'):positions=[(50,0),(50,220),(50,221),(800,0),(900,0)]
        if key.startswith('N113'):positions=[(100,0),(160,0),(250,0),(350,0),(401,0)]
        if key in ['N064','N094']:positions=[(600,0),(601,0),(800,0),(900,0),(1000,0)]
        if key.endswith('.empty'):positions=[(800+i*80,0) for i in range(5)]
        if BATCH10 and key.startswith('N072'):
            positions=[(601 if key=='N072.empty' else 600,0),(800,0),(900,0),(1000,0),(1100,0)]
        if BATCH9:
            if key.startswith('N118'):positions=[(100,0),(220,0),(221,0),(800,0),(900,0)]
            if key=='N118.hold':positions=[(500,0),(600,0),(800,0),(900,0),(1000,0)]
            if key=='N117':positions=[(100+i*90,0) for i in range(9)]
        if BATCH11:
            if key.startswith('N128'):positions=[(100,0),(260,0),(261,0),(800,0),(900,0)]
            if key.startswith('N129'):positions=[(50,0),(50,240),(50,241),(800,0),(900,0)]
            if key=='N126':positions=[(400,0),(100,0),(601,0),(800,0),(900,0)]
            if key=='N126.empty':positions=[(601,0),(800,0),(900,0),(1000,0),(1100,0)]
            if key=='N126.wall':positions=[(100,0),(800,0),(900,0),(1000,0),(1100,0)]
            if key=='N132':positions=[(100,0),(100,260),(100,520),(100,261),(900,0)]
            if key=='N132.empty':positions=[(100+i*800,0) for i in range(5)]
            if key=='N132.wall':positions=[(50,0),(200,0),(800,0),(900,0),(1000,0)]
        if BATCH12:
            if key.startswith(('N057','N098')):positions=[(100,0),(180,0),(181,0),(800,0),(900,0)]
            if key.startswith('N119'):positions=[(100,0),(250,0),(251,0),(800,0),(900,0)]
        if BATCH13:
            typ=key.split('.')[0];radius={'N083':150,'N106':200,'N127':300}[typ];center=600 if typ=='N127' else 450
            positions=[(center,0),(center+radius,0),(center+radius+1,0),(center,20),(1200,0)]
            if key.endswith('.wall'):positions=[(200,0),(400,0),(290-radius,0),(289-radius,0),(1200,0)]
            if key.endswith('.inside'):positions=[(250,0),(850,0),(900,0),(1000,0),(1100,0)]
        if BATCH14:
            typ=key.split('.')[0];positions=[(100,0),(300,0),(800,0),(900,0),(1100,0)]
            if typ=='N009':positions=[(100,0),(200,0),(500,80),(750,0),(500,0)]
            if typ=='N015':positions=[(300,0),(500,0),(501,0),(300,50),(1000,0)]
            if typ=='N023':positions=[(600,0),(650,0),(900,0),(1000,0),(1200,0)]
            if typ=='N030':positions=[(100,0),(400,0),(460,0),(900,0),(1100,0)]
            if typ=='N032':positions=[(200,80),(220,-80),(800,0),(900,0),(1100,0)]
            if key in ['N105.turn','N105.lost','N105.dead']:positions=[(500,0),(900,0),(1000,0),(1100,0),(1200,0)]
            if key=='N023.range':positions=[(700,0),(900,0),(1000,0),(1100,0),(1200,0)]
            if key=='N032.single':positions=[(500,0),(900,0),(1000,0),(1100,0),(1200,0)]
            if key=='N059.dodge':positions=[(500,0),(700,0),(900,0),(1100,0),(1300,0)]
            if typ=='N077':positions=[(200,0),(180,66),(180,-66),(600,0),(700,0)]
            if typ=='N087':positions=[(500,0),(300,80),(300,-80),(800,0),(900,0)]
            if typ=='N101':positions=[(300,0),(520,0),(290,78),(290,-78),(500,134)]
            if typ=='N102':positions=[(100,0),(250,180),(430,180),(600,180),(800,180)]
            if typ=='N105':positions=[(100,100),(200,-100),(250,100),(300,-150),(800,0)]
            if key in ['N105.empty','N131.miss']:positions=[(1400+i*100,0) for i in range(5)]
            if key.endswith('.wall'):positions=[(400,0),(550,0),(800,0),(900,0),(1100,0)]
        for i,(dx,dy) in enumerate(positions):
            e=level.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(x+dx,dy,0));e.tags=['response_'+key+'.e'+str(i)]
        if key in ['N020','N064','N094','N113.wall'] or (BATCH9 and key=='N118.hold') or (BATCH10 and key=='N072') or (BATCH11 and key in ['N123.wall','N126.wall','N132.wall']) or (BATCH12 and key in ['N057.wall','N098.wall']) or (BATCH13 and key.endswith('.wall')) or (BATCH14 and key.endswith('.wall')):
            w=level.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x+(200 if BATCH14 else 300 if BATCH13 else 150 if key=='N113.wall' else 80),0,0));w.tags=['response_wall_'+key]
            w.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));w.static_mesh_component.set_collision_profile_name('BlockAll');w.static_mesh_component.set_collision_object_type(unreal.CollisionChannel.cast(20));w.set_actor_scale3d(unreal.Vector(.2,.4,2))
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(False,traceback.format_exc())
