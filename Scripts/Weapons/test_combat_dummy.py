"""Real saved-map inputs; never enlarge capsules or normalize target Z."""
import math,time,traceback
SRC=u.ARSourceInfo();SRC.set_editor_property('SourceId','DummyPatch.Validation')
AC=u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Attack.BP_Excalibur_Attack_C')
MC=u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_MagicSword.BP_Excalibur_MagicSword_C')
def now():return u.ARTimeBlueprintLibrary.get_time_group_seconds(player,u.ARTimeGroup.PLAYER)
initial=[a.get_actor_location()for a in dummies]
cases=[dict(kind='1S',stage=s,angle=angle,size=i)for i in range(3)for s in range(4)for angle in [0,90,180,270]]
cases += [dict(kind=k,stage=0,angle=90,size=i)for k in ['2Snormal','2Sfull','Q']for i in range(3)]
T={'phase':'next','index':-1,'rows':[],'checks':[],'deadline':time.monotonic()+400}
def check(ok,name,detail=None):
 T['checks'].append(dict(passed=bool(ok),name=name,detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def save(error=None):dump('play-result.json',dict(success=not error,error=error,rows=T['rows'],checks=T['checks']))
def state(n):T.update(phase=n,start=now())
def shot(n):u.SystemLibrary.execute_console_command(world,'HighResShot 1280x720 filename="'+str(D/(n+'.png'))+'"',u.GameplayStatics.get_player_controller(world,0))
for a in dummies:
 row=inspect(a);check(not row['snap'],'Saved dummy snap disabled',row['name']);check(row['pos'][2]>a.get_component_by_class(u.CapsuleComponent).get_scaled_capsule_half_height(),'Capsule above ground',row);check('NO_COLLISION'in row['spriteCollision'],'Artwork has no combat collision',row['name']);check('Scarecrow'in row['sprite'],'Approved idle asset',row['sprite'])
def run(dt):
 try:
  if time.monotonic()>T['deadline']:raise RuntimeError('Runtime test timeout')
  if T['phase']=='next':
   T['index']+=1
   if T['index']>=len(cases):
    check(all(x['damage']>0 for x in T['rows']),'All 57 natural-height target hits');check(any(x['hitAnimationSeen']for x in T['rows']),'Hit animation visible during real combat');check(any(x['returnedIdle']for x in T['rows']),'Hit animation returns to idle');save();u.unregister_slate_post_tick_callback(test_callback);dump('READY_FOR_REVIEW.json',{'cases':len(T['rows'])});return
   c=cases[T['index']];T['case']=c;target=dummies[c['size']];T['target']=target
   for a,loc in zip(dummies,initial):a.set_actor_location(loc,False,True);a.restore_dummy()
   # Preserve the saved target's natural height, size, and capsule geometry.
   a=math.radians(c['angle']);dist=160 if c['kind'].startswith('2S')else(360 if c['kind']=='Q'else 180)
   b=target.get_actor_location();player.set_actor_location(u.Vector(b.x-math.cos(a)*dist,b.y-math.sin(a)*dist,98),False,True)
   l=player.get_loadout_component();q=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,status=l.commit_loadout_acquisition(q.token);T['rt']=rt
   check(status.result==u.ARRequestResult.SUCCESS,'Equip actual weapon',str(status));rt.call_method('CompleteTorchCooldown')
   for skill in ['TorchLight','KnightSwordsmanship','SwordThrow']:rt.set_item_skill_cooldown(skill,0)
   if c['kind']=='Q':rt.call_method('GrantHeldSword')
   for r in [player.get_mana_component(),player.get_stamina_component()]:r.restore(100000,SRC)
   T['row']={'case':c,'targetBefore':inspect(target),'before':target.get_health_component().get_current_health(),'hitAnimationSeen':False,'returnedIdle':False,'samples':[]};T['released']=False;state('settle');return
  age=now()-T['start'];c=T['case'];target=T['target'];sprite=target.get_component_by_class(u.PaperFlipbookComponent)
  if T['phase']=='settle':
   if age<.45:return
   if T['index']==0 and not T.get('idleShot'):shot('dummy_idle');T['idleShot']=True;return
   rt=T['rt'];u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,c['stage']);player.set_aim_world_location(target.get_actor_location())
   key='MouseRight'if c['kind']=='1S'else('Q'if c['kind']=='Q'else'Shift');tag=u.GameplayTag();tag.import_text('(TagName="Input.Skill.'+key+'")');status,group=player.get_loadout_component().handle_skill_input(tag);T['group']=group;T['row']['input']=str(status);check(status.result==u.ARRequestResult.SUCCESS,'Actual input '+str(c),str(status));state('playing');return
  if c['kind']=='2Snormal'and age>1.1 and not T['released']:player.get_loadout_component().release_skill_input(T['group']);T['released']=True
  fb=sprite.get_flipbook();name=fb.get_name()if fb else''
  if name=='FB_Scarecrow_Hit':
   T['row']['hitAnimationSeen']=True
   if T['index']==0 and not T.get('hitShot'):shot('dummy_hit');T['hitShot']=True
  if T['row']['hitAnimationSeen']and name=='FB_Scarecrow_Idle':T['row']['returnedIdle']=True
  if len(T['row']['samples'])<3 and (name=='FB_Scarecrow_Hit'or age>1.3):T['row']['samples'].append(dict(age=age,animation=name,frame=sprite.get_playback_position_in_frames(),target=inspect(target)))
  if age<(4.3 if c['kind']=='2Sfull'else(2.5 if c['stage']==3 else 1.9)):return
  after=target.get_health_component().get_current_health();T['row'].update(after=after,damage=T['row']['before']-after,targetAfter=inspect(target));T['rows'].append(T['row']);save();state('next')
 except Exception:save(traceback.format_exc());u.unregister_slate_post_tick_callback(test_callback)
test_callback=u.register_slate_post_tick_callback(run)
