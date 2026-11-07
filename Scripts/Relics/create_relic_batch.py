"""Import approved icons and create the nine data-only relics in batch 1.

Run with UE 5.8's PythonScript commandlet. Pass --check for a read-only
saved-asset check. Existing assets are verified, never overwritten.
"""

import hashlib
import json
from pathlib import Path
import re
import struct
import sys

import unreal


PROJECT = Path(unreal.Paths.project_dir()).resolve()
MANIFEST = json.loads((PROJECT / "Scripts/Relics/relic_manifest.json").read_text(encoding="utf-8"))
ROWS = MANIFEST["relics"]
STAT_ROWS = [row for row in ROWS if "stat" in row]
ASSETS = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
CHECK_ONLY = "--check" in sys.argv
PIXELS_PER_UNREAL_UNIT = 32.0 / 100.0


def relic_paths(row):
    root = "/Game/Game/Objects/Items/Relics/" + row["kind"] + "/" + row["id"]
    paths = {"definition_asset": root + "/Data/DA_Relic_" + row["id"],
             "pickup_asset": root + "/BP_Pickup_" + row["id"],
             "sprite_asset": "/Game/Game/Art/Items/Relics/" + row["kind"] + "/Sprites/" +
             row["sprite_asset"].rsplit("/", 1)[-1]}
    if "stat" not in row:
        paths["runtime_asset"] = root + "/Runtime/BP_Relic_" + row["id"]
    return paths


def definition_path(key):
    return relic_paths(next(row for row in ROWS if row["id"] == key))["definition_asset"]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def enum_value(enum, camel_name):
    return getattr(enum, re.sub(r"(?<!^)(?=[A-Z])", "_", camel_name).upper())


def load(path, asset_class):
    asset = ASSETS.load_asset(path)
    require(isinstance(asset, asset_class), "Missing or wrong asset type: " + path)
    return asset


def save(asset):
    require(ASSETS.save_loaded_asset(asset, only_if_is_dirty=False), "Save failed: " + asset.get_path_name())


def create(path, asset_class, factory):
    folder, _, name = path.rpartition("/")
    asset = TOOLS.create_asset(name, folder, asset_class, factory)
    require(asset is not None, "Create failed: " + path)
    return asset


