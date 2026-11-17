"""Small Blueprint graph builder shared by the boss setup scripts (Unreal Editor Python, editor closed)."""
import re
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
A = u.EditorAssetLibrary
KML = '/Script/Engine.KismetMathLibrary.'
KSL = '/Script/Engine.KismetSystemLibrary.'
ARR = '/Script/Engine.KismetArrayLibrary.'
GPS = '/Script/Engine.GameplayStatics.'
STATS = '/Script/Action_RogueLike.ARStatsBlueprintLibrary.'
COMBAT = '/Script/Action_RogueLike.ARCombatBlueprintLibrary.'
TRACK = '/Script/Action_RogueLike.ARMapBlueprintLibrary.TrackEnemyEffect'
MACROS = '/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:'
BPS = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
TAG = ['[Boss]']


def log(s):
    u.log(TAG[0] + ' ' + s)


def need(ok, label):
    if not ok:
        raise RuntimeError(TAG[0] + ' ' + label)


def load(path):
    return u.load_asset(path + '.' + path.rsplit('/', 1)[1])


def cls_path(bp):
    return B.generated_class(bp).get_path_name()


def title(n):
    try:
        return str(n.get_node_title()).replace('\n', ' ')
    except Exception:
        return ''


def pin(node, name, output=False):
    p = node.find_output_pin(name) if output else node.find_input_pin(name)
    if not p.is_valid():
        want = name.replace(' ', '').lower()
        m = [x for x in node.list_all_pins() if str(x.get_pin_name()).replace(' ', '').lower() == want
             and (node.find_input_pin(str(x.get_pin_name())).is_valid() != output)]
        if len(m) == 1:
            p = m[0]
    need(p.is_valid(), f'pin {title(node)}.{name}({"out" if output else "in"}): ' + str([str(x.get_pin_name()) for x in node.list_all_pins()]))
    return p


def has_pin(node, name):
    return node.find_input_pin(name).is_valid()


PENDING = {}


def link(a, an, b, bn):
    need(pin(a, an, True).try_create_connection(pin(b, bn)), f'link {title(a)}.{an} -> {title(b)}.{bn}')
    for n in (a, b):
        left = []
        for k, v in PENDING.pop(n.get_path_name(), []):
            if not _try_lit(n, k, v):
                left.append((k, v))
        if left:
            PENDING[n.get_path_name()] = left


def _fmt(value):
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, u.Object):
        return value.get_path_name()
    return str(value)


def _try_lit(node, name, value):
    try:
        return pin(node, name).set_pin_value(_fmt(value))
    except RuntimeError:
        return False


def lit(node, name, value):
    need(_try_lit(node, name, value), f'literal {title(node)}.{name}={value}')


def lit_later(node, name, value):
    """Wildcard operator nodes only accept literals once a typed pin is linked: retry on the next link."""
    if not _try_lit(node, name, value):
        PENDING.setdefault(node.get_path_name(), []).append((name, value))


def check_pending():
    need(not PENDING, 'literals never applied: ' + str(PENDING))


def errors(bp):
    out = []
    for g in B.list_graphs(bp):
        out += [f'{g.get_name()}: {n.get_editor_property("ErrorMsg")}' for n in G.get_graph_editor(g).list_nodes_with_errors()]
    return out


# ---------------------------------------------------------------- types
def T(kind):
    return B.get_basic_type_by_name(kind)


def struct_t(struct):
    return B.get_struct_type(struct)


VEC = None


def types():
    global VEC
    VEC = struct_t(u.Vector.static_struct())
    return VEC


