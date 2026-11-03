"""Read saved goblin class defaults; never save assets."""
import unreal,json,traceback
from pathlib import Path
p=Path(unreal.Paths.project_saved_dir())/'GoblinBalance_20261101';p.mkdir(parents=True,exist_ok=True);r={'success':False,'enemies':[]}
try:
 for name in ['BP_Goblin','BP_Goblin_Archer']:
  bp=unreal.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/'+name);cdo=unreal.get_default_object(bp.generated_class());stats=cdo.get_stats_component()
  names=['MAX_HEALTH','ATTACK_POWER','SPELL_POWER','DEFENSE','MOVE_SPEED','ATTACK_SPEED','STAGGER_POWER','STAGGER_RESISTANCE','MAX_GROGGY','CRITICAL_CHANCE']
  row=dict(name=name,stats={},attacks=str(cdo.get_editor_property('Attacks')))
  for n in names:
   try:row['stats'][n]=stats.get_base_stat(getattr(unreal.ARStatType,n))
   except Exception as e:row['stats'][n]='unavailable: '+str(e)
  row['all_stats']=str(unreal.ARMapAuthoringLibrary.describe_properties(stats));r['enemies'].append(row)
 r['success']=True
except Exception:r['error']=traceback.format_exc();unreal.log_error(r['error'])
(p/'defaults.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
