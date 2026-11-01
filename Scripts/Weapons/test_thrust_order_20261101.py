"""Real attacks: 3 weapons, 8 directions, AAA and 1S; no asset saves."""
import math,json,time,traceback,sys,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/BalanceThrust_20261101';sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=O;S={'phase':'startup','wall':time.monotonic(),'rows':[],'i':-1};cb=None
CASES=[(s,d,m) for s in ['SealedCaliburn','Caliburn','Excalibur'] for d in range(8) for m in ['AAA','1S']]
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def active():return [o for o in unreal.GameplayStatics.get_all_actors_of_class(S['w'],a.cls('Visual')) if unreal.SystemLibrary.is_valid(o) and prop(o,'DetachedWind') and prop(o,'ApprovedThrust')]
def finish(error=None):
 (O/'thrust_gameplay.json').write_text(json.dumps(dict(success=error is None,error=error,rows=S['rows']),ensure_ascii=False,indent=2),encoding='utf8')
 if cb:unreal.unregister_slate_post_tick_callback(cb)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def start():
 S['i']+=1
 if S['i']>=len(CASES):finish();return
 stage,direction,mode=CASES[S['i']];p=S['p'];p.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL)
 for x in active():x.destroy_actor()
 if S.get('stage')!=stage:
  da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+stage+'/DA/DA_'+stage);pending=p.get_loadout_component().begin_loadout_acquisition(da);rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);a.need(rt is not None and rt.is_registered(),'Equip '+stage+' '+str(status));S.update(rt=rt,stage=stage)
 rt=S['rt'];rt.call_method('ClearCombo');rt.set_editor_property('Combo',2 if mode=='AAA' else 0);rt.set_editor_property('ComboDeadline',now()+10);rt.set_editor_property('Charges',2 if stage!='Excalibur' else 3);rt.set_item_skill_cooldown('BasicAttack',0);rt.set_item_skill_cooldown('KnightSwordsmanship',0)
 unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_mana(p,10000,unreal.ARSourceInfo())
 rot=p.get_top_down_camera().get_world_rotation();up=unreal.MathLibrary.get_up_vector(rot);right=unreal.MathLibrary.get_right_vector(rot);angle=direction*math.pi/4;p.set_aim_world_location(p.get_actor_location()+(up*math.cos(angle)+right*math.sin(angle))*1000)
 tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+('MouseLeft' if mode=='AAA' else 'MouseRight')+'")');res,_=p.get_loadout_component().handle_skill_input(tag);a.need(res.result==unreal.ARRequestResult.SUCCESS,'Input '+str(CASES[S['i']]));S.update(phase='wait',start=now())
def tick(dt):
 try:
  if time.monotonic()-S['wall']>240:raise RuntimeError('Timeout '+str(S['phase'])+' '+str(S['i']))
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  if S['phase']=='startup':
   cls=unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C');ps=unreal.GameplayStatics.get_all_actors_of_class(w,cls)
   if not ps:return
   p=ps[0];S.update(p=p,w=w);p.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE);S.update(phase='next',next=now()+.4);return
  if S['phase']=='next' and now()>=S['next']:start();return
  if S['phase']=='wait':
   found=[v for v in active() if prop(v,'WindStage')==1 and prop(v,'ApprovedCoreFront').is_visible()]
   if not found:
    if now()-S['start']>2:raise RuntimeError('No visible thrust '+str(CASES[S['i']]))
    return
   wv=found[0];front=prop(wv,'ApprovedCoreFront');back=prop(wv,'ApprovedCoreBack');blade=prop(prop(S['rt'],'Visual'),'Blade');fp=prop(front,'translucency_sort_priority');bp=prop(back,'translucency_sort_priority');wp=prop(blade,'translucency_sort_priority');a.need(fp>wp>bp,'Depth order '+str((CASES[S['i']],bp,wp,fp)))
   ex=prop(S['rt'],'Execution');a.need(abs(prop(ex,'StageBaseStagger')-(10 if S['stage']=='SealedCaliburn' else 1))<.001,'Stage snapshot '+str(CASES[S['i']]))
   S['rows'].append(dict(stage=S['stage'],direction=CASES[S['i']][1],mode=CASES[S['i']][2],back=bp,blade=wp,front=fp,stagger_base=prop(ex,'StageBaseStagger')));S.update(phase='next',next=now()+.1)
 except Exception:finish(traceback.format_exc())
try:
 for name in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),name,True)
 a.compile_bp(a.bp('Runtime'));a.B.set_blueprint_variable_instance_editable(a.bp('Attack'),'StageBaseStagger',True);a.compile_bp(a.bp('Attack'));a.compile_bp(a.bp('Visual'));unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
 unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C'),unreal.Vector(0,0,100));cb=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