# ---------------------------------------------------------------- graph builder
class GB:
    """Places exec nodes left->right on a row, data nodes beneath the exec node that uses them."""

    def __init__(self, ed, x=0, y=0):
        self.ed, self.x, self.y, self.dy = ed, x, y, 0

    def _place(self, n, exec_node):
        if exec_node:
            n.set_node_pos(u.IntPoint(int(self.x), int(self.y)))
            self.x += 320
            self.dy = 0
        else:
            self.dy += 110
            n.set_node_pos(u.IntPoint(int(self.x - 220), int(self.y + 160 + self.dy)))
        return n

    def row(self, x, y):
        self.x, self.y, self.dy = x, y, 0
        return self

    def call(self, path, exec_node=True, **lits):
        n = self.ed.add_call_function_node(path)
        need(n, 'call ' + path)
        self._place(n, exec_node)
        for k, v in lits.items():
            lit_later(n, k, v)
        return n

    def pure(self, path, **lits):
        return self.call(path, False, **lits)

    def get(self, var):
        return self._place(self.ed.add_get_member_variable_node(var), False)

    def set(self, var):
        return self._place(self.ed.add_set_member_variable_node(var), True)

    def branch(self):
        return self._place(self.ed.add_branch_node(), True)

    def macro(self, name):
        n = self.ed.add_macro_node(MACROS + name)
        need(n, 'macro ' + name)
        return self._place(n, True)

    def node(self, action, exec_node=True):
        n = self.ed.create_node_from_name(action, u.Vector2D(self.x, self.y), [])
        need(n, 'node ' + action)
        return self._place(n, exec_node)

    def spawn(self, cls):
        n = self.node('Game|SpawnActorfromClass')
        lit(n, 'Class', cls)
        return n

    def self_(self):
        for cand in ('Variables|GetareferencetoSelf', 'GetareferencetoSelf'):
            try:
                n = self.ed.create_node_from_name(cand, u.Vector2D(0, 0), [])
                if n:
                    return self._place(n, False)
            except Exception:
                pass
        names = [str(s) for s in self.ed.list_available_nodes([]) if 'self' in str(s).lower() and 'reference' in str(s).lower()]
        need(names, 'self node')
        return self._place(self.ed.create_node_from_name(names[0], u.Vector2D(0, 0), []), False)

    def getv(self, var, into, into_pin):
        link(self.get(var), var, into, into_pin)

    def find_action(self, *words):
        names = [str(s) for s in self.ed.list_available_nodes([])]
        hits = [s for s in names if all(w.lower() in s.lower().replace(' ', '') for w in words)]
        need(hits, f'action {words}')
        return sorted(hits, key=len)[0]


def chain(a, b, out='then', inn='execute'):
    link(a, out, b, inn)
    return b


def graph(bp, name):
    e = G.get_graph_editor_by_name(bp, name)
    need(e, 'graph ' + name)
    return e


def entry_of(ed):
    m = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionEntry']
    need(m, 'entry')
    return m[0]


def result_of(ed):
    m = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionResult']
    if not m:
        return ed.add_return_node()
    return m[0]


def new_function(bp, name, inputs=(), outputs=()):
    if not G.get_graph_editor_by_name(bp, name):
        B.add_function_graph(bp, name)
    ed = graph(bp, name)
    ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
    for pname, ptype in inputs:
        ed.add_graph_input_parameter(pname, ptype)
    for pname, ptype in outputs:
        ed.add_graph_output_parameter(pname, ptype)
    return ed


def override(bp, fn):
    if not G.get_graph_editor_by_name(bp, fn):
        need(B.add_function_override(bp, fn), 'override ' + fn)
    ed = graph(bp, fn)
    entry = entry_of(ed)
    parent = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction']
    need(len(parent) == 1, fn + ' parent node')
    parent = parent[0]
    for p in entry.list_all_pins():
        name = str(p.get_pin_name())
        if not entry.find_input_pin(name).is_valid() and name != 'then' and has_pin(parent, name) and not pin(parent, name).list_connected_pins():
            link(entry, name, parent, name)
    return ed, entry, parent


def add_var(bp, ed, name, ptype, default='', category='Boss', editable=True, expose=False):
    if name not in [str(v) for v in B.list_member_variable_names(bp)]:
        need(ed.add_member_variable(name, ptype, str(default)), 'var ' + name)
    B.set_blueprint_variable_category(bp, name, category)
    if editable or expose:
        B.set_blueprint_variable_instance_editable(bp, name, True)
    if expose:
        B.set_blueprint_variable_expose_on_spawn(bp, name, True)


