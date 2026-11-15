"""Unreal Editor Python (editor closed): BP_Boss_Wolf werewolf update 2 (2026-11-14 user request).

Only BP_Boss_Wolf changes (backup first). Numbers are placeholder variables (category Wolf).
  Basic attack: plain combo again (ComboLand override removed -> no claw slash), hits 3/5 by phase kept.
  Dash chain : StopDash override -> Parent, then while DashRemaining > 0 and the attack action is still active:
               DashRemaining-1 -> AimAtTarget -> StartDash(HitAttack). OnAttackRelease Dash sets DashRemaining = DashChainCount-1.
  GroundSlam : circle telegraph, then SlamHits circle hits around the wolf every SlamInterval (Evt_GroundSlam).
  ClawFrenzy : sector telegraph, then FrenzyHits melee hitboxes in place every FrenzyInterval, each with FireSlash (Evt_Frenzy).
New attack ids are routed by Branch(AttackId == ...) chains on the Switch's Default pin before Parent.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, A, KML, KSL, BPS, log, need, link, lit, chain, pin, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Werewolf2]'
P = Path(u.Paths.project_dir()).resolve()
WOLF = BPS + 'Ch1/BP_Boss_Wolf'
bk = P / ('Saved/Werewolf2Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / ('Content' + WOLF[len('/Game'):] + '.uasset'), bk)
log('backup -> ' + str(bk))

base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
ATTACK_T = pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
REAL, INT = bb.T('real'), bb.T('int')
ACTIVE = '/Script/Action_RogueLike.ARActionComponent.IsActionActive'
wolf = bb.load(WOLF)
WOLF_CLASS = bb.cls_path(wolf)

# ---------------------------------------------------------------- 1) plain combo: drop ComboLand override
if G.get_graph_editor_by_name(wolf, 'ComboLand'):
    B.remove_function_graph(wolf, 'ComboLand')
    log('ComboLand override removed (basic attack = plain combo)')

ev = G.get_graph_editor(B.find_event_graph(wolf))
for name, t, d in (('DashChainCount', INT, 3), ('DashRemaining', INT, 0), ('DashAttack', ATTACK_T, ''),
                   ('SlamHits', INT, 3), ('SlamInterval', REAL, 0.5), ('SlamRadius', REAL, 300), ('SlamIndex', INT, 0),
                   ('SlamAttack', ATTACK_T, ''),
                   ('FrenzyHits', INT, 20), ('FrenzyInterval', REAL, 0.2), ('FrenzyLifetime', REAL, 0.1), ('FrenzyIndex', INT, 0),
                   ('FrenzyAttack', ATTACK_T, '')):
    bb.add_var(wolf, ev, name, t, d, 'Wolf')
B.compile_blueprint(wolf)
bb.new_function(wolf, 'CastGroundSlam', (('Attack', ATTACK_T),))
bb.new_function(wolf, 'CastClawFrenzy', (('Attack', ATTACK_T),))
ev = G.get_graph_editor(B.find_event_graph(wolf))
for evn in ('Evt_GroundSlam', 'Evt_Frenzy'):
    if not [x for x in ev.list_all_nodes() if bb.title(x).startswith(evn)]:
        ev.add_custom_event_node(evn)
B.compile_blueprint(wolf)


def evt(name, x, y):
    e = G.get_graph_editor(B.find_event_graph(wolf))
    n = [x2 for x2 in e.list_all_nodes() if bb.title(x2).startswith(name)][0]
    g = GB(e, x, y)
    g._place(n, True)
    return g, n


def repeat(g, after, after_pin, index_var, limit_var, event_node, interval_var):
    inc = g.set(index_var)
    link(after, after_pin, inc, 'execute')
    ai = g.pure(KML + 'Add_IntInt', B=1)
    g.getv(index_var, ai, 'A')
    link(ai, 'ReturnValue', inc, index_var)
    lt = g.pure(KML + 'Less_IntInt')
    g.getv(index_var, lt, 'A')
    g.getv(limit_var, lt, 'B')
    br = g.branch()
    chain(inc, br)
    link(lt, 'ReturnValue', br, 'Condition')
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(br, 'then', tm, 'execute')
    link(event_node, 'OutputDelegate', tm, 'Delegate')
    g.getv(interval_var, tm, 'Time')


def self_loc(g):
    al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    return al


# ---------------------------------------------------------------- 2) dash chain: StopDash override
ed, en, par = bb.override(wolf, 'StopDash')
if [n for n in ed.list_all_nodes() if bb.title(n) == 'StartDash']:
    ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_CallParentFunction')])
    log('StopDash: rebuilding chain')
g = GB(ed, 640, 0)
par.set_node_pos(u.IntPoint(320, 0))
gt = g.pure(KML + 'Greater_IntInt', B=0)
g.getv('DashRemaining', gt, 'A')
act = g.pure(ACTIVE)
g.getv('ActionComp', act, 'self')
g.getv('CurrentAttackHandle', act, 'Handle')
both = g.pure(KML + 'BooleanAND')
link(gt, 'ReturnValue', both, 'A')
link(act, 'ReturnValue', both, 'B')
br = g.branch()
chain(par, br)
link(both, 'ReturnValue', br, 'Condition')
dec = g.set('DashRemaining')
link(br, 'then', dec, 'execute')
sub = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('DashRemaining', sub, 'A')
link(sub, 'ReturnValue', dec, 'DashRemaining')
aim = g.call(BASE + '.AimAtTarget')
chain(dec, aim)
sd = g.call(BASE + '.StartDash')
chain(aim, sd)
g.getv('DashAttack', sd, 'Attack')
log('StopDash override: Parent -> DashRemaining>0 AND IsActionActive -> AimAtTarget -> StartDash(DashAttack)')

# ---------------------------------------------------------------- 3) CastGroundSlam / Evt_GroundSlam
ed = bb.graph(wolf, 'CastGroundSlam')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
s1 = g.set('SlamAttack')
chain(e, s1)
link(e, 'Attack', s1, 'SlamAttack')
s2 = g.set('SlamIndex')
lit(s2, 'SlamIndex', 0)
chain(s1, s2)
chain(s2, g.call(WOLF_CLASS + '.Evt_GroundSlam'))
g, ev_slam = evt('Evt_GroundSlam', 0, 3000)
dc = g.call(BASE + '.DamageCircleAt')
chain(ev_slam, dc)
g.getv('SlamAttack', dc, 'Attack')
link(g.pure(BASE + '.GetFloorLocation', Offset=0.0), 'Location', dc, 'Location')
g.getv('SlamRadius', dc, 'Radius')
repeat(g, dc, 'then', 'SlamIndex', 'SlamHits', ev_slam, 'SlamInterval')

# ---------------------------------------------------------------- 4) CastClawFrenzy / Evt_Frenzy
ed = bb.graph(wolf, 'CastClawFrenzy')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
s1 = g.set('FrenzyAttack')
chain(e, s1)
link(e, 'Attack', s1, 'FrenzyAttack')
s2 = g.set('FrenzyIndex')
lit(s2, 'FrenzyIndex', 0)
chain(s1, s2)
chain(s2, g.call(WOLF_CLASS + '.Evt_Frenzy'))
g, ev_fr = evt('Evt_Frenzy', 0, 3800)
aim = g.call(BASE + '.AimAtTarget')
chain(ev_fr, aim)
hb = g.call(BASE + '.SpawnMeleeHitbox')
chain(aim, hb)
g.getv('FrenzyAttack', hb, 'Attack')
g.getv('FrenzyLifetime', hb, 'Lifetime')
fs = g.call(WOLF_CLASS + '.FireSlash', AngleOffset=0.0)
chain(hb, fs)
g.getv('FrenzyAttack', fs, 'Attack')
repeat(g, fs, 'then', 'FrenzyIndex', 'FrenzyHits', ev_fr, 'FrenzyInterval')


# ---------------------------------------------------------------- 5) route new ids on the Switch Default pin; dash count
def route_default(fn, cases):
    ed = bb.graph(wolf, fn)
    sw = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_SwitchName'][0]
    brk = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_BreakStruct'][0]
    idp = [p for p in bb.output_pins(brk) if p.startswith('AttackId')][0]
    entry = bb.entry_of(ed)
    parent = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction'][0]
    ids = [c[0] for c in cases]
    if any(n.find_input_pin('B').is_valid() and str(n.find_input_pin('B').get_pin_value()) in ids
           for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallFunction'):
        log(fn + ': already routed')
        return ed, sw
    pin(sw, 'Default', True).break_pin_links()
    g = GB(ed, sw.get_node_pos().x + 320, 1200)
    prev = (sw, 'Default')
    for aid, target in cases:
        eq = g.pure(KML + 'EqualEqual_NameName', B=aid)
        link(brk, idp, eq, 'A')
        b = g.branch()
        link(prev[0], prev[1], b, 'execute')
        link(eq, 'ReturnValue', b, 'Condition')
        c = GB(ed, b.get_node_pos().x + 320, b.get_node_pos().y + 300).call(target)
        link(b, 'then', c, 'execute')
        link(entry, 'Attack', c, 'Attack')
        prev = (b, 'else')
    link(prev[0], prev[1], parent, 'execute')
    return ed, sw


route_default('OnAttackWindupStart', (('GroundSlam', BASE + '.ShowCircleTelegraph'), ('ClawFrenzy', BASE + '.ShowSectorTelegraph')))
ed = bb.graph(wolf, 'OnAttackWindupStart')
circ = [n for n in ed.list_all_nodes() if bb.title(n) == 'ShowCircleTelegraph']
if circ and not pin(circ[0], 'Radius').list_connected_pins():
    g = GB(ed, circ[0].get_node_pos().x, circ[0].get_node_pos().y)
    link(self_loc(g), 'ReturnValue', circ[0], 'Location')
    g.getv('SlamRadius', circ[0], 'Radius')
ed, sw = route_default('OnAttackRelease', (('GroundSlam', WOLF_CLASS + '.CastGroundSlam'), ('ClawFrenzy', WOLF_CLASS + '.CastClawFrenzy')))
start = [p.get_owning_node() for p in pin(sw, 'Dash', True).list_connected_pins()]
need(len(start) == 1 and bb.title(start[0]) == 'StartDash', 'Dash case -> StartDash')
if not [n for n in ed.list_all_nodes() if bb.title(n) == 'Set DashRemaining']:
    pin(sw, 'Dash', True).break_pin_links()
    g = GB(ed, start[0].get_node_pos().x - 320, start[0].get_node_pos().y + 200)
    sr = g.set('DashRemaining')
    link(sw, 'Dash', sr, 'execute')
    sub = g.pure(KML + 'Subtract_IntInt', B=1)
    g.getv('DashChainCount', sub, 'A')
    link(sub, 'ReturnValue', sr, 'DashRemaining')
    sa = g.set('DashAttack')
    chain(sr, sa)
    link(bb.entry_of(ed), 'Attack', sa, 'DashAttack')
    chain(sa, start[0])
log('routes added (GroundSlam, ClawFrenzy), Dash sets DashRemaining')

# ---------------------------------------------------------------- 6) attacks
bb.check_pending()
B.compile_blueprint(wolf)
cdo = u.get_default_object(B.generated_class(wolf))
cur = list(cdo.get_editor_property('Attacks'))
kept = [a for a in cur if str(a.get_editor_property('AttackId')) not in ('GroundSlam', 'ClawFrenzy')]
for a in kept:
    if str(a.get_editor_property('AttackId')) == 'Dash':
        a.set_editor_property('RecoverySeconds', 4.0)
new = bb.attacks_from(wolf, [
    dict(AttackId='GroundSlam', MinRange=0.0, MaxRange=300.0, Cooldown=10.0, WindupSeconds=0.8, RecoverySeconds=1.8,
         bAimOnRelease=False, DamageName='Wolf_GroundSlam', AttackPowerCoef=1.0, bShowTelegraph=True, HalfAngle=0.0,
         DamageAttribute='Physical'),
    dict(AttackId='ClawFrenzy', MinRange=0.0, MaxRange=200.0, Cooldown=12.0, WindupSeconds=0.6, RecoverySeconds=4.3,
         bAimOnRelease=False, DamageName='Wolf_ClawFrenzy', AttackPowerCoef=0.5, bShowTelegraph=True, HalfAngle=40.0,
         DamageAttribute='Physical')])
cdo.set_editor_property('Attacks', kept + new)
B.compile_blueprint(wolf)
errs = bb.errors(wolf)
need(not errs, 'wolf errors ' + str(errs))
need(A.save_loaded_asset(wolf, False), 'save wolf')
log('saved, attacks ' + str([(str(a.get_editor_property('AttackId')), a.get_editor_property('RecoverySeconds'))
                             for a in cdo.get_editor_property('Attacks')]))
