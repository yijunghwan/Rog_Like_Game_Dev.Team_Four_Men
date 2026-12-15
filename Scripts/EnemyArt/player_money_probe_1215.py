"""2026-12-15 read-only: player BaseStats (money, passive relic capacity) and BP_RoomManager passive slot setting."""
import unreal as u
W = lambda s: u.log_warning('[PMP] ' + s)
bp = u.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel')
cdo = u.get_default_object(u.BlueprintEditorLibrary.generated_class(bp))
for c in cdo.get_components_by_class(u.ActorComponent):
    try: d = c.get_editor_property('BaseStats')
    except Exception: continue
    for k, v in sorted(d.items(), key=lambda kv: str(kv[0])):
        W(f'stat {str(k).split(".")[-1].split(":")[0]} = {v}')
ar = u.AssetRegistryHelpers.get_asset_registry()
for d in ar.get_assets_by_path('/Game/Game/Maps', True):
    if str(d.asset_name) == 'BP_RoomManager':
        rm = d.get_asset(); rc = u.get_default_object(u.BlueprintEditorLibrary.generated_class(rm))
        for p in ('층당_추가_패시브칸',):
            try: W(f'RoomManager {p} = {rc.get_editor_property(p)}')
            except Exception as e: W(f'RoomManager {p} err {e}')
W('DONE')
