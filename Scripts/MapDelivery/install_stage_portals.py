"""Install approved portal flipbooks and connect the live dungeon's two floor exits."""
from functools import reduce
from math import gcd
from pathlib import Path
import json
import shutil
import sys

import unreal as u

PROJECT = Path(u.Paths.project_dir()).resolve()
OUTPUT = PROJECT / "Saved/StagePortals_20261118"
SOURCE = PROJECT / "ArtSource/Production/20261118/PortalOpening"
MAPS = "/Game/Game/Maps"
PORTALS = MAPS + "/System/Portals"
BLUEPRINTS = u.BlueprintEditorLibrary
ASSETS = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
AUTHORING = u.ARMapAuthoringLibrary
SUBOBJECTS = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SUBOBJECT = u.SubobjectDataBlueprintFunctionLibrary

sys.path[:0] = [str(PROJECT / "Scripts/Player"), str(PROJECT / "Scripts/MapDelivery")]
import blueprint_tools
from blueprint_tools import Graph, V, compile_bp, variable
from layout_map_blueprints import plan_graph

OUTPUT.mkdir(parents=True, exist_ok=True)
blueprint_tools.OUT = OUTPUT

def save(asset):
    assert ASSETS.save_loaded_asset(asset, False), asset.get_path_name()

def get_or_create(path, cls, factory):
    if ASSETS.does_asset_exist(path):
        asset = u.load_asset(path)
    else:
        package, name = path.rsplit("/", 1)
        asset = TOOLS.create_asset(name, package, cls, factory)
    assert isinstance(asset, cls), path
    return asset

def blueprint(path, parent):
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    asset = get_or_create(path, u.Blueprint, factory)
    assert BLUEPRINTS.get_blueprint_parent_class(asset) == parent, path
    return asset

def backup(asset):
    package = asset.get_path_name().split(".")[0]
    path = Path("Content") / (package.removeprefix("/Game/") + ".uasset")
    copy = OUTPUT / "Backup" / path
    if not copy.exists():
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT / path, copy)

def placement(bp, name):
    for handle in SUBOBJECTS.k2_gather_subobject_data_for_blueprint(bp):
        data = SUBOBJECT.get_data(handle)
        if str(SUBOBJECT.get_variable_name(data)) == name:
            return SUBOBJECT.get_object_for_blueprint(data, bp)
    raise AssertionError(f"Missing {name} on {bp.get_name()}")

def position_checkpoint_elin(layout):
    npc = placement(layout, "FacilityNPC")
    package = layout.get_path_name().partition(".")[0]
    assert npc.get_path_name().startswith(package + "."), "Expected a checkpoint-only component override"
    location = npc.get_editor_property("relative_location")
    npc.set_editor_property("relative_location", u.Vector(location.x, 100.0, location.z))

