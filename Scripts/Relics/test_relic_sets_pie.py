"""Verify set stages and ownership in one unsaved PIE world."""
import ast,json,re,sys,time,traceback
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import create_relic_sets as sets

state={'phase':'waiting','checks':[],'done':set(),'instances':{},'started':time.monotonic()}
REPORT=Path(unreal.Paths.project_dir())/'Saved/Relics/sets_pie.json'
# Reuse the established public-API fixture operations without starting its PIE.
names={'require','close','enum','stat','modifier','hp','sh','mana','stamina','groggy','damage','heal','consume','move'}
tree=ast.parse((sets.base.PROJECT/'Scripts/Relics/test_relic_response_pie.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'<existing relic fixture helpers>','exec'))
GROUPS={
'S04.pair':['N007','N009'],'S04.alt':['N008','N009'],'S04.full':['N007','N008','N009'],'S04.kill':['N007','N009'],
'S05.pair':['N010','N012'],'S05.full':['N010','N011','N012'],
'S06.pair':['N013','N014'],'S06.full':['N013','N014','N015'],'S06.snapshot':['N013','N014','N015'],
'S07.pair':['N016','N017'],'S07.full':['N016','N017','N018','N019'],
'S08.pair':['N020','N022'],'S08.full':['N020','N021','N022','N023'],
'S09.pair':['N024','N025'],'S09.full':['N024','N025','N026','N027'],
'S10.pair':['N028','N029'],'S10.upgrade':['N028','N029'],
'S11.pair':['N033','N034'],'S11.charge':['N033','N034','N036'],'S11.full':['N033','N034','N035','N036','N037'],
'S12.pair':['N038','N039'],'S12.three':['N038','N039','N040'],'S12.full':['N038','N039','N040','N041','N042'],'S12.low':['N038','N039','N040','N041','N042']}
KEYS=list(GROUPS)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state['a'][KEYS[0]],unreal.ARTimeGroup.WORLD)
def enemy(k,i=0):return state['a'][k+'.e'+str(i)]
def acquire(k,key):
    a=state['a'][k];pending=a.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(sets.base.definition_path(key)));instance,status=a.get_loadout_component().commit_loadout_acquisition(pending.token);require(instance is not None,k+' acquired '+key,str(status));state['instances'].setdefault(k,{})[key]=instance;return instance
def discard(k,key):
    instance=state['instances'][k][key];state['a'][k].get_loadout_component().discard_loadout_item(instance.get_instance_id());require(not instance.is_registered(),k+' removed '+key)
def actors(k):return [i.get_editor_property('SetActor') for i in state['instances'][k].values() if i.is_registered()]
def leader(k):return next(a for a in actors(k) if a.get_editor_property('Level')>=2)
def cast(k):
    result,_=state['a'][k].get_loadout_component().handle_active_relic_slot_input(1,1);require(result.result==unreal.ARRequestResult.SUCCESS,k+' active success',str(result));close(state['a'][k].get_action_component().get_active_action_count(),0,k+' instant action end')
