"""PIE-only cancellation, shield coexistence, low MP and real death cleanup."""
import unreal as u,time,json,traceback
from pathlib import Path
OUT=Path(u.Paths.project_dir()).resolve()/'Saved/Patch0711_20261121'
E={'phase':'start','wall':time.monotonic(),'checks':[]};edge_cb=None
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def check(ok,name,detail=None):
 E['checks'].append(dict(passed=bool(ok),name=name,detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def phase(n,**kw):E.update(phase=n,real=time.monotonic(),**kw)
def equip(name):
 l=E['p'].get_loadout_component();q=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/'+name+'/DA/DA_'+name));rt,status=l.commit_loadout_acquisition(q.token);check(valid(rt),'Equip edge '+name,str(status));E.update(rt=rt,fx=prop(rt,'Effects'));return rt
def mana(v):
 c=E['p'].get_mana_component();c.restore(100000,E['source']);c.try_consume(max(0,c.get_current()-v),E['source'])
def key(name):
 t=u.GameplayTag();t.import_text('(TagName="Input.Skill.'+name+'")');return E['p'].get_loadout_component().handle_skill_input(t)
def query(source):return u.ARStatsBlueprintLibrary.get_stat_modifiers_by_source(E['p'],u.ARModifierSourceCategory.WEAPON,source)
def damage(v):
 r=u.ARCombatDamageRequest();r.set_editor_property('Attacker',E['dummy']);r.set_editor_property('Target',E['p']);r.set_editor_property('BaseDamage',v);r.set_editor_property('Attribute',u.ARDamageAttribute.VOID);r.set_editor_property('bApplyEvasion',False);r.set_editor_property('bCanCrit',False);r.set_editor_property('bIgnoreDefense',True);r.set_editor_property('bIgnoreShield',True);r.set_editor_property('bApplyAmplification',False);r.set_editor_property('bApplyOnHitEffects',False);r.set_editor_property('Source',E['source']);return u.ARCombatBlueprintLibrary.apply_combat_damage(E['p'],r)
def finish(error=None):
 (OUT/'edge-result.json').write_text(json.dumps(dict(success=error is None,error=error,checks=E['checks'],assets_saved=False),ensure_ascii=False,indent=2,default=str),encoding='utf-8');u.unregister_slate_post_tick_callback(edge_cb)
 if error:u.log_error(error)
 else:u.log('PATCH0711_EDGES_OK')
def tick(dt):
 try:
  if time.monotonic()-E['wall']>80:raise RuntimeError('Edge timeout '+E['phase'])
  if E['phase']=='start':
   world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world();p=u.GameplayStatics.get_player_pawn(world,0);source=u.ARSourceInfo();source.set_editor_property('SourceId','Patch0711.Edge');E.update(p=p,world=world,source=source,dummy=u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatTestDummy)[0]);rt=equip('Excalibur');E['fx'].call_method('EndInheritance',(False,));p.get_health_component().restore_health(100000,source);p.get_health_component().clear_shields()
   rt.call_method('SetLightningStacks',(10,));handles=[str(prop(rt,n)) for n in ['벼락공속핸들','벼락이속핸들','벼락피해핸들','벼락방관핸들']];rt.call_method('SetLightningStacks',(10,));check(handles==[str(prop(rt,n)) for n in ['벼락공속핸들','벼락이속핸들','벼락피해핸들','벼락방관핸들']],'Identical lightning leaves all handles unchanged')
   E['cases']=[0,20];phase('torch');return
  if E['phase']=='torch':
   if not E['cases']:phase('coexist');return
   c=E['cases'].pop(0);E['p'].get_health_component().clear_shields();mana(c);E['rt'].set_item_skill_cooldown('TorchLight',0);status,group=key('Shift');check(status.result==u.ARRequestResult.SUCCESS,'Actual low MP 2S '+str(c));ex=prop(E['rt'],'Execution');h=E['p'].get_stats_component().get_final_stat(u.ARStatType.MAX_HEALTH);check(abs(prop(ex,'ConsumedMana')-c*.5)<.001,'Actual half mana '+str(c));check(abs(E['p'].get_health_component().get_current_shield()-h*(.15+c*.005))<.001,'Low MP shield formula '+str(c));E['p'].get_loadout_component().release_skill_input(group);phase('torch_wait',ex=ex);return
  if E['phase']=='torch_wait':
   if valid(E['ex']) and not prop(E['ex'],'Finished'):return
   phase('torch');return
  if E['phase']=='coexist':
   p=E['p'];health=p.get_health_component();health.clear_shields();health.restore_health(100000,E['source']);r=damage(20);check(r.outcome==u.ARDamageOutcome.APPLIED,'Shield fixture real HP loss')
   shield=u.ARShieldSpec();shield.set_editor_property('Amount',25.);shield.set_editor_property('Duration',30.);shield.set_editor_property('Source',E['source']);u.ARResourceBlueprintLibrary.apply_shield(p,shield)
   h=p.get_stats_component().get_final_stat(u.ARStatType.MAX_HEALTH);missing=h-health.get_current_health();E['fx'].call_method('계승보호막부여',());check(abs(health.get_current_shield()-(25+missing))<.001,'X preserves unrelated shield');E['fx'].call_method('계승보호막부여',());check(abs(health.get_current_shield()-(25+missing))<.001,'X repeat replaces only own source');health.restore_health(100000,E['source']);E['fx'].call_method('계승보호막부여',());check(abs(health.get_current_shield()-(25+missing))<.001,'Full health retains old X remainder');before=health.get_current_shield();equip('Caliburn');check(abs(health.get_current_shield()-before)<.001,'X shield survives unequip');rt=equip('Excalibur');rt.call_method('GrantInheritanceUses',(1,));mana(100);u.ARTimeBlueprintLibrary.set_time_group_rate(p,u.ARTimeGroup.WORLD,.8);status,group=key('X');check(status.result==u.ARRequestResult.SUCCESS,'X cancellation fixture input');phase('cancel_cast');return
  if E['phase']=='cancel_cast':
   if time.monotonic()-E['real']<.15:return
   rate=u.ARTimeBlueprintLibrary.get_time_group_rate(E['p'],u.ARTimeGroup.WORLD);check(abs(rate-.33)<.001,'Cast override independent of old .8 rate');E['p'].get_action_component().cancel_all_actions(u.ARActionCancelReason.MANUAL);phase('cancel_wait');return
  if E['phase']=='cancel_wait':
   if time.monotonic()-E['real']<.1:return
   rate=u.ARTimeBlueprintLibrary.get_time_group_rate(E['p'],u.ARTimeGroup.WORLD);check(abs(rate-.8)<.001,'Cancelled cast restores prior .8 rate',rate);u.ARTimeBlueprintLibrary.set_time_group_rate(E['p'],u.ARTimeGroup.WORLD,1.);rt=E['rt'];rt.call_method('GrantInheritanceUses',(-1,));rt.call_method('계승게이지적립',(37,));equip('Caliburn');check(query('Excalibur.Memory.Stored').exists and query('Excalibur.Memory.Gauge').stack_count==37,'Hidden integer memory exists while unequipped');damage(100000);check(E['p'].get_health_component().is_dead(),'Actual player death');phase('dead');return
  if E['phase']=='dead':
   if time.monotonic()-E['real']<.1:return
   for source in ['Excalibur.Memory.Stored','Excalibur.Memory.Gauge','Excalibur.Memory.Use']:check(not query(source).exists,'Death clears '+source)
   finish();return
 except Exception:finish(traceback.format_exc())
edge_cb=u.register_slate_post_tick_callback(tick)
