"""Reuse Test_Level2's existing game mode on the other saved playable maps."""
import unreal,json
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/PlayerDefaults_20261025'
GM=unreal.load_class(None,'/Game/Game/Tests/Blueprints/BP_TestPlayer.BP_TestPlayer_C');assert GM
assert unreal.get_default_object(GM).get_editor_property('default_pawn_class').get_path_name()=='/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C'
changed=[]
for name in ['/Game/Game/Tests/Maps/Test_Level','/Game/Game/Tests/Weapons/Excalibur/L_ExcaliburTrial','/Game/LevelTestXY']:
    world=unreal.EditorLoadingAndSavingUtils.load_map(name);assert world
    ws=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.WorldSettings)[0]
    ws.set_editor_property('default_game_mode',GM)
    assert unreal.EditorLoadingAndSavingUtils.save_map(world,name),name
    changed.append(name)
(O/'reuse-game-mode.json').write_text(json.dumps({'success':True,'existingGameMode':GM.get_path_name(),'maps':changed,'newGameModeCreated':False,'gameModeAssetsModified':False},ensure_ascii=False,indent=2),encoding='utf-8')
