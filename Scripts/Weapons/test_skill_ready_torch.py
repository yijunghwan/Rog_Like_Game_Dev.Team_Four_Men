"""Rendered PIE acceptance: existing skill conditions, X gauge, full-2S range.

All fixtures are PIE instances; no content/map saves. Screenshot requests include UI.
"""
import unreal as u,time,json,traceback,math
from pathlib import Path
P=Path(u.Paths.project_dir()).resolve();O=P/'Saved/SkillReadyTorch_20261123';(O/'Screens').mkdir(exist_ok=True)
S={'phase':'boot','start':time.monotonic(),'checks':[],'shots':[],'deadline':0};callback=None
SRC=u.ARSourceInfo(source_id='SkillReadyTorch.Test');H=u.ARRunUIAuthoringLibrary;Q=u.MapFacilityEditorTestLibrary
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def check(ok,n,d=None):
 S['checks'].append(dict(passed=bool(ok),name=n,detail=d))
 (O/'progress.json').write_text(json.dumps(dict(checks=len(S['checks']),last=n,passed=bool(ok)),ensure_ascii=False),encoding='utf-8')
 if not ok:raise AssertionError(n+' '+str(d))
def named(w,n):
 x=H.find_named_widget(w,n);assert x,n;return x
def stat(t,v):
 p=S['p'];s=u.ARStatModifierSpec(stat_type=t,operation=u.ARStatModifierOperation.PERMANENT_FLAT,value=v-p.get_stats_component().get_base_stat(t));_,ok=u.ARStatsBlueprintLibrary.apply_stat_modifier(p,s);assert ok
def mana(v):
 c=S['p'].get_mana_component();c.restore(100000,SRC)
 if c.get_current()>v:c.try_consume(c.get_current()-v,SRC)
def equip(w):
 req=S['p'].get_loadout_component().begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/'+w+'/DA/DA_'+w));rt,status=S['p'].get_loadout_component().commit_loadout_acquisition(req.token);check(valid(rt),'Equip '+w,str(status));S['rt']=rt;return rt
def cell(skill):
 entry=next(s for s in S['p'].get_loadout_component().get_registered_skill_ui_data()if str(s.skill_id)==skill)
 key=str(u.GameplayTagLibrary.get_tag_name(entry.input_tag)).rsplit('.',1)[-1];key='RMB' if key=='MouseRight' else key
 for host in ['SkillStrip','ResourceSkillStrip']:
  for c in named(S['hud'],host).get_all_children():
   if str(named(c,'Input').get_text())==key:return c
 raise AssertionError('Missing HUD cell '+skill)
def ready(skill):return named(cell(skill),'Icon').get_is_enabled()
def input(skill):
 row=next(x for x in S['p'].get_loadout_component().get_registered_skill_ui_data()if str(x.skill_id)==skill)
 return S['p'].get_loadout_component().handle_skill_input(row.input_tag)
def shot(n):
 Q.capture_screen(str(O/'Screens'/(n+'.png')));S['shots'].append(n)
def rate(v):
 for g in [u.ARTimeGroup.PLAYER,u.ARTimeGroup.WORLD]:u.ARTimeBlueprintLibrary.set_time_group_rate(S['p'],g,v)
def fixture(cls,pos):
 a=u.ARMapRuntimeTestLibrary.spawn_probe_actor(S['world'],cls,u.Transform(location=pos))
 if isinstance(a,u.ARCombatTestDummy):a.set_editor_property('bPlaceOnGround',False)
 return a