def preflight():
    require(len(ROWS) == 132 and len({row["id"] for row in ROWS}) == 132, "Expected 132 unique relic icons")
    require(sorted(row["item_id"] for row in ROWS) == list(range(1, 133)), "Expected reserved Item IDs 1-132")
    for row in ROWS:
        require(row["item_id"] == int(row["id"][1:]), "Catalogue number and Item Id differ: " + row["id"])
        data = (PROJECT / row["source_png"]).read_bytes()
        require(hashlib.sha256(data).hexdigest() == row["sha256"], "Source PNG changed: " + row["id"])
        require(data[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", data[16:24]) == (32, 32)
                and data[24:26] == bytes((8, 6)), "Expected 32x32 RGBA PNG: " + row["id"])
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.search_all_assets(synchronous_search=True)
    expected_paths = {row["definition_asset"]: row for row in STAT_ROWS}
    planned_ids = {row["item_id"] for row in STAT_ROWS}
    require(len(planned_ids) == len(STAT_ROWS), "Duplicate planned Item Id")
    for data in registry.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Action_RogueLike", "ARItemDefinition"), True):
        definition = data.get_asset()
        if str(data.package_name) in expected_paths:
            continue
        if definition.get_editor_property("item_type_tag").export_text() == '(TagName="Item.Type.PassiveRelic")':
            require(definition.get_editor_property("item_id") not in planned_ids,
                    "Item Id conflicts with existing asset: " + str(data.package_name))


def icon(row):
    path = row["icon_asset"]
    if not ASSETS.does_asset_exist(path):
        require(not CHECK_ONLY, "Missing icon: " + path)
        folder, _, name = path.rpartition("/")
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", str(PROJECT / row["source_png"]))
        task.set_editor_property("destination_path", folder)
        task.set_editor_property("destination_name", name)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", False)
        task.set_editor_property("save", False)
        TOOLS.import_asset_tasks([task])
        texture = load(path, unreal.Texture2D)
        texture.set_editor_property("filter", unreal.TextureFilter.TF_NEAREST)
        texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        texture.set_editor_property("srgb", True)
        texture.set_editor_property("never_stream", True)
        ASSETS.set_metadata_tag(texture, "RelicIconSHA256", row["sha256"])
        save(texture)
    texture = load(path, unreal.Texture2D)
    require((texture.blueprint_get_size_x(), texture.blueprint_get_size_y()) == (32, 32), "Icon dimensions: " + path)
    require(texture.get_editor_property("filter") == unreal.TextureFilter.TF_NEAREST, "Icon filter: " + path)
    require(texture.get_editor_property("mip_gen_settings") == unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, "Icon mips: " + path)
    require(texture.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_EDITOR_ICON, "Icon compression: " + path)
    require(ASSETS.get_metadata_tag(texture, "RelicIconSHA256") == row["sha256"], "Icon source hash: " + path)
    return texture


def definition(row, texture):
    path = row["definition_asset"]
    labels = ["Relic.Catalogue.132", "Relic." + row["id"], row["tier"]]
    if row["set"] != "없음":
        labels.append("Set." + row["set"])
    if not ASSETS.does_asset_exist(path):
        require(not CHECK_ONLY, "Missing definition: " + path)
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", unreal.ARItemDefinition)
        asset = create(path, unreal.ARItemDefinition, factory)
        tag = unreal.GameplayTag()
        require(tag.import_text('(TagName="Item.Type.PassiveRelic")'), "Cannot create passive relic tag")
        modifier = unreal.ARStatModifierSpec()
        modifier.set_editor_property("stat_type", enum_value(unreal.ARStatType, row["stat"]["type"]))
        modifier.set_editor_property("operation", enum_value(unreal.ARStatModifierOperation, row["stat"]["operation"]))
        modifier.set_editor_property("value", float(row["stat"]["value"]))
        modifier.set_editor_property("duration", -1.0)
        asset.set_editor_property("item_type_tag", tag)
        asset.set_editor_property("item_id", row["item_id"])
        asset.set_editor_property("additional_tags", labels)
        asset.set_editor_property("display_name", row["name"])
        asset.set_editor_property("short_description", row.get("short_description", row["effect"]))
        asset.set_editor_property("detailed_description", row.get("detailed_description", row["effect"]))
        asset.set_editor_property("icon", texture)
        asset.set_editor_property("runtime_behavior_class", unreal.ARLoadoutItemInstance)
        asset.set_editor_property("default_stat_modifiers", [modifier])
        save(asset)
    asset = load(path, unreal.ARItemDefinition)
    require(asset.get_editor_property("item_type_tag").export_text() == '(TagName="Item.Type.PassiveRelic")', "Definition type: " + path)
    require(asset.get_editor_property("item_id") == row["item_id"], "Definition id: " + path)
    require(list(asset.get_editor_property("additional_tags")) == labels, "Definition labels: " + path)
    require(str(asset.get_editor_property("display_name")) == row["name"], "Definition name: " + path)
    require(str(asset.get_editor_property("short_description")) == row.get("short_description", row["effect"]), "Definition description: " + path)
    require(asset.get_editor_property("icon") == texture, "Definition icon: " + path)
    runtime_class = unreal.BlueprintEditorLibrary.generated_class(load(row["runtime_asset"], unreal.Blueprint)) if row.get("set_runtime_actor") else unreal.ARLoadoutItemInstance.static_class()
    require(asset.get_editor_property("runtime_behavior_class") == runtime_class, "Definition runtime: " + path)
    require(len(asset.get_editor_property("skill_definitions")) == 0, "Unexpected passive skills: " + path)
    modifiers = asset.get_editor_property("default_stat_modifiers")
    require(len(modifiers) == 1, "Modifier count: " + path)
    spec = modifiers[0]
    for key, value in [("stat_type", enum_value(unreal.ARStatType, row["stat"]["type"])),
                       ("operation", enum_value(unreal.ARStatModifierOperation, row["stat"]["operation"])),
                       ("value", float(row["stat"]["value"])), ("duration", -1.0)]:
        require(spec.get_editor_property(key) == value, "Modifier " + key + ": " + path)
    return asset


def sprite(row, texture):
    path = row["sprite_asset"]
    if not ASSETS.does_asset_exist(path):
        require(not CHECK_ONLY, "Missing sprite: " + path)
        asset = create(path, unreal.PaperSprite, unreal.PaperSpriteFactory())
        asset.set_editor_property("source_texture", texture)
        asset.set_editor_property("source_uv", unreal.Vector2D(0, 0))
        asset.set_editor_property("source_dimension", unreal.Vector2D(32, 32))
        asset.set_editor_property("pixels_per_unreal_unit", PIXELS_PER_UNREAL_UNIT)
        asset.set_editor_property("sprite_collision_domain", unreal.SpriteCollisionMode.NONE)
        save(asset)
    asset = load(path, unreal.PaperSprite)
    require(asset.get_editor_property("source_dimension") == unreal.Vector2D(32, 32), "Sprite dimensions: " + path)
    require(abs(asset.get_editor_property("pixels_per_unreal_unit") - PIXELS_PER_UNREAL_UNIT) < 1e-6, "Sprite scale: " + path)
    require(asset.get_editor_property("source_texture") == texture, "Sprite texture: " + path)
    require(asset.get_editor_property("sprite_collision_domain") == unreal.SpriteCollisionMode.NONE, "Sprite collision: " + path)
    require(asset.get_editor_property("default_material") is not None, "Sprite material: " + path)
    return asset


def pickup(row, item, item_sprite):
    path = row["pickup_asset"]
    if not ASSETS.does_asset_exist(path):
        require(not CHECK_ONLY, "Missing pickup: " + path)
        blueprint = unreal.BlueprintEditorLibrary.create_blueprint_asset_with_parent(path, unreal.ARLoadoutItemPickup)
        require(blueprint is not None, "Cannot create pickup: " + path)
        subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
        handles = subsystem.k2_gather_subobject_data_for_blueprint(blueprint)
        library = unreal.SubobjectDataBlueprintFunctionLibrary
        roots = [handle for handle in handles if library.is_root_component(library.get_data(handle))]
        require(len(roots) == 1, "Pickup root component: " + path)
        handle, error = subsystem.add_new_subobject(unreal.AddNewSubobjectParams(
            parent_handle=roots[0], new_class=unreal.PaperSpriteComponent, blueprint_context=blueprint))
        require(library.is_handle_valid(handle), "Cannot add pickup sprite: " + str(error))
        component = library.get_associated_object(library.get_data(handle))
        require(component.set_sprite(item_sprite), "Cannot set pickup sprite: " + path)
        component.set_editor_property("relative_rotation", unreal.Rotator(pitch=0, yaw=0, roll=-90))
        component.set_editor_property("relative_location", unreal.Vector(0, 0, 2))
        component.set_editor_property("cast_shadow", False)
        component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        require(unreal.BlueprintEditorLibrary.compile_blueprint(blueprint), "Pickup compile failed: " + path)
        cdo = unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(blueprint))
        cdo.set_editor_property("item_definition", item)
        save(blueprint)
    blueprint = load(path, unreal.Blueprint)
    require(unreal.BlueprintEditorLibrary.get_blueprint_parent_class(blueprint) == unreal.ARLoadoutItemPickup.static_class(), "Pickup parent: " + path)
    require(unreal.BlueprintEditorLibrary.compile_blueprint(blueprint), "Pickup compile failed: " + path)
    cdo = unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(blueprint))
    require(cdo.get_editor_property("item_definition") == item, "Pickup definition: " + path)
    subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    library = unreal.SubobjectDataBlueprintFunctionLibrary
    components = [library.get_associated_object(library.get_data(handle))
                  for handle in subsystem.k2_gather_subobject_data_for_blueprint(blueprint)]
    visuals = [component for component in components if isinstance(component, unreal.PaperSpriteComponent)]
    require(len(visuals) == 1 and visuals[0].get_sprite() == item_sprite, "Pickup sprite: " + path)
    return blueprint


def main():
    preflight()
    textures = {row["id"]: icon(row) for row in ROWS}
    for row in STAT_ROWS:
        texture = textures[row["id"]]
        item = definition(row, texture)
        item_sprite = sprite(row, texture)
        pickup(row, item, item_sprite)
        unreal.log("RELIC_BATCH verified: " + row["id"] + " " + row["name"])
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    valid = errors is not None and len(errors) == 0
    require(valid, "Item catalog validation failed: " + str(errors))
    report = {"version": MANIFEST["version"], "mode": "check" if CHECK_ONLY else "create",
              "icons": len(ROWS), "definitions": len(STAT_ROWS), "pickups": len(STAT_ROWS),
              "sprites": len(STAT_ROWS), "item_catalog_valid": valid, "gameplay_tested": False,
              "ids": [row["id"] for row in STAT_ROWS]}
    directory = PROJECT / "Saved/Relics"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / ("batch1_" + report["mode"] + ".json")).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    unreal.log("RELIC_BATCH complete: " + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
