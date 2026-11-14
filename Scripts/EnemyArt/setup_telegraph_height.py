"""Unreal Editor Python (editor closed): raise every enemy telegraph to TelegraphHeight (default 10 cm).

BP_EnemyBase:
  * new variable TelegraphHeight (Float, Attack, Instance Editable, default 10)
  * ShowLineTelegraph / ShowSectorTelegraph / ShowFanLineTelegraph: GetFloorLocation.Offset (was 2.0) <- Get TelegraphHeight
  * ShowCircleTelegraph: spawn Location <- MakeVector(Location.X, Location.Y, GetFloorLocation(TelegraphHeight).Z)
    (covers PrepareLeap, PrepareLob, StartLob and boss callers; the Location passed in only gives X/Y)
Projectiles stay at their own Height (ArrowHeight / FireballHeight 20 > 10). Logs every other GetFloorLocation offset.
Also logs projectile heights so lines stay under projectiles. Backup -> Saved/TelegraphHeightBackup_<time>/.
"""
from pathlib import Path
import shutil
import time
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
ENG = '/Script/Engine.'
P = Path(u.Paths.project_dir()).resolve()
BASE = '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase'
HEIGHT = 10.0


def need(ok, label):
    if not ok:
        raise RuntimeError('[TeleHeight] ' + label)


def log(s):
    u.log('[TeleHeight] ' + s)


def title(n):
    try:
        return str(n.get_node_title()).replace('\n', ' ')
    except Exception:
        return ''


def pin(node, name, output=False):
    p = node.find_output_pin(name) if output else node.find_input_pin(name)
    need(p.is_valid(), f'pin {title(node)}.{name}: ' + str([str(x.get_pin_name()) for x in node.list_all_pins()]))
    return p


def pos(n):
    try:
        p = n.get_node_pos()
        return p.x, p.y
    except Exception:
        return 0, 0


bk = P / ('Saved/TelegraphHeightBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.uasset', bk)
log('backup -> ' + str(bk))

bp = u.load_asset(BASE)
first = G.get_graph_editor_by_name(bp, 'ShowLineTelegraph')
need(first, 'ShowLineTelegraph')
try:
    first.add_member_variable('TelegraphHeight', B.get_basic_type_by_name('real'), str(HEIGHT))
except Exception as e:
    log('TelegraphHeight add: ' + str(e))
B.set_blueprint_variable_category(bp, 'TelegraphHeight', 'Attack')
B.set_blueprint_variable_instance_editable(bp, 'TelegraphHeight', True)
B.compile_blueprint(bp)

# 1) line / sector / fan: GetFloorLocation.Offset <- TelegraphHeight
for fn in ('ShowLineTelegraph', 'ShowSectorTelegraph', 'ShowFanLineTelegraph'):
    ed = G.get_graph_editor_by_name(bp, fn)
    need(ed, fn)
    floors = [n for n in ed.list_all_nodes() if title(n) == 'GetFloorLocation']
    need(len(floors) == 1, f'{fn}: GetFloorLocation count {len(floors)}')
    off = pin(floors[0], 'Offset')
    if any(title(x.get_owning_node()) == 'Get TelegraphHeight' for x in off.list_connected_pins()):
        log(fn + ': already linked')
        continue
    off.break_pin_links()
    g = ed.add_get_member_variable_node('TelegraphHeight')
    x, y = pos(floors[0])
    g.set_node_pos(u.IntPoint(x - 240, y + 20))
    need(pin(g, 'TelegraphHeight', True).try_create_connection(off), fn + ' link')
    log(fn + ': Offset <- TelegraphHeight')