def attack(k,i=0,amount=1,**kw):return damage(state['a'][k],enemy(k,i),amount,**kw)
def initial():
    a=state['a'];state['root']=unreal.GameplayTag();state['root'].import_text('(TagName="Status.Root")')
    for k,keys in GROUPS.items():
        if k=='S09.pair':consume(a[k],'stamina',40)
        if k=='S12.low':damage(enemy(k),a[k],65,apply_on_hit_effects=False)
        for key in keys:acquire(k,key)
        require(sum(x.get_editor_property('Level')>=2 for x in actors(k))==1,k+' exactly one set processor')
        close(leader(k).get_editor_property('Level'),len(keys),k+' correct set level')
        modifier(a[k],'MaxMana',100-stat(a[k],'MaxMana'));unreal.ARResourceBlueprintLibrary.restore_mana(a[k],1000,unreal.ARSourceInfo());
        if k!='S09.pair':unreal.ARResourceBlueprintLibrary.restore_stamina(a[k],1000,unreal.ARSourceInfo())
        a[k].set_aim_direction(unreal.Vector(1,0,0));a[k].set_aim_world_location(unreal.Vector(state['x'][k]+100,0,0))
    for k in ['S04.pair','S04.alt']:attack(k)
    attack('S04.kill',amount=1000);cast('S04.full');close(hp(enemy('S04.pair',1)),979,'S04 pair magic seventy percent');close(hp(enemy('S04.alt',1)),966,'S04 alternate pair and individual chain coexist');close(hp(enemy('S04.kill',1)),979,'S04 lethal primary still chains');close(hp(enemy('S04.full')),916,'S04 full beam extra hundred percent');close(groggy(enemy('S04.full')),73,'S04 beam extra groggy fifteen')
    for k in ['S05.pair','S05.full']:
        damage(enemy(k),a[k],sh(a[k])+1,apply_on_hit_effects=False)
    attack('S06.pair')
    for k in ['S06.full','S06.snapshot']:cast(k)
    discard('S06.snapshot','N013')
    attack('S07.pair');close(groggy(enemy('S07.pair')),91,'S07 individual four plus set five groggy')
    for _ in range(4):attack('S07.full')
    consume(a['S08.pair'],'stamina',40);attack('S08.pair');close(stamina(a['S08.pair']),60,'S08 requires two hits');attack('S08.pair');close(stamina(a['S08.pair']),70,'S08 two hits restores ten')
    consume(a['S08.full'],'stamina',40)
    for _ in range(3):attack('S08.full')
    for _ in range(8):attack('S08.full',1)
    require(all(x==0 for x in leader('S08.full').get_editor_property('Counts4')),'S08 interval ignores extra hits')
    consume(a['S09.pair'],'mana',10);close(stamina(a['S09.pair']),70,'S09 conversion ten');consume(a['S09.pair'],'stamina',10);close(mana(a['S09.pair']),90,'S09 opposite direction shares interval')
    consume(a['S09.full'],'mana',20);consume(a['S09.full'],'stamina',30);close(sh(a['S09.full']),15,'S09 fifty gives fifteen percent shield');close(hp(enemy('S09.full')),955,'S09 fifty gives magic wave');consume(a['S09.full'],'stamina',50);close(leader('S09.full').get_editor_property('Accumulated'),50,'S09 one pending charge during interval')
    attack('S11.pair',can_crit=True,guaranteed_critical=True)
    consume(a['S11.charge'],'mana',10);attack('S11.charge');close(hp(enemy('S11.charge')),951,'S11 hundred percent and N036 sixty percent both apply');consume(a['S11.charge'],'mana',10);require(not leader('S11.charge').get_editor_property('Armed'),'S11 no recharge in interval')
    damage(enemy('S11.full'),a['S11.full'],20,apply_on_hit_effects=False);attack('S11.full',can_crit=True,guaranteed_critical=True)
    damage(enemy('S12.pair'),a['S12.pair'],50,apply_on_hit_effects=False)
    damage(enemy('S12.three'),a['S12.three'],55,apply_on_hit_effects=False)
    close(stat(a['S12.pair'],'DirectDamageAmplification'),25,'S12 set fifteen plus N038 ten amplification')
    attack('S12.three');close(hp(a['S12.three']),50,'S12 three-percent and N040 two-percent healing');unreal.ARResourceBlueprintLibrary.restore_health(a['S12.three'],1,unreal.ARSourceInfo());close(stat(a['S12.three'],'DirectDamageAmplification'),0,'S12 amplification removed above half health')
    damage(enemy('S12.full'),a['S12.full'],65,apply_on_hit_effects=False);close(sh(a['S12.full']),45,'S12 thirty-percent plus N041 fifteen shield');close(sh(a['S12.low']),45,'S12 completed while already low grants shield')

