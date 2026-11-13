"""Unreal Editor Python (editor closed: UnrealEditor-Cmd -run=pythonscript): goblin arrow projectile.

1) BP_EnemyBase: new variable ProjectileClass (class of BP_EnemyProjectile, default BP_EnemyProjectile)
   and FireProjectile's SpawnActor Class pin <- Get ProjectileClass (other enemies keep the old projectile).
2) BP_GoblinArrow (child of BP_EnemyProjectile, Blueprints/Ch1): PaperSprite component ArrowSprite = SPR_GoblinArrow,
   Construction Script hides the parent Visual mesh and turns the arrow along Facing:
     angle = DegAtan2(Dot(Facing, Up(ArrowBaseRotation)), Dot(Facing, Forward(ArrowBaseRotation)))
     ArrowSprite.SetRelativeRotation(ComposeRotators(MakeRotator(Pitch=angle), ArrowBaseRotation))
   ArrowBaseRotation = (0, 90, -90) = the enemy Sprite rotation, scale 5 = the enemy Sprite scale.
3) BP_Goblin_Archer.ProjectileClass = BP_GoblinArrow.
Touched .uasset files are copied to Saved/EnemyArrowBackup_<time>/ first.
"""
from pathlib import Path
import shutil
import time
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
ENG = '/Script/Engine.'
BPS = '/Game/Game/Objects/Characters/Enemies/Blueprints'
BASE = BPS + '/Base/BP_EnemyBase'
PROJ = BPS + '/Base/BP_EnemyProjectile'
ARROW_DIR, ARROW = BPS + '/Ch1', 'BP_GoblinArrow'
ARCHER = BPS + '/Ch1/BP_Goblin_Archer'
SPRITE = '/Game/Game/Art/Characters/Enemies/Ch1/GoblinArcher/Projectiles/SPR_GoblinArrow'
BASE_ROT = (0.0, 90.0, -90.0)   # pitch, yaw, roll
SCALE = 5.0


def need(ok, label):
    if not ok:
        raise RuntimeError('[EnemyArrow] ' + label)


def log(s):
    u.log('[EnemyArrow] ' + s)


def pin(node, name, output=False):
    p = node.find_output_pin(name) if output else node.find_input_pin(name)
    need(p.is_valid(), f'pin {node.get_name()}.{name}: ' + str([str(x.get_pin_name()) for x in node.list_all_pins()]))
    return p


def link(src_node, src, dst_node, dst):
    need(pin(src_node, src, True).try_create_connection(pin(dst_node, dst)), f'{src} -> {dst}')


def at(node, x, y):
    node.set_node_pos(u.IntPoint(x, y))
    return node


def title(n):
    try:
        return str(n.get_node_title())
    except Exception:
        return ''


def errors_of(bp):
    out = []
    for g in B.list_graphs(bp):
        out += [f'{g.get_name()}: {n.get_editor_property("ErrorMsg")}' for n in G.get_graph_editor(g).list_nodes_with_errors()]
    return out


# ---------------------------------------------------------------- backup
stamp = time.strftime('%Y%m%d_%H%M%S')
bk = P / ('Saved/EnemyArrowBackup_' + stamp)
bk.mkdir(parents=True, exist_ok=True)
for path in (BASE, ARCHER):
    shutil.copy2(P / ('Content' + path[len('/Game'):] + '.uasset'), bk)
log('backup -> ' + str(bk))

proj = u.load_asset(PROJ)
need(proj, 'BP_EnemyProjectile')
proj_class = B.generated_class(proj)
sprite = u.load_asset(SPRITE)
need(sprite, 'SPR_GoblinArrow')

