"""Author the normal and elite encounters for the three live dungeon floors."""
import json
import shutil
from pathlib import Path

import unreal as u

from room_variant_layouts import layouts, rectangle


ROOT = "/Game/Game/Maps"
FLOOR_ONE = ROOT + "/Data/Floors/DA_Floor_Example_01"
PROJECT = Path(u.Paths.project_dir()).resolve()
OUT = PROJECT / "Saved/DungeonEncounters_20261125"
ASSETS = u.EditorAssetLibrary
BLUEPRINTS = u.BlueprintEditorLibrary
AUTHORING = u.ARMapAuthoringLibrary
SUBOBJECTS = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SUBOBJECT = u.SubobjectDataBlueprintFunctionLibrary

# Per floor: S (slime), M (melee), R (ranged), E (elite).
ROSTERS = (
    ("BP_Blue_Slime", "BP_Goblin", "BP_Goblin_Archer", "BP_Wolf"),
    ("BP_Green_Slime", "BP_Ork", "BP_Ork_Archer", "BP_Ork_Shaman"),
    ("BP_purple_Slime", "BP_StoneGolem", "BP_Golem_Archer", "BP_GiantStoneGolem"),
)

# A token is one enemy role and one marker number. Each inner string is one wave.
ENCOUNTERS = (
    {
        "Intro": ("S2 S3 S5 M4 M6",),
        "Normal": ("M1 S3 M4 R5 S6",),
        "Straight": ("S1 M2 M3 R4 S5",),
        "Corner": ("M1 S2 M3 R5 M6",),
        "Cliff": ("M1 M4 S5 S8 R12",),
        "Elite": ("M1 M4 S5 S8 R12", "M2 S3 S6 E10 M11"),
    },
    {
        "Intro": ("S2 M3 M4 S5 M6",),
        "Normal": ("M1 R2 M3 S4 M5 S6",),
        "Straight": ("M1 M2 S3 R4 S5",),
        "Corner": ("M1 M2 S3 R5 M6",),
        "Cliff": ("M1 M4 S5 S8 R7 M12", "M2 M3 S6 R10 M11"),
        "Elite": ("M1 M4 S5 S8 R12", "M2 M3 S6 E10 M11"),
    },
    {
        "Intro": ("S2 M3 M4 S5 M6",),
        "Normal": ("M1 S2 M3 R4 R5 S6",),
        "Straight": ("M1 S2 M3 R4 S5",),
        "Corner": ("M1 S2 M3 R5 S6",),
        "Cliff": ("M1 M4 S5 S8 R7 M12", "M2 M3 S6 R9 R10 S11"),
        "Elite": ("M1 M4 S5 S8 R12", "M2 M3 S6 E10 S11"),
    },
)

EXTRA_POINTS = {
    "Normal_01": {5: (500, 700, 80), 6: (0, -700, 80)},
    "Straight_0": {5: (-500, 0, 110)},
    "Straight_1": {5: (0, -300, 110)},
    "Corner_0": {5: (-500, 700, 110), 6: (-500, -400, 110)},
    "Corner_1": {5: (500, 700, 110), 6: (500, -400, 110)},
    "Corner_2": {5: (500, -700, 110), 6: (500, 400, 110)},
    "Corner_3": {5: (-500, -700, 110), 6: (-500, 400, 110)},
    # Wave one uses the lower-left and upper-right quadrants. Wave two uses the other pair.
    "Cliff_0": {5: (-700, -600, 110), 6: (-700, 600, 110), 7: (700, 1100, 110),
                8: (-700, -1100, 110), 9: (-700, 1100, 110), 10: (700, -600, 110),
                11: (700, -1100, 110), 12: (700, 600, 110)},
}


def props(obj, **values):
    for key, value in values.items():
        obj.set_editor_property(key, value)
    return obj


def get(obj, field):
    return obj.get_editor_property(field)


def copy_asset(source, target):
    asset = ASSETS.load_asset(target) if ASSETS.does_asset_exist(target) else ASSETS.duplicate_asset(source, target)
    assert asset, target
    return asset


def save(asset):
    assert ASSETS.save_loaded_asset(asset, False), asset.get_path_name()


def marker_id(number):
    return f"Goblin_{int(number):02d}"


