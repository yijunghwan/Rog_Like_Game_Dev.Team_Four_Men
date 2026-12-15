"""2026-12-15 read-only: floor-1 start room weapons in LevelLinearXY (BP_Layout_Linear_Start_F01) vs BP_Layout_Start."""
import unreal as u
W = lambda s: u.log_warning('[SLP] ' + s)
SDS = u.get_engine_subsystem(u.SubobjectDataSubsystem)
BFL = u.SubobjectDataBlueprintFunctionLibrary
def comps(bp):
    out = []
    for h in SDS.k2_gather_subobject_data_for_blueprint(bp):
        o = BFL.get_object(BFL.get_data(h))
        if isinstance(o, u.SceneComponent) or isinstance(o, u.ActorComponent):
            out.append(o)
    return out
for path in ('/Game/Game/Maps/Layouts/BP_Layout_Start', '/Game/Game/Maps/Layouts/Linear/BP_Layout_Linear_Start_F01',
             '/Game/Game/Maps/Layouts/Linear/BP_Layout_Linear_Start_F02', '/Game/Game/Maps/Layouts/Linear/BP_Layout_Linear_Start_F03'):
    bp = u.load_asset(path)
    W(f'== {path} status={bp.get_editor_property("status")}')
    for c in comps(bp):
        cls = c.get_class().get_name()
        if cls in ('SceneComponent',) and c.get_name() == 'DefaultSceneRoot': continue
        info = ''
        for p in ('PlacementId', 'ActorClass', 'Role', 'bPersistentState', 'child_actor_class', 'bEnabled', 'SpawnChance'):
            try:
                v = c.get_editor_property(p)
                if p in ('ActorClass', 'child_actor_class') and v:
                    cdo = u.get_default_object(v); idf = None
                    try: idf = cdo.get_editor_property('ItemDefinition')
                    except Exception: pass
                    v = f'{v.get_name()}(item={idf.get_name() if idf else None})'
                info += f' {p}={v}'
            except Exception: pass
        loc = c.get_editor_property('relative_location') if isinstance(c, u.SceneComponent) else None
        par = c.get_attach_parent().get_name() if isinstance(c, u.SceneComponent) and c.get_attach_parent() else '-'
        W(f'  {c.get_name()} [{cls}] loc={loc.to_tuple() if loc else None} parent={par}{info}')
# which room DA uses Linear start F01, and floor start room
ar = u.AssetRegistryHelpers.get_asset_registry()
for d in ar.get_assets_by_path('/Game/Game/Maps/RoomArt/Rooms/Linear/F01', True):
    n = str(d.asset_name)
    if 'Start' in n or 'start' in n:
        a = d.get_asset()
        for p in ('LayoutClass', 'RoomArt', 'bUseCombat', 'RoomType'):
            try: W(f'  {n}.{p} = {a.get_editor_property(p)}')
            except Exception: pass
W('DONE')
