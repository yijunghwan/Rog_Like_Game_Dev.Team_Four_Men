"""Rendered PIE: live HP/kill callbacks, dash guarantees, clock restoration, royal trails."""
import unreal as u, time,json,traceback,math
from pathlib import Path
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/Patch0711_20261121'
L={'phase':'start','checks':[],'wall':time.monotonic(),'tails':0,'early_tails':0,'dash_samples':0};cb=None
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def check(ok,n,d=None):
 L['checks'].append(dict(passed=bool(ok),name=n,detail=d))
 if not ok:raise RuntimeError(n+' '+str(d))
def phase(n,**kw):L.update(phase=n,real=time.monotonic(),**kw)
def age():return time.monotonic()-L['real']
def now():return u.ARTimeBlueprintLibrary.get_time_group_seconds(L['p'],u.ARTimeGroup.PLAYER)
def stat(t):return L['p'].get_stats_component().get_final_stat(t)
def query(source):return u.ARStatsBlueprintLibrary.get_stat_modifiers_by_source(L['p'],u.ARModifierSourceCategory.WEAPON,source)
def tag(name):
 t=u.GameplayTag();t.import_text('(TagName="Input.Skill.'+name+'")');return t
def key(k):return L['p'].get_loadout_component().handle_skill_input(tag(k))
def res(m=200):
 for c,v in [(L['p'].get_mana_component(),m),(L['p'].get_stamina_component(),200)]:
  c.restore(100000,L['source'])
  if c.get_current()>v:c.try_consume(c.get_current()-v,L['source'])
def damage(target,amount,attacker=None,ignore_shield=True):
 if attacker is None:attacker=u.GameplayStatics.get_all_actors_of_class(L['world'],u.ARCombatTestDummy)[0]
 r=u.ARCombatDamageRequest();r.set_editor_property('Attacker',attacker);r.set_editor_property('Target',target);r.set_editor_property('BaseDamage',amount);r.set_editor_property('Attribute',u.ARDamageAttribute.VOID);r.set_editor_property('bApplyEvasion',False);r.set_editor_property('bCanCrit',False);r.set_editor_property('bIgnoreDefense',True);r.set_editor_property('bIgnoreShield',ignore_shield);r.set_editor_property('bApplyAmplification',False);r.set_editor_property('bApplyOnHitEffects',False);r.set_editor_property('Source',L['source']);return u.ARCombatBlueprintLibrary.apply_combat_damage(L['p'],r)
def finish(err=None):
 (OUT/'lifecycle-result.json').write_text(json.dumps(dict(success=err is None,error=err,checks=L['checks'],tail_samples=L['tails'],early_tails=L['early_tails'],dash_samples=L['dash_samples'],assets_saved=False),ensure_ascii=False,indent=2,default=str),encoding='utf-8');L['phase']='done';u.unregister_slate_post_tick_callback(cb)
 if err:u.log_error(err)
 else:u.log('PATCH0711_LIFECYCLE_OK')