def markers(blueprint):
    result = {}
    for handle in SUBOBJECTS.k2_gather_subobject_data_for_blueprint(blueprint):
        data = SUBOBJECT.get_data(handle)
        if not isinstance(SUBOBJECT.get_object(data), u.ARMapSpawnPointComponent):
            continue
        component = SUBOBJECT.get_object_for_blueprint(data, blueprint)
        if component:
            marker = str(get(component, "MarkerId"))
            assert marker not in result, (blueprint.get_name(), marker)
            result[marker] = get(component, "relative_location")
    return result


def build_layout(name, source_layout):
    path = ROOT + "/Layouts/Encounters/BP_Layout_Encounter_" + name
    parent = source_layout
    if ASSETS.does_asset_exist(path):
        blueprint = ASSETS.load_asset(path)
    else:
        factory = props(u.BlueprintFactory(), ParentClass=parent)
        directory, asset_name = path.rsplit("/", 1)
        blueprint = u.AssetToolsHelpers.get_asset_tools().create_asset(asset_name, directory, u.Blueprint, factory)
    assert blueprint and BLUEPRINTS.get_blueprint_parent_class(blueprint) == parent, path
    for number, coords in EXTRA_POINTS[name].items():
        marker = AUTHORING.ensure_map_component(blueprint, u.ARMapSpawnPointComponent, f"EncounterSpawn_{number:02d}")
        assert marker, (path, number)
        props(marker, MarkerId=marker_id(number), relative_location=u.Vector(*coords))
    assert AUTHORING.attach_layout_markers_to_origin(blueprint), path
    assert BLUEPRINTS.compile_blueprint(blueprint), path
    actual = markers(blueprint)
    assert all(marker_id(n) in actual for n in range(1, 5)), path
    for number, coords in EXTRA_POINTS[name].items():
        assert (actual[marker_id(number)] - u.Vector(*coords)).length() < .01, (path, number)
    return blueprint, actual


def configure_room(source, blueprint, available, floor, profile, enemies):
    family = profile if profile in ("Intro", "Elite") else str(get(source, "VariantId"))
    name = family + f"_F{floor:02d}"
    room = copy_asset(source.get_path_name(), ROOT + "/Data/Encounters/DA_Room_" + name)
    rules, waves = [], []
    for index, line in enumerate(ENCOUNTERS[floor - 1][profile], 1):
        slots = line.split()
        assert 5 <= len(slots) <= 6 and len({slot[1:] for slot in slots}) == len(slots)
        assert sum(slot[0] == "E" for slot in slots) <= 1
        assert sum(slot[0] == "R" for slot in slots) <= (1 if profile in ("Straight", "Corner") else 2)
        wave_id = f"Wave_{index}"
        rule_ids = []
        for slot in slots:
            marker = marker_id(slot[1:])
            assert marker in available, (name, slot)
            rule_id = f"{wave_id}_{marker}"
            rule_ids.append(rule_id)
            rules.append(props(u.ARMapSpawnRule(), RuleId=rule_id, MarkerIds=[marker],
                               Candidates=[props(u.ARMapEnemyCandidate(), EnemyClass=enemies[slot[0]])],
                               Safety=props(u.ARMapPlacementSafety(), bAdjustNearby=True, SearchRadiusCm=100.0)))
        wave = props(u.ARMapWaveDefinition(), WaveId=wave_id, SpawnRuleIds=rule_ids, DelaySeconds=.8 if index == 1 else 1.2)
        if index > 1:
            props(wave, StartCondition=u.ARMapWaveStart.PREVIOUS_WAVE, PreviousWaveId=f"Wave_{index - 1}")
        waves.append(wave)
    variant = family if profile not in ("Intro", "Elite") else profile + "_01"
    settings = dict(VariantId=variant, LayoutClass=BLUEPRINTS.generated_class(blueprint),
                    bUseCombat=True, SpawnRules=rules, Waves=waves)
    if profile in ("Intro", "Elite"):
        settings["DisplayName"] = "첫 전투방" if profile == "Intro" else "정예 기둥방"
    props(room, **settings)
    valid = room.validate_definition()
    assert valid[0] if isinstance(valid, tuple) else valid, (name, valid)
    return room