def remove_default_events(bp):
    ev = G.get_graph_editor(B.find_event_graph(bp))
    dead = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event'
            and not any(p.list_connected_pins() for p in n.list_all_pins())]
    ev.remove_nodes(dead)
    return ev


def recreate(path, parent_class):
    # deleting + recreating the same path inside one editor session crashes: the runner removes the files first
    need(not A.does_asset_exist(path), 'already exists (remove the new .uasset before running): ' + path)
    bp = B.create_blueprint_asset_with_parent(path, parent_class)
    need(bp, 'create ' + path)
    return bp


def make_attack(template, **f):
    """template = an exported S_EnemyAttack text; f = AttackId/MinRange/... (field prefix before _<n>_<GUID>)."""
    text = template
    for k, v in f.items():
        if isinstance(v, bool):
            v = 'True' if v else 'False'
        elif isinstance(v, str) and k in ('AttackId', 'DamageName'):
            v = f'"{v}"'
        text, n = re.subn(rf'({k}_\d+_[0-9A-F]+=)("[^"]*"|[^,)]*)', lambda m: m.group(1) + str(v), text)
        need(n == 1, f'attack field {k}')
    return text


def int_dispatch(gb, index_getter, index_pin, targets):
    """Chain of Branch(index == k) -> targets[k](then_pin_source). targets = list of callables(gb, branch, 'then')."""
    head = prev = None
    for k, build in enumerate(targets):
        eq = gb.pure(KML + 'EqualEqual_IntInt', B=k)
        link(index_getter(), index_pin, eq, 'A')
        br = gb.branch()
        link(eq, 'ReturnValue', br, 'Condition')
        if prev:
            link(prev, 'else', br, 'execute')
        head = head or br
        build(br, 'then')
        prev = br
    return head, prev


def build_random_arena_point(bp, base_cls):
    """RandomArenaPoint -> Point: HomeLocation (first call) XY + random ring offset, Z = floor + 18.
    Needs vars ArenaRadius, ArenaMinRadius, bHomeSet, HomeLocation, HomeFloorZ."""
    vec = struct_t(u.Vector.static_struct())
    new_function(bp, 'RandomArenaPoint', outputs=(('Point', vec),))
    B.compile_blueprint(bp)
    ed = graph(bp, 'RandomArenaPoint')
    gb = GB(ed, 0, 0)
    en = gb._place(entry_of(ed), True)
    hb = gb.branch()
    chain(en, hb)
    gb.getv('bHomeSet', hb, 'Condition')
    sh = gb.set('HomeLocation')
    link(hb, 'else', sh, 'execute')
    al = gb.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(gb.self_(), 'self', al, 'self')
    link(al, 'ReturnValue', sh, 'HomeLocation')
    sz = gb.set('HomeFloorZ')
    chain(sh, sz)
    fl = gb.pure(base_cls + '.GetFloorLocation', Offset=18.0)
    bv = gb.pure(KML + 'BreakVector')
    link(fl, 'Location', bv, 'InVec')
    link(bv, 'Z', sz, 'HomeFloorZ')
    sb = gb.set('bHomeSet')
    lit(sb, 'bHomeSet', True)
    chain(sz, sb)
    ret = gb._place(result_of(ed), True)
    link(hb, 'then', ret, 'execute')
    chain(sb, ret)
    rot = gb.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
    mv = gb.pure(KML + 'MakeVector', Y=0.0, Z=0.0)
    rr = gb.pure(KML + 'RandomFloatInRange')
    gb.getv('ArenaMinRadius', rr, 'Min')
    gb.getv('ArenaRadius', rr, 'Max')
    link(rr, 'ReturnValue', mv, 'X')
    link(mv, 'ReturnValue', rot, 'InVect')
    link(gb.pure(KML + 'RandomFloatInRange', Min=0.0, Max=360.0), 'ReturnValue', rot, 'AngleDeg')
    hv = gb.pure(KML + 'BreakVector')
    gb.getv('HomeLocation', hv, 'InVec')
    ov = gb.pure(KML + 'BreakVector')
    link(rot, 'ReturnValue', ov, 'InVec')
    fx = gb.pure(KML + 'Add_DoubleDouble')
    link(hv, 'X', fx, 'A')
    link(ov, 'X', fx, 'B')
    fy = gb.pure(KML + 'Add_DoubleDouble')
    link(hv, 'Y', fy, 'A')
    link(ov, 'Y', fy, 'B')
    out = gb.pure(KML + 'MakeVector')
    link(fx, 'ReturnValue', out, 'X')
    link(fy, 'ReturnValue', out, 'Y')
    gb.getv('HomeFloorZ', out, 'Z')
    link(out, 'ReturnValue', ret, 'Point')


