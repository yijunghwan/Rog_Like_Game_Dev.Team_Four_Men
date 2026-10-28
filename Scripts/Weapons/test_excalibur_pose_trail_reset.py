"""Reuse real-input, damage and heat tests, now require no outgoing trail residue."""
import unreal
from pathlib import Path
p=Path(unreal.Paths.project_dir()).resolve()
source=(p/'Scripts/Weapons/test_excalibur_vfx_followup.py').read_text(encoding='utf8')
source=source.replace("OUT=P/'Saved/ExcaliburVfxFollowup_20261016'","OUT=P/'Saved/ExcaliburTrailDeath_20261016'")
source=source.replace("MODE='post' if (OUT/'patch.json').exists() else 'pre'","MODE='post'")
source=source.replace("'white_line_reproduced','field_start'","'white_line_reproduced','pre_cancel','field_start'")
source=source.replace("check(S.get('white_line_reproduced',False),'Observe old thrust residual')","check(S.get('pre_cancel',{}).get('visible',False),'Original third-hit trail visible before cancel');check(not S.get('white_line_reproduced',False),'No old thrust residual')")
needle="if t<.58 and kind==14 and trail.is_visible() and 'basic_thrust' in row['trail']:S['white_line_reproduced']=True"
assert needle in source
source=source.replace(needle,needle+"\n   if t<.58 and kind==14:check(not trail.is_visible() and not prop(v,'SecondTrail').is_visible() and not prop(v,'ThrustWind').is_visible(),'No outgoing pose trails during AAA1S prepare')")
needle="fx=prop(S['rt'],'Effects');old=(prop(v,'MotionKind'),prop(v,'MotionTime'),prop(fx,'SwordHeat'))"
assert needle in source
source=source.replace(needle,needle+"\n for name in ['Trail','SecondTrail','ThrustWind']:prop(v,name).set_visibility(True)\n v.call_method('BeginPose')\n for name in ['Trail','SecondTrail','ThrustWind']:check(not prop(v,name).is_visible(),'BeginPose resets '+name)")
exec(compile(source,str(p/'Scripts/Weapons/test_excalibur_pose_trail_reset.py'),'exec'))
