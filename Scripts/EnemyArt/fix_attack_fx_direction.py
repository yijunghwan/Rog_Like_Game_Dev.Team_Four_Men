"""Unreal Editor Python (editor closed): attack FX rotate to the real attack direction instead of fixed L/R.

Before: PlayAttackFX picked Right or Left purely from bFacingRight (body facing, 2-way only) and spawned
BP_EnemyFX with a single pre-picked Flipbook, no rotation -> diagonal/vertical attacks still showed the flat
left/right pose.

After: PlayAttackFX passes BOTH flipbooks + the real AttackDirection to BP_EnemyFX, which decides the
hemisphere (left/right art, so asymmetric art like WolfBite still mirrors correctly, never upside-down)
AND rotates by the deviation from that hemisphere's straight axis, so the effect's facing is centered on the
exact attack angle (works for the 8-direction/diagonal cases, not just flat left/right). Symmetric FX with no
L/R pair (WolfLand: Right==Left) are left unrotated, same as before.

BP_EnemyFX (rebuilt):
  vars: FlipbookR, FlipbookL, Direction (all Expose on Spawn), Depth (kept), FXBaseRotation (Rotator, 0,90,-90)
  Construction Script: Branch(IsValid(FlipbookR))
    -> Branch(NotEqual(FlipbookR, FlipbookL))
         true  -> angle = DegAtan2(Dot(Direction,Up(Base)), Dot(Direction,Forward(Base)))
                  Branch(angle >= 0) -> true: SetFlipbook(R), FXPitch = angle-90 ; false: SetFlipbook(L), FXPitch = angle+90
                  -> SetRelativeRotation(ComposeRotators(MakeRotator(Pitch=FXPitch), Base))
         false -> SetFlipbook(R)   (no direction data, e.g. ground FX: leave current flat pose)
    -> (rejoin) SetLooping(false) -> SetRelativeLocation(0,Depth,0) -> PlayFromStart -> SetLifeSpan(R.GetTotalDuration+0.05)

BP_EnemyBase.PlayAttackFX (rebuilt, same signature Right/Left/Depth/bAttach):
  Branch(IsValid(Right)) -> SpawnActor BP_EnemyFX(Transform=Sprite world, FlipbookR=Right, FlipbookL=Left,
    Direction=Get AttackDirection, Depth=Depth) -> Branch(bAttach) -> AttachActorToComponent(Sprite, KeepWorld)
Removes the now-unused FXPending variable.
"""
from pathlib import Path
import shutil
import time
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
A = u.EditorAssetLibrary
ENG = '/Script/Engine.'
P = Path(u.Paths.project_dir()).resolve()
BPS = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
BASE, FX_PATH = BPS + 'Base/BP_EnemyBase', BPS + 'Base/BP_EnemyFX'
STEP = 320


def need(ok, label):
    if not ok:
        raise RuntimeError('[FXDir] ' + label)


def log(s):
    u.log('[FXDir] ' + s)


def load(path):
    return u.load_asset(path + '.' + path.rsplit('/', 1)[1])


def title(n):
    try:
        return str(n.get_node_title()).replace('\n', ' ')
    except Exception:
        return ''


def pin(node, name, output=False):
    p = node.find_output_pin(name) if output else node.find_input_pin(name)
    if not p.is_valid():
        m = [x for x in node.list_all_pins() if str(x.get_pin_name()).replace(' ', '').lower() == name.replace(' ', '').lower()]
        if len(m) == 1:
            p = m[0]
    need(p.is_valid(), f'pin {title(node)}.{name}: ' + str([str(x.get_pin_name()) for x in node.list_all_pins()]))
    return p


def link(a, an, b, bn):
    need(pin(a, an, True).try_create_connection(pin(b, bn)), f'{title(a)}.{an} -> {title(b)}.{bn}')


def lit(node, name, value):
    if isinstance(value, bool):
        value = 'true' if value else 'false'
    elif isinstance(value, u.Object):
        value = value.get_path_name()
    need(pin(node, name).set_pin_value(str(value)), f'literal {title(node)}.{name}={value}')


def at(n, x, y):
    n.set_node_pos(u.IntPoint(int(x), int(y)))
    return n


def errors(bp):
    out = []
    for g in B.list_graphs(bp):
        out += [f'{g.get_name()}: {n.get_editor_property("ErrorMsg")}' for n in G.get_graph_editor(g).list_nodes_with_errors()]
    return out


