"""Check actual relic VFX instances, ownership, playback and teardown in an unsaved map."""
import ast,json,re,sys,time,traceback
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import bind_relic_vfx as v
state={'phase':'waiting','checks':[],'done':set(),'instances':{},'started':time.monotonic()}
REPORT=v.OUT/'pilot_pie.json'
names={'require','close','enum','stat','modifier','hp','sh','mana','stamina','damage','heal','consume','move'}
tree=ast.parse((v.base.PROJECT/'Scripts/Relics/test_relic_response_pie.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'<existing fixtures>','exec'))
KEYS=['N007','N010','N010.manual','N010.owner','N023','N103','N037','N036','N086','N078','N127','N119','N113']
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state['a']['N007'],unreal.ARTimeGroup.WORLD)
def fx(k,name=None):
    hero=state['a'][k]
    return [a for a in unreal.GameplayStatics.get_all_actors_of_class(hero,v.B.generated_class(v.VISUAL)) if a.get_owner()==hero and (not name or str(a.get_editor_property('VisualId'))==name)]

def canvas_cm(actor):
    sprite=actor.get_editor_property('RenderComponent').get_flipbook().get_editor_property('key_frames')[0].get_editor_property('sprite')
    size=sprite.get_editor_property('source_dimension');ppu=sprite.get_editor_property('pixels_per_unreal_unit');scale=actor.get_actor_scale3d()
    return size.x/ppu*abs(scale.x),size.y/ppu*abs(scale.z)

def shield_axes(actor,label):
    camera=actor.get_owner().get_component_by_class(unreal.CameraComponent).get_world_rotation()
    for actual,expected,axis in [(actor.get_actor_forward_vector(),unreal.MathLibrary.get_right_vector(camera),'right'),(actor.get_actor_up_vector(),unreal.MathLibrary.get_up_vector(camera),'up')]:
        close(unreal.MathLibrary.dot_vector_vector(actual,expected),1,label+' screen '+axis)

def initial():
    a=state['a']
    for k in KEYS:
        p=a[k].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(v.base.definition_path(k.split('.')[0])));item,status=a[k].get_loadout_component().commit_loadout_acquisition(p.token);require(item is not None,k+' acquired');state['instances'][k]=item
        a[k].set_aim_direction(unreal.Vector(1,0,0))
        a[k].set_aim_world_location(a[k].get_actor_location()+unreal.Vector(100,0,0))
    shield=fx('N010.owner','FX_Shared_shieldLoop')[0]
    state['shield_diagnostic']=dict(key=str(shield.get_editor_property('VisualKey')),amount=shield.get_editor_property('ShieldAmount'),registered=[str(a) for a in state['instances']['N010.owner'].get_editor_property('RelicVisuals')])
    require(len(fx('N010','FX_Shared_shieldSpawn'))==1,'Shield spawn visual');require(len(fx('N010','FX_Shared_shieldLoop'))==1,'Shield loop visual')
    damage(a['N007'],a['N007.e'],1);require(len(fx('N007','FX_Shared_stagger'))==1,'Groggy buff visual at actual proc')
    consume(a['N037'],'mana',40);damage(a['N037.e'],a['N037'],40,apply_on_hit_effects=False)
    consume(a['N036'],'mana',10);require(len(fx('N036','FX_Shared_charge'))==1,'Actual mana consume prepares charge visual')
    damage(a['N036'],a['N036.e'],1);require(not fx('N036','FX_Shared_charge'),'Prepared hit clears charge immediately');require(fx('N036','FX_N036_impact'),'Queued prepared attack emits request-time impact')
    damage(a['N086'],a['N086.e'],1);require(fx('N086','FX_N086_chain'),'Queued chain request emits segment');require(fx('N086','FX_N086_impact'),'Queued chain emits impact')
    chain=fx('N086','FX_N086_chain')[0];where=chain.get_actor_location()
    state['chain_diagnostic']=dict(root=str(chain.get_editor_property('root_component')),render=str(chain.get_editor_property('RenderComponent')),position=str(where),transform=str(chain.get_actor_transform()))
    close(where.x,a['N086.e'].get_actor_location().x+50,'Chain midpoint comes from struck target');close(chain.get_actor_scale3d().x,100*v.base.PIXELS_PER_UNREAL_UNIT/v.ASSETS['FX_N086_chain']['width'],'Chain length uses source and target distance')
    damage(a['N113'],a['N113.e'],1);require(len(fx('N113','FX_N113_chain'))==2,'Two-target chain renders both segments')
    for k in ['N023','N103','N037','N078','N127','N119']:
        result,_=a[k].get_loadout_component().handle_active_relic_slot_input(1,1);require(result.result==unreal.ARRequestResult.SUCCESS,k+' cast')
    require(fx('N078','FX_N078_area'),'Non-damage control wave appears once');require(fx('N127','FX_N127_field'),'Ground field begins on successful cast');require(fx('N119','FX_N119_field'),'Storm field begins on successful cast')
    close(canvas_cm(fx('N023','FX_N023_projectile')[0])[0],100,'32px projectile canvas is one metre')
    close(canvas_cm(fx('N127','FX_N127_field')[0])[0],600,'N127 field keeps six-metre diameter')
    close(canvas_cm(fx('N119','FX_N119_field')[0])[0],500,'N119 field keeps five-metre diameter')
    close(canvas_cm(fx('N078','FX_N078_area')[0])[0],300,'N078 wave keeps three-metre diameter')
    close(canvas_cm(chain)[0],100,'N086 chain keeps one-metre length')
    shield_axes(fx('N010','FX_Shared_shieldSpawn')[0],'Shield spawn')
    shield_axes(fx('N010','FX_Shared_shieldLoop')[0],'Shield loop')

    state['start_world']=now()