TELE_COLORS = {'red': '(R=1.0,G=0.15,B=0.1,A=1.0)', 'purple': '(R=0.7,G=0.2,B=1.0,A=1.0)',
               'blue': '(R=0.2,G=0.55,B=1.0,A=1.0)', 'orange': '(R=1.0,G=0.5,B=0.1,A=1.0)',
               'yellow': '(R=1.0,G=0.9,B=0.2,A=1.0)', 'green': '(R=0.4,G=1.0,B=0.3,A=1.0)'}


def build_show_tele(bp, base_cls):
    """ShowBossTele(Shape 0 circle/1 ring/2 box, Location, Radius, InnerRadius, Length, Width, Facing, Duration, Hold,
    TeleColor) -> Tele. Spawns BP_BossTelegraph at Location XY on the telegraph floor height, tracked as enemy effect."""
    vec = struct_t(u.Vector.static_struct())
    real, integer = T('real'), T('int')
    color = struct_t(u.LinearColor.static_struct())
    actor = B.get_object_reference_type(u.Actor)
    new_function(bp, 'ShowBossTele', (('Shape', integer), ('Location', vec), ('Radius', real), ('InnerRadius', real),
                                      ('Length', real), ('Width', real), ('Facing', vec), ('Duration', real),
                                      ('Hold', real), ('TeleColor', color)), (('Tele', actor),))
    B.compile_blueprint(bp)
    ed = graph(bp, 'ShowBossTele')
    g = GB(ed, 0, 0)
    en = g._place(entry_of(ed), True)
    tele_cls = B.generated_class(load(BPS + 'Base/BP_BossTelegraph'))
    s = g.spawn(tele_cls)
    chain(en, s)
    lbv = g.pure(KML + 'BreakVector')
    link(en, 'Location', lbv, 'InVec')
    fl = g.pure(base_cls + '.GetFloorLocation')
    g.getv('TelegraphHeight', fl, 'Offset')
    fbv = g.pure(KML + 'BreakVector')
    link(fl, 'Location', fbv, 'InVec')
    mv = g.pure(KML + 'MakeVector')
    link(lbv, 'X', mv, 'X')
    link(lbv, 'Y', mv, 'Y')
    link(fbv, 'Z', mv, 'Z')
    mt = g.pure(KML + 'MakeTransform')
    link(mv, 'ReturnValue', mt, 'Location')
    link(mt, 'ReturnValue', s, 'SpawnTransform')
    lit(s, 'CollisionHandlingOverride', 'AlwaysSpawn')
    lit(s, 'HalfAngle', 0.0)
    for p in ('Shape', 'Radius', 'InnerRadius', 'Length', 'Width', 'Facing', 'Duration', 'Hold', 'TeleColor'):
        link(en, p, s, p)
    tr = g.call(TRACK)
    chain(s, tr)
    link(g.self_(), 'self', tr, 'Source')
    link(s, 'ReturnValue', tr, 'Effect')
    ret = g._place(result_of(ed), True)
    chain(tr, ret)
    link(s, 'ReturnValue', ret, 'Tele')


