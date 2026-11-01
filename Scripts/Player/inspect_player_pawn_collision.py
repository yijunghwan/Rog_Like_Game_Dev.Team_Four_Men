"""Read the saved pixel player and enemy capsule collision settings."""
import json,traceback,shutil,hashlib,unreal
from pathlib import Path
p=Path(unreal.Paths.project_dir());out=p/'Saved/PlayerPawnCollision';out.mkdir(parents=True,exist_ok=True)
r={'success':False,'actors':[]}
try:
 r['setter_help']=str(unreal.PrimitiveComponent.set_collision_response_to_channel.__doc__)
 for name,path in [('Player','/Game/Game/Objects/Characters/Player/BP_Player_Pixel'),('Goblin','/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin'),('GoblinArcher','/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin_Archer')]:
  bp=unreal.load_asset(path);cdo=unreal.get_default_object(bp.generated_class());cap=cdo.get_component_by_class(unreal.CapsuleComponent)
  channels={n:unreal.CollisionChannel.cast(i) for n,i in [('WorldStatic',0),('WorldDynamic',1),('Pawn',2),('Visibility',3)]}
  before={n:str(cap.get_collision_response_to_channel(c)) for n,c in channels.items()}
  if name=='Player' and '-ApplyPawnIgnore' in unreal.SystemLibrary.get_command_line():
   source=p/'Content/Game/Objects/Characters/Player/BP_Player_Pixel.uasset';backup=p.parent/'_Backups/PlayerPawnCollision_20261101/BP_Player_Pixel.uasset';backup.parent.mkdir(parents=True,exist_ok=True)
   if not backup.exists():shutil.copy2(source,backup)
   assert hashlib.sha256(source.read_bytes()).digest()==hashlib.sha256(backup.read_bytes()).digest()
   cap.set_collision_response_to_channel(channels['Pawn'],unreal.CollisionResponseType.ECR_IGNORE)
   after={n:str(cap.get_collision_response_to_channel(c)) for n,c in channels.items()}
   assert all(after[n]==before[n] for n in ['WorldStatic','WorldDynamic','Visibility'])
   assert unreal.EditorAssetLibrary.save_loaded_asset(bp,only_if_is_dirty=False)
   r['backup']=str(backup);r['player_before']=before
  r['actors'].append(dict(name=name,profile=str(cap.get_collision_profile_name()),enabled=str(cap.get_collision_enabled()),object_type=str(cap.get_collision_object_type()),responses={n:str(cap.get_collision_response_to_channel(c)) for n,c in channels.items()}))
 r['success']=True
except Exception:r['error']=traceback.format_exc();unreal.log_error(r['error'])
(out/'inspect.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
