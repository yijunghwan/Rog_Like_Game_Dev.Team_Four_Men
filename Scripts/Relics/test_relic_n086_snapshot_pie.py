"""N086: real enemy deletion, zero origin, nearest/range/wall/cooldown and N008 sibling."""
import ast,json,os,re,sys,time,traceback
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import bind_relic_vfx as v
OUT=v.base.PROJECT/'Saved/Relics/n086_snapshot_20261016'
REPORT=OUT/('before_pie.json' if os.environ.get('ROG_N086_BEFORE')=='1' else 'pie.json')
state={'phase':'waiting','checks':[],'started':time.monotonic(),'positions':{}}
tree=ast.parse((v.base.PROJECT/'Scripts/Relics/test_relic_response_pie.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in {'require','close','enum','stat','modifier','hp','damage','heal'}],type_ignores=[]),'<existing fixtures>','exec'))
CASES=['killed','zero','alive','range','wall','no_onhit','N008.dead','N008.alive']

def fx(player,name):
    cls=unreal.load_class(None,v.VISUAL_PATH+'.BP_RelicVisual_C')
    return [a for a in unreal.GameplayStatics.get_all_actors_of_class(player,cls) if a.get_owner()==player and str(a.get_editor_property('VisualId'))==name]

def destroy_on_death(character,killing_damage):
    # Test-only death listener: move, then delete before the combat hit event.
    character.set_actor_location(character.get_actor_location()+unreal.Vector(1000,0,0),False,True)
    character.destroy_actor()

def initial():
    a=state['a']
    for actor in a.values():
        actor.set_actor_tick_enabled(False)
        move=actor.get_component_by_class(unreal.CharacterMovementComponent);move.disable_movement();move.set_component_tick_enabled(False)
        actor.set_actor_location(unreal.Vector(*state['positions'][str(actor.tags[0])]),False,True)
        for name in ['PhysicalDefense','MagicDefense','Tenacity']:modifier(actor,name,-stat(actor,name))
        key=str(actor.tags[0]);lethal=any(key=='n086snapshot_'+k+'.victim' for k in ['killed','zero','wall','N008.dead'])
        modifier(actor,'MaxHealth',(1 if lethal else 1000)-stat(actor,'MaxHealth'));heal(actor)
        if lethal:actor.get_editor_property('OnCharacterDeath').add_callable(destroy_on_death)
        if isinstance(actor,unreal.ARPlayerCharacter):
            for name in ['AttackPower','SpellPower']:modifier(actor,name,30-stat(actor,name))
    for case in CASES:
        uid='N008' if case.startswith('N008.') else 'N086'
        player=a[case+'.player'];loadout=player.get_loadout_component();pending=loadout.begin_loadout_acquisition(unreal.load_asset(v.base.definition_path(uid)))
        item,status=loadout.commit_loadout_acquisition(pending.token);require(item is not None,case+' acquired',str(status))
        state[case+'.item']=item
    for case in ['killed','zero','alive','range','wall','no_onhit','N008.dead','N008.alive']:
        player=a[case+'.player'];victim=a[case+'.victim'];origin=victim.get_actor_location()
        result=damage(player,victim,100,apply_on_hit_effects=case!='no_onhit')
        if case in ['killed','zero','wall','N008.dead']:
            require(not unreal.SystemLibrary.is_valid(victim),case+' test death callback deletes actual BP_TestEnemy')
            ctx=result.get_editor_property('hit_context')
            require(ctx.get_editor_property('bHasTargetSpatialSnapshot'),case+' snapshot remains valid')
            close((ctx.get_editor_property('TargetLocationSnapshot')-origin).length(),0,case+' snapshot keeps original location')
        expected=984 if case in ['killed','zero','alive'] else 987 if case=='N008.alive' else 1000
        close(hp(a[case+'.nearest']),expected,case+' nearest secondary damage')
        close(hp(a[case+'.farther']),1000,case+' does not hit a second target')
        if case in ['killed','zero','alive']:
            chain=fx(player,'FX_N086_chain');require(len(chain)==1,case+' chain visual once')
            close(chain[0].get_actor_location().x,origin.x+50,case+' chain starts at hit snapshot')
            close(chain[0].get_actor_scale3d().x,100*v.base.PIXELS_PER_UNREAL_UNIT/v.ASSETS['FX_N086_chain']['width'],case+' chain length')
            require(len(fx(player,'FX_N086_impact'))==1,case+' impact visual once')
    damage(a['alive.player'],a['alive.victim'])
    close(hp(a['alive.nearest']),984,'N086 cooldown blocks immediate repeat')
    # No eligible target must not consume the proc interval.
    origin=a['range.victim'].get_actor_location()
    a['range.nearest'].set_actor_location(origin+unreal.Vector(200,0,0),False,True)
    damage(a['range.player'],a['range.victim'])
    close(hp(a['range.nearest']),984,'N086 out-of-range hit did not consume cooldown')
    state['start']=unreal.GameplayStatics.get_time_seconds(a['alive.player'])

def finish(ok,error=None):
    if state['phase']=='finished':return
    state['phase']='finished';unreal.unregister_slate_post_tick_callback(callback)
    REPORT.write_text(json.dumps(dict(success=ok,error=error,checks=state['checks']),ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()

def tick(delta):
    try:
        if time.monotonic()-state['started']>45:raise RuntimeError('N086 PIE timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['phase']=='waiting':
            if unreal.GameplayStatics.get_time_seconds(world)<1:return
            state['a']={str(a.tags[0]).removeprefix('n086snapshot_'):a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseCharacter) if a.tags and str(a.tags[0]).startswith('n086snapshot_')}
            initial();state['phase']='running'
        elif state['phase']=='running' and unreal.GameplayStatics.get_time_seconds(world)-state['start']>4.1:
            a=state['a'];damage(a['alive.player'],a['alive.victim']);close(hp(a['alive.nearest']),968,'N086 rearms after four seconds');finish(True)
    except Exception:finish(False,traceback.format_exc())

callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    OUT.mkdir(parents=True,exist_ok=True);unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    enemy_cls=unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Test_1/BP_TestEnemy.BP_TestEnemy_C')
    for i,case in enumerate(CASES):
        x=0 if case=='zero' else 2000000+i*4000
        for role,dx,cls in [('player',-600,unreal.ARPlayerCharacter),('victim',0,enemy_cls if case in ['killed','zero','wall','N008.dead'] else unreal.ARBaseEnemy),('nearest',251 if case=='range' else 100,unreal.ARBaseEnemy),('farther',400 if case=='range' else 200,unreal.ARBaseEnemy)]:
            actor=level.spawn_actor_from_class(cls,unreal.Vector(x+dx,0,0));tag='n086snapshot_'+case+'.'+role;actor.tags=[tag];state['positions'][tag]=(x+dx,0,0)
        if case=='wall':
            wall=level.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x+50,0,0));wall.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));wall.static_mesh_component.set_collision_profile_name('BlockAll');wall.static_mesh_component.set_collision_object_type(unreal.CollisionChannel.cast(20));wall.set_actor_scale3d(unreal.Vector(.1,.8,2))
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(False,traceback.format_exc())
