"""Apply confirmed class and sealed-weapon stat defaults; back up all targets first."""
import json,traceback,shutil,hashlib,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/BalanceThrust_20261101';O.mkdir(parents=True,exist_ok=True);B=P.parent/'_Backups/StartBalance_20261101';r={'success':False,'saved':[]}
paths={'Player':'/Game/Game/Objects/Characters/Player/BP_Player_Pixel','Goblin':'/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin','Archer':'/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin_Archer','Sealed':'/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn'}
try:
 assets={k:unreal.load_asset(v) for k,v in paths.items()};assert all(assets.values())
 for k,path in paths.items():
  source=P/'Content'/Path(path.removeprefix('/Game/')).with_suffix('.uasset');dest=B/source.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
  if not dest.exists():shutil.copy2(source,dest)
  assert hashlib.sha256(source.read_bytes()).digest()==hashlib.sha256(dest.read_bytes()).digest(),str(source)
 stats={'Player':{'MAX_HEALTH':100,'MAX_MANA':100,'MAX_STAMINA':100,'ATTACK_POWER':0,'SPELL_POWER':0,'PHYSICAL_DEFENSE':0,'FIRE_DEFENSE':0,'MAGIC_DEFENSE':0,'OVERALL_DAMAGE_REDUCTION':0,'ATTACK_SPEED':100,'CRITICAL_CHANCE':0,'CRITICAL_DAMAGE':150,'EVASION':0,'COOLDOWN_REDUCTION':0,'RANGE':100,'STAGGER_RESISTANCE':50,'MANA_RECOVERY_PER_SECOND':1},'Goblin':{'MAX_HEALTH':110,'STAGGER_RESISTANCE':5},'Archer':{'MAX_HEALTH':100,'STAGGER_RESISTANCE':5}}
 for k,changes in stats.items():
  bp=assets[k];obj=unreal.get_default_object(bp.generated_class());component=obj.get_stats_component();base=dict(component.get_editor_property('base_stats'))
  for name,value in changes.items():base[getattr(unreal.ARStatType,name)]=float(value)
  component.set_editor_property('base_stats',base)
  for name,value in changes.items():assert abs(component.get_base_stat(getattr(unreal.ARStatType,name))-value)<.001,(k,name)
  assert unreal.EditorAssetLibrary.save_loaded_asset(bp,only_if_is_dirty=False);r['saved'].append(k)
 da=assets['Sealed'];assert len(da.get_editor_property('default_stat_modifiers'))==0,'Existing weapon modifiers must be preserved'
 mods=[]
 for typ,val in [('ATTACK_POWER',50),('SPELL_POWER',50),('ATTACK_SPEED',40)]:
  spec=unreal.ARStatModifierSpec();spec.set_editor_property('stat_type',getattr(unreal.ARStatType,typ));spec.set_editor_property('value',float(val));spec.set_editor_property('duration',-1.0);mods.append(spec)
 da.set_editor_property('default_stat_modifiers',mods);assert unreal.EditorAssetLibrary.save_loaded_asset(da,only_if_is_dirty=False);r['saved'].append('Sealed');r.update(success=True,backup=str(B),stats=stats,weapon={'ATTACK_POWER':50,'SPELL_POWER':50,'ATTACK_SPEED':40})
except Exception:r['error']=traceback.format_exc();unreal.log_error(r['error'])
(O/'stats_patch.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