def windup_time(g, attack_src, attack_pin, base_cls):
    """Scaled(Attack.WindupSeconds) node (pin 'Result') - the same time the attack waits before release."""
    brk = g.node(g.find_action('break', 'enemyattack'), False)
    link(attack_src, attack_pin, brk, input_pins(brk)[0])
    sc = g.pure(base_cls + '.Scaled')
    link(brk, [p for p in output_pins(brk) if p.startswith('WindupSeconds')][0], sc, 'Second')
    return sc


def show_tele(g, prev, prev_pin, owner_cls, shape, location=None, radius=None, inner=None, length=None, width=None,
              facing=None, duration=None, hold=0.12, color='red'):
    """Call ShowBossTele. Each arg is a literal, a (node, pin) pair, or a 'Var' name string (Get node)."""
    c = g.call(owner_cls + '.ShowBossTele', Shape=shape, TeleColor=TELE_COLORS[color])
    link(prev, prev_pin, c, 'execute')
    for pname, v in (('Location', location), ('Radius', radius), ('InnerRadius', inner), ('Length', length),
                     ('Width', width), ('Facing', facing), ('Duration', duration), ('Hold', hold)):
        if v is None:
            continue
        if isinstance(v, tuple):
            link(v[0], v[1], c, pname)
        elif isinstance(v, str):
            g.getv(v, c, pname)
        else:
            lit(c, pname, v)
    return c


def attacks_from(template_bp, rows):
    """rows = list of make_attack kwargs -> list of S_EnemyAttack copies (fresh copy per get_editor_property call)."""
    cdo = u.get_default_object(B.generated_class(template_bp))
    tmpl = cdo.get_editor_property('Attacks')[0].export_text()
    out = []
    # FindUsableAttack picks the first usable entry: longest cooldown first so signature skills are not starved
    for f in sorted(rows, key=lambda r: -float(r.get('Cooldown', 0))):
        s = cdo.get_editor_property('Attacks')[0]
        need(s.import_text(make_attack(tmpl, **f)), 'import attack ' + str(f.get('AttackId')))
        out.append(s)
    return out


def counted_loop(gb, count_var, prev, prev_pin='then'):
    """ForLoop 0..count_var-1 linked after prev. Returns the loop node."""
    lp = gb.macro('ForLoop')
    link(prev, prev_pin, lp, 'execute')
    lit(lp, 'FirstIndex', 0)
    sub = gb.pure(KML + 'Subtract_IntInt', B=1)
    gb.getv(count_var, sub, 'A')
    link(sub, 'ReturnValue', lp, 'LastIndex')
    return lp


def evenly(gb, index_src, index_pin, count_var, extra=None, extra_pin='ReturnValue'):
    """Pure angle = Index * 360 / Count (+ extra pure node ReturnValue). Returns the node with ReturnValue."""
    cnt = gb.pure(KML + 'Conv_IntToDouble')
    gb.getv(count_var, cnt, 'InInt')
    stp = gb.pure(KML + 'SafeDivide', A=360.0)
    link(cnt, 'ReturnValue', stp, 'B')
    idx = gb.pure(KML + 'Conv_IntToDouble')
    link(index_src, index_pin, idx, 'InInt')
    m = gb.pure(KML + 'Multiply_DoubleDouble')
    link(idx, 'ReturnValue', m, 'A')
    link(stp, 'ReturnValue', m, 'B')
    if extra is None:
        return m
    ad = gb.pure(KML + 'Add_DoubleDouble')
    link(m, 'ReturnValue', ad, 'A')
    link(extra, extra_pin, ad, 'B')
    return ad


def input_pins(node):
    return [str(p.get_pin_name()) for p in node.list_all_pins() if node.find_input_pin(str(p.get_pin_name())).is_valid()]


def output_pins(node):
    return [str(p.get_pin_name()) for p in node.list_all_pins() if not node.find_input_pin(str(p.get_pin_name())).is_valid()]


