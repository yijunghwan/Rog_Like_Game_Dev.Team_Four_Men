"""Read saved map/player defaults and snapshot before the requested switch."""
import unreal,json,hashlib,shutil
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/PlayerDefaults_20261025';O.mkdir(parents=True,exist_ok=True)
B=unreal.BlueprintEditorLibrary;L=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
snapshot=O/'before-files.json'
if not snapshot.exists():
    files={str(f.relative_to(P)).replace('\\','/'):hashlib.sha256(f.read_bytes()).hexdigest() for folder in ['Content','Source','Config'] for f in (P/folder).rglob('*') if f.is_file()}
    snapshot.write_text(json.dumps(files,indent=2),encoding='utf-8')
    dest=O/'Before/Config/DefaultEngine.ini';dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(P/'Config/DefaultEngine.ini',dest)
def path(v):return v.get_path_name() if v else None
report={'gameModes':{},'maps':{}}
def mode(cls):
    if not cls or path(cls) in report['gameModes']:return
    c=unreal.get_default_object(cls)
    report['gameModes'][path(cls)]={k:path(c.get_editor_property(k)) for k in ['default_pawn_class','player_controller_class','hud_class','game_state_class','player_state_class']}
    report['gameModes'][path(cls)]['startPlayersAsSpectators']=c.get_editor_property('start_players_as_spectators')
    if isinstance(c.get_class(),unreal.Class):
        package=cls.get_path_name().split('.')[0]
        if package.startswith('/Game/'):
            src=P/'Content'/(package.removeprefix('/Game/')+'.uasset');dst=O/'Before'/src.relative_to(P);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
for p in ['/Game/Game/Tests/Blueprints/BP_TestGameMode','/Game/Game/Tests/Blueprints/BP_TestPlayer']:mode(B.generated_class(unreal.load_asset(p)))
for name in ['/Game/Game/Tests/Maps/Test_Level','/Game/Game/Tests/Maps/Test_Level2','/Game/Game/Tests/Weapons/Excalibur/L_ExcaliburTrial','/Game/LevelTestXY']:
    world=unreal.EditorLoadingAndSavingUtils.load_map(name);assert world,name
    if name=='/Game/LevelTestXY':
        descs=unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
        if isinstance(descs,tuple):descs=next(x for x in descs if not isinstance(x,bool))
        unreal.WorldPartitionBlueprintLibrary.load_actors([d.guid for d in descs])
    ws=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.WorldSettings)[0];cls=ws.get_editor_property('default_game_mode');mode(cls)
    pawns=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.Pawn)
    starts=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.PlayerStart)
    report['maps'][name]={'gameMode':path(cls),'pawns':[{'name':a.get_name(),'class':path(a.get_class()),'autoPossess':str(a.get_editor_property('auto_possess_player')),'location':str(a.get_actor_location())} for a in pawns],'starts':[{'name':a.get_name(),'location':str(a.get_actor_location())} for a in starts]}
    src=P/'Content'/(name.removeprefix('/Game/')+'.umap');dst=O/'Before'/src.relative_to(P);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
(O/'inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