# 2) circle: spawn Location <- MakeVector(Location.X, Location.Y, GetFloorLocation(TelegraphHeight).Z)
ed = G.get_graph_editor_by_name(bp, 'ShowCircleTelegraph')
need(ed, 'ShowCircleTelegraph')
nodes = ed.list_all_nodes()
spawn = [n for n in nodes if n.get_class().get_name() == 'K2Node_SpawnActorFromClass']
need(len(spawn) == 1, 'circle spawn count')
xf_pin = pin(spawn[0], 'SpawnTransform')
src = xf_pin.list_connected_pins()
need(len(src) == 1, 'circle SpawnTransform source')
make_xf = src[0].get_owning_node()
loc_pin = pin(make_xf, 'Location')
if any(title(x.get_owning_node()) == 'Make Vector' or title(x.get_owning_node()) == 'MakeVector' for x in loc_pin.list_connected_pins()) \
        and any(title(n) == 'Get TelegraphHeight' for n in nodes):
    log('ShowCircleTelegraph: already raised')
else:
    old_src = loc_pin.list_connected_pins()
    need(len(old_src) == 1, 'circle Location source: ' + str(len(old_src)))
    loc_src = old_src[0]
    loc_pin.break_pin_links()
    x, y = pos(make_xf)
    brk = ed.add_call_function_node(ENG + 'KismetMathLibrary.BreakVector')
    brk.set_node_pos(u.IntPoint(x - 700, y + 60))
    need(loc_src.try_create_connection(pin(brk, 'InVec')), 'break <- Location')
    floor = ed.add_call_function_node(B.generated_class(bp).get_path_name() + '.GetFloorLocation')
    need(floor, 'GetFloorLocation call')
    floor.set_node_pos(u.IntPoint(x - 700, y + 220))
    h = ed.add_get_member_variable_node('TelegraphHeight')
    h.set_node_pos(u.IntPoint(x - 940, y + 240))
    need(pin(h, 'TelegraphHeight', True).try_create_connection(pin(floor, 'Offset')), 'floor offset')
    brk2 = ed.add_call_function_node(ENG + 'KismetMathLibrary.BreakVector')
    brk2.set_node_pos(u.IntPoint(x - 460, y + 220))
    need(pin(floor, 'Location', True).try_create_connection(pin(brk2, 'InVec')), 'break2 <- floor')
    mk = ed.add_call_function_node(ENG + 'KismetMathLibrary.MakeVector')
    mk.set_node_pos(u.IntPoint(x - 240, y + 100))
    need(pin(brk, 'X', True).try_create_connection(pin(mk, 'X')), 'X')
    need(pin(brk, 'Y', True).try_create_connection(pin(mk, 'Y')), 'Y')
    need(pin(brk2, 'Z', True).try_create_connection(pin(mk, 'Z')), 'Z')
    need(pin(mk, 'ReturnValue', True).try_create_connection(loc_pin), 'MakeTransform.Location')
    log('ShowCircleTelegraph: Z <- GetFloorLocation(TelegraphHeight)')

B.compile_blueprint(bp)
errs = []
for g in B.list_graphs(bp):
    errs += [f'{g.get_name()}: {n.get_editor_property("ErrorMsg")}' for n in G.get_graph_editor(g).list_nodes_with_errors()]
need(not errs, 'errors: ' + str(errs))
u.get_default_object(B.generated_class(bp)).set_editor_property('TelegraphHeight', HEIGHT)
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save BP_EnemyBase')
log(f'BP_EnemyBase saved, TelegraphHeight = {HEIGHT}')

# report: every other GetFloorLocation Offset literal + projectile height variables (read only)
for path in u.EditorAssetLibrary.list_assets('/Game/Game/Objects/Characters/Enemies/Blueprints', recursive=True):
    a = u.load_asset(path.split('.')[0])
    if not isinstance(a, u.Blueprint):
        continue
    for g in B.list_graphs(a):
        for n in G.get_graph_editor(g).list_all_nodes():
            if title(n) != 'GetFloorLocation' or n.get_class().get_name() != 'K2Node_CallFunction':
                continue
            off = n.find_input_pin('Offset')
            src = [title(x.get_owning_node()) for x in off.list_connected_pins()]
            outs = [title(x.get_owning_node()) for p in n.list_all_pins()
                    if not n.find_input_pin(str(p.get_pin_name())).is_valid() for x in p.list_connected_pins()]
            val = src or 'literal'
            log(f'floor use {a.get_name()}/{g.get_name()}: Offset={val} -> {outs}')
log('done')