def clear_graph(ed, keep_classes=('K2Node_FunctionEntry',)):
    nodes = ed.list_all_nodes()
    keep = [n for n in nodes if n.get_class().get_name() in keep_classes]
    ed.remove_nodes([n for n in nodes if n not in keep])
    return keep


bk = P / ('Saved/EnemyFXDirBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for path in (BASE, FX_PATH):
    shutil.copy2(P / ('Content' + path[len('/Game'):] + '.uasset'), bk)
log('backup -> ' + str(bk))

FB = B.get_object_reference_type(u.PaperFlipbook)
VEC = B.get_struct_type(u.Vector.static_struct())
ROT = B.get_struct_type(u.Rotator.static_struct())
REAL = B.get_basic_type_by_name('real')

# ---------------------------------------------------------------- BP_EnemyFX
fx = load(FX_PATH)
ev = G.get_graph_editor(B.find_event_graph(fx))
try:
    ev.remove_member_variable('Flipbook')
except Exception as e:
    log('remove Flipbook: ' + str(e))
for name, t, default, expose in (
        ('FlipbookR', FB, '', True), ('FlipbookL', FB, '', True), ('Direction', VEC, '', True),
        ('FXBaseRotation', ROT, '', False), ('FXPitch', REAL, '0.0', False)):
    try:
        ev.add_member_variable(name, t, default)
    except Exception as e:
        log(f'{name} exists? {e}')
    B.set_blueprint_variable_category(fx, name, 'FX')
    if expose:
        B.set_blueprint_variable_instance_editable(fx, name, True)
        B.set_blueprint_variable_expose_on_spawn(fx, name, True)
B.compile_blueprint(fx)
u.get_default_object(B.generated_class(fx)).set_editor_property(
    'FXBaseRotation', u.Rotator(pitch=0.0, yaw=90.0, roll=-90.0))

ucs = G.get_graph_editor_by_name(fx, 'UserConstructionScript')
need(ucs, 'BP_EnemyFX UserConstructionScript')
keep = clear_graph(ucs, ('K2Node_FunctionEntry', 'K2Node_CallParentFunction'))
entry = [n for n in keep if n.get_class().get_name() == 'K2Node_FunctionEntry'][0]
parent = [n for n in keep if n.get_class().get_name() == 'K2Node_CallParentFunction']
at(entry, 0, 0)
cur, x = (entry, 'then'), STEP
if parent:
    link(entry, 'then', parent[0], 'execute')
    at(parent[0], x, 0)
    cur, x = (parent[0], 'then'), x + STEP


def call(path, px, py=0):
    n = ucs.add_call_function_node(path)
    need(n, path)
    return at(n, px, py)


def get(name, px, py):
    return at(ucs.add_get_member_variable_node(name), px, py)


def setv(name, px, py):
    return at(ucs.add_set_member_variable_node(name), px, py)


valid = call(ENG + 'KismetSystemLibrary.IsValid', x - 120, 200)
link(get('FlipbookR', x - 320, 220), 'FlipbookR', valid, 'Object')
b1 = at(ucs.add_branch_node(), x, 0)
link(valid, 'ReturnValue', b1, 'Condition')
link(*cur, b1, 'execute')
x += STEP

neq = call(ENG + 'KismetMathLibrary.NotEqual_ObjectObject', x - 120, 200)
link(get('FlipbookR', x - 320, 220), 'FlipbookR', neq, 'A')
link(get('FlipbookL', x - 320, 300), 'FlipbookL', neq, 'B')
b2 = at(ucs.add_branch_node(), x, 0)
link(neq, 'ReturnValue', b2, 'Condition')
link(b1, 'then', b2, 'execute')
x += STEP

# -- has-direction branch: compute angle, pick flipbook + FXPitch, rotate
fwd = call(ENG + 'KismetMathLibrary.GetForwardVector', x - 100, 420)
up = call(ENG + 'KismetMathLibrary.GetUpVector', x - 100, 540)
link(get('FXBaseRotation', x - 320, 440), 'FXBaseRotation', fwd, 'InRot')
link(get('FXBaseRotation', x - 320, 560), 'FXBaseRotation', up, 'InRot')
dotf = call(ENG + 'KismetMathLibrary.Dot_VectorVector', x + 180, 420)
dotu = call(ENG + 'KismetMathLibrary.Dot_VectorVector', x + 180, 540)
link(get('Direction', x - 60, 380), 'Direction', dotf, 'A')
link(fwd, 'ReturnValue', dotf, 'B')
link(get('Direction', x - 60, 500), 'Direction', dotu, 'A')
link(up, 'ReturnValue', dotu, 'B')
atan = call(ENG + 'KismetMathLibrary.DegAtan2', x + 440, 460)
link(dotu, 'ReturnValue', atan, 'Y')
link(dotf, 'ReturnValue', atan, 'X')
ge = call(ENG + 'KismetMathLibrary.GreaterEqual_DoubleDouble', x, 240)
link(atan, 'ReturnValue', ge, 'A')
lit(ge, 'B', 0.0)
b3 = at(ucs.add_branch_node(), x + STEP, 0)
link(ge, 'ReturnValue', b3, 'Condition')
link(b2, 'then', b3, 'execute')
x3 = x + 2 * STEP
setr = call('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook', x3, 0)
link(get('FX', x3 - 220, 160), 'FX', setr, 'self')
link(get('FlipbookR', x3 - 220, 240), 'FlipbookR', setr, 'NewFlipbook')
link(b3, 'then', setr, 'execute')
pr = setv('FXPitch', x3 + STEP, 0)
sub = call(ENG + 'KismetMathLibrary.Subtract_DoubleDouble', x3 + STEP - 160, 160)
link(atan, 'ReturnValue', sub, 'A')
lit(sub, 'B', 90.0)
link(sub, 'ReturnValue', pr, 'FXPitch')
link(setr, 'then', pr, 'execute')
setl = call('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook', x3, 300)
link(get('FX', x3 - 220, 440), 'FX', setl, 'self')
link(get('FlipbookL', x3 - 220, 520), 'FlipbookL', setl, 'NewFlipbook')
link(b3, 'else', setl, 'execute')
pl = setv('FXPitch', x3 + STEP, 300)
add = call(ENG + 'KismetMathLibrary.Add_DoubleDouble', x3 + STEP - 160, 440)
link(atan, 'ReturnValue', add, 'A')
lit(add, 'B', 90.0)
link(add, 'ReturnValue', pl, 'FXPitch')
link(setl, 'then', pl, 'execute')
x4 = x3 + 2 * STEP
mk = call(ENG + 'KismetMathLibrary.MakeRotator', x4, 240)
link(get('FXPitch', x4 - 220, 300), 'FXPitch', mk, 'Pitch')
comp = call(ENG + 'KismetMathLibrary.ComposeRotators', x4 + STEP, 200)
link(mk, 'ReturnValue', comp, 'A')
link(get('FXBaseRotation', x4 + STEP - 220, 360), 'FXBaseRotation', comp, 'B')
setrot = call(ENG + 'SceneComponent.K2_SetRelativeRotation', x4 + 2 * STEP, 0)
link(get('FX', x4 + 2 * STEP - 220, 160), 'FX', setrot, 'self')
link(comp, 'ReturnValue', setrot, 'NewRotation')
link(pr, 'then', setrot, 'execute')
link(pl, 'then', setrot, 'execute')

# -- no-direction branch (symmetric FX): just the R flipbook, no rotation
x5 = x + STEP
setr_flat = call('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook', x5, 700)
link(get('FX', x5 - 220, 760), 'FX', setr_flat, 'self')
link(get('FlipbookR', x5 - 220, 840), 'FlipbookR', setr_flat, 'NewFlipbook')
link(b2, 'else', setr_flat, 'execute')

# -- rejoin -> SetLooping -> SetRelativeLocation -> PlayFromStart -> SetLifeSpan
x6 = x4 + 3 * STEP
loop = call('/Script/Paper2D.PaperFlipbookComponent.SetLooping', x6)
link(get('FX', x6 - 220, 160), 'FX', loop, 'self')
lit(loop, 'bNewLooping', False)
link(setrot, 'then', loop, 'execute')
link(setr_flat, 'then', loop, 'execute')
x6 += STEP
mv = call(ENG + 'KismetMathLibrary.MakeVector', x6 - 220, 260)
link(get('Depth', x6 - 420, 300), 'Depth', mv, 'Y')
loc = call(ENG + 'SceneComponent.K2_SetRelativeLocation', x6)
link(get('FX', x6 - 220, 160), 'FX', loc, 'self')
link(mv, 'ReturnValue', loc, 'NewLocation')
link(loop, 'then', loc, 'execute')
x6 += STEP
play = call('/Script/Paper2D.PaperFlipbookComponent.PlayFromStart', x6)
link(get('FX', x6 - 220, 160), 'FX', play, 'self')
link(loc, 'then', play, 'execute')
x6 += STEP
dur = call('/Script/Paper2D.PaperFlipbook.GetTotalDuration', x6 - 420, 220)
link(get('FlipbookR', x6 - 620, 240), 'FlipbookR', dur, 'self')
addl = call(ENG + 'KismetMathLibrary.Add_DoubleDouble', x6 - 200, 220)
link(dur, 'ReturnValue', addl, 'A')
lit(addl, 'B', 0.05)
life = call(ENG + 'Actor.SetLifeSpan', x6)
link(addl, 'ReturnValue', life, 'InLifespan')
link(play, 'then', life, 'execute')

B.compile_blueprint(fx)
need(not errors(fx), 'BP_EnemyFX errors ' + str(errors(fx)))
need(A.save_loaded_asset(fx, False), 'save BP_EnemyFX')
fx_class = B.generated_class(fx)
log('BP_EnemyFX saved')

# ---------------------------------------------------------------- BP_EnemyBase.PlayAttackFX
bp = load(BASE)
pe = G.get_graph_editor_by_name(bp, 'PlayAttackFX')
need(pe, 'PlayAttackFX')
entry = clear_graph(pe)[0]
at(entry, 0, 0)


def pcall(path, px, py=0):
    n = pe.add_call_function_node(path)
    need(n, path)
    return at(n, px, py)


def pget(name, px, py):
    return at(pe.add_get_member_variable_node(name), px, py)


valid = pcall(ENG + 'KismetSystemLibrary.IsValid', STEP - 120, 200)
link(entry, 'Right', valid, 'Object')
b1 = at(pe.add_branch_node(), STEP, 0)
link(valid, 'ReturnValue', b1, 'Condition')
link(entry, 'then', b1, 'execute')

spawn = pe.create_node_from_name('Game|SpawnActorfromClass', u.Vector2D(2 * STEP, 0), [])
need(spawn, 'SpawnActorfromClass')
at(spawn, 2 * STEP, 0)
lit(spawn, 'Class', fx_class)
log('PlayAttackFX spawn pins: ' + str([str(p.get_pin_name()) for p in spawn.list_all_pins()]))
xf = pcall(ENG + 'SceneComponent.K2_GetComponentToWorld', 2 * STEP - 260, 220)
link(pget('Sprite', 2 * STEP - 460, 240), 'Sprite', xf, 'self')
link(xf, 'ReturnValue', spawn, 'SpawnTransform')
lit(spawn, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(entry, 'Right', spawn, 'FlipbookR')
link(entry, 'Left', spawn, 'FlipbookL')
link(pget('AttackDirection', 2 * STEP - 260, 340), 'AttackDirection', spawn, 'Direction')
link(entry, 'Depth', spawn, 'Depth')
link(b1, 'then', spawn, 'execute')

b2 = at(pe.add_branch_node(), 3 * STEP + 120, 0)
link(entry, 'bAttach', b2, 'Condition')
link(spawn, 'then', b2, 'execute')
att = pcall(ENG + 'Actor.K2_AttachToComponent', 4 * STEP + 120, 0)
link(spawn, 'ReturnValue', att, 'self')
link(pget('Sprite', 4 * STEP - 100, 260), 'Sprite', att, 'Parent')
for rule in ('LocationRule', 'RotationRule', 'ScaleRule'):
    lit(att, rule, 'KeepWorld')
link(b2, 'then', att, 'execute')

B.compile_blueprint(bp)
try:
    ev2 = G.get_graph_editor(B.find_event_graph(bp))
    ev2.remove_member_variable('FXPending')
    log('removed unused FXPending variable')
except Exception as e:
    log('FXPending removal: ' + str(e))
B.compile_blueprint(bp)
need(not errors(bp), 'BP_EnemyBase errors ' + str(errors(bp)))
need(A.save_loaded_asset(bp, False), 'save BP_EnemyBase')
log('BP_EnemyBase saved')
log('done')