def suite():
 p=S['p'];world=S['world'];load=p.get_loadout_component();stat(u.ARStatType.MANA_RECOVERY_PER_SECOND,0);stat(u.ARStatType.MAX_MANA,200);stat(u.ARStatType.ATTACK_POWER,50);stat(u.ARStatType.SPELL_POWER,50);stat(u.ARStatType.CRITICAL_CHANCE,0)
 S['hud']=u.WidgetLibrary.get_all_widgets_of_class(world,u.ARRunHUDWidget,False)[0]
 H.resize_play_view(S['hud'],1280,720);yield .5
 for d in u.GameplayStatics.get_all_actors_of_class(world,u.ARBaseEnemy):d.set_actor_location(u.Vector(10000,10000,100),False,False)
 for w in ['SealedCaliburn','Caliburn','Excalibur']:
  rt=equip(w);yield .3
  for stage,cost in enumerate([15,25,25,35]):
   for enough in [False,True]:
    u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,stage);rt.set_item_skill_cooldown('KnightSwordsmanship',0);mana(cost if enough else cost-.5);yield .15
    before=p.get_mana_component().get_current();check(ready('KnightSwordsmanship')==enough,'1S form mana HUD '+w+str(stage)+str(enough),before)
    yield .12;check(abs(before-p.get_mana_component().get_current())<.001,'HUD never spends mana '+w+str(stage)+str(enough))
  rt.set_item_skill_cooldown('KnightSwordsmanship',2);mana(100);yield .15;check(not ready('KnightSwordsmanship'),'1S actual cooldown dims '+w);rt.set_item_skill_cooldown('KnightSwordsmanship',0)
  if w!='SealedCaliburn':
   check(not ready('SwordThrow'),'Q no held sword dims '+w)
   rt.call_method('GrantHeldSword');yield .2;check(ready('SwordThrow'),'Q held sword bright '+w)
   status,group=input('SwordThrow');check(status.result==u.ARRequestResult.SUCCESS,'Actual Q input '+w,str(status));yield .2;check(not ready('SwordThrow'),'Q consumption dims '+w)
 rt=S['rt'];rt.call_method('GrantInheritanceUses',(1,));mana(100);yield .5
 debug=dict(runtime={n:str(prop(rt,n))for n in ['InheritanceUses','HasInheritance','계승게이지']},effects={n:str(prop(prop(rt,'Effects'),n))for n in ['Inherited','RoundActive']},blocked=p.get_action_component().is_other_skill_action_blocked(),skills=[str(x)for x in load.get_registered_skill_ui_data()])
 (O/'x-ready-debug.json').write_text(json.dumps(debug,ensure_ascii=False,indent=2),encoding='utf-8')
 check(ready('Liberation'),'X stored use ready',debug)
 shot('HUD_X_Ready');yield .2
 rt.call_method('GrantInheritanceUses',(-1,));yield .2
 for count in [0,37,62]:
  if count:rt.call_method('계승게이지적립',(count,))
  mana(0);yield .2
  current=prop(rt,'계승게이지');view=cell('Liberation');mask=named(view,'CooldownMask')
  check(not ready('Liberation'),'X incomplete dims '+str(current))
  check(str(named(view,'Cooldown').get_text())==str(current)+'%','X percentage '+str(current))
  check(abs(mask.get_editor_property('percent')-(1-current/100))<.001,'X real gauge mask '+str(current))
  if current in [0,37,99]:shot('HUD_X_Gauge'+str(current));yield .15
 rt.call_method('계승게이지적립',(1,));mana(100);yield .2;check(ready('Liberation'),'X 100 grants ready use');check(str(named(cell('Liberation'),'Cooldown').get_text())=='','X ready clears old percentage')
 before=prop(rt,'InheritanceUses');yield .3;check(prop(rt,'InheritanceUses')==before,'HUD never consumes X use')
 # Actual cast and actual recast, not synthetic flags.
 status,group=input('Liberation');check(status.result==u.ARRequestResult.SUCCESS,'Actual X first cast',str(status));yield 2.6
 fx=prop(rt,'Effects');check(prop(fx,'Inherited'),'Actual inheritance active');check(ready('Liberation'),'X recast bright without stored use');check(str(named(cell('Liberation'),'Cooldown').get_text())=='','X recast has no stale 0%');check(named(cell('Liberation'),'CooldownMask').get_visibility()==u.SlateVisibility.COLLAPSED,'X recast icon unobscured');shot('HUD_X_Recast');yield .2
 status,group=input('Liberation');check(status.result==u.ARRequestResult.SUCCESS,'Actual X recast input',str(status));yield .3;check(not ready('Liberation'),'X recast in progress dims')
 yield 6.4;rate(1)
 # End the transient inheritance fixture using its existing cleanup function.
 if prop(fx,'Inherited'):fx.call_method('EndInheritance',(False,))
 yield .3
 cls=u.load_class(None,'/Game/Game/Tests/Blueprints/BP_CombatTestDummy.BP_CombatTestDummy_C')
 targets=[]
 for i in range(5):
  d=fixture(cls,p.get_actor_location()+u.Vector(0,500+i*80,0));d.get_component_by_class(u.CapsuleComponent).set_capsule_radius(5,True);d.set_editor_property('bFaceCamera',True);targets.append(d)
  _,extent=d.get_actor_bounds(True,False);check(max(extent.x,extent.y)<6,'Point target bounds '+str(i),str(extent))
 origin=p.get_actor_location();S['torch_results']=[]
 for w in ['Caliburn','Excalibur']:
  rt=equip(w);yield .3
  for axis in [u.Vector(1,0,0),u.Vector(0,1,0)]:
   S['torch_case']=w+('_Forward'if axis.x else '_Right')
   p.set_actor_location(origin,False,False);p.set_aim_world_location(origin+axis*1000);mana(100);rt.set_item_skill_cooldown('TorchLight',0)
   offsets=[-45,5,395,420,-70];old=[]
   for d,x in zip(targets,offsets):d.set_actor_location(origin+axis*x,False,False);d.restore_dummy();old.append(d.get_health_component().get_current_health())
   status,group=input('TorchLight');check(status.result==u.ARRequestResult.SUCCESS,'Actual full2S start '+w+str(axis),str(status));yield 3.06
   pending=[a for a in u.GameplayStatics.get_all_actors_of_class(world,u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Attack.BP_Excalibur_Attack_C'))if prop(a,'Kind')==22 and prop(a,'Committed')]
   check(bool(pending),'Full2S committed independent attack '+w)
   full=pending[0];rear=origin-prop(full,'Origin');radius=prop(full,'Radius')
   check(abs(u.MathLibrary.dot_vector_vector(rear,axis)-50)<.01,'Full2S rear offset 50 '+w,str(rear));check(abs(radius-450)<.01,'Full2S keeps front endpoint '+w,radius)
   yield .32
   outcomes=[d.get_health_component().get_current_health()<hp-.001 for d,hp in zip(targets,old)]
   check(outcomes==[True,True,True,False,False],'Full2S rear/near/front/outside '+w+str(axis),outcomes)
   shot('Full2S_Impact_'+S['torch_case'])
   S['torch_results'].append(dict(weapon=w,axis=str(axis),offsets=offsets,hit=outcomes))
   # Same enemy must not be picked twice by the expanded geometry.
   hit_points=[d.get_health_component().get_current_health()for d in targets];yield .2
   check(hit_points==[d.get_health_component().get_current_health()for d in targets],'No repeat full2S hits '+w)
  # The unchanged ordinary blast still reaches behind the player in a circle.
  mana(100);rt.set_item_skill_cooldown('TorchLight',0);p.set_actor_location(origin,False,False);p.set_aim_world_location(origin+u.Vector(1000,0,0))
  offsets=[-200,340,370,500,600];old=[]
  for d,x in zip(targets,offsets):d.set_actor_location(origin+u.Vector(x,0,0),False,False);d.restore_dummy();old.append(d.get_health_component().get_current_health())
  status,group=input('TorchLight');check(status.result==u.ARRequestResult.SUCCESS,'Actual normal2S start '+w);yield 1.1;load.release_skill_input(group);yield .3
  hit=[d.get_health_component().get_current_health()<hp-.001 for d,hp in zip(targets,old)];check(hit==[True,True,False,False,False],'Normal2S circle unchanged '+w,hit)
  yield .5
 # A rear extension still respects a wall between player and rear target; the
 # same wall behind the player must not suppress an unobstructed forward hit.
 rt=S['rt'];wall=fixture(u.StaticMeshActor,origin+u.Vector(-20,0,0));mesh=wall.get_component_by_class(u.StaticMeshComponent)
 mesh.set_mobility(u.ComponentMobility.MOVABLE);check(mesh.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube.Cube')),'Wall fixture has collision mesh');mesh.set_collision_profile_name('BlockAll');wall.set_actor_scale3d(u.Vector(.02,.8,2))
 old=[]
 for i,d in enumerate(targets):d.set_actor_location(origin+u.Vector([-45,50,10000,10200,10400][i],0,0),False,False);d.restore_dummy();old.append(d.get_health_component().get_current_health())
 mana(100);rt.set_item_skill_cooldown('TorchLight',0);p.set_actor_location(origin,False,False);p.set_aim_world_location(origin+u.Vector(1000,0,0));status,group=input('TorchLight');check(status.result==u.ARRequestResult.SUCCESS,'Wall fixture actual2S input');yield 3.5
 hit=[d.get_health_component().get_current_health()<hp-.001 for d,hp in zip(targets,old)];check(hit[:2]==[False,True],'Rear wall blocks rear target, not clear forward target',hit);wall.destroy_actor();yield .3
 # Final clear screenshot with ordinary target size; no test map is saved.
 for i,d in enumerate(targets):d.set_actor_location(origin+u.Vector(10000,i*100,0),False,False)
 rt=equip('Excalibur');mana(100);p.set_actor_location(origin,False,False);p.set_aim_world_location(origin+u.Vector(1000,0,0));yield .4
 shot('HUD_Final');yield .3

def finish(error=None):
 if 'p'in S:rate(1)
 S['phase']='failed' if error else 'done'
 (O/'play-result.json').write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],screenshots=S['shots'],torch_results=S.get('torch_results',[]),assets_saved=False),ensure_ascii=False,indent=2,default=str),encoding='utf-8')
 u.unregister_slate_post_tick_callback(callback)
 if error:u.log_error(error)
 else:u.log('SKILL_READY_TORCH_RENDERED_OK')

