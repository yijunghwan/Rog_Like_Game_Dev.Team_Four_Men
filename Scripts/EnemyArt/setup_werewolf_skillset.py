"""Unreal Editor Python (editor closed): BP_Boss_Wolf -> werewolf skill set (2026-11-14 confirmed rules).

Only BP_Boss_Wolf changes. BP_EnemyBase / BP_BossBase / AI decision loop are untouched.

  Basic attack (AttackId Bite = StartCombo): hits SelectInt(bPhase2: ComboHitsP2 5 / ComboHitsP1 3),
    + ComboLand override: Parent (hitbox) -> FireSlash(ComboAttack, 0)  = claw slash on every hit
  Leap: phase 1 = parent landing circle damage (unchanged)
        phase 2 = landing circle damage + FireShockwave ring (ShockwaveCount 8, 360/8 = 45 deg apart)
        (old Slam: SlamDelay timer -> Evt_Slam -> DamageCircleAt removed)
  Dash: unchanged. Bleed: Evt_Bleed condition RandomBoolWithWeight(BleedChance) -> bDashing (dash hit = always)
  Roar: removed from Attacks; OnPhase2Start override (after groggy) -> CastRoar
        CastRoar = self only ApplyStatModifier MoveSpeed / AttackSpeed (AdditivePercent), RoarBuffDuration -1 = permanent
        (SummonAround + area buff removed)
  3-way Slash skill: removed (Attacks + switch cases). FireSlash function kept (claw slash).
New function FireShockwave(Attack, AngleOffset) = copy of FireSlash (separate so its projectile class can change later).
Backup -> Saved/WerewolfBackup_<time>/. Saves once at the end only if there are no compile errors.
"""
from pathlib import Path
import shutil
import time
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
A = u.EditorAssetLibrary
ENG = '/Script/Engine.KismetMathLibrary.'
P = Path(u.Paths.project_dir()).resolve()
BPS = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
WOLF = BPS + 'Ch1/BP_Boss_Wolf'
STEP = 320
COMBO_P1, COMBO_P2, SHOCKWAVE_COUNT = 3, 5, 8


def need(ok, label):
    if not ok:
        raise RuntimeError('[Werewolf] ' + label)


def log(s):
    u.log('[Werewolf] ' + s)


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


def ed_of(bp, name):
    e = G.get_graph_editor_by_name(bp, name)
    need(e, 'graph ' + name)
    return e


def nodes_titled(ed, text):
    return [n for n in ed.list_all_nodes() if title(n) == text]


def one(ed, text):
    m = nodes_titled(ed, text)
    need(len(m) == 1, f'{text} count {len(m)}')
    return m[0]


def remove_case(ed, switch, case):
    p = switch.find_output_pin(case)
    if p.is_valid():
        need(ed.remove_node_pin(switch, p), f'remove case {case}')


def self_node(ed, x, y):
    for cand in ('Variables|GetareferencetoSelf', 'GetareferencetoSelf', 'Get a reference to self'):
        try:
            n = ed.create_node_from_name(cand, u.Vector2D(x, y), [])
            if n:
                return at(n, x, y)
        except Exception:
            pass
    names = [str(s) for s in ed.list_available_nodes([]) if 'self' in str(s).lower() and 'reference' in str(s).lower()]
    need(names, 'no self node action')
    return at(ed.create_node_from_name(names[0], u.Vector2D(x, y), []), x, y)


