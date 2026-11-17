"""Read the existing room/map authoring defaults without saving any package."""
from pathlib import Path
import json
import traceback
import unreal as u

OUT = Path(u.Paths.project_saved_dir()) / 'BossCrossTest_20261117'
OUT.mkdir(parents=True, exist_ok=True)
report = {'success': False}

def path(obj):
    return obj.get_path_name() if obj else None

try:
    assets = {}
    for name in ('Start', 'Boss'):
        asset = u.load_asset('/Game/Game/Maps/Data/Rooms/DA_Room_' + name + '_01')
        assert asset, name
        assets[name] = u.ARMapAuthoringLibrary.describe_properties(asset)
        if name == 'Boss':
            cls = asset.get_editor_property('LayoutClass')
            assets['boss_layout_class'] = str(cls)
    report['rooms'] = assets
    level = u.get_editor_subsystem(u.LevelEditorSubsystem)
    assert level.load_level('/Game/Game/Maps/Main/LevelTestXY')
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    report['actors'] = [{'class': path(a.get_class()), 'name': a.get_name(),
                        'location': str(a.get_actor_location())} for a in actors]
    managers = [a for a in actors if a.get_component_by_class(u.ARMapRuntimeComponent)]
    assert len(managers) == 1
    report['runtime'] = u.ARMapAuthoringLibrary.describe_properties(
        managers[0].get_component_by_class(u.ARMapRuntimeComponent))
    report['manager'] = u.ARMapAuthoringLibrary.describe_properties(managers[0])
    report['game_mode'] = path(u.get_editor_subsystem(u.UnrealEditorSubsystem)
                              .get_editor_world().get_world_settings()
                              .get_editor_property('default_game_mode'))
    layout = u.load_asset('/Game/Game/Maps/Layouts/BP_Layout_Boss')
    if layout:
        cls = u.BlueprintEditorLibrary.generated_class(layout)
        instance = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(cls, u.Vector())
        report['boss_layout_components'] = [
            {'name': c.get_name(), 'properties': u.ARMapAuthoringLibrary.describe_properties(c)}
            for c in instance.get_components_by_class(u.ARMapSpawnPointComponent)]
        u.get_editor_subsystem(u.EditorActorSubsystem).destroy_actor(instance)
    report['success'] = True
except Exception:
    report['error'] = traceback.format_exc()
finally:
    (OUT / 'inspect.json').write_text(json.dumps(report, ensure_ascii=False, indent=2,
        default=lambda value: list(value) if isinstance(value, u.Array) else str(value)), encoding='utf-8')
    if not report['success']:
        raise RuntimeError(report['error'])
