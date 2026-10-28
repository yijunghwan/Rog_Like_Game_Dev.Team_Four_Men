"""Reload/compile, actual ordinary skill input, following recovery, discard/death."""
import hashlib,json,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_HTMLApply_20261023';sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT;S=dict(phase='startup',wall=time.monotonic(),checks=[],ordinary=[],recovery=[]);callback=None
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def check(v,name,detail=None):
 S['checks'].append(dict(name=name,passed=bool(v),detail=detail))
 if not v:raise RuntimeError(name+' '+str(detail))
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def acquire():
 loadout=S['p'].get_loadout_component();pending=loadout.begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=loadout.commit_loadout_acquisition(pending.token);check(rt is not None,'Native Excalibur acquisition');S['rt']=rt;S['fx']=prop(rt,'Effects');return rt
def skill(combo):
 rt=S['rt'];rt.set_editor_property('Combo',combo);rt.set_editor_property('ComboDeadline',now()+10);rt.set_editor_property('Charges',3);rt.set_item_skill_cooldown('KnightSwordsmanship',0);unreal.ARResourceBlueprintLibrary.restore_stamina(S['p'],10000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_mana(S['p'],10000,unreal.ARSourceInfo());tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.MouseRight")');status,_=S['p'].get_loadout_component().handle_skill_input(tag);check(status.result==unreal.ARRequestResult.SUCCESS,'Native1S variation input '+str(combo),str(status));S['start']=now();S['skillOrigin']=S['p'].get_actor_location()
def finish(error=None):
 try:check(all(sha(P/k)==v for k,v in before.items()),'No saved files changed by transient actions')
 except Exception:error=(error or'')+traceback.format_exc()
 (OUT/'actions.json').write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],ordinary=S['ordinary'],recovery=S['recovery'],scope='Native input/movement/recovery/discard/death in disposable PIE; fixture only restores resources/cooldowns between cases, not user map/OSkeys/Shipping'),ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def visible_html(world):
 return[(x.get_name(),n)for x in unreal.GameplayStatics.get_all_actors_of_class(world,a.cls('Visual'))for n in ['HTMLCharge','HTMLWind','HTMLCracks']if prop(x,n).is_visible()]