# ---------------------------------------------------------------- backup
bk = P / ('Saved/WerewolfBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / ('Content' + WOLF[len('/Game'):] + '.uasset'), bk)
log('backup -> ' + str(bk))

bp = load(WOLF)
need(isinstance(bp, u.Blueprint), 'BP_Boss_Wolf')
WOLF_CLASS = B.generated_class(bp).get_path_name()
BASE_CLASS = B.generated_class(load(BPS + 'Base/BP_EnemyBase')).get_path_name()
SLASH_CLASS = B.generated_class(load(BPS + 'Base/BP_WolfSlash'))
ev = G.get_graph_editor(B.find_event_graph(bp))
INT = B.get_basic_type_by_name('int')
for name, default in (('ComboHitsP1', COMBO_P1), ('ComboHitsP2', COMBO_P2), ('ShockwaveCount', SHOCKWAVE_COUNT)):
    if name not in [str(v) for v in B.list_member_variable_names(bp)]:
        ev.add_member_variable(name, INT, str(default))
    B.set_blueprint_variable_category(bp, name, 'Wolf')
    B.set_blueprint_variable_instance_editable(bp, name, True)
B.compile_blueprint(bp)

# ---------------------------------------------------------------- 1) windup: drop Slash / Roar cases
we = ed_of(bp, 'OnAttackWindupStart')
sw = [n for n in we.list_all_nodes() if n.get_class().get_name() == 'K2Node_SwitchName'][0]
we.remove_nodes(nodes_titled(we, 'ShowFanLineTelegraph') + nodes_titled(we, 'CastRoar'))
remove_case(we, sw, 'Slash')
remove_case(we, sw, 'Roar')
log('windup: Slash/Roar removed')

# ---------------------------------------------------------------- 2) release: drop Slash, combo hits by phase
re_ = ed_of(bp, 'OnAttackRelease')
sw = [n for n in re_.list_all_nodes() if n.get_class().get_name() == 'K2Node_SwitchName'][0]
re_.remove_nodes(nodes_titled(re_, 'FireSlash'))
remove_case(re_, sw, 'Slash')
combo = one(re_, 'StartCombo')
cp = combo.get_node_pos()
sel = at(re_.add_call_function_node(ENG + 'SelectInt'), cp.x - 260, cp.y + 220)
link(at(re_.add_get_member_variable_node('ComboHitsP2'), cp.x - 520, cp.y + 200), 'ComboHitsP2', sel, 'A')
link(at(re_.add_get_member_variable_node('ComboHitsP1'), cp.x - 520, cp.y + 280), 'ComboHitsP1', sel, 'B')
link(at(re_.add_get_member_variable_node('bPhase2'), cp.x - 520, cp.y + 360), 'bPhase2', sel, 'bPickA')
link(sel, 'ReturnValue', combo, 'Hits')
log('release: Slash removed, StartCombo.Hits <- SelectInt(bPhase2, P2, P1)')

# ---------------------------------------------------------------- 3) ComboLand override: hitbox then claw slash
if not G.get_graph_editor_by_name(bp, 'ComboLand'):
    need(B.add_function_override(bp, 'ComboLand'), 'override ComboLand')
ce = ed_of(bp, 'ComboLand')
entry = [n for n in ce.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionEntry'][0]
parent = [n for n in ce.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction']
need(len(parent) == 1, 'ComboLand parent call')
parent = parent[0]
at(entry, 0, 0)
at(parent, STEP, 0)
if not pin(entry, 'then', True).list_connected_pins():
    link(entry, 'then', parent, 'execute')
fs = at(ce.add_call_function_node(WOLF_CLASS + '.FireSlash'), 2 * STEP, 0)
link(parent, 'then', fs, 'execute')
link(at(ce.add_get_member_variable_node('ComboAttack'), 2 * STEP - 260, 160), 'ComboAttack', fs, 'Attack')
lit(fs, 'AngleOffset', 0.0)
log('ComboLand override: Parent -> FireSlash(ComboAttack, 0)')

# ---------------------------------------------------------------- 4) FireShockwave = copy of FireSlash
fse = ed_of(bp, 'FireSlash')
rot_src = one(fse, 'Rotate Vector Around Axis')
axis = pin(rot_src, 'Axis').get_pin_value()
floor_src = one(fse, 'GetFloorLocation')
floor_off = pin(floor_src, 'Offset').get_pin_value()
log(f'FireSlash axis={axis} floor offset={floor_off}')
if not G.get_graph_editor_by_name(bp, 'FireShockwave'):
    B.add_function_graph(bp, 'FireShockwave')
se = ed_of(bp, 'FireShockwave')
se.remove_nodes([n for n in se.list_all_nodes() if n.get_class().get_name() != 'K2Node_FunctionEntry'])
attack_type = pin([n for n in fse.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionEntry'][0], 'Attack', True).get_pin_type()
se.add_graph_input_parameter('Attack', attack_type)
se.add_graph_input_parameter('AngleOffset', B.get_basic_type_by_name('real'), '0.0')
B.compile_blueprint(bp)
se = ed_of(bp, 'FireShockwave')
sentry = at([n for n in se.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionEntry'][0], 0, 0)
spawn = se.create_node_from_name('Game|SpawnActorfromClass', u.Vector2D(2 * STEP, 0), [])
need(spawn, 'SpawnActorfromClass')
at(spawn, 2 * STEP, 0)
lit(spawn, 'Class', SLASH_CLASS)
floor = at(se.add_call_function_node(BASE_CLASS + '.GetFloorLocation'), STEP - 200, 260)
lit(floor, 'Offset', floor_off)
mk = at(se.add_call_function_node(ENG + 'MakeTransform'), 2 * STEP - 260, 260)
link(floor, 'Location', mk, 'Location')
link(mk, 'ReturnValue', spawn, 'SpawnTransform')
link(sentry, 'Attack', spawn, 'Attack')
link(self_node(se, 2 * STEP - 200, 420), 'self', spawn, 'Source')
rot = at(se.add_call_function_node(ENG + 'RotateAngleAxis'), 2 * STEP - 260, 520)
link(at(se.add_get_member_variable_node('AttackDirection'), 2 * STEP - 520, 520), 'AttackDirection', rot, 'InVect')
link(sentry, 'AngleOffset', rot, 'AngleDeg')
need(pin(rot, 'Axis').set_pin_value(axis), 'axis literal')
link(rot, 'ReturnValue', spawn, 'Facing')
link(sentry, 'then', spawn, 'execute')
track = at(se.add_call_function_node('/Script/Action_RogueLike.ARMapBlueprintLibrary.TrackEnemyEffect'), 3 * STEP + 80, 0)
link(spawn, 'then', track, 'execute')
link(self_node(se, 3 * STEP - 120, 200), 'self', track, 'Source')
link(spawn, 'ReturnValue', track, 'Effect')
log('FireShockwave built (BP_WolfSlash placeholder)')

# ---------------------------------------------------------------- 5) LandLeap: phase 2 slam -> shockwave ring
le = ed_of(bp, 'LandLeap')
p2 = [n for n in le.list_all_nodes() if n.get_class().get_name() == 'K2Node_IfThenElse'
      and any(title(x.get_owning_node()) == 'Get bPhase2' for x in pin(n, 'Condition').list_connected_pins())]
need(len(p2) == 1, 'LandLeap bPhase2 branch')
p2 = p2[0]
old = [n for n in le.list_all_nodes() if title(n) in ('Set SlamLocation', 'GetFloorLocation', 'Set Action Timer by Event',
                                                       'Get ActionComp', 'Get SlamDelay', 'Create Event', 'Get CurrentAttackHandle')]
le.remove_nodes(old)
bx = p2.get_node_pos().x
loop = le.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop')
need(loop, 'ForLoop')
at(loop, bx + STEP, 0)
lit(loop, 'FirstIndex', 0)
last = at(le.add_call_function_node(ENG + 'Subtract_IntInt'), bx + STEP - 220, 200)
link(at(le.add_get_member_variable_node('ShockwaveCount'), bx + STEP - 480, 200), 'ShockwaveCount', last, 'A')
lit(last, 'B', 1)
link(last, 'ReturnValue', loop, 'LastIndex')
link(p2, 'then', loop, 'execute')
cnt = at(le.add_call_function_node(ENG + 'Conv_IntToDouble'), bx + 2 * STEP - 260, 420)
link(at(le.add_get_member_variable_node('ShockwaveCount'), bx + 2 * STEP - 520, 420), 'ShockwaveCount', cnt, 'InInt')
step = at(le.add_call_function_node(ENG + 'SafeDivide'), bx + 2 * STEP - 40, 400)
log('divide node: ' + title(step))
lit(step, 'A', 360.0)
link(cnt, 'ReturnValue', step, 'B')
idx = at(le.add_call_function_node(ENG + 'Conv_IntToDouble'), bx + 2 * STEP - 40, 280)
link(loop, 'Index', idx, 'InInt')
ang = at(le.add_call_function_node(ENG + 'Multiply_DoubleDouble'), bx + 2 * STEP + 180, 300)
log('multiply node: ' + title(ang))
link(idx, 'ReturnValue', ang, 'A')
link(step, 'ReturnValue', ang, 'B')
sh = at(le.add_call_function_node(WOLF_CLASS + '.FireShockwave'), bx + 3 * STEP, 0)
link(loop, 'LoopBody', sh, 'execute')
link(at(le.add_get_member_variable_node('LeapAttack'), bx + 3 * STEP - 260, 200), 'LeapAttack', sh, 'Attack')
link(ang, 'ReturnValue', sh, 'AngleOffset')
log('LandLeap: phase 2 -> ForLoop(0..ShockwaveCount-1) FireShockwave(LeapAttack, i*360/Count)')

# ---------------------------------------------------------------- 6) EventGraph: drop Evt_Slam, bleed = dash hit
ev = G.get_graph_editor(B.find_event_graph(bp))
slam = nodes_titled(ev, 'Evt_Slam')
if slam:
    dmg = nodes_titled(ev, 'DamageCircleAt')
    gets = [n for n in ev.list_all_nodes() if title(n) in ('Get LeapAttack', 'Get SlamLocation', 'Get SlamRadius')]
    ev.remove_nodes(slam + dmg + gets)
rnd = one(ev, 'RandomBoolWithWeight')
target = pin(rnd, 'ReturnValue', True).list_connected_pins()[0]
andn, and_pin = target.get_owning_node(), str(target.get_pin_name())
rp = rnd.get_node_pos()
ev.remove_nodes([rnd] + nodes_titled(ev, 'Get BleedChance'))
link(at(ev.add_get_member_variable_node('bDashing'), rp.x, rp.y), 'bDashing', andn, and_pin)
log('Evt_Bleed: RandomBoolWithWeight(BleedChance) -> bDashing')

# ---------------------------------------------------------------- 7) CastRoar: self permanent buff only
re2 = ed_of(bp, 'CastRoar')
re2.remove_nodes([n for n in re2.list_all_nodes() if n.get_class().get_name() != 'K2Node_FunctionEntry'])
try:
    re2.remove_graph_input_parameter('Attack')
except Exception as e:
    log('CastRoar Attack param: ' + str(e))
B.compile_blueprint(bp)
re2 = ed_of(bp, 'CastRoar')
rentry = at([n for n in re2.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionEntry'][0], 0, 0)
prev = (rentry, 'then')
for i, (stat, var) in enumerate((('MoveSpeed', 'RoarMoveSpeedPercent'), ('AttackSpeed', 'RoarAttackSpeedPercent'))):
    x = (i + 1) * 2 * STEP
    ap = at(re2.add_call_function_node('/Script/Action_RogueLike.ARStatsBlueprintLibrary.ApplyStatModifier'), x, 0)
    spec = re2.create_node_from_name('Utilities|Struct|MakeARStatModifierSpec', u.Vector2D(x - 300, 200), [])
    need(spec, 'MakeARStatModifierSpec')
    at(spec, x - 300, 200)
    lit(spec, 'StatType', stat)
    lit(spec, 'Operation', 'AdditivePercent')
    link(at(re2.add_get_member_variable_node(var), x - 600, 240), var, spec, 'Value')
    link(at(re2.add_get_member_variable_node('RoarBuffDuration'), x - 600, 320), 'RoarBuffDuration', spec, 'Duration')
    link(spec, 'ARStatModifierSpec', ap, 'Spec')
    link(self_node(re2, x - 200, 120), 'self', ap, 'Target')
    link(*prev, ap, 'execute')
    prev = (ap, 'then')
log('CastRoar: ApplyStatModifier(self) MoveSpeed + AttackSpeed, Duration RoarBuffDuration')

# ---------------------------------------------------------------- 8) OnPhase2Start override -> CastRoar
if not G.get_graph_editor_by_name(bp, 'OnPhase2Start'):
    need(B.add_function_override(bp, 'OnPhase2Start'), 'override OnPhase2Start')
pe = ed_of(bp, 'OnPhase2Start')
pentry = at([n for n in pe.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionEntry'][0], 0, 0)
pparent = [n for n in pe.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction']
need(len(pparent) == 1, 'OnPhase2Start parent call')
at(pparent[0], STEP, 0)
if not pin(pentry, 'then', True).list_connected_pins():
    link(pentry, 'then', pparent[0], 'execute')
roar = at(pe.add_call_function_node(WOLF_CLASS + '.CastRoar'), 2 * STEP, 0)
link(pparent[0], 'then', roar, 'execute')
log('OnPhase2Start override: Parent -> CastRoar')

# ---------------------------------------------------------------- 9) unused variables, attack list, defaults
B.compile_blueprint(bp)
ev = G.get_graph_editor(B.find_event_graph(bp))
for name in ('BleedChance', 'RoarSummonPattern', 'RoarSummonRadius', 'RoarBuffRadius', 'SlamLocation', 'SlamRadius', 'SlamDelay'):
    try:
        ev.remove_member_variable(name)
        log('removed variable ' + name)
    except Exception as e:
        log(f'variable {name}: {e}')
B.compile_blueprint(bp)
cdo = u.get_default_object(B.generated_class(bp))
attacks = [a for a in cdo.get_editor_property('Attacks') if str(a.get_editor_property('AttackId')) not in ('Slash', 'Roar')]
cdo.set_editor_property('Attacks', attacks)
cdo.set_editor_property('RoarBuffDuration', -1.0)
cdo.set_editor_property('ComboHitsP1', COMBO_P1)
cdo.set_editor_property('ComboHitsP2', COMBO_P2)
cdo.set_editor_property('ShockwaveCount', SHOCKWAVE_COUNT)
B.compile_blueprint(bp)
errs = errors(bp)
need(not errs, 'errors: ' + str(errs))
need(A.save_loaded_asset(bp, False), 'save BP_Boss_Wolf')
log('attacks now: ' + str([str(a.get_editor_property('AttackId')) for a in cdo.get_editor_property('Attacks')]))
log('saved')