# ---------------------------------------------------------------- 1) BP_EnemyBase.ProjectileClass
base = u.load_asset(BASE)
fire = G.get_graph_editor_by_name(base, 'FireProjectile')
need(fire, 'FireProjectile graph')
spawn = [n for n in fire.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass']
need(len(spawn) == 1, 'SpawnActor count %d' % len(spawn))
spawn = spawn[0]
class_pin = pin(spawn, 'Class')
if not class_pin.list_connected_pins():
    fire.add_member_variable('ProjectileClass', B.get_class_reference_type(proj_class), '')
    B.set_blueprint_variable_category(base, 'ProjectileClass', 'Attack')
    B.set_blueprint_variable_instance_editable(base, 'ProjectileClass', True)
    B.compile_blueprint(base)
    before = {str(p.get_pin_name()): [x.get_owning_node().get_name() + '.' + str(x.get_pin_name()) for x in p.list_connected_pins()]
              for p in spawn.list_all_pins()}
    getter = fire.add_get_member_variable_node('ProjectileClass')
    try:
        pos = spawn.get_node_pos()
        at(getter, pos.x - 260, pos.y - 60)
    except Exception:
        pass
    link(getter, 'ProjectileClass', spawn, 'Class')
    after = {str(p.get_pin_name()): [x.get_owning_node().get_name() + '.' + str(x.get_pin_name()) for x in p.list_connected_pins()]
             for p in spawn.list_all_pins()}
    lost = {k: v for k, v in before.items() if v and after.get(k) != v}
    need(not lost, 'spawn links lost after Class link: ' + str(lost))
else:
    log('FireProjectile Class already linked; skipped')
B.compile_blueprint(base)
need(not errors_of(base), 'BP_EnemyBase errors: ' + str(errors_of(base)))
u.get_default_object(B.generated_class(base)).set_editor_property('ProjectileClass', proj_class)
need(A.save_loaded_asset(base, False), 'save BP_EnemyBase')
log('BP_EnemyBase: ProjectileClass -> FireProjectile Class, default BP_EnemyProjectile')

# ---------------------------------------------------------------- 2) BP_GoblinArrow
arrow_path = f'{ARROW_DIR}/{ARROW}'
if A.does_asset_exist(arrow_path):
    arrow = u.load_asset(arrow_path)
else:
    f = u.BlueprintFactory()
    f.set_editor_property('parent_class', proj_class)
    arrow = u.AssetToolsHelpers.get_asset_tools().create_asset(ARROW, ARROW_DIR, u.Blueprint, f)
need(arrow, 'create BP_GoblinArrow')

sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SD = u.SubobjectDataBlueprintFunctionLibrary
handles = sub.k2_gather_subobject_data_for_blueprint(arrow)
by_name = {}
for h in handles:
    o = SD.get_object(SD.get_data(h))
    if o:
        by_name[o.get_name().replace('_GEN_VARIABLE', '')] = h
log('arrow subobjects: ' + str(sorted(by_name)))
if 'ArrowSprite' not in by_name:
    need('Collision' in by_name, 'Collision root')
    params = u.AddNewSubobjectParams(parent_handle=by_name['Collision'], new_class=u.PaperSpriteComponent,
                                     blueprint_context=arrow)
    new_h, fail = sub.add_new_subobject(params)
    need(not str(fail), 'add ArrowSprite: ' + str(fail))
    sub.rename_subobject(new_h, u.Text('ArrowSprite'))
    by_name['ArrowSprite'] = new_h
comp = SD.get_object(SD.get_data(by_name['ArrowSprite']))
need(comp, 'ArrowSprite template')
comp.set_editor_property('source_sprite', sprite)
comp.set_editor_property('relative_rotation', u.Rotator(pitch=BASE_ROT[0], yaw=BASE_ROT[1], roll=BASE_ROT[2]))
comp.set_editor_property('relative_scale3d', u.Vector(SCALE, SCALE, SCALE))
try:
    comp.set_collision_profile_name('NoCollision')
except Exception as e:
    log('collision profile not set: ' + str(e))
B.compile_blueprint(arrow)

ev = G.get_graph_editor(B.find_event_graph(arrow))
if not hasattr(B, 'list_member_variables') or 'ArrowBaseRotation' not in [str(v) for v in B.list_member_variables(arrow)]:
    try:
        ev.add_member_variable('ArrowBaseRotation', B.get_struct_type(u.Rotator.static_struct()), '')
    except Exception as e:
        log('ArrowBaseRotation add: ' + str(e))
B.set_blueprint_variable_category(arrow, 'ArrowBaseRotation', 'Arrow')
B.compile_blueprint(arrow)

# Construction Script, nodes left -> right in execution order
ucs = G.get_graph_editor_by_name(arrow, 'UserConstructionScript')
need(ucs, 'UserConstructionScript')
nodes = ucs.list_all_nodes()
entry = [n for n in nodes if n.get_class().get_name() == 'K2Node_FunctionEntry'][0]
parent_call = [n for n in nodes if n.get_class().get_name() == 'K2Node_CallParentFunction']
ucs.remove_nodes([n for n in nodes if n is not entry and n not in parent_call])
at(entry, 0, 0)
cursor = (entry, 'then')
x = 300
if parent_call:   # keep "Parent: Construction Script" first
    at(parent_call[0], x, 0)
    link(entry, 'then', parent_call[0], 'execute')
    cursor = (parent_call[0], 'then')
    x += 320


def call(path, px, py):
    n = ucs.add_call_function_node(ENG + path)
    need(n, path)
    return at(n, px, py)


def get(name, px, py):
    return at(ucs.add_get_member_variable_node(name), px, py)


# (1) Visual.SetVisibility(false): hide the inherited round mesh
vis = call('SceneComponent.SetVisibility', x, 0)
link(get('Visual', x - 220, 140), 'Visual', vis, 'self')
pin(vis, 'bNewVisibility').set_pin_value('false')
link(*cursor, vis, 'execute')
cursor = (vis, 'then')
x += 420

# (2) angle in the sprite plane, then ArrowSprite.SetRelativeRotation
rot = call('SceneComponent.K2_SetRelativeRotation', x + 1500, 0)
link(get('ArrowSprite', x + 1260, 140), 'ArrowSprite', rot, 'self')
fwd = call('KismetMathLibrary.GetForwardVector', x + 220, 320)
up = call('KismetMathLibrary.GetUpVector', x + 220, 440)
link(get('ArrowBaseRotation', x, 380), 'ArrowBaseRotation', fwd, 'InRot')
link(get('ArrowBaseRotation', x, 500), 'ArrowBaseRotation', up, 'InRot')
dot_x = call('KismetMathLibrary.Dot_VectorVector', x + 480, 300)
dot_y = call('KismetMathLibrary.Dot_VectorVector', x + 480, 440)
link(get('Facing', x + 260, 220), 'Facing', dot_x, 'A')
link(fwd, 'ReturnValue', dot_x, 'B')
link(get('Facing', x + 260, 560), 'Facing', dot_y, 'A')
link(up, 'ReturnValue', dot_y, 'B')
atan = call('KismetMathLibrary.DegAtan2', x + 740, 360)
link(dot_y, 'ReturnValue', atan, 'Y')
link(dot_x, 'ReturnValue', atan, 'X')
mk = call('KismetMathLibrary.MakeRotator', x + 980, 340)
link(atan, 'ReturnValue', mk, 'Pitch')
comp_rot = call('KismetMathLibrary.ComposeRotators', x + 1240, 300)
link(mk, 'ReturnValue', comp_rot, 'A')
link(get('ArrowBaseRotation', x + 1000, 520), 'ArrowBaseRotation', comp_rot, 'B')
link(comp_rot, 'ReturnValue', rot, 'NewRotation')
link(*cursor, rot, 'execute')

B.compile_blueprint(arrow)
need(not errors_of(arrow), 'BP_GoblinArrow errors: ' + str(errors_of(arrow)))
cdo = u.get_default_object(B.generated_class(arrow))
cdo.set_editor_property('ArrowBaseRotation', u.Rotator(pitch=BASE_ROT[0], yaw=BASE_ROT[1], roll=BASE_ROT[2]))
need(A.save_loaded_asset(arrow, False), 'save BP_GoblinArrow')
log('BP_GoblinArrow saved')

# ---------------------------------------------------------------- 3) archer default
archer = u.load_asset(ARCHER)
B.compile_blueprint(archer)
acdo = u.get_default_object(B.generated_class(archer))
acdo.set_editor_property('ProjectileClass', B.generated_class(arrow))
B.compile_blueprint(archer)
need(A.save_loaded_asset(archer, False), 'save BP_Goblin_Archer')
log('BP_Goblin_Archer.ProjectileClass = BP_GoblinArrow')
log('done')
