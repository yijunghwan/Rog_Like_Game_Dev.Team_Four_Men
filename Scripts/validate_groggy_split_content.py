"""Unreal Python commandlet: compile saved game BPs, without saving any assets."""
import unreal


def main():
    if not unreal.ARCombatDamageRequest().get_editor_property('apply_groggy_damage'):
        raise RuntimeError('New damage request must enable groggy by default')
    try:
        unreal.ARStaggerRequestTemplate().get_editor_property('base_groggy_damage')
    except Exception:
        pass  # Removed reflection field: new Make/Break/split pins must not expose it.
    else:
        raise RuntimeError('Stagger template still exposes the removed base groggy input')
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.search_all_assets(synchronous_search=True)
    count = 0
    for data in registry.get_assets_by_path('/Game/Game', recursive=True):
        if not str(data.asset_class_path.asset_name).endswith('Blueprint'):
            continue
        blueprint = data.get_asset()
        if not isinstance(blueprint, unreal.Blueprint):
            raise RuntimeError('Could not load BP: ' + str(data.package_name))
        result = unreal.BlueprintEditorLibrary.compile_blueprint(blueprint)
        if result is False:
            raise RuntimeError('Compilation failed: ' + str(data.package_name))
        unreal.log('GROGGY_SPLIT compiled: ' + str(data.package_name))
        count += 1
    if not count:
        raise RuntimeError('No project Blueprint was checked')
    unreal.log('GROGGY_SPLIT verified {} Blueprints; no assets saved'.format(count))


main()