def tick(dt):
 try:
  if time.monotonic()-S['start']>240:raise RuntimeError('Timeout '+S['phase'])
  if S['phase']=='boot':
   if time.monotonic()-S['start']<8:return
   u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S['phase']='startup';return
  if S['phase']=='startup':
   w=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
   if not w:return
   p=u.GameplayStatics.get_player_pawn(w,0)
   if not p or not u.WidgetLibrary.get_all_widgets_of_class(w,u.ARRunHUDWidget,False):return
   S.update(world=w,p=p,phase='running',generator=suite(),attack_class=u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Attack.BP_Excalibur_Attack_C'),full_shots=set());return
  for a in u.GameplayStatics.get_all_actors_of_class(S['world'],S['attack_class']):
   if prop(a,'Kind')==22 and prop(a,'Committed') and a.get_name()not in S['full_shots']:
    elapsed=u.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],u.ARTimeGroup.PLAYER)-prop(a,'StartTime')
    if elapsed>.1:
     shot('Full2S_'+S.get('torch_case','Wall'));S['full_shots'].add(a.get_name())
  if time.monotonic()<S['deadline']:return
  try:S['deadline']=time.monotonic()+float(next(S['generator']))
  except StopIteration:finish()
 except Exception:finish(traceback.format_exc())
u.EditorPythonScripting.set_keep_python_script_alive(True)
callback=u.register_slate_post_tick_callback(tick)
