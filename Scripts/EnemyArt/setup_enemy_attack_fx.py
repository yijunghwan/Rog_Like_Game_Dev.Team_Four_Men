"""Unreal Editor Python (editor closed): enemy attack FX + wolf images.

1) BP_EnemyFX (Blueprints/Base, Actor): component FX (PaperFlipbook, no collision), expose-on-spawn Flipbook / Depth.
   Construction Script: Branch(IsValid(Flipbook)) -> FX.SetFlipbook -> SetLooping(false) -> FX.SetRelativeLocation(0, Depth, 0)
   -> PlayFromStart -> SetLifeSpan(Flipbook.GetTotalDuration + 0.05)
   Spawned at the enemy Sprite world transform, so the FX pivot (= body pivot in FX pixels) matches the art composite.
   Depth is along the sprite normal (local Y = toward camera): + in front of the body, - behind.
2) BP_EnemyBase (category FX):
   variables AttackFXR/L, AttackFXDelay, AttackFXDepth, AttackFX2R/L, AttackFX2Delay, AttackFX2Depth,
             LeapFXR/L, LeapFXDelay, LeapFXDepth, LandFX, LandFXDepth, FXPending
   PlayAttackFX(Right, Left, Depth, bAttach): Branch(bFacingRight) -> Set FXPending -> Branch(IsValid) -> SpawnActor BP_EnemyFX
       (Transform = Sprite world) -> Branch(bAttach) -> AttachActorToComponent(Sprite, KeepWorld)
   Event graph: Evt_AttackFX1 / Evt_AttackFX2 / Evt_LeapFX = Delay(xxDelay) -> Branch(IsActionActive) -> PlayAttackFX(.., attach)
   OnAttackWindupStart (base body): IsValid(AttackFXR) -> Evt_AttackFX1 ; IsValid(AttackFX2R) -> Evt_AttackFX2
   PrepareLeap start: IsValid(LeapFXR) -> Evt_LeapFX ;  LandLeap start: IsValid(LandFX) -> PlayAttackFX(LandFX, no attach)
3) BP_Goblin: GoblinSlash (0.5 s, -0.4) + GoblinBladeTrail (0.5 s, -0.2)
4) BP_Wolf: Idle/Move/Attack(bite)/Hit flipbooks, HitAnimSeconds 0.42, Slash windup 0.76 / recovery 0.54 (bite contact frame 12),
   WolfBite (0.61 s, -0.4), WolfClaw at leap frame 12 (0.93 s, +0.4), WolfLand on landing (-0.4);
   OnAttackWindupStart: Leap branch -> SetAttackAnim(Wolf_Leap), other branch -> SetAttackAnim(Wolf_Attack)
"""
from pathlib import Path
import shutil
import time
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
A = u.EditorAssetLibrary
SD = u.SubobjectDataBlueprintFunctionLibrary
ENG = '/Script/Engine.'
P = Path(u.Paths.project_dir()).resolve()
BPS = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
ART = '/Game/Game/Art/Characters/Enemies/Ch1/'
BASE, WOLF, GOBLIN = BPS + 'Base/BP_EnemyBase', BPS + 'Ch1/BP_Wolf', BPS + 'Ch1/BP_Goblin'
FX_DIR, FX_NAME = BPS + 'Base', 'BP_EnemyFX'
STEP = 340


def need(ok, label):
    if not ok:
        raise RuntimeError('[EnemyFX] ' + label)


def log(s):
    u.log('[EnemyFX] ' + s)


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


def flip(name):
    fb = u.load_asset(name)
    need(fb, 'flipbook ' + name)
    return fb


def errors(bp):
    out = []
    for g in B.list_graphs(bp):
        out += [f'{g.get_name()}: {n.get_editor_property("ErrorMsg")}' for n in G.get_graph_editor(g).list_nodes_with_errors()]
    return out