def tick(dt):
 try:
  if time.monotonic()-S['wall']>180:raise RuntimeError('Timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter)[0];e=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy)[0];S.update(p=p,e=e)
   e.set_actor_tick_enabled(False);e.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
   p.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_WALKING)
   p.get_component_by_class(unreal.CharacterMovementComponent).set_editor_property('run_physics_with_no_controller',True)
   mod=unreal.ARStatModifierSpec();mod.set_editor_property('stat_type',unreal.ARStatType.MOVE_SPEED);mod.set_editor_property('value',300-p.get_stats_component().get_final_stat(unreal.ARStatType.MOVE_SPEED));mod.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,mod)
   e.set_actor_location(p.get_actor_location()+unreal.Vector(600,0,0),False,True);p.set_aim_world_location(e.get_actor_location());acquire();S['index']=0;skill(0);S['phase']='ordinary'
  elif S['phase']=='ordinary':
   visual=prop(S['rt'],'Visual');names=['Trail','ThrustWind','AA1SSlash',*[f'RetreatPath{i}'for i in range(4)]];row=dict(index=S['index'],t=now()-S['start'],position=str(S['p'].get_actor_location()),pathPoints=[str(p)for p in prop(visual,'RetreatPoints')],components={})
   for name in names:
    c=prop(visual,name);fb=c.get_flipbook()if isinstance(c,unreal.PaperFlipbookComponent)else None;row['components'][name]=dict(visible=c.is_visible(),clip=fb.get_name()if fb else None)
   S['ordinary'].append(row)
   if row['t']<1.8:return
   rows=[r for r in S['ordinary']if r['index']==S['index']]
   if S['index']==0:
    check(any(r['components']['Trail']['visible']and r['components']['Trail']['clip']=='FB_HTML_rush'for r in rows),'1S uses HTML-accent rush');check(all(not r['components']['ThrustWind']['visible']for r in rows),'No extra gold1S thrust wind overlay')
   if S['index']==1:check(any(r['components']['Trail']['visible']and r['components']['Trail']['clip']=='FB_HTML_slash'for r in rows),'A1S uses HTML-accent slash')
   if S['index']==2:
    check(any(r['components']['AA1SSlash']['visible']and r['components']['AA1SSlash']['clip']=='FB_HTML_slash'for r in rows),'AA1S slash retains approved color');check(any(any(r['components'][f'RetreatPath{i}']['visible']and r['components'][f'RetreatPath{i}']['clip']=='FB_HTML_retreat'for i in range(4))for r in rows),'AA1S retains sampled actual retreat path')
   S['index']+=1
   if S['index']<3:skill(S['index']);return
   S['fx'].call_method('EmitEffect',(4,S['p'].get_actor_location(),unreal.Vector(1,0,0),3.125,.7,False));S.update(phase='recovery',start=now())
  elif S['phase']=='recovery':
   age=now()-S['start'];p=S['p']
   if age>.1 and not S.get('moved'):p.set_actor_location(p.get_actor_location()+unreal.Vector(100,40,0),False,True);S['moved']=True
   effects=[x for x in unreal.GameplayStatics.get_all_actors_of_class(world,a.cls('Visual'))if prop(x,'EffectOnly')and prop(x,'EffectKind')==4]
   for x in effects:
    c=prop(x,'Trail');up=unreal.MathLibrary.get_up_vector(p.get_top_down_camera().get_world_rotation());expected=p.get_actor_location()+up*(-14*3.125);delta=c.get_world_location()-expected
    S['recovery'].append(dict(age=age,offsetError=delta.length(),clip=c.get_flipbook().get_name(),lifetime=prop(x,'EffectLifetime'),visible=c.is_visible(),frame=c.get_playback_position_in_frames()))
   if age<.65:return
   rows=[r for r in S['recovery']if .18<r['age']<.45];check(rows and all(r['offsetError']<.01 for r in rows),'Recovery follows current visual foot after player displacement');check(all(r['clip']=='FB_HTML_recovery'and abs(r['lifetime']-.5)<.001 for r in S['recovery']),'Recovery uses approved32px clip and0.5s lifetime');check(not effects,'No frozen last recovery frame after0.5s');skill(3);S['phase']='drop'
  elif S['phase']=='drop':
   if now()-S['start']<.8:return
   replacement=unreal.load_asset('/Game/Game/Tests/Weapons/Excalibur/DA_ReplacementFixture');check(replacement is not None,'Existing native replacement fixture');pending=S['p'].get_loadout_component().begin_loadout_acquisition(replacement);other,status=S['p'].get_loadout_component().commit_loadout_acquisition(pending.token);check(other is not None and not S['rt'].is_registered(),'Native weapon replacement unregisters Excalibur');S.update(phase='afterdrop',changed=now())
  elif S['phase']=='afterdrop':
   if now()-S['changed']<.2:return
   check(not visible_html(world),'Dropping before detonation clears action-bound HTML layers');acquire();skill(3);S['phase']='death'
  elif S['phase']=='death':
   if now()-S['start']<.8:return
   req=unreal.ARCombatDamageRequest();req.set_editor_property('attacker',S['e']);req.set_editor_property('target',S['p']);req.set_editor_property('attribute',unreal.ARDamageAttribute.VOID);req.set_editor_property('base_damage',100000);req.set_editor_property('bIgnoreShield',True);req.set_editor_property('bGuaranteedHit',True);req.set_editor_property('bCanCrit',False);unreal.ARCombatBlueprintLibrary.apply_combat_damage(S['p'],req);check(S['p'].get_health_component().is_dead(),'Actual lethal damage');S.update(phase='afterdeath',changed=now())
  elif S['phase']=='afterdeath':
   if now()-S['changed']<.3:return
   check(not visible_html(world),'Death clears action-bound HTML layers');finish()
 except Exception:finish(traceback.format_exc())
try:
 receipt=json.loads((OUT/'patch.json').read_text(encoding='utf-8'));baseline=json.loads((OUT/'before.json').read_text(encoding='utf-8'));check(receipt['success'],'Saved visual patch receipt');check(all(sha(P/k)==v for k,v in receipt['hashes'].items()),'Saved3BP hashes match receipt');check(all(sha(P/k)==v for k,v in baseline['protected'].items()),'All prior non-target game/Source/Config/version files unchanged')
 for role in ['Attack','Visual','GroundField']:a.compile_bp(a.bp(role));check(True,'Saved Blueprint reload compile '+role)
 for name in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),name,True)
 a.compile_bp(a.bp('Runtime'))
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 fixture=actors.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(0,0,100));height=fixture.get_component_by_class(unreal.CapsuleComponent).get_scaled_capsule_half_height()
 floor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-height-51));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.static_mesh_component.set_collision_profile_name('BlockAll');floor.set_actor_scale3d(unreal.Vector(100,100,1))
 actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(600,0,100));callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
