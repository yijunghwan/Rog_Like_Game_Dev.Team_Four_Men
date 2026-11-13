"""Unreal Editor Python (editor closed): enemy telegraph / projectile heights vs the room floor art.

Room NavFloor (collision) top is Z -16, the floor TileMap art is drawn at Z 0, and GetFloorLocation measures from the
capsule bottom (= collision top). So every offset gets +16 to be measured from the visible floor:
  TelegraphHeight 10 -> 26   (floor art + 10)
  ArrowHeight / FireballHeight 20 -> 36   (floor art + 20, above the telegraph)
  BP_Boss_Wolf.FireSlash GetFloorLocation Offset literal -> 36 (wolf slash projectile)
Enemy sprites stay at capsule centre (+88 -> art +72). Every touched .uasset is backed up first.
"""
from pathlib import Path
import shutil
import time
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
TELEGRAPH, PROJECTILE = 26.0, 36.0
VALUES = {
    'Base/BP_EnemyBase': {'TelegraphHeight': TELEGRAPH},
    'Base/BP_Archer_Base': {'ArrowHeight': PROJECTILE},
    'Ch1/BP_Goblin_Archer': {'ArrowHeight': PROJECTILE},
    'Ch2/BP_Ork_Archer': {'ArrowHeight': PROJECTILE},
    'Ch3/BP_Golem_Archer': {'ArrowHeight': PROJECTILE},
    'Ch2/BP_Ork_Shaman': {'FireballHeight': PROJECTILE},
    'Ch3/BP_Orc_Shaman_C': {'FireballHeight': PROJECTILE},
}
WOLF = 'Ch1/BP_Boss_Wolf'


def log(s):
    u.log('[VisHeight] ' + s)


def title(n):
    try:
        return str(n.get_node_title()).replace('\n', ' ')
    except Exception:
        return ''


bk = P / ('Saved/VisualHeightBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in list(VALUES) + [WOLF]:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
log('backup -> ' + str(bk))

# parents first so children compile against the new parent defaults
for rel, vals in VALUES.items():
    bp = u.load_asset(R + rel + '.' + rel.split('/')[-1])
    if not isinstance(bp, u.Blueprint):
        log(f'skip {rel}: not a Blueprint asset ({bp.get_class().get_name() if bp else None})')
        continue
    B.compile_blueprint(bp)
    cdo = u.get_default_object(B.generated_class(bp))
    for k, v in vals.items():
        try:
            before = cdo.get_editor_property(k)
        except Exception as e:
            log(f'{rel}: no {k} ({e})')
            continue
        cdo.set_editor_property(k, v)
        log(f'{rel}: {k} {before} -> {v}')
    B.compile_blueprint(bp)
    assert A.save_loaded_asset(bp, False), 'save ' + rel

# wolf slash: literal Offset on the GetFloorLocation in FireSlash
wolf = u.load_asset(R + WOLF + '.BP_Boss_Wolf')
ed = G.get_graph_editor_by_name(wolf, 'FireSlash')
floors = [n for n in ed.list_all_nodes() if title(n) == 'GetFloorLocation'] if ed else []
if len(floors) == 1 and not floors[0].find_input_pin('Offset').list_connected_pins():
    assert floors[0].find_input_pin('Offset').set_pin_value(str(PROJECTILE)), 'FireSlash offset'
    B.compile_blueprint(wolf)
    assert A.save_loaded_asset(wolf, False), 'save wolf'
    log(f'BP_Boss_Wolf FireSlash GetFloorLocation Offset -> {PROJECTILE}')
else:
    log(f'BP_Boss_Wolf FireSlash skipped (GetFloorLocation count {len(floors)})')

# ground effects that used Offset 0 (= 16 cm under the floor art): floor art + 2
GROUND = 18.0
for rel, graph in (('Base/BP_EnemyBase', 'PrepareLob'), ('Base/BP_EnemyBase', 'CastTornado'),
                   ('Ch2/BP_Green_Slime', 'EventGraph'), ('Ch3/BP_purple_Slime', 'EventGraph')):
    bp = u.load_asset(R + rel + '.' + rel.split('/')[-1])
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    eds = [G.get_graph_editor(g) for g in B.list_graphs(bp) if g.get_name() == graph]
    floors = [n for ed in eds for n in ed.list_all_nodes()
              if title(n) == 'GetFloorLocation' and n.get_class().get_name() == 'K2Node_CallFunction'
              and not n.find_input_pin('Offset').list_connected_pins()]
    for n in floors:
        assert n.find_input_pin('Offset').set_pin_value(str(GROUND)), f'{rel} {graph}'
    B.compile_blueprint(bp)
    assert A.save_loaded_asset(bp, False), 'save ' + rel
    log(f'{rel}/{graph}: {len(floors)} GetFloorLocation Offset -> {GROUND}')

# verify: reload values, compile errors
for rel, vals in VALUES.items():
    bp = u.load_asset(R + rel + '.' + rel.split('/')[-1])
    if not isinstance(bp, u.Blueprint):
        continue
    cdo = u.get_default_object(B.generated_class(bp))
    errs = []
    for g in B.list_graphs(bp):
        errs += [str(n.get_editor_property('ErrorMsg')) for n in G.get_graph_editor(g).list_nodes_with_errors()]
    log(f'check {rel}: ' + ', '.join(f'{k}={cdo.get_editor_property(k)}' for k in vals) + f' errors={errs}')
log('done')
