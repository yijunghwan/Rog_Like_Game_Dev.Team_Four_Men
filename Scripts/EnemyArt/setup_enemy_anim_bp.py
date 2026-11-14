"""Unreal Editor Python: add R/L flipbook animation to BP_EnemyBase and fill goblin / slime defaults.

Run in the editor Output Log:
  py "<project>/Scripts/EnemyArt/setup_enemy_anim_bp.py"

What it does (BP_EnemyBase):
  * variables (Category Anim): AnimIdleR/L, AnimMoveR/L, AnimAttackR/L, AnimHitR/L (Paper Flipbook),
    AnimLockUntil (Float), HitAnimSeconds (Float 0.4)
  * new functions, nodes laid out left->right in execution order:
      PlayAnim(Right, Left, Loop, Restart)  pick by bFacingRight, set flipbook only when it changes
      UpdateAnim()                          Idle / Move / Attack choice (skipped when AnimIdleR is empty)
      PlayHit()                             Hit flipbook + AnimLockUntil
  * Evt_UpdateFacing: inserts UpdateAnim right after the bDeadHandled check (same 0.05 s timer, Tick untouched)
  * UpdateFacing: removes the camera-based tilt (SetRelativeRotation) and turns the left/right
    scale flip off when the enemy has flipbooks (L art is drawn separately)
  * Event On Damage Applied -> PlayHit when not attacking; ReceiveActionCancelled -> PlayHit at the end
Then fills Anim* + HitAnimSeconds on BP_Goblin, BP_Goblin_Archer, BP_Blue_Slime.
Every touched .uasset is copied to Saved/EnemyAnimBackup_<time>/ first.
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
LIB = '/Script/Action_RogueLike.'
BASE = '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase'
ART = '/Game/Game/Art/Characters/Enemies/Ch1'
CHILDREN = {
    '/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin': ('GoblinWarrior', 0.38, 0.68, 0.57),
    '/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin_Archer': ('GoblinArcher', 0.38, 1.18, 0.55),
    '/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Blue_Slime': ('BlueSlime', 0.42, 0.54, 0.52),
}
ANIM_VARS = [f'Anim{a}{d}' for a in ('Idle', 'Move', 'Attack', 'Hit') for d in ('R', 'L')] + ['AnimPending']
STEP_X, PURE_DX, PURE_DY = 360, 300, 110


def need(ok, label):
    if not ok:
        raise RuntimeError('[EnemyAnim] ' + label)


def backup(paths):
    out = P / ('Saved/EnemyAnimBackup_' + time.strftime('%Y%m%d_%H%M%S'))
    out.mkdir(parents=True, exist_ok=True)
    for path in paths:
        src = P / ('Content' + path[len('/Game'):] + '.uasset')
        need(src.exists(), 'missing file ' + str(src))
        shutil.copy2(src, out / src.name)
    u.log('[EnemyAnim] backup -> ' + str(out))


def flipbook_type():
    return B.get_object_reference_type(u.PaperFlipbook)


def pin(node, name, output=False):
    p = node.find_output_pin(name) if output else node.find_input_pin(name)
    if not p.is_valid():
        matches = [x for x in node.list_all_pins() if str(x.get_pin_name()).replace(' ', '') == name.replace(' ', '')]
        if len(matches) == 1:
            p = matches[0]
    need(p.is_valid(), f'pin {node.get_name()}.{name}: ' + str([str(x.get_pin_name()) for x in node.list_all_pins()]))
    return p


def pins(node):
    return {str(p.get_pin_name()): p for p in node.list_all_pins()}


def linked_nodes(p):
    return [x.get_owning_node() for x in p.list_connected_pins()]


class V:
    """Value from an output pin."""
    def __init__(self, node, name='ReturnValue'):
        self.node, self.name = node, name

    def handle(self):
        return pin(self.node, self.name, True)


class Builder:
    """Builds one function graph from scratch and lays it out in execution order."""
    def __init__(self, bp, name):
        self.bp, self.name = bp, name
        self.ed = G.get_graph_editor_by_name(bp, name)
        need(self.ed, 'graph ' + name)
        nodes = self.ed.list_all_nodes()
        keep = [n for n in nodes if n.get_class().get_name() == 'K2Node_FunctionEntry']
        self.ed.remove_nodes([n for n in nodes if n not in keep])
        self.entry = keep[0]
        self.cursor = V(self.entry, 'then')
        self.column = 0
        self.entry.set_node_pos(u.IntPoint(0, 0))
        self.pure_rows = {}
        self.row_y = 0

    def place_inputs(self, node, x):
        """Put pure nodes feeding `node` to the left-below, one row each, recursively."""
        for p in node.list_all_pins():
            name = str(p.get_pin_name())
            if name in ('execute', 'then', 'else') or self.is_output(node, p):
                continue
            for src in linked_nodes(p):
                if self.is_pure(src) and src not in self.pure_rows:
                    row = len(self.pure_rows)
                    self.pure_rows[src] = row
                    src.set_node_pos(u.IntPoint(x - PURE_DX, self.row_y + 160 + (row % 5) * PURE_DY))
                    self.place_inputs(src, x - PURE_DX)

    @staticmethod
    def is_output(node, p):
        return not node.find_input_pin(str(p.get_pin_name())).is_valid()

    @staticmethod
    def is_pure(node):
        names = [str(p.get_pin_name()) for p in node.list_all_pins()]
        return 'execute' not in names and 'exec' not in names

    def input(self, name):
        return V(self.entry, name)

    def put(self, node, name, value):
        p = pin(node, name)
        if isinstance(value, V):
            need(value.handle().try_create_connection(p), f'connect {value.name} -> {name}')
        else:
            if isinstance(value, bool):
                value = str(value).lower()
            elif isinstance(value, u.Object):
                value = value.get_path_name()
            need(p.set_pin_value(str(value)), f'literal {name}={value}')

    def node(self, n, /, exec_node=True, **kwargs):
        need(n, 'node in ' + self.name)
        for k, v in sorted(kwargs.items(), key=lambda kv: 0 if isinstance(kv[1], V) else 1):
            self.put(n, k, v)
        e = pins(n).get('execute')
        if exec_node and e is not None and self.cursor:
            need(self.cursor.handle().try_create_connection(e), 'exec ' + self.name)
            self.column += 1
            x = self.column * STEP_X
            n.set_node_pos(u.IntPoint(x, self.row_y))
            self.place_inputs(n, x)
            self.cursor = V(n, 'then')
        return n

    def call(self, path, /, **kwargs):
        outer, _, fn = path.rpartition('.')
        need(u.load_object(None, outer + ':' + fn), 'missing function ' + path)
        return self.node(self.ed.add_call_function_node(path), **kwargs)

    def eng(self, path, /, **kwargs):
        return self.call(('/Script/Paper2D.' if path.startswith('Paper') else ENG) + path, **kwargs)

    def pure(self, path, /, out='ReturnValue', **kwargs):
        return V(self.eng(path, **kwargs), out)

    def own(self, fn, /, **kwargs):
        return self.call(B.generated_class(self.bp).get_path_name() + '.' + fn, **kwargs)

    def get(self, name):
        return V(self.node(self.ed.add_get_member_variable_node(name)), name)

    def set(self, name, value):
        return self.node(self.ed.add_set_member_variable_node(name), **{name: value})

    def branch(self, condition):
        n = self.node(self.ed.add_branch_node(), Condition=condition)
        self.cursor = V(n, 'then')
        return V(n, 'else')

    def lit(self, value):
        return V(self.eng('KismetSystemLibrary.MakeLiteralDouble', Value=value))


def math(b, fn, **kw):
    conv = {}
    for k, v in kw.items():
        conv[k] = b.lit(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v
    return V(b.eng('KismetMathLibrary.' + fn, **conv))


# ---------------------------------------------------------------- BP_EnemyBase
bp = u.load_asset(BASE)
need(bp, 'BP_EnemyBase')
backup([BASE] + list(CHILDREN))
event_ed = G.get_graph_editor(B.find_event_graph(bp))

existing = {str(v) for v in B.list_member_variables(bp)} if hasattr(B, 'list_member_variables') else set()
for name in ANIM_VARS:
    if name not in existing:
        event_ed.add_member_variable(name, flipbook_type(), '')
    B.set_blueprint_variable_category(bp, name, 'Anim')
for name, default in (('AnimLockUntil', '0.0'), ('HitAnimSeconds', '0.4')):
    if name not in existing:
        event_ed.add_member_variable(name, B.get_basic_type_by_name('real'), default)
    B.set_blueprint_variable_category(bp, name, 'Anim')
for name in ANIM_VARS + ['HitAnimSeconds']:
    try:
        B.set_blueprint_variable_instance_editable(bp, name, True)
    except Exception:
        pass

fresh = not G.get_graph_editor_by_name(bp, 'UpdateAnim')   # existing-graph edits run only the first time
for fn, inputs in (('PlayAnim', {'Right': flipbook_type(), 'Left': flipbook_type(),
                                 'Loop': B.get_basic_type_by_name('bool'), 'Restart': B.get_basic_type_by_name('bool')}),
                   ('UpdateAnim', {}), ('PlayHit', {}),
                   ('SetAttackAnim', {'Right': flipbook_type(), 'Left': flipbook_type()})):
    if not G.get_graph_editor_by_name(bp, fn):
        graph = G.create_and_edit_function_graph(bp, fn)
        need(graph, 'create ' + fn)
        for k, t in inputs.items():
            graph.add_graph_input_parameter(k, t)
need(B.compile_blueprint(bp) or True, 'first compile')

# PlayAnim(Right, Left, Loop, Restart)
b = Builder(bp, 'PlayAnim')
# 1) AnimPending <- Right or Left (Branch on bFacingRight; both sets join the same check)
left_path = b.branch(b.get('bFacingRight'))
set_r = b.set('AnimPending', b.input('Right'))
b.cursor = left_path
b.row_y = 260
b.column -= 1
set_l = b.set('AnimPending', b.input('Left'))
b.row_y = 0
# 2) only when the flipbook changes (or Restart) and is set
pending = b.get('AnimPending')
current = V(b.eng('PaperFlipbookComponent.GetFlipbook', self=b.get('Sprite')))
changed = V(b.eng('KismetMathLibrary.NotEqual_ObjectObject', A=pending, B=current))
valid = V(b.eng('KismetSystemLibrary.IsValid', Object=b.get('AnimPending')))
go = V(b.eng('KismetMathLibrary.BooleanAND', A=valid,
             B=V(b.eng('KismetMathLibrary.BooleanOR', A=changed, B=b.input('Restart')))))
b.cursor = V(set_r, 'then')
check = b.node(b.ed.add_branch_node(), Condition=go)
need(pin(set_l, 'then', True).try_create_connection(pin(check, 'execute')), 'PlayAnim join')
b.cursor = V(check, 'then')
# 3) set + loop + play
b.eng('PaperFlipbookComponent.SetFlipbook', self=b.get('Sprite'), NewFlipbook=b.get('AnimPending'))
b.eng('PaperFlipbookComponent.SetLooping', self=b.get('Sprite'), bNewLooping=b.input('Loop'))
b.eng('PaperFlipbookComponent.PlayFromStart', self=b.get('Sprite'))

# UpdateAnim()
b = Builder(bp, 'UpdateAnim')
b.branch(V(b.eng('KismetSystemLibrary.IsValid', Object=b.get('AnimIdleR'))))
now = V(b.eng('KismetSystemLibrary.GetGameTimeInSeconds'))
b.branch(V(b.eng('KismetMathLibrary.GreaterEqual_DoubleDouble', A=now, B=b.get('AnimLockUntil'))))
attacking = V(b.call(LIB + 'ARActionComponent.IsActionActive', self=b.get('ActionComp'), Handle=b.get('CurrentAttackHandle')))
not_attacking = b.branch(attacking)
b.own('PlayAnim', Right=b.get('AnimAttackR'), Left=b.get('AnimAttackL'), Loop=False, Restart=False)
b.cursor = not_attacking
b.row_y = 350
speed = V(b.eng('KismetMathLibrary.VSizeXY', A=V(b.eng('Actor.GetVelocity'))))
idle = b.branch(V(b.eng('KismetMathLibrary.Greater_DoubleDouble', A=speed, B=b.lit(10.0))))
b.own('PlayAnim', Right=b.get('AnimMoveR'), Left=b.get('AnimMoveL'), Loop=True, Restart=False)
b.cursor = idle
b.column -= 1
b.row_y = 700
b.own('PlayAnim', Right=b.get('AnimIdleR'), Left=b.get('AnimIdleL'), Loop=True, Restart=False)

# PlayHit()
b = Builder(bp, 'PlayHit')
b.branch(V(b.eng('KismetSystemLibrary.IsValid', Object=b.get('AnimHitR'))))
b.own('PlayAnim', Right=b.get('AnimHitR'), Left=b.get('AnimHitL'), Loop=False, Restart=True)
b.set('AnimLockUntil', V(b.eng('KismetMathLibrary.Add_DoubleDouble',
                                 A=V(b.eng('KismetSystemLibrary.GetGameTimeInSeconds')), B=b.get('HitAnimSeconds'))))

# SetAttackAnim(Right, Left): bosses call this at windup start (per skill) -> swap the attack flipbooks and play now
b = Builder(bp, 'SetAttackAnim')
b.set('AnimAttackR', b.input('Right'))
b.set('AnimAttackL', b.input('Left'))
b.own('PlayAnim', Right=b.input('Right'), Left=b.input('Left'), Loop=False, Restart=True)
need(B.compile_blueprint(bp) or True, 'second compile')
gen = B.generated_class(bp).get_path_name()


def add_exec_after(ed, after_pin, path, offset=(STEP_X, 0), **kwargs):
    """Insert one call between `after_pin` and whatever it was linked to."""
    nxt = after_pin.list_connected_pins()
    after_pin.break_pin_links()
    n = ed.add_call_function_node(path)
    need(n, 'insert ' + path)
    for k, v in kwargs.items():
        p = pin(n, k)
        need(v.handle().try_create_connection(p) if isinstance(v, V) else p.set_pin_value(str(v).lower()), 'insert pin ' + k)
    need(after_pin.try_create_connection(pin(n, 'execute')), 'insert exec in')
    for p in nxt:
        need(pin(n, 'then', True).try_create_connection(p), 'insert exec out')
    owner = after_pin.get_owning_node()
    try:
        pos = owner.get_node_pos()
        n.set_node_pos(u.IntPoint(pos.x + offset[0], pos.y + offset[1]))
    except Exception:
        pass
    return n


# Evt_UpdateFacing: Branch(bDeadHandled).False -> UpdateAnim -> (old next)
def calls_update_facing(node, depth=0):
    if depth > 4 or node is None:
        return False
    if 'Dir' in pins(node):
        return True
    return any(calls_update_facing(x, depth + 1)
               for name, p in pins(node).items() if name in ('then', 'else')
               for x in linked_nodes(p))


def all_editors():
    return [G.get_graph_editor(g) for g in B.list_graphs(bp)]


def title(n):
    try:
        return str(n.get_node_title())
    except Exception:
        return ''


def find_titled(text):
    """(editor, node) for the first node whose title is `text`, in any graph page."""
    for ed in all_editors():
        for n in ed.list_all_nodes():
            if title(n) == text:
                return ed, n
    return None, None


def find_dead_branch():
    """Evt_UpdateFacing lives on its own event-graph page (06_Facing)."""
    ed, ev = find_titled('Evt_UpdateFacing')
    need(ev, 'Evt_UpdateFacing event')
    for n in linked_nodes(pin(ev, 'then', True)):
        if n.get_class().get_name() == 'K2Node_IfThenElse':
            return ed, n
    return ed, None


def remove_orphans(ed):
    """Delete pure nodes whose outputs feed nothing (left over after removing the tilt node)."""
    changed = True
    while changed:
        changed = False
        for n in ed.list_all_nodes():
            if n.get_class().get_name() in ('K2Node_FunctionEntry', 'K2Node_FunctionResult') or not Builder.is_pure(n):
                continue
            outs = [p for p in n.list_all_pins() if Builder.is_output(n, p)]
            if outs and not any(p.list_connected_pins() for p in outs):
                ed.remove_nodes([n])
                changed = True
                break


def edit_existing_graphs():
    # 1) Evt_UpdateFacing: Branch(bDeadHandled).False -> UpdateAnim -> old next node
    face_ed, dead_branch = find_dead_branch()
    need(dead_branch, 'Evt_UpdateFacing bDeadHandled branch')
    add_exec_after(face_ed, pin(dead_branch, 'else', True), gen + '.UpdateAnim', offset=(0, 220))

    # 2) UpdateFacing: remove the camera tilt rotation node and its now-unused inputs
    uf = G.get_graph_editor_by_name(bp, 'UpdateFacing')
    need(uf, 'UpdateFacing graph')
    for n in [n for n in uf.list_all_nodes() if 'NewRotation' in pins(n)]:
        before = list(pin(n, 'execute').list_connected_pins())
        after = list(pin(n, 'then', True).list_connected_pins())
        uf.remove_nodes([n])
        for a in before:
            for c in after:
                a.try_create_connection(c)
    remove_orphans(uf)

    # 3) UpdateFacing scale flip: bPickA <- OR(bFacingRight, IsValid(AnimIdleR))
    selects = [n for n in uf.list_all_nodes() if 'bPickA' in pins(n)]
    need(len(selects) == 1, 'scale SelectFloat count %d' % len(selects))
    pick = pin(selects[0], 'bPickA')
    facing = list(pick.list_connected_pins())
    pick.break_pin_links()
    orn = uf.add_call_function_node(ENG + 'KismetMathLibrary.BooleanOR')
    has_art = uf.add_call_function_node(ENG + 'KismetSystemLibrary.IsValid')
    idle_get = uf.add_get_member_variable_node('AnimIdleR')
    need(pin(idle_get, 'AnimIdleR', True).try_create_connection(pin(has_art, 'Object')), 'IsValid(AnimIdleR)')
    for f in facing:
        need(f.try_create_connection(pin(orn, 'A')), 'OR.A <- bFacingRight')
    need(pin(has_art, 'ReturnValue', True).try_create_connection(pin(orn, 'B')), 'OR.B <- IsValid')
    need(pin(orn, 'ReturnValue', True).try_create_connection(pick), 'bPickA <- OR')
    try:
        p0 = selects[0].get_node_pos()
        orn.set_node_pos(u.IntPoint(p0.x - 260, p0.y + 140))
        has_art.set_node_pos(u.IntPoint(p0.x - 520, p0.y + 200))
        idle_get.set_node_pos(u.IntPoint(p0.x - 760, p0.y + 200))
    except Exception:
        pass

    # 4) Event On Damage Applied -> Branch(IsActionActive) False -> PlayHit
    _, dmg = find_titled('Event On Damage Applied')
    dmg = dmg or B.add_event_override(bp, 'ReceiveDamageApplied', u.IntPoint(0, 1600))
    need(dmg, 'On Damage Applied event')
    ac = event_ed.add_get_member_variable_node('ActionComp')
    hd = event_ed.add_get_member_variable_node('CurrentAttackHandle')
    act = event_ed.add_call_function_node(LIB + 'ARActionComponent.IsActionActive')
    need(pin(ac, 'ActionComp', True).try_create_connection(pin(act, 'self')), 'IsActionActive self')
    need(pin(hd, 'CurrentAttackHandle', True).try_create_connection(pin(act, 'Handle')), 'IsActionActive handle')
    br = event_ed.add_branch_node()
    need(pin(act, 'ReturnValue', True).try_create_connection(pin(br, 'Condition')), 'branch cond')
    need(pin(dmg, 'then', True).try_create_connection(pin(br, 'execute')), 'dmg -> branch')
    hit = event_ed.add_call_function_node(gen + '.PlayHit')
    need(pin(br, 'else', True).try_create_connection(pin(hit, 'execute')), 'branch false -> PlayHit')
    try:
        p0 = dmg.get_node_pos()
        br.set_node_pos(u.IntPoint(p0.x + STEP_X, p0.y))
        hit.set_node_pos(u.IntPoint(p0.x + 2 * STEP_X, p0.y))
        act.set_node_pos(u.IntPoint(p0.x + 40, p0.y + 160))
        ac.set_node_pos(u.IntPoint(p0.x - 240, p0.y + 150))
        hd.set_node_pos(u.IntPoint(p0.x - 240, p0.y + 230))
    except Exception:
        pass

    # 5) ReceiveActionCancelled: ... last node -> PlayHit
    cancel_ed, cancel = find_titled('Event On Action Cancelled')
    need(cancel, 'ReceiveActionCancelled event')
    first = linked_nodes(pin(cancel, 'then', True))
    need(first, 'ActionCancelled branch')
    last = first[0]
    out = pin(last, 'then', True)
    for _ in range(10):
        nxt = linked_nodes(out)
        if not nxt:
            break
        last = nxt[0]
        out = pin(last, 'then', True)
    add_exec_after(cancel_ed, out, gen + '.PlayHit')


if fresh:
    edit_existing_graphs()
else:
    u.log('[EnemyAnim] existing graphs were edited on an earlier run; only PlayAnim/UpdateAnim/PlayHit rebuilt')

B.compile_blueprint(bp)
errors = []
for graph in B.list_graphs(bp):
    errors.extend(str(n.get_editor_property('ErrorMsg')) for n in G.get_graph_editor(graph).list_nodes_with_errors())
need(not errors, 'compile errors: ' + str(errors))
need(A.save_loaded_asset(bp, False), 'save BP_EnemyBase')


# ---------------------------------------------------------------- children defaults
def set_field(struct, names, value):
    for name in names:
        try:
            struct.set_editor_property(name, value)
            return name
        except Exception:
            continue
    raise RuntimeError('[EnemyAnim] struct field not found: ' + str(names))


for path, (art, hit_seconds, windup, recovery) in CHILDREN.items():
    child = u.load_asset(path)
    need(child, path)
    B.compile_blueprint(child)
    cdo = u.get_default_object(B.generated_class(child))
    for action in ('Idle', 'Move', 'Attack', 'Hit'):
        for d in ('R', 'L'):
            fb = u.load_asset(f'{ART}/{art}/Flipbooks/FB_{art}_{action}_{d}')
            need(fb, f'flipbook {art} {action} {d}')
            cdo.set_editor_property(f'Anim{action}{d}', fb)
    cdo.set_editor_property('HitAnimSeconds', hit_seconds)
    attacks = list(cdo.get_editor_property('Attacks'))
    need(attacks, 'Attacks empty on ' + path)
    for atk in attacks:   # one attack each today; all rows get the art timing
        set_field(atk, ('windup_seconds', 'WindupSeconds'), windup)
        set_field(atk, ('recovery_seconds', 'RecoverySeconds'), recovery)
    cdo.set_editor_property('Attacks', attacks)
    B.compile_blueprint(child)
    need(A.save_loaded_asset(child, False), 'save ' + path)
    u.log(f'[EnemyAnim] {child.get_name()} <- {art} flipbooks, Hit {hit_seconds}s, '
          f'{len(attacks)} attack(s) windup {windup}s recovery {recovery}s')

u.log('[EnemyAnim] BP setup done')
