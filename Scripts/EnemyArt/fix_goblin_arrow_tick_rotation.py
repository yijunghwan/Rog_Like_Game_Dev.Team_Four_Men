"""Unreal Editor Python (editor closed): BP_GoblinArrow image follows the real flight direction.

User report: the arrow image kept the direction from aim start. Instead of trusting Facing at spawn,
Event Tick turns ArrowSprite from the actor's current velocity (BP_EnemyProjectile has no Tick, so no parent call needed):
  Event Tick -> Branch(VSize(GetVelocity) > 1)
    -> ArrowSprite.SetRelativeRotation(Combine Rotators(MakeRotator(Pitch = Atan2(Degrees)(
         Y = Dot(Velocity, GetUpVector(ArrowBaseRotation)), X = Dot(Velocity, GetForwardVector(ArrowBaseRotation)))),
         ArrowBaseRotation))
Velocity is taken in actor-local space (InverseTransformDirection(GetTransform, GetVelocity)) because the parent's
ProjectileMovement has Rotation Follows Velocity = True (the actor already yaws to the flight direction).
Construction Script (Visual hide + first rotation from Facing; actor rotation is still 0 there) is kept.
"""
from pathlib import Path
import shutil
import time
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
ENG = '/Script/Engine.'
P = Path(u.Paths.project_dir()).resolve()
PATH = '/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_GoblinArrow'


def need(ok, label):
    if not ok:
        raise RuntimeError('[ArrowTick] ' + label)


def pin(node, name, output=False):
    p = node.find_output_pin(name) if output else node.find_input_pin(name)
    need(p.is_valid(), f'pin {name}: ' + str([str(x.get_pin_name()) for x in node.list_all_pins()]))
    return p


def link(a, an, b, bn):
    need(pin(a, an, True).try_create_connection(pin(b, bn)), f'{an} -> {bn}')


def title(n):
    try:
        return str(n.get_node_title())
    except Exception:
        return ''


bk = P / ('Saved/EnemyArrowBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_GoblinArrow.uasset', bk)

bp = u.load_asset(PATH)
ed = G.get_graph_editor(B.find_event_graph(bp))
old = [n for n in ed.list_all_nodes() if title(n).startswith('Event Tick')]
if old:   # re-run: rebuild the Tick chain
    seen, todo = set(), list(old)
    while todo:
        n = todo.pop()
        if n.get_name() in seen:
            continue
        seen.add(n.get_name())
        for p in n.list_all_pins():
            todo += [x.get_owning_node() for x in p.list_connected_pins()]
    ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_name() in seen])

tick = B.add_event_override(bp, 'ReceiveTick', u.IntPoint(0, 0))
need(tick, 'Event Tick')
tick.set_node_pos(u.IntPoint(0, 0))


def call(path, x, y):
    n = ed.add_call_function_node(ENG + path)
    need(n, path)
    n.set_node_pos(u.IntPoint(x, y))
    return n


def get(name, x, y):
    n = ed.add_get_member_variable_node(name)
    n.set_node_pos(u.IntPoint(x, y))
    return n


vel = call('Actor.GetVelocity', 0, 220)
size = call('KismetMathLibrary.VSize', 220, 220)
link(vel, 'ReturnValue', size, 'A')
gt = call('KismetMathLibrary.Greater_DoubleDouble', 420, 220)
link(size, 'ReturnValue', gt, 'A')
pin(gt, 'B').set_pin_value('1.0')
br = ed.add_branch_node()
br.set_node_pos(u.IntPoint(320, 0))
link(tick, 'then', br, 'execute')
link(gt, 'ReturnValue', br, 'Condition')

fwd = call('KismetMathLibrary.GetForwardVector', 640, 300)
up = call('KismetMathLibrary.GetUpVector', 640, 420)
link(get('ArrowBaseRotation', 420, 360), 'ArrowBaseRotation', fwd, 'InRot')
link(get('ArrowBaseRotation', 420, 480), 'ArrowBaseRotation', up, 'InRot')
dx = call('KismetMathLibrary.Dot_VectorVector', 900, 280)
dy = call('KismetMathLibrary.Dot_VectorVector', 900, 420)
vel_world = call('Actor.GetVelocity', 400, 120)
# ProjectileMovement.RotationFollowsVelocity turns the actor itself; ArrowSprite rotation is relative,
# so use the velocity in actor-local space (otherwise the flight angle is applied twice)
xf = call('Actor.GetTransform', 400, 40)
vel2 = call('KismetMathLibrary.InverseTransformDirection', 640, 120)
link(xf, 'ReturnValue', vel2, 'T')
link(vel_world, 'ReturnValue', vel2, 'Direction')
link(vel2, 'ReturnValue', dx, 'A')
link(fwd, 'ReturnValue', dx, 'B')
link(vel2, 'ReturnValue', dy, 'A')
link(up, 'ReturnValue', dy, 'B')
atan = call('KismetMathLibrary.DegAtan2', 1140, 340)
link(dy, 'ReturnValue', atan, 'Y')
link(dx, 'ReturnValue', atan, 'X')
mk = call('KismetMathLibrary.MakeRotator', 1360, 320)
link(atan, 'ReturnValue', mk, 'Pitch')
comp = call('KismetMathLibrary.ComposeRotators', 1600, 280)
link(mk, 'ReturnValue', comp, 'A')
link(get('ArrowBaseRotation', 1380, 480), 'ArrowBaseRotation', comp, 'B')
rot = call('SceneComponent.K2_SetRelativeRotation', 1860, 0)
link(get('ArrowSprite', 1640, 140), 'ArrowSprite', rot, 'self')
link(comp, 'ReturnValue', rot, 'NewRotation')
link(br, 'then', rot, 'execute')

B.compile_blueprint(bp)
errs = []
for g in B.list_graphs(bp):
    errs += [str(n.get_editor_property('ErrorMsg')) for n in G.get_graph_editor(g).list_nodes_with_errors()]
need(not errs, 'errors: ' + str(errs))
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
cdo = u.get_default_object(B.generated_class(bp))
u.log('[ArrowTick] saved, backup ' + str(bk))
