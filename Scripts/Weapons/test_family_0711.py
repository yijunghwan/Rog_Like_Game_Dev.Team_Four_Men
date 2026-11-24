"""Rendered PIE checks, transient fixtures only. Leaves editor open for visual review."""
import unreal as u, time,json,traceback
from pathlib import Path
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/Patch0711_20261121'
u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'boot','wall':time.monotonic(),'checks':[],'index':0};callback=None
SOURCE=u.ARSourceInfo();SOURCE.set_editor_property('SourceId','Patch0711.Test')
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def check(ok,name,detail=None):
 S['checks'].append(dict(passed=bool(ok),name=name,detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def phase(name,**args):S.update(phase=name,real=time.monotonic(),**args);(OUT/'test-progress.json').write_text(json.dumps(dict(phase=name,checks=len(S['checks'])),ensure_ascii=False),encoding='utf-8')
def age():return time.monotonic()-S['real']
def stat(t):return S['p'].get_stats_component().get_final_stat(t)
def addstat(t,v):
 s=u.ARStatModifierSpec();s.set_editor_property('StatType',t);s.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);s.set_editor_property('Value',v);return u.ARStatsBlueprintLibrary.apply_stat_modifier(S['p'],s)
def setstat(t,v):addstat(t,v-S['p'].get_stats_component().get_base_stat(t))
def equip(w):
 l=S['p'].get_loadout_component();req=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/'+w+'/DA/DA_'+w));rt,status=l.commit_loadout_acquisition(req.token);check(valid(rt),'Equip '+w,str(status));S.update(rt=rt,weapon=w);return rt
def res(m,st=100):
 for c,v in [(S['p'].get_mana_component(),m),(S['p'].get_stamina_component(),st)]:
  c.restore(100000,SOURCE)
  if c.get_current()>v:c.try_consume(c.get_current()-v,SOURCE)
def mana():return S['p'].get_mana_component().get_current()
def tag(key):
 t=u.GameplayTag();t.import_text('(TagName="Input.Skill.'+key+'")');return t
def input(key):return S['p'].get_loadout_component().handle_skill_input(tag(key))
def actual_damage(amount):
 r=u.ARCombatDamageRequest();r.set_editor_property('Target',S['p']);r.set_editor_property('BaseDamage',amount);r.set_editor_property('Attribute',u.ARDamageAttribute.VOID);r.set_editor_property('bGuaranteedHit',True);r.set_editor_property('bCanCrit',False);r.set_editor_property('bIgnoreDefense',True);r.set_editor_property('bIgnoreShield',True);r.set_editor_property('bApplyAmplification',False);r.set_editor_property('Source',SOURCE);return u.ARCombatBlueprintLibrary.apply_combat_damage(S['p'],r)
def emit_received(amount):
 c=u.ARDamageHitContext();c.set_editor_property('HealthDamageSnapshot',amount);c.set_editor_property('Target',S['p'])
 r=u.ARCombatDamageResult();r.set_editor_property('Outcome',u.ARDamageOutcome.APPLIED);r.set_editor_property('HitContext',c);S['rt'].call_method('HandleCombatReceived',(S['p'],r))
def save_result(error=None):
 (OUT/'play-result.json').write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],assets_saved=False,visual_review_pending=True),ensure_ascii=False,indent=2,default=str),encoding='utf-8')
def done(error=None):
 save_result(error);phase('failed' if error else 'manual');u.unregister_slate_post_tick_callback(callback)
 if error:u.log_error(error)
 else:u.log('PATCH0711_NUMERIC_OK -- editor left in PIE for visual review')
