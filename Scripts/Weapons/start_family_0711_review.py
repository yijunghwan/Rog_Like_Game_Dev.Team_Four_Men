"""Reopen the rendered test session after interruption, using existing fixtures."""
import unreal as u,sys,time,json,traceback
from pathlib import Path
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/Patch0711_20261121';sys.path.insert(0,str(P/'Scripts/Weapons'))
u.EditorPythonScripting.set_keep_python_script_alive(True)
review={'phase':'boot','wall':time.monotonic()};review_cb=None
def start_review(dt):
 try:
  if review['phase']=='boot':
   if time.monotonic()-review['wall']<12:return
   changes=[]
   for w in ['Excalibur','Caliburn','SealedCaliburn']:
    d=u.load_asset('/Game/Game/Objects/Items/Weapons/'+w+'/DA/DA_'+w);skills=list(d.get_editor_property('SkillDefinitions'))
    for s in skills:
     if str(s.get_editor_property('SkillId'))!='Liberation':continue
     changes.append(dict(weapon=w,before_cd=s.get_editor_property('BaseCooldown'),before_min=s.get_editor_property('MinimumCooldown')))
     s.set_editor_property('BaseCooldown',0.);s.set_editor_property('MinimumCooldown',0.)
     s.set_editor_property('SkillDescription',u.Text('처치·실제 체력 피해로 사용권을 충전합니다(최대 1회). 최초 1회 지급. 잃은 체력 100% 보호막 10초, 계승 10초, 재시전 원탁, 종료 후 반동 10초. 일반 쿨타임 0초.'))
    d.set_editor_property('SkillDefinitions',skills);u.EditorAssetLibrary.save_loaded_asset(d,False)
   (OUT/'liberation-definition-check.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2),encoding='utf-8')
   review['phase']='play';u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();return
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  p=u.GameplayStatics.get_player_pawn(world,0)
  if not p:return
  loadout=p.get_loadout_component();req=loadout.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,status=loadout.commit_loadout_acquisition(req.token)
  if not rt:raise RuntimeError('Review equip: '+str(status))
  review['phase']='running';u.unregister_slate_post_tick_callback(review_cb)
  exec((P/'Scripts/Weapons/test_family_0711_lifecycle.py').read_text(encoding='utf-8'),globals())
 except Exception:
  (OUT/'review-start-error.txt').write_text(traceback.format_exc(),encoding='utf-8');u.unregister_slate_post_tick_callback(review_cb);u.log_error(traceback.format_exc())
review_cb=u.register_slate_post_tick_callback(start_review)