# ---------------------------------------------------------------- backup
bk = P / ('Saved/EnemyFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for path in (BASE, WOLF, GOBLIN):
    shutil.copy2(P / ('Content' + path[len('/Game'):] + '.uasset'), bk)
log('backup -> ' + str(bk))

FB = B.get_object_reference_type(u.PaperFlipbook)
REAL = B.get_basic_type_by_name('real')
BOOL = B.get_basic_type_by_name('bool')

# ---------------------------------------------------------------- 1) BP_EnemyFX
fx_path = f'{FX_DIR}/{FX_NAME}'
if A.does_asset_exist(fx_path):
    fxbp = load(fx_path)
else:
    f = u.BlueprintFactory()
    f.set_editor_property('parent_class', u.Actor)
    fxbp = u.AssetToolsHelpers.get_asset_tools().create_asset(FX_NAME, FX_DIR, u.Blueprint, f)
need(fxbp, 'BP_EnemyFX')
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
handles = {}
for h in sub.k2_gather_subobject_data_for_blueprint(fxbp):
    o = SD.get_object(SD.get_data(h))
    if o:
        handles[o.get_name().replace('_GEN_VARIABLE', '')] = (h, o)
log('BP_EnemyFX subobjects ' + str(sorted(handles)))
if 'FX' not in handles:
    root = [h for k, (h, o) in handles.items() if isinstance(o, u.SceneComponent)]
    need(root, 'FX root component')
    nh, fail = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root[0], new_class=u.PaperFlipbookComponent,
                                                             blueprint_context=fxbp))
    need(not str(fail), 'add FX component ' + str(fail))
    sub.rename_subobject(nh, u.Text('FX'))
    handles['FX'] = (nh, SD.get_object(SD.get_data(nh)))
comp = handles['FX'][1]
try:
    comp.set_collision_profile_name('NoCollision')
except Exception as e:
    log('collision: ' + str(e))
B.compile_blueprint(fxbp)
ucs = G.get_graph_editor_by_name(fxbp, 'UserConstructionScript')
fx_ev = G.get_graph_editor(B.find_event_graph(fxbp))
for name, t, d in (('Flipbook', FB, ''), ('Depth', REAL, '0.0')):
    try:
        fx_ev.add_member_variable(name, t, d)
    except Exception as e:
        log(f'{name} exists? {e}')
    B.set_blueprint_variable_instance_editable(fxbp, name, True)
    B.set_blueprint_variable_expose_on_spawn(fxbp, name, True)
    B.set_blueprint_variable_category(fxbp, name, 'FX')
B.compile_blueprint(fxbp)
nodes = ucs.list_all_nodes()
entry = [n for n in nodes if n.get_class().get_name() == 'K2Node_FunctionEntry'][0]
keep = [n for n in nodes if n.get_class().get_name() == 'K2Node_CallParentFunction']
ucs.remove_nodes([n for n in nodes if n is not entry and n not in keep])
at(entry, 0, 0)
cur, x = (entry, 'then'), STEP
if keep:
    link(entry, 'then', keep[0], 'execute')
    at(keep[0], x, 0)
    cur, x = (keep[0], 'then'), x + STEP


def ucs_call(path, px, py=0):
    n = ucs.add_call_function_node(path)
    need(n, path)
    return at(n, px, py)


def ucs_get(name, px, py):
    return at(ucs.add_get_member_variable_node(name), px, py)