def step(t):
    a=state['a']
    def due(name,at):
        if t>=at and name not in state['done']:state['done'].add(name);return True
        return False
    if state.get('pause_started'):
        if time.monotonic()-state['pause_started']<.3:return
        close(now(),state['pause_world'],'Set World clock pauses');require(unreal.GameplayStatics.set_game_paused(a['S10.pair'],False),'Set unpause');state['pause_started']=None
    if due('pause',.3):
        state['pause_world']=now();state['pause_started']=time.monotonic();require(unreal.GameplayStatics.set_game_paused(a['S10.pair'],True),'Set pause');return
    if due('early',.15):
        close(sh(a['S05.pair']),12,'S05 twelve-percent shield after damage');close(sh(a['S05.full']),12,'S05 full retains stage-two shield');close(hp(enemy('S05.full',1)),946,'S05 full magic wave to other enemy')
        require(enemy('S06.full').get_status_effect_component().has_status(state['root']),'S06 first entry roots');require(enemy('S06.snapshot').get_status_effect_component().has_status(state['root']),'S06 cast snapshot roots after a component was removed');close(hp(enemy('S07.full')),915,'S07 four hits includes N019 wave and set single hit');close(groggy(enemy('S07.full')),63,'S07 groggy contributions do not duplicate');close(hp(enemy('S08.full')),936,'S08 third hit extra physical damage');require(enemy('S08.full').get_status_effect_component().has_status(state['root']),'S08 full root');close(hp(enemy('S11.pair',1)),981,'S11 critical wave sixty-five percent');close(hp(enemy('S11.full',1)),961,'S11 full wave replaces base with one-thirty percent');close(hp(a['S11.full']),84,'S11 one four-percent heal per wave')
    if due('one',1.3):
        unreal.ARCombatBlueprintLibrary.apply_crowd_control(a['S12.full'],unreal.ARCrowdControlType.ROOT,1,True,unreal.ARSourceInfo())
        require(not a['S12.full'].get_status_effect_component().has_status(state['root']),'S12 new crowd control blocked during four-second immunity')
        close(hp(enemy('S06.pair')),990,'S06 individual three plus set six DOT');close(hp(enemy('S06.full')),979,'S06 full field seventy-percent tick');close(hp(enemy('S06.snapshot')),979,'S06 snapshot seventy-percent tick')
    if due('four',4.4):
        unreal.ARCombatBlueprintLibrary.apply_crowd_control(a['S12.full'],unreal.ARCrowdControlType.ROOT,1,True,unreal.ARSourceInfo())
        require(a['S12.full'].get_status_effect_component().has_status(state['root']),'S12 crowd control applies after immunity expires')
        close(hp(enemy('S06.pair')),963,'S06 exactly four independent DOT ticks');close(hp(enemy('S06.full')),916,'S06 four enhanced field ticks');close(hp(enemy('S06.snapshot')),916,'S06 enhanced field fixed for its lifetime')
        for k in ['S06.full','S06.snapshot']:close(stat(enemy(k),'MoveSpeed'),state['speeds'][k],'S06 field end removes slow')
        require(not enemy('S06.full').get_status_effect_component().has_status(state['root']),'S06 entry root not repeated while staying inside')
        attack('S08.pair',1);close(stamina(a['S08.pair']),70,'S08 interval ends with fresh first hit');attack('S08.pair',1);close(stamina(a['S08.pair']),80,'S08 new two hits after interval')
    if due('six',6.3):
        before=hp(enemy('S08.full',1));attack('S08.full',1);close(hp(enemy('S08.full',1)),before-1,'S08 fresh first hit after full interval');attack('S08.full',1);attack('S08.full',1)
        for _ in range(4):attack('S07.full',1)
        consume(a['S11.charge'],'mana',10);require(leader('S11.charge').get_editor_property('Armed'),'S11 ready after interval');consume(a['S11.charge'],'mana',10);require(leader('S11.charge').get_editor_property('Armed'),'S11 one charge refreshed')
        acquire('S10.upgrade','N030');close(leader('S10.upgrade').get_editor_property('Level'),3,'S10 stage three upgrade')
    if due('seven',7.5):close(hp(enemy('S10.pair')),1000,'S10 no shot before eight');close(hp(enemy('S10.upgrade')),1000,'S10 upgrade does not emit early')
    if due('eight',8.8):
        close(hp(enemy('S10.pair')),976,'S10 stage two one eighty-percent ghost');close(hp(enemy('S10.upgrade')),976,'S10 stage three first ghost');close(hp(enemy('S10.upgrade',1)),976,'S10 stage three second ghost keeps original cycle');close(hp(enemy('S09.full')),910,'S09 pending charge automatically releases after interval');close(leader('S09.full').get_editor_property('Accumulated'),0,'S09 pending charge consumed once')
        acquire('S10.upgrade','N031');acquire('S10.upgrade','N032');consume(a['S10.upgrade'],'mana',30)
        # Keep new N032's individual contribution separate from the set's next wave.
    if due('fifteen',15.8):state['ghost_hp']=[hp(enemy('S10.upgrade',i)) for i in [0,1]];state['ghost_mana']=mana(a['S10.upgrade'])
    if due('sixteen',16.8):
        for i in [0,1]:close(hp(enemy('S10.upgrade',i)),state['ghost_hp'][i]-42,'S10 full ghost damage '+str(i))
        close(mana(a['S10.upgrade']),state['ghost_mana']+6,'S10 two successful ghosts refund once')
        discard('S10.pair','N029');close(leader('S10.upgrade').get_editor_property('Level'),5,'S10 full still active')
        discard('S04.full','N009');close(leader('S04.full').get_editor_property('Level'),2,'S04 active removal drops to two');discard('S08.full','N023');require(not leader('S08.full').get_editor_property('Counts4'),'S08 active removal clears full-stage counters');discard('S11.full','N037');close(leader('S11.full').get_editor_property('Level'),4,'S11 active required for final stage')
    if due('twentyfive',25.5):
        close(sh(a['S12.full']),0,'S12 no repeat from staying low');unreal.ARResourceBlueprintLibrary.restore_health(a['S12.full'],10,unreal.ARSourceInfo());damage(enemy('S12.full'),a['S12.full'],10,apply_on_hit_effects=False);close(sh(a['S12.full']),45,'S12 recovery and re-entry after interval re-arms')
        before=hp(enemy('S11.charge'));attack('S11.charge');close(hp(enemy('S11.charge')),before-1,'S11 expired preparation adds no damage')
        for k in KEYS:
            helpers=actors(k);a[k].destroy_actor();require(all(not unreal.SystemLibrary.is_valid(x) for x in helpers),k+' helper owner cleanup')
        finish(True)

