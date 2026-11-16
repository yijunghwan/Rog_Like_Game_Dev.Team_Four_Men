"""Saved royal VFX + real 2S/X damage-number/impact/shake timing. No asset saves."""
from pathlib import Path
import unreal as u,json,time,traceback
P=Path(u.Paths.project_dir()).resolve();D=P/'Saved/XPresentationPatch_20261116';u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'boot','wall':time.monotonic(),'checks':[],'samples':[],'shots':[]};callback=None
SRC=u.ARSourceInfo();SRC.set_editor_property('SourceId','RoyalPatch.Test')
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def check(ok,name,detail=None):
 S['checks'].append(dict(name=name,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def now():return u.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],u.ARTimeGroup.PLAYER)
def rates():return[u.ARTimeBlueprintLibrary.get_time_group_rate(S['p'],g)for g in [u.ARTimeGroup.WORLD,u.ARTimeGroup.PLAYER]]
def phase(n,**kw):S.update(phase=n,start=now()if'p'in S else 0,real=time.monotonic(),**kw);S['start']=now()if'p'in S else 0
# Captures are only diagnostics, never inputs to game logic.
def shot(label):
 f=str(D/(label+'.png'));u.SystemLibrary.execute_console_command(S['world'],'HighResShot 1280x720 filename="'+f+'"',u.GameplayStatics.get_player_controller(S['world'],0));S['shots'].append(f)
def tag(n):t=u.GameplayTag();t.import_text('(TagName="Input.Skill.'+n+'")');return t
def press(n):
 status,group=S['p'].get_loadout_component().handle_skill_input(tag(n));check(status.result==u.ARRequestResult.SUCCESS,'Actual input '+n,str(status));return group
def refill():
 for c in [S['p'].get_mana_component(),S['p'].get_stamina_component()]:c.restore(100000,SRC)
def park(hit,aim=None):
 for i,d in enumerate(S['targets']):d.set_actor_location(S['p'].get_actor_location()+(aim or u.Vector(1,0,0))*150+u.Vector(0,(i-1)*15,0)if hit else u.Vector(10000,10000,100),False,False)
def effects():return[a for a in u.GameplayStatics.get_all_actors_of_class(S['world'],u.ARCombatSpriteEffect)]
def animations():return[c.get_flipbook().get_name()for a in effects()for c in a.get_components_by_class(u.PaperFlipbookComponent)if c.get_flipbook()]
def pulse_reset():S.update(saw=False,pulse_start=None,pulse_end=None,queued=set(),max_shake=0.,shot_pulse=False)
def observe(king=False):
 state=list(u.WeaponReworkEditorTestLibrary.impact_debug_state(S['p']));r=rates();S['samples'].append(dict(case=('x'+str(S.get('royal_case',0)))if king else'torch'+str(S.get('torch_case',0)),real=time.monotonic(),clock=now(),rates=r,debug=state))
 S['max_shake']=max(S['max_shake'],state[5])
 if r[1]<.1:
  S['queued'].add(state[1])
  if not S['saw']:
   check(S['hit'],'Only actual positive hit slows player');check(state[1]==state[2]==state[3],'Number ready / request / apply share the impact frame',state);check(abs(r[1]-.03)<.001,'Near-stop player3%',r)
   if not king:check(abs(r[0]-.03)<.001,'2S near-stop world3%',r)
   else:check(r[0]<=.0011,'X preserves stronger existing world stop',r)
   numbers=[(a,[c for c in a.get_components_by_class(u.PaperSpriteComponent)if c.get_sprite()and c.get_sprite().get_path_name()in S['digits']])for a in effects()];numbers=[(a,cs)for a,cs in numbers if cs];check(bool(numbers),'Actual damage number glyphs exist before stop');check(all(c.is_visible()for a,cs in numbers for c in cs),'Glyphs visible immediately');S['saw']=True;S['pulse_start']=time.monotonic()
 elif S['saw']and S['pulse_end']is None:
  S['pulse_end']=time.monotonic();shot('x_numbers_after_stop'if king else'torch_numbers_after_stop')