def tick(dt):
 try:
  if time.monotonic()-L['wall']>120:raise RuntimeError('Lifecycle timeout '+L['phase'])
  if L['phase']=='start':
   world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world();p=u.GameplayStatics.get_player_pawn(world,0);L.update(world=world,p=p)
   source=u.ARSourceInfo();source.set_editor_property('SourceId','Patch0711.Lifecycle');L['source']=source
   # The previous suite leaves Excalibur equipped and ordinary time restored.
   rt=next(x for x in p.get_loadout_component().get_loadout_item_snapshots() if False) if False else None
   # Find the live runtime via the existing effects actor reference, avoiding saved defaults.
   effects=u.GameplayStatics.get_all_actors_of_class(world,u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_OwnerEffects.BP_Excalibur_OwnerEffects_C'))
   fx=next(x for x in effects if valid(prop(x,'Runtime')));rt=prop(fx,'Runtime');L.update(rt=rt,fx=fx)
   fx.call_method('EndInheritance',(False,));p.get_health_component().restore_health(100000,source);p.get_health_component().clear_shields();rt.call_method('GrantInheritanceUses',(-1,));rt.call_method('SetLightningStacks',(10,))
   h=stat(u.ARStatType.MAX_HEALTH);part=math.ceil(h*.01);r=damage(p,part);check(r.outcome==u.ARDamageOutcome.APPLIED,'Actual HP damage accepted',str(r));check(prop(rt,'Lightning')==7,'Actual HP callback loses three',prop(rt,'Lightning'));check(prop(rt,'계승게이지')==0,'Actual small damage carry')
   damage(p,part);check(prop(rt,'계승게이지')==1,'Actual two HP events form one gauge');check(prop(rt,'Lightning')==4,'Separate HP callbacks lose six')
   shield=u.ARShieldSpec();shield.set_editor_property('Amount',50.);shield.set_editor_property('Duration',30.);shield.set_editor_property('Source',source);u.ARResourceBlueprintLibrary.apply_shield(p,shield)
   gauge=prop(rt,'계승게이지');n=prop(rt,'Lightning');damage(p,5.,ignore_shield=False);check(prop(rt,'계승게이지')==gauge and prop(rt,'Lightning')==n,'Shield-only damage changes neither gauge nor lightning')
   # Reuse a real combat enemy in a transient fixture; no enemy content changes.
   cls=u.load_class(None,'/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin.BP_Goblin_C')
   if not cls:
    matches=[x for x in u.EditorAssetLibrary.list_assets('/Game',True,False) if x.endswith('/BP_Goblin.BP_Goblin')];check(len(matches)==1,'Locate existing goblin fixture',matches);cls=u.BlueprintEditorLibrary.generated_class(u.load_asset(matches[0]))
   transform=u.Transform(location=p.get_actor_location()+u.Vector(10000,10000,0))
   enemy=u.ARMapRuntimeTestLibrary.spawn_probe_actor(p,cls,transform);before=prop(rt,'계승게이지');r=damage(enemy,100000,p);check(prop(r,'bKilledTarget'),'Actual enemy killed');check(prop(rt,'계승게이지')==before+1,'Owner kill event adds one X gauge')
   res();rt.call_method('ClearCombo',());u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,0);rt.set_item_skill_cooldown('KnightSwordsmanship',0);p.set_aim_world_location(p.get_actor_location()+u.Vector(1000,0,0));status,group=key('MouseRight');check(status.result==u.ARRequestResult.SUCCESS,'Actual dash skill input');phase('dash',ex=prop(rt,'Execution'));return
  if L['phase']=='dash':
   ex=L['ex']
   if valid(ex) and not prop(ex,'Finished'):
    if prop(ex,'Moving'):
     L['dash_samples']+=1;check(query('Excalibur.1S.DashEvasion').exists,'Dash movement owns guaranteed-evasion modifier')
    return
   check(L['dash_samples']>0,'Observed actual dash window');check(not query('Excalibur.1S.DashEvasion').exists,'Dash guarantee removed at completion')
   L['rt'].call_method('GrantInheritanceUses',(1,));L['rt'].set_item_skill_cooldown('Liberation',0);status,group=key('X');check(status.result==u.ARRequestResult.SUCCESS,'Actual X initial input',str(status));phase('cast');return
  if L['phase']=='cast':
   if age()<.2:return
   rate=u.ARTimeBlueprintLibrary.get_time_group_rate(L['p'],u.ARTimeGroup.WORLD);check(abs(rate-.33)<.001,'Initial cast World rate exactly .33',rate);phase('inherit');return
  if L['phase']=='inherit':
   if not prop(L['fx'],'Inherited'):return
   check(prop(L['rt'],'Lightning')==30,'Inheritance fixes lightning at thirty');check(abs(stat(u.ARStatType.DEFENSE_PENETRATION)-50)<.001,'Inheritance penetration fifty');check(abs(prop(L['rt'],'벼락적용보너스')-70)<.001,'Inheritance bonus seventy, no extra multiplier')
   res();status,group=key('X');check(status.result==u.ARRequestResult.SUCCESS,'Actual X recast without new use',str(status));check(prop(L['rt'],'InheritanceUses')==0,'Recast never consumes a second charge');phase('round');return
  if L['phase']=='round':
   for ex in u.GameplayStatics.get_all_actors_of_class(L['world'],u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Attack.BP_Excalibur_Attack_C')):
    if prop(ex,'Kind')!=50:continue
    comp=prop(ex,'PixelKnightTail');sprite=comp.get_sprite();t=now()-prop(ex,'StartTime');i=prop(ex,'KnightIndex')
    visible=comp.is_visible() and valid(sprite)
    if visible:
     L['tails']+=1;idx=int(sprite.get_name().rsplit('_',1)[1]);expected=max(0,min(171,int(t*30)));check(abs(idx-expected)<=1,'Tail frame matches native thirty-fps clock',dict(knight=i,age=t,sprite=idx,expected=expected))
     # Both TickRound and the approved 30-fps source use these three stage starts.
     if t<[1.3,2.,2.7][i//4]-.01:L['early_tails']+=1
   if age()<8:return
   check(L['tails']>0,'Observed actual moving trails');check(L['early_tails']==0,'No trail before stage attack',L['early_tails']);check(abs(u.ARTimeBlueprintLibrary.get_time_group_rate(L['p'],u.ARTimeGroup.WORLD)-1)<.001,'World time restored after recast')
   finish();return
 except Exception:finish(traceback.format_exc())
cb=u.register_slate_post_tick_callback(tick)
