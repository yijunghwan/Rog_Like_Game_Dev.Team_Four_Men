"""Run with UnrealEditor-Cmd -run=pythonscript; do not save assets."""

import json
from pathlib import Path
import unreal

packages = [
    "/Game/Map/BP_DebugEnemy",
    "/Game/Map/BP_RoomBase",
    "/Game/Map/BP_RoomBase_XY",
    "/Game/Map/BP_RoomManager",
    "/Game/Map/BP_TestPlayer",
    "/Game/Map/BP_TestPlayer_Child_XY",
    "/Game/Map/Door/BP_Door",
    "/Game/Map/Door/BP_Door_Up",
    "/Game/Map/Door/BP_Door_Down",
    "/Game/Map/Door/BP_Door_Left",
    "/Game/Map/Door/BP_Door_Right",
]
registry = unreal.AssetRegistryHelpers.get_asset_registry()
registry.search_all_assets(True)
results = []
for package in packages:
    asset = unreal.load_asset(package)
    if not isinstance(asset, unreal.Blueprint):
        raise RuntimeError("Blueprint unavailable: " + package)
    unreal.BlueprintEditorLibrary.compile_blueprint(asset)
    status = str(asset.get_editor_property("status"))
    results.append({"package": package, "status": status})
    if status != str(unreal.BlueprintStatus.BS_UP_TO_DATE):
        raise RuntimeError("Blueprint compile did not pass: " + package + " " + status)
project = Path(unreal.Paths.project_dir()).resolve()
destination = project / "Saved/MapDelivery/blueprint_validation.json"
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
unreal.log("MAP_BLUEPRINT_VALIDATION_OK " + str(len(results)))
