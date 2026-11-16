"""Actual saved family mana contracts in PIE. Transient fixtures only; no content saves."""
from pathlib import Path
import unreal as u
import time,json,traceback,math
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/ManaCameraPhasePatch_20261116'
u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'boot','wall':time.monotonic(),'checks':[],'cases':[],'index':0};callback=None
SRC=u.ARSourceInfo();SRC.set_editor_property('SourceId','ManaPatch.Test')
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def check(ok,name,detail=None):
 S['checks'].append(dict(name=name,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def phase(name,**kw):S.update(phase=name,real=time.monotonic(),**kw)
def age():return time.monotonic()-S['real']
def tag(name):
 t=u.GameplayTag();t.import_text('(TagName="Input.Skill.'+name+'")');return t
def resources():return[S['player'].get_mana_component().get_current(),S['player'].get_stamina_component().get_current()]
def set_resources(m,st=100):
 for c,a in [(S['player'].get_mana_component(),m),(S['player'].get_stamina_component(),st)]:
  c.restore(100000,SRC)
  if c.get_current()>a:c.try_consume(c.get_current()-a,SRC)
def equip(w):
 l=S['player'].get_loadout_component();pending=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/'+w+'/DA/DA_'+w));rt,status=l.commit_loadout_acquisition(pending.token);check(valid(rt),'Equip '+w,str(status));S.update(runtime=rt,weapon=w);return rt
def stat(st):return S['player'].get_stats_component().get_final_stat(st)
def modifier(st,v):
 s=u.ARStatModifierSpec();s.set_editor_property('StatType',st);s.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);s.set_editor_property('Value',v);return u.ARStatsBlueprintLibrary.apply_stat_modifier(S['player'],s)
def parked():
 for d in S['targets']:d.set_actor_location(u.Vector(10000,10000,100),False,False)
def clear_torch():u.ARStatsBlueprintLibrary.remove_stat_modifiers_by_source(S['player'],u.ARModifierSourceCategory.WEAPON,'Excalibur.Torch.Buff')
def finish(error=None):
 (OUT/'play-result.json').write_text(json.dumps(dict(success=not error,error=error,checks=S['checks'],cases=S['cases'],assets_saved=False),ensure_ascii=False,indent=2,default=str),encoding='utf-8');S['phase']='done';u.unregister_slate_post_tick_callback(callback);u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if S['phase']=='done':return
  if time.monotonic()-S['wall']>260:raise RuntimeError('Timeout '+S['phase'])
  if S['phase']=='boot':
   for path in json.loads((OUT/'assets-to-save.json').read_text(encoding='utf-8')):
    if 'BP_'in path:
     b=u.load_asset(path);check(prop(b,'Status')==u.BlueprintStatus.BS_UP_TO_DATE,'Saved BP compiled '+b.get_name(),str(prop(b,'Status')))
   u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();phase('startup');return
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=u.GameplayStatics.get_player_pawn(world,0)
   if not p:return
   S.update(player=p,world=world,targets=u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatTestDummy))
   for st in [u.ARStatType.MANA_RECOVERY_PER_SECOND,u.ARStatType.STAMINA_RECOVERY_PER_SECOND]:modifier(st,-p.get_stats_component().get_base_stat(st))
   modifier(u.ARStatType.ATTACK_POWER,50);modifier(u.ARStatType.SPELL_POWER,50);modifier(u.ARStatType.MAX_MANA,100)
   for d in S['targets']:d.get_component_by_class(u.CapsuleComponent).set_capsule_radius(80,True)
   parked();p.set_aim_world_location(p.get_actor_location()+u.Vector(1000,0,0));equip('SealedCaliburn');phase('settle');return
  if S['phase']=='settle':
   if age()<.5:return
   S['todo']=[dict(w=w,stage=i,cost=[15,25,25,35][i],m=m,st=st,ok=ok)for w in ['SealedCaliburn','Caliburn','Excalibur']for i in range(4)for m,st,ok in [([15,25,25,35][i]-1,1,False),([15,25,25,35][i],0,False),([15,25,25,35][i],1,True)]];phase('cost');return
  if S['phase']=='cost':
   if S['index']>=len(S['todo']):S['todo']=[dict(w=w,stage=i)for w in ['SealedCaliburn','Caliburn','Excalibur']for i in range(3)];S['index']=0;phase('basic');return
   c=S['todo'][S['index']]
   if S['weapon']!=c['w']:equip(c['w'])
   rt=S['runtime'];u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,c['stage']);rt.set_item_skill_cooldown('KnightSwordsmanship',0);set_resources(c['m'],c['st']);before=resources()
   cost=rt.call_method('검술마나비용조회',(c['stage'],));check(abs(cost-c['cost'])<.001,'Shared cost query '+str(S['index']),cost)
   for _ in range(3):ok=u.WeaponReworkEditorTestLibrary.can_use_knight(rt)
   check(ok==c['ok']and resources()==before,'Pure eligibility and no payment '+str(S['index']))
   status,group=S['player'].get_loadout_component().handle_skill_input(tag('MouseRight'));accepted=status.result==u.ARRequestResult.SUCCESS;check(accepted==c['ok'],'Actual RMB eligibility '+str(S['index']),str(status));expected=[0,0]if accepted else before;check(all(abs(a-b)<.001 for a,b in zip(resources(),expected)),'Actual MP/ST paid once '+str(S['index']),resources());S['cases'].append(dict(c,after=resources()))
   if accepted:
    ex=prop(rt,'Execution');check(prop(ex,'Kind')==[11,13,12,14][c['stage']],'Form mapping '+str(S['index']));phase('cost_wait',execution=ex)
   else:S['index']+=1
   return
  if S['phase']=='cost_wait':
   if valid(S['execution'])and not prop(S['execution'],'Finished'):return
   if age()<.15:return
   S['index']+=1;phase('cost');return
  if S['phase']=='basic':
   if S['index']>=len(S['todo']):S['todo']=[dict(w=w,m=m)for w in ['SealedCaliburn','Caliburn','Excalibur']for m in [0,20,100,180]];S['index']=0;parked();phase('torch');return
   c=S['todo'][S['index']]
   if S['weapon']!=c['w']:equip(c['w'])
   rt=S['runtime'];u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,c['stage']);rt.set_item_skill_cooldown('BasicAttack',0);set_resources(30)
   S['health']=[d.get_health_component().get_current_health()for d in S['targets']]
   for i,d in enumerate(S['targets']):d.set_actor_location(S['player'].get_actor_location()+u.Vector(140,i*30-30,0),False,False)
   status,group=S['player'].get_loadout_component().handle_skill_input(tag('MouseLeft'));check(status.result==u.ARRequestResult.SUCCESS,'Actual basic '+str(c),str(status));ex=prop(rt,'Execution');check(prop(ex,'Kind')==c['stage']+1,'Actual basic stage',prop(ex,'Kind'));check(prop(ex,'평타마나회복량')==[4,4,8][c['stage']],'Per-execution restore snapshot');ex.call_method('평타마나회복시도',(u.ARCombatDamageResult(),));check(not prop(ex,'평타마나회복완료')and abs(resources()[0]-30)<.001,'Zero/unapplied result cannot consume recovery latch');phase('basic_wait',execution=ex,expected=30+[4,4,8][c['stage']]);return
  if S['phase']=='basic_wait':
   if valid(S['execution'])and not prop(S['execution'],'Finished'):return
   if age()<.3:return
   actual=resources()[0];hits=sum(d.get_health_component().get_current_health()<h for d,h in zip(S['targets'],S['health']));check(hits>=2,'Multiple actual targets hit '+str(S['index']),hits);check(abs(actual-S['expected'])<.001,'Exactly one restore despite multi-target '+str(S['index']),actual);S['cases'].append(dict(S['todo'][S['index']],mana_after=actual,targets_hit=hits));S['index']+=1;phase('basic');return
  if S['phase']=='torch':
   if S['index']>=len(S['todo']):equip('Excalibur');phase('full');return
   c=S['todo'][S['index']]
   if S['weapon']!=c['w']:equip(c['w'])
   clear_torch();set_resources(c['m']);rt=S['runtime'];rt.set_item_skill_cooldown('TorchLight',0);before_move=stat(u.ARStatType.MOVE_SPEED);before_def=stat(u.ARStatType.PHYSICAL_DEFENSE);status,group=S['player'].get_loadout_component().handle_skill_input(tag('Shift'));check(status.result==u.ARRequestResult.SUCCESS,'Actual 2S '+str(c),str(status));ex=prop(rt,'Execution');spent=min(c['m']*.5,50);factor=.5+.5*(spent/50);check(abs(prop(ex,'ConsumedMana')-spent)<.001,'Current half and cap '+str(c),prop(ex,'ConsumedMana'));check(abs(prop(ex,'ManaFactor')-factor)<.001,'Cap-normalized potency '+str(c),prop(ex,'ManaFactor'));check(abs(resources()[0]-(c['m']-spent))<.001,'2S pays actual current-half only');expected=spent+stat(u.ARStatType.MAX_HEALTH)*.15;check(abs(S['player'].get_health_component().get_current_shield()-expected)<.001,'Cast shield C plus HP15%',dict(actual=S['player'].get_health_component().get_current_shield(),expected=expected));phase('torch_charge',execution=ex,group=group,before_move=before_move,before_def=before_def,spent=spent,factor=factor);return
  if S['phase']=='torch_charge':
   if age()<1.05:return
   S['player'].get_loadout_component().release_skill_input(S['group']);phase('torch_wait');return
  if S['phase']=='torch_wait':
   if valid(S['execution'])and not prop(S['execution'],'Finished'):return
   if age()<.3:return
   check(abs(stat(u.ARStatType.MOVE_SPEED)/S['before_move']-1.2)<.002,'Fixed move20% even at low MP',stat(u.ARStatType.MOVE_SPEED)/S['before_move']);check(abs(stat(u.ARStatType.PHYSICAL_DEFENSE)-S['before_def']-S['spent']*2)<.002,'Defense100r',stat(u.ARStatType.PHYSICAL_DEFENSE)-S['before_def']);check(abs(prop(prop(S['runtime'],'Effects'),'TorchFactor')-S['factor'])<.001,'Heat damage retains cast factor');S['cases'].append(dict(S['todo'][S['index']],spent=S['spent'],factor=S['factor']));S['index']+=1;phase('torch');return
  if S['phase']=='full':
   clear_torch();rt=S['runtime'];rt.set_editor_property('횃불강화이동속도증가율',.2);set_resources(100);rt.set_item_skill_cooldown('TorchLight',0);before_move=stat(u.ARStatType.MOVE_SPEED);status,group=S['player'].get_loadout_component().handle_skill_input(tag('Shift'));check(status.result==u.ARRequestResult.SUCCESS,'Full actual input');ex=prop(rt,'Execution');rt.set_editor_property('횃불강화이동속도증가율',.9);rt.set_editor_property('횃불최대소비마나',5);phase('full_charge',execution=ex,group=group,before_move=before_move);return
  if S['phase']=='full_charge':
   children=[a for a in u.GameplayStatics.get_all_actors_of_class(world,u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Attack.BP_Excalibur_Attack_C'))if prop(a,'Kind')==22]
   if children:
    child=children[0];check(abs(prop(child,'횃불강화이속배율')-1.2)<.001,'Full child retained cast movement snapshot');check(abs(prop(child,'ManaFactor')-1)<.001,'Full child retained potency after runtime tuning');phase('full_wait',execution=child);return
   if age()>5:raise RuntimeError('No full child')
   return
  if S['phase']=='full_wait':
   if valid(S['execution'])and not prop(S['execution'],'Finished'):return
   if age()<.4:return
   check(abs(stat(u.ARStatType.MOVE_SPEED)/S['before_move']-1.2)<.002,'Full buff uses old snapshot instead of runtime90%');finish()
 except Exception:finish(traceback.format_exc())
def finalize_saved_content():
 checks=[];error=None
 try:
  for path in json.loads((OUT/'assets-to-save.json').read_text(encoding='utf-8')):
   if 'BP_'in path:
    bp=u.load_asset(path);assert prop(bp,'Status')==u.BlueprintStatus.BS_UP_TO_DATE,path;checks.append('Compiled '+path)
  expected={'일반마나소모량':15,'A연계마나소모량':25,'AA연계마나소모량':25,'마지막연계마나소모량':35,'검술스태미나소모량':1,'평타A마나회복량':4,'평타AA마나회복량':4,'평타AAA마나회복량':8,'횃불최대소비마나':50,'횃불현재마나소비비율':.5,'횃불보호막체력비율':.15,'횃불강화이동속도증가율':.2}
  for w in ['Excalibur','Caliburn','SealedCaliburn']:
   obj=u.get_default_object(u.load_class(None,'/Game/Game/Objects/Items/Weapons/'+w+'/RunTime/BP_'+w+'_W.BP_'+w+'_W_C'))
   for k,v in expected.items():assert abs(prop(obj,k)-v)<.0001,(w,k,prop(obj,k))
   checks.append('Saved tuning '+w)
  phases={str(k).lower():v for k,v in prop(u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation'),'PhaseEffects').items()};assert len(phases)==6
  for k in ['primary.14','second.14','torchnormal.21','king.0','initialize.31']:assert prop(phases[k],'screen_aligned'),k
  assert not prop(phases['fullprepare.21'],'screen_aligned');checks.append('Phase mapping six entries preserved')
 except Exception:error=traceback.format_exc()
 (OUT/'final-content-check.json').write_text(json.dumps(dict(success=not error,error=error,checks=checks),ensure_ascii=False,indent=2),encoding='utf-8');u.SystemLibrary.quit_editor()
if (OUT/'FINALIZE_ONLY').exists():
 (OUT/'FINALIZE_ONLY').unlink();finalize_saved_content()
else:callback=u.register_slate_post_tick_callback(tick)