def step(t):
    a=state['a']
    if t>=.15 and 'frame' not in state['done']:
        effect=fx('N010','FX_Shared_shieldLoop')[0];component=effect.get_editor_property('RenderComponent');require(component.get_playback_position()>0,'Flipbook position progresses')
        require(component.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION,'Visual has no collision')
        before=component.get_playback_position();state['pause_effect']=effect;state['pause_frame']=before
        unreal.GameplayStatics.set_game_paused(a['N010'],True);state['pause_at']=time.monotonic();state['done'].add('frame');return
    if 'pause_at' in state and time.monotonic()-state['pause_at']>.2:
        close(state['pause_effect'].get_editor_property('RenderComponent').get_playback_position(),state['pause_frame'],'Pause freezes visual')
        unreal.GameplayStatics.set_game_paused(a['N010'],False);del state['pause_at']
    if t>=.8 and 'shield' not in state['done']:
        require(not fx('N007','FX_Shared_stagger'),'One-shot expires')
        require(len(fx('N023','FX_Shared_root'))==1,'Actual root handle starts marker')
        require(len(fx('N103','FX_Shared_dotPoison'))==1,'DOT marker outlives spent projectile')
        damage(a['N010.e'],a['N010'],5,apply_on_hit_effects=False)
        require(len(fx('N010','FX_Shared_shieldLoop'))==1,'Partial damage retains one aggregate shield loop')
        require(not fx('N010','FX_Shared_shieldBreak'),'Partial damage has no break flash')
        a['N010.manual'].get_health_component().clear_shields();require(not fx('N010.manual','FX_Shared_shieldLoop'),'Manual clear ends shield loop');require(not fx('N010.manual','FX_Shared_shieldBreak'),'Manual clear is silent')
        keep=unreal.ARShieldSpec(amount=7,duration=-1,source=unreal.ARSourceInfo(source_id='VisualTest.Persistent'))
        state['kept_shield'],ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N010.owner'],keep);require(ok,'Persistent independent shield added')
        a['N010.owner'].get_loadout_component().destroy_component(a['N010.owner']);close(sh(a['N010.owner']),7,'Unregister removes only relic shield')
        spec=unreal.ARShieldSpec();spec.amount=7;spec.duration=.25;spec.source=unreal.ARSourceInfo(source_id='VisualTest.OtherShield')
        state['other_shield'],ok,_=unreal.ARResourceBlueprintLibrary.apply_shield(a['N010'],spec);require(ok,'Independent second shield added')
        require(len(fx('N010','FX_Shared_shieldLoop'))==1,'Multiple shields use one aggregate loop')
        state['done'].add('shield')
    if t>=1.2 and 'heal' not in state['done']:
        require(hp(a['N037'])>60,'Organ actually heals');require(fx('N037','FX_Shared_heal'),'Positive healing emits particles')
        require(fx('N037','FX_N037_area'),'Organ emits one wave per pulse');require(fx('N037','FX_Shared_dotPhysical'),'Organ hit particle follows actual pulse')
        a['N119'].get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL);require(not fx('N119'),'Action cancellation immediately clears storm visual')
        require(len(fx('N010.owner','FX_Shared_shieldLoop'))==1,'Aggregate shield survives source unregister while another shield remains')
        unreal.ARResourceBlueprintLibrary.remove_shield(a['N010.owner'],state['kept_shield']);require(not fx('N010.owner','FX_Shared_shieldLoop'),'Last independent shield removal clears aggregate loop');require(not fx('N010.owner','FX_Shared_shieldBreak'),'Independent removal is silent')
        a['N103'].get_loadout_component().destroy_component(a['N103']);require(not fx('N103'),'Unregister immediately clears DOT visuals')
        require(len(fx('N010','FX_Shared_shieldLoop'))==1,'Second shield expiry preserves remaining shield loop')
        require(not fx('N010','FX_Shared_shieldBreak'),'Expiry is silent')
        damage(a['N010.e'],a['N010'],15,apply_on_hit_effects=False)
        require(not fx('N010','FX_Shared_shieldLoop'),'Aggregate depletion ends loop')
        require(len(fx('N010','FX_Shared_shieldBreak'))==1,'Aggregate damage depletion flashes once')
        shield_axes(fx('N010','FX_Shared_shieldBreak')[0],'Shield break')
        state['done'].add('heal')
    if t>=2.5:
        require(not fx('N023','FX_Shared_root'),'Root marker ends with status')
        a['N037'].get_loadout_component().destroy_component(a['N037']);require(not fx('N037'),'Organ visuals cleared on unregister')
        a['N010'].get_loadout_component().destroy_component(a['N010']);require(not fx('N010'),'Shield visuals clear on unregister')
        a['N127'].get_loadout_component().destroy_component(a['N127']);require(not fx('N127'),'Ground field clears on unregister')
        a['N119'].get_loadout_component().destroy_component(a['N119']);require(not fx('N119'),'Storm clears on unregister')
        finish(True)
