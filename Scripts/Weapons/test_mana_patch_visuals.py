"""Run camera and phase audits against saved content; preserve earlier diagnostic evidence."""
from pathlib import Path
import json,time,traceback
import unreal as u
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/ManaCameraPhasePatch_20261116/visuals';OUT.mkdir(exist_ok=True)
u.EditorPythonScripting.set_keep_python_script_alive(True)
J={'index':0,'results':[]};handoff=None
JOBS=[('camera','Scripts/Camera/audit_deadzone_pie.py','Saved/CameraDeadZoneAudit_20261116','result.json'),('phase','Scripts/Weapons/audit_phase_orientation.py','Saved/AAAFieldOrientationAudit_20261116','phase-audit.json'),('aaa','Scripts/Weapons/audit_aaa_field_orientation.py','Saved/AAAFieldOrientationAudit_20261116','result.json')]
def next_job():
 if J['index']>=len(JOBS):
  (OUT/'validation.json').write_text(json.dumps(dict(success=all(x['success']for x in J['results']),jobs=J['results'],assets_saved=False),ensure_ascii=False,indent=2),encoding='utf-8');u.SystemLibrary.quit_editor();return
 name,path,old,result=JOBS[J['index']];J['name']=name;J['result']=OUT/name/result;(OUT/name).mkdir(exist_ok=True)
 source=(P/path).read_text(encoding='utf-8-sig').replace(old,'Saved/ManaCameraPhasePatch_20261116/visuals/'+name).replace('u.SystemLibrary.quit_editor()','audit_completed()')
 ns={'__file__':str(P/path),'audit_completed':completed};exec(compile(source,path,'exec'),ns)
def completed():
 global handoff
 try:
  d=json.loads(J['result'].read_text(encoding='utf-8'));assert d['success'],d.get('error')
  count=0
  if J['name']=='camera':
   assert len(d['cases'])==6
   for c in d['cases']:
    v=c['rendered_centre_delta'];a=c['anchor_delta'];assert sum((x-y)**2 for x,y in zip(v,a))**.5<1,(c,'Rendered view does not match anchor')
    assert abs(c['player_rendered_distance']-(100 if c['condition']in ['edge','outside']else 56.5685))<1,c;count+=1
  elif J['name']=='phase':
   assert len(d['rows'])==6
   for r in d['rows']:
    assert r['components'],r
    if r['screen_aligned']:
     assert all(c['up_dot_screen_up']>.99 and c['right_dot_screen_right']>.99 for c in r['components']),r
    count+=1
  else:
   assert len(d['cases'])==4
   for c in d['cases']:
    assert len(c['samples'])==3
    for sample in c['samples']:
     found=[]
     for a in sample['actors']:
      for component in a['components']:
       asset=component['asset']or''
       if any(x in asset for x in ['FB_Phase_Plant','FB_Phase_Eruption','FB_HTML_field']):found.append(component)
     assert found,(c['requested_direction'],sample['stage'])
     assert all(x['up_dot_screen_up']>.99 for x in found),(c['requested_direction'],sample['stage'],found);count+=1
  J['results'].append(dict(name=J['name'],success=True,checks=count))
 except Exception:J['results'].append(dict(name=J['name'],success=False,error=traceback.format_exc()))
 J['index']+=1;J['wait']=time.monotonic();handoff=u.register_slate_post_tick_callback(wait)
def wait(dt):
 if time.monotonic()-J['wait']<.8 or u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():return
 u.unregister_slate_post_tick_callback(handoff);next_job()
next_job()