def finish(ok,error=None):
    if state['phase']=='finished':return
    state['phase']='finished';unreal.unregister_slate_post_tick_callback(callback);REPORT.write_text(json.dumps({'success':ok,'error':error,'checks':state['checks']},ensure_ascii=False,indent=2),encoding='utf-8');unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(delta):
    try:
        if time.monotonic()-state['started']>110:raise RuntimeError('Set PIE timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['phase']=='waiting':
            if unreal.GameplayStatics.get_time_seconds(world)<2:return
            state['a']={str(a.tags[0]).removeprefix('settest_'):a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseCharacter) if a.tags and str(a.tags[0]).startswith('settest_')}
            for a in state['a'].values():
                a.set_actor_tick_enabled(False);movement=a.get_component_by_class(unreal.CharacterMovementComponent);movement.disable_movement();movement.set_component_tick_enabled(False)
                for name in ['PhysicalDefense','MagicDefense','FireDefense','Tenacity']:modifier(a,name,-stat(a,name))
                modifier(a,'MaxHealth',(100 if isinstance(a,unreal.ARPlayerCharacter) else 1000)-stat(a,'MaxHealth'));heal(a)
                if isinstance(a,unreal.ARPlayerCharacter):
                    a.get_mana_component().set_component_tick_enabled(False);a.get_stamina_component().set_component_tick_enabled(False);modifier(a,'AttackPower',30-stat(a,'AttackPower'));modifier(a,'SpellPower',30-stat(a,'SpellPower'))
                else:a.get_component_by_class(unreal.ARStaggerComponent).set_editor_property('bUseGroggyGauge',True);modifier(a,'MaxGroggy',100-stat(a,'MaxGroggy'));a.get_component_by_class(unreal.ARStaggerComponent).reset_groggy_gauge()
            state['speeds']={k:stat(enemy(k),'MoveSpeed') for k in KEYS};initial();state.update(phase='running',start_world=now())
        elif state['phase']=='running':step(now()-state['start_world'])
    except Exception:finish(False,traceback.format_exc())

callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    sets.base.CHECK_ONLY=True;sets.main();unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);state['x']={}
    for j,k in enumerate(KEYS):
        x=800000+j*4000;state['x'][k]=x;a=level.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(x,0,0));a.tags=['settest_'+k]
        positions=[(100,100),(200,-100),(700,0),(1000,0)] if k.startswith('S10') else [(100,0),(200,80),(600,0),(1000,0)]
        for i,(dx,dy) in enumerate(positions):
            e=level.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(x+dx,dy,0));e.tags=['settest_'+k+'.e'+str(i)]
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(False,traceback.format_exc())