def tick(dt):
 try:
  if S['phase']=='boot':
   if time.monotonic()-S['wall']<12:return
   if not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play()
   phase('startup');return
  if S['phase'] in ['failed','manual']:return
  if time.monotonic()-S['wall']>360:raise RuntimeError('Timeout '+S['phase'])
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=u.GameplayStatics.get_player_pawn(world,0)
   if not p or age()<1:return
   S.update(p=p,world=world,targets=u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatTestDummy))
   setstat(u.ARStatType.MANA_RECOVERY_PER_SECOND,0);setstat(u.ARStatType.STAMINA_RECOVERY_PER_SECOND,0)
   setstat(u.ARStatType.MAX_MANA,200);setstat(u.ARStatType.MAX_HEALTH,200)
   p.get_health_component().restore_health(100000,SOURCE)
   for i,d in enumerate(S['targets']):d.set_actor_location(p.get_actor_location()+u.Vector(140,i*35-35,0),False,False)
   p.set_aim_world_location(p.get_actor_location()+u.Vector(1000,0,0))
   equip('SealedCaliburn');phase('static');return
  if S['phase']=='static':
   for w,cap in [('SealedCaliburn',10),('Caliburn',20),('Excalibur',30)]:
    rt=equip(w);cfg=prop(rt,'무기설정');check(prop(rt,'MaximumLightning')==cap,'Family cap '+w,prop(rt,'MaximumLightning'))
    check(prop(rt,'검술스태미나소모량')==0,'Skill stamina removed '+w)
    for i,cost in enumerate([15,25,25,35]):check(rt.call_method('검술마나비용조회',(i,))==cost,'DA form cost '+w+str(i))
    rt.call_method('SetLightningStacks',(0,));base_as=stat(u.ARStatType.ATTACK_SPEED);base_ms=stat(u.ARStatType.MOVE_SPEED);base_dmg=stat(u.ARStatType.OVERALL_DAMAGE_AMPLIFICATION)
    for n in [1,10,20,30]:
     rt.call_method('SetLightningStacks',(n,));count=min(n,cap);b=count+10*(count//10);pen=0 if count<10 else 10+10*(count//10)
     check(prop(rt,'Lightning')==count,'Clamp '+w+str(n));check(abs(stat(u.ARStatType.ATTACK_SPEED)/base_as-(1+b/100))<.001,'Lightning AS '+w+str(n),stat(u.ARStatType.ATTACK_SPEED)/base_as);check(abs(stat(u.ARStatType.MOVE_SPEED)/base_ms-(1+b/100))<.001,'Lightning MS '+w+str(n));check(abs(stat(u.ARStatType.OVERALL_DAMAGE_AMPLIFICATION)-base_dmg-b)<.001,'Lightning damage '+w+str(n));check(abs(stat(u.ARStatType.DEFENSE_PENETRATION)-pen)<.001,'Lightning pen '+w+str(n))
    rt.call_method('SetLightningStacks',(0,))
   rt=S['rt'];check(prop(rt,'InheritanceUses')==1,'First X acquisition one use',prop(rt,'InheritanceUses'))
   rt.call_method('계승게이지적립',(99,));check(prop(rt,'계승게이지')==0,'Ready use suppresses gauge')
   rt.call_method('GrantInheritanceUses',(-1,));h=stat(u.ARStatType.MAX_HEALTH)
   rt.call_method('계승피해적립',(h*.01,));check(prop(rt,'계승게이지')==0,'Small HP damage accumulates');rt.call_method('계승피해적립',(h*.01,));check(prop(rt,'계승게이지')==1,'Exact two percent HP yields one gauge')
   rt.call_method('계승게이지적립',(36,));rt.call_method('계승피해적립',(h*.005,));equip('Caliburn');rt=equip('Excalibur');check(prop(rt,'계승게이지')==37 and prop(rt,'InheritanceUses')==0 and prop(rt,'계승피해잔여비율')==0,'Drop/reacquire restores integer state only')
   rt.call_method('계승게이지적립',(63,));check(prop(rt,'InheritanceUses')==1 and prop(rt,'계승게이지')==0,'100 gauge gives single charge');rt.call_method('GrantInheritanceUses',(10,));check(prop(rt,'InheritanceUses')==1,'Single use cap')
   S['todo']=[dict(w=w,stage=i) for w in ['SealedCaliburn','Caliburn','Excalibur'] for i in range(4)];S['index']=0;phase('skill');return
  if S['phase']=='skill':
   if S['index']>=len(S['todo']):S['todo']=[dict(w=w,stage=i,regen=r)for w in ['SealedCaliburn','Caliburn','Excalibur']for i in range(3)for r in [0,1,3]];S['index']=0;phase('basic');return
   case=S['todo'][S['index']];rt=equip(case['w']);u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,case['stage']);rt.set_item_skill_cooldown('KnightSwordsmanship',0);res(150,0);before=mana();status,group=input('MouseRight');check(status.result==u.ARRequestResult.SUCCESS,'Actual RMB at zero ST '+str(case),str(status));check(abs(mana()-(before-[15,25,25,35][case['stage']]))<.001,'Actual mana cost once '+str(case),mana());phase('skill_wait',ex=prop(rt,'Execution'));return
  if S['phase']=='skill_wait':
   if valid(S['ex']) and not prop(S['ex'],'Finished'):return
   if age()<.2:return
   S['index']+=1;phase('skill');return
  if S['phase']=='basic':
   if S['index']>=len(S['todo']):equip('Excalibur');phase('shield');return
   case=S['todo'][S['index']];rt=equip(case['w']);u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,case['stage']);rt.set_item_skill_cooldown('BasicAttack',0);setstat(u.ARStatType.MANA_RECOVERY_PER_SECOND,case['regen']);res(30,100);status,group=input('MouseLeft');check(status.result==u.ARRequestResult.SUCCESS,'Actual basic '+str(case),str(status));ex=prop(rt,'Execution')
   check(prop(ex,'StageBaseStagger')==10,'Body stagger base ten '+str(case),prop(ex,'StageBaseStagger'));check(prop(ex,'StaggerCoefficient')==([1,1,2][case['stage']]),'Basic stagger multiplier '+str(case),prop(ex,'StaggerCoefficient'))
   req=u.ARCombatDamageRequest();req.set_editor_property('Attacker',S['p']);req.set_editor_property('Target',S['targets'][0]);req.set_editor_property('BaseDamage',1.);req.set_editor_property('bGuaranteedHit',True);req.set_editor_property('bCanCrit',False);req.set_editor_property('bIgnoreDefense',True);req.set_editor_property('bApplyOnHitEffects',False);req.set_editor_property('Source',SOURCE)
   r=u.ARCombatBlueprintLibrary.apply_combat_damage(S['p'],req);check(r.outcome==u.ARDamageOutcome.APPLIED,'Real result fixture applied',str(r.outcome))
   ex.call_method('평타마나회복시도',(r,));expected=30+([2,2,4][case['stage']])+2*case['regen'];check(abs(mana()-expected)<.001,'Mana formula '+str(case),mana());ex.call_method('평타마나회복시도',(r,));check(abs(mana()-expected)<.001,'One per execution latch '+str(case))
   setstat(u.ARStatType.MANA_RECOVERY_PER_SECOND,0);phase('basic_wait',ex=ex);return
  if S['phase']=='basic_wait':
   if valid(S['ex']) and not prop(S['ex'],'Finished'):return
   S['index']+=1;phase('basic');return
  if S['phase']=='shield':
   rt=S['rt'];res(100);rt.set_item_skill_cooldown('TorchLight',0);status,group=input('Shift');check(status.result==u.ARRequestResult.SUCCESS,'Actual 2S cast');ex=prop(rt,'Execution');check(abs(prop(ex,'ConsumedMana')-50)<.001,'2S current-half cap');expected=stat(u.ARStatType.MAX_HEALTH)*.65;check(abs(S['p'].get_health_component().get_current_shield()-expected)<.001,'2S C50 shield65 percent HP',dict(actual=S['p'].get_health_component().get_current_shield(),expected=expected));S['p'].get_loadout_component().release_skill_input(group);phase('shield_wait',ex=ex);return
  if S['phase']=='shield_wait':
   if valid(S['ex']) and not prop(S['ex'],'Finished'):return
   rt=S['rt'];fx=prop(rt,'Effects');S['p'].get_health_component().clear_shields();actual_damage(50);missing=stat(u.ARStatType.MAX_HEALTH)-S['p'].get_health_component().get_current_health();fx.call_method('계승보호막부여',());check(abs(S['p'].get_health_component().get_current_shield()-missing)<.001,'X shield equals actual missing HP',dict(missing=missing,shield=S['p'].get_health_component().get_current_shield()));fx.call_method('계승보호막부여',());check(abs(S['p'].get_health_component().get_current_shield()-missing)<.001,'X same source replaces not stacks')
   rt.call_method('GrantInheritanceUses',(1,));res(200);setstat(u.ARStatType.MANA_RECOVERY_PER_SECOND,1);done();return
 except Exception:done(traceback.format_exc())
callback=u.register_slate_post_tick_callback(tick)