valid = ucs_call(ENG + 'KismetSystemLibrary.IsValid', x - 120, 180)
link(ucs_get('Flipbook', x - 320, 200), 'Flipbook', valid, 'Object')
br = at(ucs.add_branch_node(), x, 0)
link(valid, 'ReturnValue', br, 'Condition')
link(*cur, br, 'execute')
cur, x = (br, 'then'), x + STEP
setfb = ucs_call('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook', x)
link(ucs_get('FX', x - 200, 160), 'FX', setfb, 'self')
link(ucs_get('Flipbook', x - 200, 240), 'Flipbook', setfb, 'NewFlipbook')
link(*cur, setfb, 'execute')
cur, x = (setfb, 'then'), x + STEP
loop = ucs_call('/Script/Paper2D.PaperFlipbookComponent.SetLooping', x)
link(ucs_get('FX', x - 200, 160), 'FX', loop, 'self')
lit(loop, 'bNewLooping', False)
link(*cur, loop, 'execute')
cur, x = (loop, 'then'), x + STEP
mv = ucs_call(ENG + 'KismetMathLibrary.MakeVector', x - 220, 260)
link(ucs_get('Depth', x - 420, 300), 'Depth', mv, 'Y')
loc = ucs_call(ENG + 'SceneComponent.K2_SetRelativeLocation', x)
link(ucs_get('FX', x - 200, 160), 'FX', loc, 'self')
link(mv, 'ReturnValue', loc, 'NewLocation')
link(*cur, loc, 'execute')
cur, x = (loc, 'then'), x + STEP
play = ucs_call('/Script/Paper2D.PaperFlipbookComponent.PlayFromStart', x)
link(ucs_get('FX', x - 200, 160), 'FX', play, 'self')
link(*cur, play, 'execute')
cur, x = (play, 'then'), x + STEP
dur = ucs_call('/Script/Paper2D.PaperFlipbook.GetTotalDuration', x - 420, 220)
link(ucs_get('Flipbook', x - 620, 240), 'Flipbook', dur, 'self')
add = ucs_call(ENG + 'KismetMathLibrary.Add_DoubleDouble', x - 200, 220)
link(dur, 'ReturnValue', add, 'A')
lit(add, 'B', 0.05)
life = ucs_call(ENG + 'Actor.SetLifeSpan', x)
link(add, 'ReturnValue', life, 'InLifespan')
link(*cur, life, 'execute')
B.compile_blueprint(fxbp)
need(not errors(fxbp), 'BP_EnemyFX errors ' + str(errors(fxbp)))
need(A.save_loaded_asset(fxbp, False), 'save BP_EnemyFX')
fx_class = B.generated_class(fxbp)
log('BP_EnemyFX saved')

# ---------------------------------------------------------------- 2) BP_EnemyBase
bp = load(BASE)
gen = B.generated_class(bp).get_path_name()
ev = G.get_graph_editor(B.find_event_graph(bp))
VARS = [('AttackFXR', FB, ''), ('AttackFXL', FB, ''), ('AttackFXDelay', REAL, '0.0'), ('AttackFXDepth', REAL, '-0.4'),
        ('AttackFX2R', FB, ''), ('AttackFX2L', FB, ''), ('AttackFX2Delay', REAL, '0.0'), ('AttackFX2Depth', REAL, '-0.2'),
        ('LeapFXR', FB, ''), ('LeapFXL', FB, ''), ('LeapFXDelay', REAL, '0.0'), ('LeapFXDepth', REAL, '0.4'),
        ('LandFX', FB, ''), ('LandFXDepth', REAL, '-0.4'), ('FXPending', FB, '')]
fresh = not G.get_graph_editor_by_name(bp, 'PlayAttackFX')
need(fresh, 'PlayAttackFX already exists: run once on a clean BP_EnemyBase (restore from backup to re-run)')
for name, t, d in VARS:
    ev.add_member_variable(name, t, d)
    B.set_blueprint_variable_category(bp, name, 'FX')
    if name != 'FXPending':
        B.set_blueprint_variable_instance_editable(bp, name, True)
graph = G.create_and_edit_function_graph(bp, 'PlayAttackFX')
for k, t in (('Right', FB), ('Left', FB), ('Depth', REAL), ('bAttach', BOOL)):
    graph.add_graph_input_parameter(k, t)
B.compile_blueprint(bp)