def finish(ok,error=None):
    if state['phase']=='finished':return
    state['phase']='finished';unreal.unregister_slate_post_tick_callback(callback);REPORT.write_text(json.dumps(dict(success=ok,error=error,checks=state['checks'],chain_diagnostic=state.get('chain_diagnostic'),shield_diagnostic=state.get('shield_diagnostic')),ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(delta):
    try:
        if time.monotonic()-state['started']>90:raise RuntimeError('VFX PIE timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['phase']=='waiting':
            if unreal.GameplayStatics.get_time_seconds(world)<2:return
            state['a']={str(a.tags[0]).removeprefix('visualtest_'):a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseCharacter) if a.tags and str(a.tags[0]).startswith('visualtest_')}
            for a in state['a'].values():
                a.set_actor_tick_enabled(False);movement=a.get_component_by_class(unreal.CharacterMovementComponent);movement.disable_movement();movement.set_component_tick_enabled(False)
                for name in ['PhysicalDefense','MagicDefense','Tenacity']:modifier(a,name,-stat(a,name))
                modifier(a,'MaxHealth',(100 if isinstance(a,unreal.ARPlayerCharacter) else 1000)-stat(a,'MaxHealth'));heal(a)
                if isinstance(a,unreal.ARPlayerCharacter):
                    a.get_mana_component().set_component_tick_enabled(False);a.get_stamina_component().set_component_tick_enabled(False)
                    for name in ['AttackPower','SpellPower']:modifier(a,name,30-stat(a,name))
                    modifier(a,'MaxMana',100-stat(a,'MaxMana'));unreal.ARResourceBlueprintLibrary.restore_mana(a,1000,unreal.ARSourceInfo())
            initial();state['phase']='running'
        elif state['phase']=='running':step(now()-state['start_world'])
    except Exception:finish(False,traceback.format_exc())
callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    v.make_visual();unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for i,k in enumerate(KEYS):
        x=1000000+i*4000;a=level.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(x,0,0));a.tags=['visualtest_'+k]
        e=level.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(x+100,0,0));e.tags=['visualtest_'+k+'.e']
        if k in ['N086','N113']:
            e=level.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(x+200,0,0));e.tags=['visualtest_'+k+'.other']
        if k=='N113':
            e=level.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(x+250,0,0));e.tags=['visualtest_'+k+'.other2']
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(False,traceback.format_exc())
