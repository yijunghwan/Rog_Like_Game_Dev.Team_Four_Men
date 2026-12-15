"""2026-12-15 read-only: floor DAs -> StartRoom -> LayoutClass, NextFloor (start-room weapons per floor)."""
import unreal as u
W = lambda s: u.log_warning('[FSP] ' + s)
ar = u.AssetRegistryHelpers.get_asset_registry()
for d in ar.get_assets_by_path('/Game/Game/Maps/Data/Floors', True):
    a = d.get_asset()
    try:
        sr = a.get_editor_property('StartRoom'); nf = a.get_editor_property('NextFloor')
        lc = sr.get_editor_property('LayoutClass') if sr else None
        W(f'{d.asset_name}: start={sr.get_name() if sr else None} layout={lc.get_name() if lc else None} next={nf.get_name() if nf else None}')
    except Exception as e: W(f'{d.asset_name}: err {e}')
for m in ('/Game/Game/Maps/Main/LevelTestXY', '/Game/Game/Maps/Main/LevelLinearXY'):
    u.EditorLoadingAndSavingUtils.load_map(m)
    for act in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if 'RoomManager' in act.get_class().get_name():
            for p in ('StartFloor', 'Floor', 'FloorDefinition', 'InitialFloor', 'MapFloor'):
                try: W(f'{m} {act.get_name()}.{p} = {act.get_editor_property(p)}')
                except Exception: pass
            for c in act.get_components_by_class(u.ActorComponent):
                for p in ('StartFloor', 'Floor', 'FloorDefinition', 'InitialFloor'):
                    try: W(f'{m} {c.get_name()}.{p} = {c.get_editor_property(p).get_name()}')
                    except Exception: pass
W('DONE')