def make_flipbook(label, directory, stem, material):
    spec = json.loads((directory / f"{stem}.json").read_text(encoding="utf-8"))
    assert spec["pixels_per_meter"] == 32 and spec["frame_size_px"] == [64, 80]
    assert spec["pivot_px_from_top_left"] == [32, 72]
    assert spec["loop"] == (label == "Idle")
    tex_name = f"T_StagePortal_{label}"
    task = u.AssetImportTask()
    task.filename = str(directory / spec["image"])
    task.destination_path = PORTALS
    task.destination_name = tex_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    texture = u.load_asset(PORTALS + "/" + tex_name)
    assert isinstance(texture, u.Texture2D), task.filename
    for key, value in {
        "filter": u.TextureFilter.TF_NEAREST,
        "lod_group": u.TextureGroup.TEXTUREGROUP_PIXELS2D,
        "mip_gen_settings": u.TextureMipGenSettings.TMGS_NO_MIPMAPS,
        "compression_settings": u.TextureCompressionSettings.TC_EDITOR_ICON,
        "srgb": True,
    }.items():
        texture.set_editor_property(key, value)
    save(texture)

    step = reduce(gcd, (frame["duration"] for frame in spec["frames"]))
    keyframes = []
    for index, frame in enumerate(spec["frames"], 1):
        rect = frame["frame"]
        uv = u.Vector2D(rect["x"], rect["y"])
        pivot = u.Vector2D(uv.x + frame["pivot_px"][0], uv.y + frame["pivot_px"][1])
        path = f"{PORTALS}/SPR_StagePortal_{label}_{index:02}"
        sprite = get_or_create(path, u.PaperSprite, u.PaperSpriteFactory())
        for key, value in {
            "source_texture": texture,
            "source_uv": uv,
            "source_dimension": u.Vector2D(rect["w"], rect["h"]),
            "pixels_per_unreal_unit": spec["paper2d_pixels_per_unreal_unit"],
            "sprite_collision_domain": u.SpriteCollisionMode.NONE,
            "default_material": material,
            "pivot_mode": u.SpritePivotMode.CUSTOM,
            "custom_pivot_point": pivot,
        }.items():
            sprite.set_editor_property(key, value)
        geometry = sprite.get_editor_property("render_geometry")
        geometry.set_editor_property("geometry_type", u.SpritePolygonMode.SOURCE_BOUNDING_BOX)
        sprite.set_editor_property("render_geometry", geometry)
        save(sprite)
        keyframe = u.PaperFlipbookKeyFrame()
        keyframe.set_editor_property("sprite", sprite)
        keyframe.set_editor_property("frame_run", frame["duration"] // step)
        keyframes.append(keyframe)
    path = f"{PORTALS}/FB_StagePortal_{label}"
    flipbook = get_or_create(path, u.PaperFlipbook, u.PaperFlipbookFactory())
    flipbook.set_editor_property("key_frames", keyframes)
    flipbook.set_editor_property("frames_per_second", 1000.0 / step)
    flipbook.set_editor_property("default_material", material)
    assert abs(flipbook.get_total_duration() - spec["duration_ms"] / 1000.0) < .01
    save(flipbook)
    return flipbook

def layout_tick(graph):
    nodes = list(graph.ed.list_all_nodes())
    snapshot = []
    for node in nodes:
        pins = [{
            "name": str(pin.get_pin_name()),
            "direction": str(pin.get_pin_direction()),
            "type": pin.get_pin_type().export_text(),
            "value": str(pin.get_pin_value()),
            "links": [link.get_owning_node().get_name() + "." + str(link.get_pin_name())
                      for link in pin.list_connected_pins()],
        } for pin in node.list_all_pins()]
        snapshot.append({"id": node.get_name(), "type": node.get_class().get_name(),
                         "title": str(node.get_node_title()), "x": 0, "y": 0, "pins": pins})
    plan = plan_graph({"name": "EventGraph", "nodes": snapshot})
    for node in nodes:
        node.set_node_pos(u.IntPoint(*plan["positions"][node.get_name()]))

def make_portals(opening, idle):
    bp = blueprint(PORTALS + "/BP_StagePortal", u.ARMapTravelNPC.static_class())
    event = BLUEPRINTS.find_event_graph(bp)
    editor = u.BlueprintGraphEditor.get_graph_editor(event)
    nodes = list(editor.list_all_nodes())
    if nodes:
        editor.remove_nodes(nodes)
    if "PortalReady" not in BLUEPRINTS.list_member_variable_names(bp, False):
        variable(bp, "PortalReady", "bool", "false")
    compile_bp(bp)

    graph = Graph(bp, "ReceiveTick", event=True)
    pending = graph.branch(graph.get("PortalReady"))
    graph.at(pending)
    sprite = graph.get("NPCSprite")
    start = graph.branch(graph.valid(V(graph.engine("PaperFlipbookComponent.GetFlipbook", self=sprite))))
    finished = graph.branch(V(graph.engine("PaperFlipbookComponent.IsPlaying", self=sprite)))
    graph.at(finished)
    graph.engine("PaperFlipbookComponent.SetFlipbook", self=sprite, NewFlipbook=idle)
    graph.engine("PaperFlipbookComponent.SetLooping", self=sprite, bNewLooping=True)
    graph.engine("PaperFlipbookComponent.PlayFromStart", self=sprite)
    graph.engine("PrimitiveComponent.SetCollisionEnabled", self=graph.get("InteractionVolume"), NewType="QueryOnly")
    graph.set("PortalReady", True)

    graph.at(start)
    room = V(graph.engine("Actor.GetOwner"))
    graph.branch(graph.valid(room))
    encounter = V(graph.engine("Actor.GetComponentByClass", self=room, ComponentClass=u.ARMapEncounterComponent.static_class()))
    graph.branch(graph.valid(encounter))
    state = V(graph.api("ARMapEncounterComponent.GetEncounterState", self=encounter))
    state_number = graph.math("Conv_ByteToInt", InByte=state)
    graph.branch(graph.math("EqualEqual_IntInt", A=state_number, B=int(u.ARMapRoomState.CLEARED.value)))
    graph.engine("PaperFlipbookComponent.SetFlipbook", self=sprite, NewFlipbook=opening)
    graph.engine("PaperFlipbookComponent.SetLooping", self=sprite, bNewLooping=False)
    graph.engine("PaperFlipbookComponent.PlayFromStart", self=sprite)
    layout_tick(graph)
    compile_bp(bp)

    old = u.get_default_object(u.load_asset(MAPS + "/System/BP_Travel_Checkpoint").generated_class())
    default = u.get_default_object(bp.generated_class())
    default.set_editor_property("PromptFrames", old.get_editor_property("PromptFrames"))
    default.set_editor_property("PromptHeightPixels", 72.0)
    default.set_editor_property("Idle", None)
    default.set_editor_property("bNextFloor", False)
    sphere = default.get_editor_property("InteractionVolume")
    assert sphere.get_outer() == default
    sphere.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    save(bp)

    next_bp = blueprint(PORTALS + "/BP_StagePortalNextFloor", bp.generated_class())
    compile_bp(next_bp)
    next_default = u.get_default_object(next_bp.generated_class())
    next_default.set_editor_property("bNextFloor", True)
    assert next_default.get_editor_property("InteractionVolume").get_collision_enabled() == u.CollisionEnabled.NO_COLLISION
    save(next_bp)
    return bp.generated_class(), next_bp.generated_class()

def connect_dungeon(boss_portal, next_portal):
    boss = u.load_asset(MAPS + "/Layouts/BP_Layout_Boss")
    checkpoint = u.load_asset(MAPS + "/Data/Rooms/DA_Room_Checkpoint_01")
    evolution = u.load_asset(MAPS + "/Data/Rooms/DA_Room_Evolution_01")
    original_layout = u.load_asset(MAPS + "/Layouts/BP_Layout_Checkpoint")
    evolution_layout = u.load_asset(MAPS + "/Layouts/BP_Layout_Evolution")
    assert evolution.get_editor_property("LayoutClass") == evolution_layout.generated_class()
    assert evolution.get_editor_property("RoomKind") == u.ARMapRoomKind.EVOLUTION
    floor = u.load_asset(MAPS + "/Data/Floors/DA_Floor_Example_01")
    floors = {}
    while floor and floor.get_path_name() not in floors:
        floors[floor.get_path_name()] = floor
        assert floor.get_editor_property("CheckpointRoom") == checkpoint, floor.get_path_name()
        floor = floor.get_editor_property("NextFloor")
    assert floors

    boss_exit = placement(boss, "TravelNPC")
    assert boss_exit.get_editor_property("ActorClass") in (
        boss_portal, u.load_asset(MAPS + "/System/BP_Travel_Checkpoint").generated_class(),
    )
    for asset in (boss, checkpoint, *floors.values()):
        backup(asset)

    layout = blueprint(MAPS + "/Layouts/BP_Layout_EvolutionCheckpoint", evolution_layout.generated_class())
    exit_point = AUTHORING.ensure_map_component(layout, u.ARMapPlacementComponent, "TravelNPC")
    assert exit_point
    exit_point.set_editor_property("PlacementId", "TravelNPC")
    exit_point.set_editor_property("ActorClass", next_portal)
    exit_point.set_editor_property("Role", u.ARMapActorRole.NPC)
    exit_point.set_editor_property("relative_location", placement(original_layout, "TravelNPC").get_editor_property("relative_location"))
    assert AUTHORING.attach_layout_markers_to_origin(layout)
    position_checkpoint_elin(layout)
    compile_bp(layout)
    save(layout)

    boss_exit.set_editor_property("ActorClass", boss_portal)
    compile_bp(boss)
    for prop in ("RoomKind", "RoomHostClass", "TemplateTileMap"):
        checkpoint.set_editor_property(prop, evolution.get_editor_property(prop))
    checkpoint.set_editor_property("DisplayName", "중간 강화소")
    checkpoint.set_editor_property("LayoutClass", layout.generated_class())
    assert str(checkpoint.validate_definition().code) == "None"

    for floor in floors.values():
        groups = []
        removed = set()
        for group in floor.get_editor_property("Groups"):
            candidates = list(group.get_editor_property("Candidates"))
            regular = [c for c in candidates if c.get_editor_property("Room").get_editor_property("RoomKind")
                       != u.ARMapRoomKind.EVOLUTION]
            if candidates and not regular:
                removed.add(str(group.get_editor_property("GroupId")))
            else:
                group.set_editor_property("Candidates", regular)
                groups.append(group)
        requirements = []
        for rule in floor.get_editor_property("Requirements"):
            exact = rule.get_editor_property("ExactRoom")
            if str(rule.get_editor_property("GroupId")) in removed:
                continue
            if exact and exact.get_editor_property("RoomKind") == u.ARMapRoomKind.EVOLUTION:
                continue
            requirements.append(rule)
        floor.set_editor_property("Groups", groups)
        floor.set_editor_property("Requirements", requirements)
    for asset in (boss, checkpoint, *floors.values()):
        save(asset)

    return {"floors": list(floors), "checkpoint": checkpoint.get_path_name(),
            "checkpoint_layout": layout.get_path_name(),
            "boss_exit": str(boss_exit.get_editor_property("relative_location")),
            "next_exit": str(exit_point.get_editor_property("relative_location"))}

def main():
    material = u.load_asset("/Paper2D/MaskedUnlitSpriteMaterial")
    opening = make_flipbook("Open", SOURCE, "Portal_Opening", material)
    idle = make_flipbook("Idle", SOURCE / "Idle", "Portal_Idle", material)
    portals = make_portals(opening, idle)
    applied = connect_dungeon(*portals)
    (OUTPUT / "applied.json").write_text(
        json.dumps({"success": True, **applied}, ensure_ascii=False, indent=2), encoding="utf-8"
    )

if __name__ == "__main__":
    main()