def configure_floor(asset, baseline, replacements, floor, next_floor):
    groups = []
    for group in get(baseline, "Groups"):
        group_id = str(get(group, "GroupId"))
        if group_id in ("Intro", "Elite"):
            continue
        if group_id in replacements:
            group.set_editor_property("Candidates", [props(u.ARMapRoomCandidate(), Room=room) for room in replacements[group_id]])
        if group_id in ("Straight", "Corner", "Cliff", "Trap"):
            props(group, bUseMaximum=True, Maximum=1)
        if group_id == "Normal":
            group.set_editor_property("Weight", .05)
        groups.append(group)
    added_rooms = (
        ("Intro", "첫 전투방", 1, True),
        ("Elite", "정예 기둥방", 2, False),
    )
    for key, title, distance, exact in added_rooms:
        rule = props(u.ARMapDistanceRule(), Minimum=distance, bUseMaximum=exact, Maximum=distance)
        groups.append(props(u.ARMapGroupDefinition(), GroupId=key, DisplayName=title, Distance=rule,
                            bUseMaximum=True, Maximum=1, Candidates=[props(u.ARMapRoomCandidate(), Room=replacements[key][0])]))
    counts = {"Intro": 1, "Elite": 1, "Cliff": 1, "Normal": 3}
    requirements = [req for req in get(baseline, "Requirements") if str(get(req, "GroupId")) not in counts]
    for key, count in counts.items():
        requirements.append(props(u.ARMapRequiredPlacement(), RequirementId="Required_" + key, GroupId=key, Count=count))
    props(asset, DisplayName=("숲의 층", "오크 부족의 층", "코어의 층")[floor - 1],
          Groups=groups, Requirements=requirements, NextFloor=next_floor)
    if floor > 1:
        asset.set_editor_property("FloorId", f"Dungeon_{floor:02d}")


def install():
    OUT.mkdir(parents=True, exist_ok=True)
    base = ASSETS.load_asset(FLOOR_ONE)
    relative = Path("Content/Game/Maps/Data/Floors/DA_Floor_Example_01.uasset")
    backup = OUT / "Backup" / relative
    if not backup.exists():
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT / relative, backup)
    floors = [base] + [copy_asset(FLOOR_ONE, f"{ROOT}/Data/Floors/DA_Floor_Encounter_{n:02d}") for n in (2, 3)]
    families = {}
    room_geometry = layouts()
    room_geometry["Normal_01"] = {"floor": rectangle(1, 1, 17, 31)}
    for name, points in EXTRA_POINTS.items():
        for x, y, _ in points.values():
            tile_x, tile_y = x // 100 + 9, y // 100 + 16
            assert all((tile_x + i, tile_y + j) in room_geometry[name]["floor"] for i in (-1, 0, 1) for j in (-1, 0, 1)), name
        folder = "/Data/Rooms/" if name == "Normal_01" else "/Variants/"
        source = ASSETS.load_asset(ROOT + folder + "DA_Room_" + name)
        assert source, name
        families[name] = (source, *build_layout(name, get(source, "LayoutClass")))
    authored_rooms = []
    for floor, roster in enumerate(ROSTERS, 1):
        enemies = {}
        for role, name in zip("SMRE", roster):
            path = f"/Game/Game/Objects/Characters/Enemies/Blueprints/Ch{floor}/{name}.{name}_C"
            enemies[role] = u.load_class(None, path)
            assert enemies[role], path
        replacements = {
            "Intro": [configure_room(*families["Normal_01"], floor, "Intro", enemies)],
            "Elite": [configure_room(*families["Cliff_0"], floor, "Elite", enemies)],
        }
        for name, assets in families.items():
            profile = name.split("_")[0]
            replacements.setdefault(profile, []).append(configure_room(*assets, floor, profile, enemies))
        authored_rooms.extend(room for rooms in replacements.values() for room in rooms)
        configure_floor(floors[floor - 1], base, replacements, floor, floors[min(floor, 2)])
    for _, blueprint, _ in families.values():
        save(blueprint)
    for asset in [*authored_rooms, *reversed(floors)]:
        save(asset)
    report = {"floors": [a.get_path_name() for a in floors], "rooms": [a.get_path_name() for a in authored_rooms],
              "layouts": [bp.get_path_name() for _, bp, _ in families.values()]}
    (OUT / "Applied.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    install()
