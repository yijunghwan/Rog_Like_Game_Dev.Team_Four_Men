"""Verify approved relic effects against 0.1.6 automatic HP-based groggy in an unsaved map."""
import ast, json, math, re, sys, time, traceback
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import migrate_relic_groggy_015 as migration
base=migration.base
state={'phase':'waiting','checks':[],'done':set(),'instances':{},'started':time.monotonic()}
REPORT=base.PROJECT/'Saved/Relics/main_sync_20261007/relic_pie.json'
names={'require','close','enum','stat','modifier','hp','sh','mana','stamina','groggy','damage','heal','consume','move'}
tree=ast.parse((base.PROJECT/'Scripts/Relics/test_relic_response_pie.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'<existing relic fixtures>','exec'))
GROUPS={k:[k] for k in list(migration.AMPLIFIERS)+list(migration.DAMAGE)}
GROUPS.update({'N018.no_crit':['N018'],'N092.low':['N092'],'secondary':['N007'],
              'cleanup':['N007'],'combined':['N007','N017'],
              'S04':['N007','N008','N009'],'S07':['N016','N017','N018','N019'],
              'S07.loss':['N017','N016'],'S06':['N013','N014'],
              'N009.shield':['N009'],'N009.resist':['N009'],'N130.shield':['N130'],
              'N130.cleanup':['N130'],'N130.deadtarget':['N130']})
KEYS=list(GROUPS)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state['a'][KEYS[0]],unreal.ARTimeGroup.WORLD)
def enemy(k,i=0):return state['a'][k+'.e'+str(i)]
def acquire(k,key):
    loadout=state['a'][k].get_loadout_component();pending=loadout.begin_loadout_acquisition(unreal.load_asset(base.definition_path(key)))
    instance,result=loadout.commit_loadout_acquisition(pending.token);require(instance is not None,k+' acquire '+key,str(result));state['instances'].setdefault(k,{})[key]=instance
def hit(k,amount=1,**kw):return damage(state['a'][k],enemy(k),amount,**kw)
def cast(k,slot=1):
    before=mana(state['a'][k]);result,_=state['a'][k].get_loadout_component().handle_active_relic_slot_input(slot,1)
    require(result.result==unreal.ARRequestResult.SUCCESS,k+' active success',str(result));close(state['a'][k].get_action_component().get_active_action_count(),0,k+' action ended')
    cost=24 if k=='N121' else 18;close(mana(state['a'][k]),before-cost,k+' cost once')
def normal_weapon_hit(k,amount=20,**kw):
    before=groggy(enemy(k));result=hit(k,amount,**kw)
    expected=math.floor(result.health_damage*(1+result.hit_context.groggy_damage_amplification_snapshot/100)*(1-result.hit_context.groggy_damage_resistance_snapshot/100))
    close(groggy(enemy(k)),before-expected,k+' damage automatically applies groggy from snapshots')
    unreal.ARCombatBlueprintLibrary.apply_stagger_and_groggy_damage_from_result(result,0,1,unreal.ARSourceInfo(),'Fixture.Weapon')
    close(groggy(enemy(k)),before-expected,k+' stagger result does not apply groggy twice');return result

def initial():
    a=state['a']
    for k,keys in GROUPS.items():
        for key in keys:acquire(k,key)
        a[k].set_aim_direction(unreal.Vector(1,0,0));a[k].set_aim_world_location(unreal.Vector(state['x'][k]+100,0,0))
    modifier(a['N018'],'CriticalChance',100)
    consume(a['N092.low'],'stamina',26);normal_weapon_hit('N092.low');close(stat(a['N092.low'],'GroggyDamageAmplification'),0,'N092 below seventy-five percent ignored')
    normal_weapon_hit('N018.no_crit');close(stat(a['N018.no_crit'],'GroggyDamageAmplification'),0,'N018 noncritical ignored')
    normal_weapon_hit('secondary',apply_on_hit_effects=False);close(stat(a['secondary'],'GroggyDamageAmplification'),0,'Secondary damage does not arm relic')
    for k,amount in migration.AMPLIFIERS.items():
        if k=='N058':
            normal_weapon_hit(k);normal_weapon_hit(k);close(stat(a[k],'GroggyDamageAmplification'),0,'N058 first two hits only count')
        first=normal_weapon_hit(k,can_crit=k=='N018');close(first.hit_context.groggy_damage_amplification_snapshot,0,k+' activating hit captures pre-buff stat')
        close(stat(a[k],'GroggyDamageAmplification'),amount,k+' approved amplification')
        second=normal_weapon_hit(k);close(second.hit_context.groggy_damage_amplification_snapshot,amount,k+' follow-up amplified')
        close(stat(a[k],'GroggyDamageAmplification'),amount,k+' same effect does not stack')
        if k=='N058':close(state['instances'][k][k].get_editor_property('HitCount'),0,'N058 interval does not accumulate')
    normal_weapon_hit('combined');close(stat(a['combined'],'GroggyDamageAmplification'),25,'Different relic amplifiers add')
    modifier(a['cleanup'],'GroggyDamageAmplification',7);normal_weapon_hit('cleanup');close(stat(a['cleanup'],'GroggyDamageAmplification'),17,'External amplification coexists')
    a['cleanup'].get_loadout_component().destroy_component(a['cleanup']);close(stat(a['cleanup'],'GroggyDamageAmplification'),7,'Unregister removes only owned buff')
    normal_weapon_hit('S07.loss');close(stat(a['S07.loss'],'GroggyDamageAmplification'),35,'One S07 processor plus individual buff')
    a['S07.loss'].get_loadout_component().discard_loadout_item(state['instances']['S07.loss']['N016'].get_instance_id())
    close(stat(a['S07.loss'],'GroggyDamageAmplification'),15,'Set loss immediately removes only set amplification')
    for _ in range(4):hit('S07')
    close(stat(a['S07'],'GroggyDamageAmplification'),35,'Full set retains two-piece amplification')
    for _ in range(4):hit('N019')
    for k in ['N130','N130.shield']:
        if k.endswith('.shield'):
            _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(enemy(k),unreal.ARShieldSpec(amount=1000,duration=-1));require(ok,'N130 shield fixture')
        for _ in range(3):hit(k)
    close(hp(enemy('N130')),997,'N130 extra damage deferred outside hit callback')
    close(hp(enemy('N130.shield')),1000,'N130 fully shielded HP unchanged');close(groggy(enemy('N130.shield')),1000,'N130 shield damage gives no groggy')
    for k in ['N130.cleanup','N130.deadtarget']:
        for _ in range(3):hit(k)
    a['N130.cleanup'].get_loadout_component().destroy_component(a['N130.cleanup'])
    damage(a['N130.deadtarget'],enemy('N130.deadtarget'),10000,apply_on_hit_effects=False)
    _,ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(enemy('N009.shield'),unreal.ARShieldSpec(amount=1000,duration=-1));require(ok,'N009 shield fixture')
    modifier(enemy('N009.resist'),'GroggyDamageResistance',50)
    for k in ['N009','N009.shield','N009.resist','S04','N121']:cast(k)
    close(hp(enemy('N009')),955,'N009 one-hundred-fifty percent');close(groggy(enemy('N009')),955,'N009 HP-based groggy once')
    close(hp(enemy('N009',1)),955,'N009 retains piercing');close(hp(enemy('N009',2)),1000,'N009 retains maximum range')
    close(groggy(enemy('N009.shield')),1000,'N009 shield gives zero groggy');close(groggy(enemy('N009.resist')),978,'N009 resistance and floor')
    close(hp(enemy('S04')),931,'S04 base forty-five plus set twenty-four damage');close(groggy(enemy('S04')),931,'S04 each new result counted once')
    hit('S06');state['start_world']=now()

def step(t):
    if t>=.8 and 'damage' not in state['done']:
        close(hp(enemy('N130')),925,'N130 seventy-two own damage plus three primary hits')
        close(groggy(enemy('N130')),925,'N130 primary and own HP damage each counted once')
        close(groggy(enemy('N130.shield')),1000,'N130 deferred shield damage gives no groggy')
        close(hp(enemy('N130.cleanup')),997,'N130 unregister cancels pending extra attack')
        close(groggy(enemy('N130.cleanup')),997,'N130 unregister leaves only primary-hit groggy')
        close(hp(enemy('N130.deadtarget',1)),1000,'N130 dead target does not retarget another enemy')
        for i in [0,1]:
            close(hp(enemy('N121',i)),910,'N121 three-hundred percent piercing '+str(i));close(groggy(enemy('N121',i)),910,'N121 HP-based groggy once '+str(i))
            root=unreal.GameplayTag();root.import_text('(TagName="Status.Root")');require(enemy('N121',i).get_status_effect_component().has_status(root),'N121 one-second root '+str(i))
        close(hp(enemy('N019',1)),978,'N019 seventy-five percent wave with native damage floor');close(groggy(enemy('N019',1)),978,'N019 floors actual wave HP damage');close(hp(enemy('N019',2)),1000,'N019 outside radius excluded')
        close(hp(enemy('S07')),932,'S07 four primary hits plus twenty-two and forty-two own hits')
        close(groggy(enemy('S07')),911,'S07 primary and own hits apply amplification once each');state['done'].add('damage')
    if t>=2.3 and 'expiry' not in state['done']:
        for k in list(migration.AMPLIFIERS)+['combined','S07','S07.loss']:close(stat(state['a'][k],'GroggyDamageAmplification'),0,k+' expires after two seconds')
        normal_weapon_hit('N007');close(stat(state['a']['N007'],'GroggyDamageAmplification'),0,'N007 interval still blocks rearm after buff expires')
        for _ in range(3):hit('N058')
        close(state['instances']['N058']['N058'].get_editor_property('HitCount'),0,'N058 cooldown hits remain uncounted');state['done'].add('expiry')
    if t>=4.3:
        normal_weapon_hit('N007');close(stat(state['a']['N007'],'GroggyDamageAmplification'),10,'N007 rearms after interval')
        hit('N058');hit('N058');close(stat(state['a']['N058'],'GroggyDamageAmplification'),0,'N058 needs three new hits');hit('N058');close(stat(state['a']['N058'],'GroggyDamageAmplification'),25,'N058 fresh third rearms')
        close(groggy(enemy('S06')),999,'S06 only primary hit applies groggy; DOT remains disabled');require(hp(enemy('S06'))<999,'S06 DOT actually ticked')
        for k in list(migration.AMPLIFIERS)+['combined','S07']:
            state['a'][k].get_loadout_component().destroy_component(state['a'][k]);close(stat(state['a'][k],'GroggyDamageAmplification'),0,k+' final unregister cleanup')
        finish(True)

def finish(ok,error=None):
    if state['phase']=='finished':return
    state['phase']='finished';unreal.unregister_slate_post_tick_callback(callback)
    REPORT.write_text(json.dumps(dict(success=ok,error=error,checks=state['checks']),ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(delta):
    try:
        if time.monotonic()-state['started']>90:raise RuntimeError('Groggy PIE timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['phase']=='waiting':
            if unreal.GameplayStatics.get_time_seconds(world)<2:return
            state['a']={str(a.tags[0]).removeprefix('gg015_'):a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseCharacter) if a.tags and str(a.tags[0]).startswith('gg015_')}
            for a in state['a'].values():
                a.set_actor_tick_enabled(False);movement=a.get_component_by_class(unreal.CharacterMovementComponent);movement.disable_movement();movement.set_component_tick_enabled(False)
                for name in ['PhysicalDefense','MagicDefense','GroggyDamageAmplification','GroggyDamageResistance','CriticalChance']:modifier(a,name,-stat(a,name))
                modifier(a,'MaxHealth',(100 if isinstance(a,unreal.ARPlayerCharacter) else 1000)-stat(a,'MaxHealth'));heal(a)
                if isinstance(a,unreal.ARPlayerCharacter):
                    a.get_mana_component().set_component_tick_enabled(False);a.get_stamina_component().set_component_tick_enabled(False)
                    for name in ['AttackPower','SpellPower']:modifier(a,name,30-stat(a,name))
                    modifier(a,'MaxMana',100-stat(a,'MaxMana'));unreal.ARResourceBlueprintLibrary.restore_mana(a,1000,unreal.ARSourceInfo())
                else:
                    a.get_component_by_class(unreal.ARStaggerComponent).set_editor_property('bUseGroggyGauge',True);modifier(a,'MaxGroggy',1000-stat(a,'MaxGroggy'));a.get_component_by_class(unreal.ARStaggerComponent).reset_groggy_gauge()
            initial();state['phase']='running'
        elif state['phase']=='running':step(now()-state['start_world'])
    except Exception:finish(False,traceback.format_exc())
callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    base.CHECK_ONLY=True;migration.main()
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);state['x']={}
    for j,k in enumerate(KEYS):
        x=900000+j*4000;state['x'][k]=x;a=level.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(x,0,0));a.tags=['gg015_'+k]
        for i,dx in enumerate([100,200,800]):
            e=level.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(x+dx,0,0));e.tags=['gg015_'+k+'.e'+str(i)]
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(False,traceback.format_exc())