def build_even_arena_point(bp, owner_cls):
    """EvenArenaPoint(Index, Count, Offset) -> Point: sunflower layout over the arena ring (even spread, user 2026-11-15
    '맵에 살포하는 거 살짝 겹치는 정도는 괜찮은데 고루 퍼지면'): r = sqrt(Min^2 + (Max^2 - Min^2) * (Index + 0.5) / Count),
    angle = Index * 137.508 + Offset, plus a random offset up to ScatterJitter. Calls RandomArenaPoint first so HomeLocation
    is set. Needs vars ArenaRadius, ArenaMinRadius, HomeLocation, HomeFloorZ, ScatterJitter."""
    vec = struct_t(u.Vector.static_struct())
    new_function(bp, 'EvenArenaPoint', (('Index', T('int')), ('Count', T('int')), ('Offset', T('real'))), (('Point', vec),))
    B.compile_blueprint(bp)
    ed = graph(bp, 'EvenArenaPoint')
    gb = GB(ed, 0, 0)
    en = gb._place(entry_of(ed), True)
    home = gb.call(owner_cls + '.RandomArenaPoint')
    chain(en, home)
    ret = gb._place(result_of(ed), True)
    chain(home, ret)

    def op(name, a, b):
        n = gb.pure(KML + name)
        for pn, v in (('A', a), ('B', b)):
            if isinstance(v, tuple):
                link(v[0], v[1], n, pn)
            elif isinstance(v, str):
                gb.getv(v, n, pn)
            else:
                lit_later(n, pn, v)
        return (n, 'ReturnValue')

    def todbl(src):
        c = gb.pure(KML + 'Conv_IntToDouble')
        link(src[0], src[1], c, 'InInt')
        return (c, 'ReturnValue')

    frac = op('SafeDivide', op('Add_DoubleDouble', todbl((en, 'Index')), 0.5), todbl((en, 'Count')))
    mn2 = op('Multiply_DoubleDouble', 'ArenaMinRadius', 'ArenaMinRadius')
    mx2 = op('Multiply_DoubleDouble', 'ArenaRadius', 'ArenaRadius')
    r2 = op('Add_DoubleDouble', mn2, op('Multiply_DoubleDouble', op('Subtract_DoubleDouble', mx2, mn2), frac))
    sq = gb.pure(KML + 'Sqrt')
    link(r2[0], r2[1], sq, 'A')
    ang = op('Add_DoubleDouble', op('Multiply_DoubleDouble', todbl((en, 'Index')), 137.508), (en, 'Offset'))
    mv = gb.pure(KML + 'MakeVector', Y=0.0, Z=0.0)
    link(sq, 'ReturnValue', mv, 'X')
    rot = gb.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
    link(mv, 'ReturnValue', rot, 'InVect')
    link(ang[0], ang[1], rot, 'AngleDeg')
    jv = gb.pure(KML + 'MakeVector', Y=0.0, Z=0.0)
    jr = gb.pure(KML + 'RandomFloatInRange', Min=0.0)
    gb.getv('ScatterJitter', jr, 'Max')
    link(jr, 'ReturnValue', jv, 'X')
    jrot = gb.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
    link(jv, 'ReturnValue', jrot, 'InVect')
    link(gb.pure(KML + 'RandomFloatInRange', Min=0.0, Max=360.0), 'ReturnValue', jrot, 'AngleDeg')
    hv = gb.pure(KML + 'BreakVector')
    gb.getv('HomeLocation', hv, 'InVec')
    ov = gb.pure(KML + 'BreakVector')
    link(rot, 'ReturnValue', ov, 'InVec')
    jb = gb.pure(KML + 'BreakVector')
    link(jrot, 'ReturnValue', jb, 'InVec')
    fx = op('Add_DoubleDouble', op('Add_DoubleDouble', (hv, 'X'), (ov, 'X')), (jb, 'X'))
    fy = op('Add_DoubleDouble', op('Add_DoubleDouble', (hv, 'Y'), (ov, 'Y')), (jb, 'Y'))
    out = gb.pure(KML + 'MakeVector')
    link(fx[0], fx[1], out, 'X')
    link(fy[0], fy[1], out, 'Y')
    gb.getv('HomeFloorZ', out, 'Z')
    link(out, 'ReturnValue', ret, 'Point')