# PlayAttackFX
pe = G.get_graph_editor_by_name(bp, 'PlayAttackFX')
entry = [n for n in pe.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionEntry'][0]
at(entry, 0, 0)


def pcall(path, px, py=0):
    n = pe.add_call_function_node(path)
    need(n, path)
    return at(n, px, py)


def pget(name, px, py):
    return at(pe.add_get_member_variable_node(name), px, py)


b1 = at(pe.add_branch_node(), STEP, 0)
link(entry, 'then', b1, 'execute')
link(pget('bFacingRight', STEP - 200, 140), 'bFacingRight', b1, 'Condition')
set_r = at(pe.add_set_member_variable_node('FXPending'), 2 * STEP, 0)
set_l = at(pe.add_set_member_variable_node('FXPending'), 2 * STEP, 220)
link(b1, 'then', set_r, 'execute')
link(b1, 'else', set_l, 'execute')
link(entry, 'Right', set_r, 'FXPending')
link(entry, 'Left', set_l, 'FXPending')
valid = pcall(ENG + 'KismetSystemLibrary.IsValid', 3 * STEP - 220, 180)
link(pget('FXPending', 3 * STEP - 420, 200), 'FXPending', valid, 'Object')
b2 = at(pe.add_branch_node(), 3 * STEP, 0)
link(valid, 'ReturnValue', b2, 'Condition')
link(set_r, 'then', b2, 'execute')
link(set_l, 'then', b2, 'execute')
spawn = pe.create_node_from_name('Game|SpawnActorfromClass', u.Vector2D(4 * STEP, 0), [])
need(spawn, 'SpawnActorfromClass node')
at(spawn, 4 * STEP, 0)
lit(spawn, 'Class', fx_class)
log('spawn pins after Class: ' + str([str(p.get_pin_name()) for p in spawn.list_all_pins()]))
xf = pcall(ENG + 'SceneComponent.K2_GetComponentToWorld', 4 * STEP - 260, 220)
link(pget('Sprite', 4 * STEP - 460, 240), 'Sprite', xf, 'self')
link(xf, 'ReturnValue', spawn, 'SpawnTransform')
lit(spawn, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(pget('FXPending', 4 * STEP - 260, 340), 'FXPending', spawn, 'Flipbook')
link(entry, 'Depth', spawn, 'Depth')
link(b2, 'then', spawn, 'execute')
b3 = at(pe.add_branch_node(), 5 * STEP + 120, 0)
link(entry, 'bAttach', b3, 'Condition')
link(spawn, 'then', b3, 'execute')
att = pcall(ENG + 'Actor.K2_AttachToComponent', 6 * STEP + 120, 0)
link(spawn, 'ReturnValue', att, 'self')
link(pget('Sprite', 6 * STEP - 100, 260), 'Sprite', att, 'Parent')
for rule in ('LocationRule', 'RotationRule', 'ScaleRule'):
    lit(att, rule, 'KeepWorld')
link(b3, 'then', att, 'execute')

# custom events with Delay -> still attacking -> PlayAttackFX(attach)
y0 = 6000
for i, (evt, prefix) in enumerate((('Evt_AttackFX1', 'AttackFX'), ('Evt_AttackFX2', 'AttackFX2'), ('Evt_LeapFX', 'LeapFX'))):
    y = y0 + i * 420
    ce = ev.add_custom_event_node(evt)
    need(ce, evt)
    at(ce, 0, y)
    delay = at(ev.add_call_function_node(ENG + 'KismetSystemLibrary.Delay'), STEP, y)
    d_get = at(ev.add_get_member_variable_node(prefix + 'Delay'), STEP - 220, y + 140)
    link(d_get, prefix + 'Delay', delay, 'Duration')
    link(ce, 'then', delay, 'execute')
    act = at(ev.add_call_function_node('/Script/Action_RogueLike.ARActionComponent.IsActionActive'), 2 * STEP - 120, y + 160)
    link(at(ev.add_get_member_variable_node('ActionComp'), 2 * STEP - 360, y + 160), 'ActionComp', act, 'self')
    link(at(ev.add_get_member_variable_node('CurrentAttackHandle'), 2 * STEP - 360, y + 240), 'CurrentAttackHandle', act, 'Handle')
    br = at(ev.add_branch_node(), 2 * STEP, y)
    link(act, 'ReturnValue', br, 'Condition')
    link(delay, 'then', br, 'execute')
    B.compile_blueprint(bp)
    play = at(ev.add_call_function_node(gen + '.PlayAttackFX'), 3 * STEP, y)
    need(play, 'PlayAttackFX call')
    link(at(ev.add_get_member_variable_node(prefix + 'R'), 3 * STEP - 240, y + 140), prefix + 'R', play, 'Right')
    link(at(ev.add_get_member_variable_node(prefix + 'L'), 3 * STEP - 240, y + 210), prefix + 'L', play, 'Left')
    link(at(ev.add_get_member_variable_node(prefix + 'Depth'), 3 * STEP - 240, y + 280), prefix + 'Depth', play, 'Depth')
    lit(play, 'bAttach', True)
    link(br, 'then', play, 'execute')
B.compile_blueprint(bp)


def first_exec(ed):
    entry = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionEntry'][0]
    return entry, list(pin(entry, 'then', True).list_connected_pins())


def guard_insert(fn, var, build):
    """entry -> Branch(IsValid(var)) -> [build(ed, x, y) returns (first, last) exec nodes] -> old next ; false -> old next"""
    ed = G.get_graph_editor_by_name(bp, fn)
    need(ed, fn)
    entry, old = first_exec(ed)
    pin(entry, 'then', True).break_pin_links()
    ex, ey = entry.get_node_pos().x, entry.get_node_pos().y
    valid = at(ed.add_call_function_node(ENG + 'KismetSystemLibrary.IsValid'), ex + 60, ey + 200)
    link(at(ed.add_get_member_variable_node(var), ex - 160, ey + 220), var, valid, 'Object')
    br = at(ed.add_branch_node(), ex + 280, ey + 360)
    link(valid, 'ReturnValue', br, 'Condition')
    link(entry, 'then', br, 'execute')
    first, last = build(ed, ex + 280 + STEP, ey + 360)
    link(br, 'then', first, 'execute')
    for o in old:
        need(pin(last, 'then', True).try_create_connection(o), fn + ' rejoin')
        need(pin(br, 'else', True).try_create_connection(o), fn + ' else rejoin')
    log(f'{fn}: IsValid({var}) guard inserted, old next = {[title(o.get_owning_node()) for o in old]}')


def call_evt(name):
    def build(ed, x, y):
        n = at(ed.add_call_function_node(gen + '.' + name), x, y)
        need(n, name)
        return n, n
    return build


def land_build(ed, x, y):
    n = at(ed.add_call_function_node(gen + '.PlayAttackFX'), x, y)
    link(at(ed.add_get_member_variable_node('LandFX'), x - 220, y + 140), 'LandFX', n, 'Right')
    link(at(ed.add_get_member_variable_node('LandFX'), x - 220, y + 210), 'LandFX', n, 'Left')
    link(at(ed.add_get_member_variable_node('LandFXDepth'), x - 220, y + 280), 'LandFXDepth', n, 'Depth')
    lit(n, 'bAttach', False)
    return n, n


# OnAttackWindupStart (base body is empty): FX1 guard then FX2 guard
ow = G.get_graph_editor_by_name(bp, 'OnAttackWindupStart')
need(ow, 'OnAttackWindupStart')
entry, old = first_exec(ow)
need(not old, 'base OnAttackWindupStart is not empty: ' + str([title(o.get_owning_node()) for o in old]))
prev = (entry, 'then')
for i, (var, evt) in enumerate((('AttackFXR', 'Evt_AttackFX1'), ('AttackFX2R', 'Evt_AttackFX2'))):
    x = STEP * (1 + 2 * i)
    valid = at(ow.add_call_function_node(ENG + 'KismetSystemLibrary.IsValid'), x - 220, 180)
    link(at(ow.add_get_member_variable_node(var), x - 420, 200), var, valid, 'Object')
    br = at(ow.add_branch_node(), x, 0)
    link(valid, 'ReturnValue', br, 'Condition')
    if isinstance(prev, tuple):
        link(*prev, br, 'execute')
    else:
        for node, pn in prev:
            link(node, pn, br, 'execute')
    c = at(ow.add_call_function_node(gen + '.' + evt), x + STEP, 0)
    link(br, 'then', c, 'execute')
    prev = [(c, 'then'), (br, 'else')]
guard_insert('PrepareLeap', 'LeapFXR', call_evt('Evt_LeapFX'))
guard_insert('LandLeap', 'LandFX', land_build)
B.compile_blueprint(bp)
need(not errors(bp), 'BP_EnemyBase errors ' + str(errors(bp)))
need(A.save_loaded_asset(bp, False), 'save BP_EnemyBase')
log('BP_EnemyBase saved')


# ---------------------------------------------------------------- children
def set_defaults(path, values, attacks=None):
    child = load(path)
    B.compile_blueprint(child)
    cdo = u.get_default_object(B.generated_class(child))
    for k, v in values.items():
        cdo.set_editor_property(k, v)
    if attacks:
        rows = list(cdo.get_editor_property('Attacks'))
        for row in rows:
            aid = str(row.get_editor_property('AttackId'))
            if aid in attacks:
                row.set_editor_property('WindupSeconds', attacks[aid][0])
                row.set_editor_property('RecoverySeconds', attacks[aid][1])
        cdo.set_editor_property('Attacks', rows)
    return child


gob = set_defaults(GOBLIN, {
    'AttackFXR': flip(ART + 'GoblinWarrior/FX/FB_GoblinSlash_R'), 'AttackFXL': flip(ART + 'GoblinWarrior/FX/FB_GoblinSlash_L'),
    'AttackFXDelay': 0.5, 'AttackFXDepth': -0.4,
    'AttackFX2R': flip(ART + 'GoblinWarrior/FX/FB_GoblinBladeTrail_R'), 'AttackFX2L': flip(ART + 'GoblinWarrior/FX/FB_GoblinBladeTrail_L'),
    'AttackFX2Delay': 0.5, 'AttackFX2Depth': -0.2})
B.compile_blueprint(gob)
need(A.save_loaded_asset(gob, False), 'save BP_Goblin')
log('BP_Goblin FX defaults saved')

W = ART + 'Wolf/'
wolf_vals = {f'Anim{a}{d}': flip(f'{W}Flipbooks/FB_Wolf_{a}_{d}') for a in ('Idle', 'Move', 'Attack', 'Hit') for d in 'RL'}
wolf_vals.update({
    'HitAnimSeconds': 0.42,
    'AttackFXR': flip(W + 'FX/FB_WolfBite_R'), 'AttackFXL': flip(W + 'FX/FB_WolfBite_L'), 'AttackFXDelay': 0.61, 'AttackFXDepth': -0.4,
    'LeapFXR': flip(W + 'FX/FB_WolfClaw_R'), 'LeapFXL': flip(W + 'FX/FB_WolfClaw_L'), 'LeapFXDelay': 0.93, 'LeapFXDepth': 0.4,
    'LandFX': flip(W + 'FX/FB_WolfLand'), 'LandFXDepth': -0.4})
wolf = set_defaults(WOLF, wolf_vals, attacks={'Slash': (0.76, 0.54)})

# OnAttackWindupStart branches: Leap -> SetAttackAnim(Leap), else -> SetAttackAnim(Attack)
we = G.get_graph_editor_by_name(wolf, 'OnAttackWindupStart')
need(we, 'BP_Wolf OnAttackWindupStart')
wbr = [n for n in we.list_all_nodes() if n.get_class().get_name() == 'K2Node_IfThenElse']
need(len(wbr) == 1, 'wolf branch count')
wbr = wbr[0]
bx, by = wbr.get_node_pos().x, wbr.get_node_pos().y
for k, (pn, action) in enumerate((('then', 'Leap'), ('else', 'Attack'))):
    out = pin(wbr, pn, True)
    old = list(out.list_connected_pins())
    out.break_pin_links()
    n = at(we.add_call_function_node(BPS + 'Base/BP_EnemyBase.BP_EnemyBase_C.SetAttackAnim'), bx + 260, by - 200 + 400 * k)
    need(n, 'SetAttackAnim')
    lit(n, 'Right', flip(f'{W}Flipbooks/FB_Wolf_{action}_R'))
    lit(n, 'Left', flip(f'{W}Flipbooks/FB_Wolf_{action}_L'))
    need(out.try_create_connection(pin(n, 'execute')), 'wolf branch -> SetAttackAnim')
    for o in old:
        need(pin(n, 'then', True).try_create_connection(o), 'SetAttackAnim -> old')
    log(f'BP_Wolf {pn}: SetAttackAnim(Wolf_{action}) -> {[title(o.get_owning_node()) for o in old]}')
B.compile_blueprint(wolf)
need(not errors(wolf), 'BP_Wolf errors ' + str(errors(wolf)))
need(A.save_loaded_asset(wolf, False), 'save BP_Wolf')
log('BP_Wolf saved')
log('done')