def finish(error=None):
 (D/'play-result.json').write_text(json.dumps(dict(success=not error,error=error,checks=S['checks'],samples=S['samples'],shots=S['shots'],assets_saved=False),ensure_ascii=False,indent=2,default=str),encoding='utf-8');S['phase']='done';u.unregister_slate_post_tick_callback(callback);u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if S['phase']=='done':return
  if time.monotonic()-S['wall']>160:raise RuntimeError('Timeout '+S['phase'])
  if S['phase']=='boot':
   path='/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_';at=u.get_default_object(u.load_class(None,path+'Attack.BP_Excalibur_Attack_C'));vis=u.get_default_object(u.load_class(None,path+'Visual.BP_Excalibur_Visual_C'))
   for i in range(12):
    frames=prop(at,'PixelKnightFrames'+str(i));check(len(frames)==172 and any(frames) and all('/Excalibur/Effects/RoyalX/'in f.get_path_name()for f in frames if f),'Reloaded approved knight layer '+str(i))
   frames=prop(vis,'PixelKingFrames');check(len(frames)==172 and any(frames) and all('/Excalibur/Effects/RoyalX/'in f.get_path_name()for f in frames if f),'Reloaded approved king layers')
   profile=u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation');S['digits']={x.get_path_name()for style in prop(profile,'Glyphs')for key in ['Normal','Critical']for x in prop(style,key)if x};ph={str(k).lower():v for k,v in prop(profile,'phase_effects').items()};check('initialize.31'not in ph and'initialize.32'in ph,'Legacy first-cast circle / recast-only embellishment');check(abs(prop(profile,'TorchFullImpactSeconds')-.09)<.0001 and abs(prop(profile,'KingsImpactSeconds')-.14)<.0001,'Distinct impact durations');u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();phase('startup');return
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=u.GameplayStatics.get_player_pawn(world,0)
   if not p:return
   S.update(p=p,world=world,targets=u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatTestDummy))
   for st in [u.ARStatType.ATTACK_POWER,u.ARStatType.SPELL_POWER]:
    spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',st);spec.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);spec.set_editor_property('Value',50);u.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
   l=p.get_loadout_component();q=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,status=l.commit_loadout_acquisition(q.token);check(valid(rt),'Equip actual Excalibur',str(status));S['rt']=rt
   for d in S['targets']:d.get_component_by_class(u.CapsuleComponent).set_capsule_radius(80,True)
   p.set_aim_world_location(p.get_actor_location()+u.Vector(1000,0,0));phase('settle');return
  if S['phase']=='settle':
   if time.monotonic()-S['real']>.5:phase('torch_start',torch_case=0)
   return
  if S['phase']=='torch_start':
   refill();S['rt'].set_item_skill_cooldown('TorchLight',0);S['hit']=S['torch_case']!=2;park(S['hit']);S['health']=[d.get_health_component().get_current_health()for d in S['targets']];pulse_reset();g=press('Shift');phase('torch_charge',group=g,released=False);return
  if S['phase']=='torch_charge':
   ex=prop(S['rt'],'Execution')
   if valid(ex):S['aim']=prop(ex,'Aim')
   park(S['hit'],S.get('aim'));observe()
   if S['torch_case']==0 and not S['released']and now()-S['start']>1.05:S['p'].get_loadout_component().release_skill_input(S['group']);S['released']=True
   if (not valid(ex)or prop(ex,'Finished'))and now()-S['start']>1.1:phase('torch_done')
   return
  if S['phase']=='torch_done':
   observe()
   if time.monotonic()-S['real']<.6:return
   if S['torch_case']==1 and (not S['saw']or S['pulse_end']is None):return
   expected=S['torch_case']==1;check(S['saw']==expected,'2S normal/full/miss gating '+str(S['torch_case']));check(abs(rates()[1]-1)<.001 and abs(rates()[0]-1)<.001,'2S both rates restored');check(len(S['queued'])<=1,'Multi-target stop not stacked')
   if expected:
    duration=S['pulse_end']-S['pulse_start'];check(.055<duration<.35,'2S short real duration',duration);check(sum(d.get_health_component().get_current_health()<h for d,h in zip(S['targets'],S['health']))>=2,'Full attack hit multiple actual enemies');check(S['max_shake']==0,'No unintended 2S shake')
   if S['torch_case']<2:phase('torch_start',torch_case=S['torch_case']+1)
   else:phase('royal_start',royal_case=0)
   return
  if S['phase']=='royal_start':
   if prop(prop(S['rt'],'Effects'),'Inherited'):return
   refill();S['hit']=S['royal_case']==0;park(S['hit']);S['rt'].call_method('GrantInheritanceUses',(1,));S['rt'].set_item_skill_cooldown('Liberation',0);press('X');phase('royal_cast',captured=False);return
  if S['phase']=='royal_cast':
   elapsed=now()-S['start'];ex=prop(S['rt'],'Execution')
   if elapsed>.65 and not S['captured']:
    check('FB_Phase_Crown'not in animations(),'No added crown over first-cast magic circle');visual=prop(S['rt'],'Visual');check(prop(visual,'CastRing').get_sprite().get_name()=='S_liberation_cast_ring_v01_128x128_draft','Original cast circle asset preserved');shot('x_cast_preserved');S['captured']=True
   if not valid(ex)or prop(ex,'Finished'):check(elapsed>=1.35,'Approved1.4s cast hold preserved',elapsed);phase('royal_recast')
   return
  if S['phase']=='royal_recast':
   S['rt'].set_item_skill_cooldown('Liberation',0);pulse_reset();press('X');phase('royal_wait',captured=False,king_at=None,king_shot=False,knight_seen=False,knight_indices=set(),king_prepared=False);return
  if S['phase']=='royal_wait':
   elapsed=now()-S['start'];observe(True);ex=prop(S['rt'],'Execution')
   if S['hit']and valid(ex)and elapsed>3.5 and not S['king_prepared']:
    center=prop(ex,'RoundCenter')
    for i,d in enumerate(S['targets']):d.set_actor_location(center+u.Vector(0,(i-1)*10,0),False,False)
    S['king_health']=[d.get_health_component().get_current_health()for d in S['targets']];S['king_prepared']=True
   if elapsed>.25 and not S['captured']:check('FB_Royal_RecastCrown'in animations(),'Actual early recast embellishment');shot('x_recast_start');S['captured']=True
   if elapsed>.2:
    for a in u.GameplayStatics.get_all_actors_of_class(world,u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Attack.BP_Excalibur_Attack_C')):
     for c in a.get_components_by_class(u.PaperSpriteComponent):
      if c.get_sprite()and c.is_visible()and c.get_sprite().get_name().startswith('S_Royal_Knight'):
       if not S['knight_seen']:shot('x_recast_knight')
       S['knight_seen']=True;S['knight_indices'].add(int(prop(a,'KnightIndex')))
   if valid(ex)and prop(ex,'KingsFired')and S['king_at']is None:S['king_at']=now()
   if S['king_at']is not None and now()-S['king_at']>.12 and not S['king_shot']:
    vis=prop(S['rt'],'Visual');f=prop(vis,'KingTail').get_sprite();check(f and f.get_name().startswith('S_Royal_King'),'Actual giant corona / plunge layer');shot('x_recast_king');S['king_shot']=True
   if (not valid(ex)or prop(ex,'Finished'))and elapsed>3:phase('royal_done')
   return
  if S['phase']=='royal_done':
   observe(True)
   if time.monotonic()-S['real']<.4:return
   check(S['saw']==S['hit'],'King actual hit / miss gating');check(S['knight_seen'],'Actual approved knight trail appears');check({i//4 for i in S['knight_indices']}=={0,1,2},'All three actual knight-wave trails appear',sorted(S['knight_indices']));check(S['king_shot'],'King strike occurs');check(len(S['queued'])<=1,'King multi-target pulse once');check(abs(rates()[1]-1)<.001,'Player clock restored after X stop');check(S['max_shake']<=7,'Readable bounded shake strength',S['max_shake'])
   if S['hit']:
    check(sum(d.get_health_component().get_current_health()<h for d,h in zip(S['targets'],S['king_health']))>=2,'King damages multiple actual targets')
    check(S['max_shake']>.01,'Camera actually shakes during slowed world',S['max_shake']);check(S['pulse_end']is not None,'King pulse expires in real time');check(.1<S['pulse_end']-S['pulse_start']<.4,'King longer real pulse',S['pulse_end']-S['pulse_start'])
   else:check(S['max_shake']==0,'King miss does not shake')
   state=list(u.WeaponReworkEditorTestLibrary.impact_debug_state(S['p']));check(state[5]<.001,'Shake returns exactly to zero',state)
   if S['royal_case']==0:phase('royal_start',royal_case=1)
   else:finish()
 except Exception:finish(traceback.format_exc())
if (D/'FINISH_AUTHORING').exists():(D/'FINISH_AUTHORING').unlink();u.SystemLibrary.quit_editor()
else:callback=u.register_slate_post_tick_callback(tick)
