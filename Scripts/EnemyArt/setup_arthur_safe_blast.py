"""Unreal Editor Python (editor closed): Arthur new phase-2 skill SafeBlast (2026-11-21, user '2페이즈에 사용하는 거로해서 맵 전체
공격인데 맵에 랜덤 위치에 안전지대를 만들어서 거기 있으면 해당 공격으로 피해 없음 3번정도 반복으로하고 이때 다른 공격은 없게').

BP_Boss_Arthur:
  CastSafeBlast(Attack): SafeAttack = Attack, SafeRound 0, SafeCenter = GetRoomCenter(HomeLocation) -> Evt_SafeRound.
  Evt_SafeRound: SafePoints = SafeZoneCount random room points (centre +- (RoomHalf - SafeEdgeMargin)), green circle telegraph
    (SafeRadius) on each + red box telegraph over the whole room, all SafeWarn long -> Evt_SafeBlast after SafeWarn.
  Evt_SafeBlast (user 11-21 '시전되면 한동안 안전지대 밖에 피해구간 ... 안전지대에 1~2초정도 있어야'): orange damage zone over
    the whole room + green safe circles, both shown (SafeTicks - 1) * SafeTickInterval -> Evt_SafeTick.
  Evt_SafeTick: player inside any safe circle (2D) -> no damage, else DamageCircleAt(SafeAttack, player position, SafeHitRadius);
    SafeTicks checks SafeTickInterval apart (4 x 0.5 s = 0 / 0.5 / 1.0 / 1.5 s) -> SafeRound + 1 -> Evt_SafeRound after SafeGap.
  'No other attack meanwhile': the attack recovery covers every round (RecoverySeconds = SafeRounds * (SafeWarn + (SafeTicks-1) *
    SafeTickInterval) + (SafeRounds - 1) * SafeGap + 0.5, written from the same numbers here; Excel note says to keep it so).
  Phase 2 only: gate first use 9999 s (never in phase 1); OnPhase2Start (end of the chain): LastAttackTimes[SafeBlast] =
    Now + SafeP2Delay - Cooldown  -> usable SafeP2Delay after phase 2 starts.
  OnAttackRelease: Branch(AttackId == SafeBlast) -> CastSafeBlast, in front of the existing dispatch.
  Attack SafeBlast (copy of Feathers): range 0-5000, cooldown 30, windup 1.0, coef 1.5, no telegraph; gate lock 2.
  GroggyCancelEvents + Evt_SafeRound / Evt_SafeBlast.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SafeBlast]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/SafeBlastBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
MAPLIB = '/Script/Engine.BlueprintMapLibrary.'
VEC = bb.types()
REAL, INT, BOOL = bb.T('real'), bb.T('int'), bb.T('bool')
names = [str(v) for v in B.list_member_variable_names(art)]
need('SafeRounds' not in names, 'already built')

ROUNDS, WARN, GAP, COOLDOWN, TICKS, TICK = 3, 2.0, 0.6, 30.0, 4, 0.5
RECOVERY = round(ROUNDS * (WARN + (TICKS - 1) * TICK) + (ROUNDS - 1) * GAP + 0.5, 2)

ev = G.get_graph_editor(B.find_event_graph(art))
attack_t = bb.pin(bb.entry_of(bb.graph(art, 'CastFeathers')), 'Attack', True).get_pin_type()
for n, t, d, e_ in (('SafeRounds', INT, ROUNDS, True), ('SafeZoneCount', INT, 3, True), ('SafeRadius', REAL, 250, True),
                    ('SafeWarn', REAL, WARN, True), ('SafeGap', REAL, GAP, True), ('SafeEdgeMargin', REAL, 300, True),
                    ('SafeHitRadius', REAL, 60, True), ('SafeP2Delay', REAL, 3.0, True),
                    ('SafeTicks', INT, TICKS, True), ('SafeTickInterval', REAL, TICK, True), ('SafeTick', INT, 0, False),
                    ('SafeRound', INT, 0, False), ('SafePoints', B.get_array_type(VEC), '', False), ('SafeCenter', VEC, '', False),
                    ('SafeAttack', attack_t, '', False), ('bSafeInside', BOOL, 'false', False)):
    bb.add_var(art, ev, n, t, d, 'Arthur', editable=e_)
ev.add_custom_event_node('Evt_SafeRound')
ev.add_custom_event_node('Evt_SafeBlast')
ev.add_custom_event_node('Evt_SafeTick')
bb.new_function(art, 'CastSafeBlast', (('Attack', attack_t),))
B.compile_blueprint(art)


def evn(name):
    return [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes()
            if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith(name)][0]


def timer(g, prev, prev_pin, event, time_var):
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(prev, prev_pin, tm, 'execute')
    link(event, 'OutputDelegate', tm, 'Delegate')
    g.getv(time_var, tm, 'Time')
    return tm


def room_box(g, prev, prev_pin, duration, hold, color):
    """whole-room box telegraph: starts at the -X wall, Length 2*RoomHalfX along +X, Width 2*RoomHalfY."""
    st = g.pure(KML + 'Subtract_VectorVector')
    g.getv('SafeCenter', st, 'A')
    hx = g.pure(KML + 'MakeVector', Y=0.0, Z=0.0)
    g.getv('RoomHalfX', hx, 'X')
    link(hx, 'ReturnValue', st, 'B')
    ln = g.pure(KML + 'Multiply_DoubleDouble', B=2.0)
    g.getv('RoomHalfX', ln, 'A')
    wd = g.pure(KML + 'Multiply_DoubleDouble', B=2.0)
    g.getv('RoomHalfY', wd, 'A')
    fc = g.pure(KML + 'MakeVector', X=1.0, Y=0.0, Z=0.0)
    return bb.show_tele(g, prev, prev_pin, ART, 2, location=(st, 'ReturnValue'), length=(ln, 'ReturnValue'),
                        width=(wd, 'ReturnValue'), facing=(fc, 'ReturnValue'), duration=duration, hold=hold, color=color)


# ---------------------------------------------------------------- CastSafeBlast
ed = bb.graph(art, 'CastSafeBlast')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
s1 = g.set('SafeAttack')
chain(e, s1)
link(e, 'Attack', s1, 'SafeAttack')
s2 = g.set('SafeRound')
lit(s2, 'SafeRound', 0)
chain(s1, s2)
gc = g.call(BOSS + '.GetRoomCenter')
chain(s2, gc)
g.getv('HomeLocation', gc, 'Fallback')
sc = g.set('SafeCenter')
chain(gc, sc)
link(gc, 'Center', sc, 'SafeCenter')
chain(sc, g.call(ART + '.Evt_SafeRound'))   # timers are made in the event graph (function graphs cannot link event delegates)

# ---------------------------------------------------------------- Evt_SafeRound
evg = G.get_graph_editor(B.find_event_graph(art))
g = GB(evg, 0, 34000)
er = evn('Evt_SafeRound')
g._place(er, True)
clr = g.call(ARR + 'Array_Clear')
chain(er, clr)
g.getv('SafePoints', clr, 'TargetArray')
lp = g.macro('ForLoop')
link(clr, 'then', lp, 'execute')
lit(lp, 'FirstIndex', 1)
g.getv('SafeZoneCount', lp, 'LastIndex')
cb = g.pure(KML + 'BreakVector')
g.getv('SafeCenter', cb, 'InVec')
mv = g.pure(KML + 'MakeVector')
for ax, half in (('X', 'RoomHalfX'), ('Y', 'RoomHalfY')):
    h = g.pure(KML + 'Subtract_DoubleDouble')
    g.getv(half, h, 'A')
    g.getv('SafeEdgeMargin', h, 'B')
    ng = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
    link(h, 'ReturnValue', ng, 'A')
    r = g.pure(KML + 'RandomFloatInRange')
    link(ng, 'ReturnValue', r, 'Min')
    link(h, 'ReturnValue', r, 'Max')
    s = g.pure(KML + 'Add_DoubleDouble')
    link(cb, ax, s, 'A')
    link(r, 'ReturnValue', s, 'B')
    link(s, 'ReturnValue', mv, ax)
g.getv('HomeFloorZ', mv, 'Z')
ad = g.call(ARR + 'Array_Add')
link(lp, 'LoopBody', ad, 'execute')
g.getv('SafePoints', ad, 'TargetArray')
link(mv, 'ReturnValue', ad, 'NewItem')
# the random node is impure-evaluated per use: read the point back from the array for the telegraph
gp = g.pure(ARR + 'Array_Get')
g.getv('SafePoints', gp, 'TargetArray')
lm1 = g.pure(KML + 'Subtract_IntInt', B=1)
link(lp, 'Index', lm1, 'A')
link(lm1, 'ReturnValue', gp, 'Index')
bb.show_tele(g, ad, 'then', ART, 0, location=(gp, bb.output_pins(gp)[0]), radius='SafeRadius', duration='SafeWarn', hold=0.12,
             color='green')
box = room_box(g, lp, 'Completed', 'SafeWarn', 0.12, 'red')
timer(g, box, 'then', evn('Evt_SafeBlast'), 'SafeWarn')

# ---------------------------------------------------------------- Evt_SafeBlast
g = GB(evg, 0, 36000)
eb = evn('Evt_SafeBlast')
g._place(eb, True)
st0 = g.set('SafeTick')
lit(st0, 'SafeTick', 0)
chain(eb, st0)
hold = g.pure(KML + 'Multiply_DoubleDouble')      # damage zone stays (SafeTicks - 1) * SafeTickInterval
tk1 = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('SafeTicks', tk1, 'A')
tkd = g.pure(KML + 'Conv_IntToDouble')
link(tk1, 'ReturnValue', tkd, 'InInt')
link(tkd, 'ReturnValue', hold, 'A')
g.getv('SafeTickInterval', hold, 'B')
zone = room_box(g, st0, 'then', 0.05, (hold, 'ReturnValue'), 'orange')
fe0 = g.macro('ForEachLoop')
chain(zone, fe0, 'then', 'Exec')
g.getv('SafePoints', fe0, 'Array')
bb.show_tele(g, fe0, 'LoopBody', ART, 0, location=(fe0, 'Array Element'), radius='SafeRadius', duration=0.05,
             hold=(hold, 'ReturnValue'), color='green')
chain(fe0, g.call(ART + '.Evt_SafeTick'), 'Completed')

# ---------------------------------------------------------------- Evt_SafeTick: one damage check outside the safe zones
g = GB(evg, 0, 37000)
etk = evn('Evt_SafeTick')
g._place(etk, True)
f0 = g.set('bSafeInside')
lit(f0, 'bSafeInside', False)
chain(etk, f0)
fe = g.macro('ForEachLoop')
chain(f0, fe, 'then', 'Exec')
g.getv('SafePoints', fe, 'Array')
iv = g.macro('IsValid')
link(fe, 'LoopBody', iv, 'exec')
g.getv('TargetActor', iv, 'InputObject')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
d2 = g.pure(KML + 'Vector_Distance2D')
link(tl, 'ReturnValue', d2, 'V1')
link(fe, 'Array Element', d2, 'V2')
le = g.pure(KML + 'LessEqual_DoubleDouble')
link(d2, 'ReturnValue', le, 'A')
g.getv('SafeRadius', le, 'B')
b1 = g.branch()
link(iv, 'Is Valid', b1, 'execute')
link(le, 'ReturnValue', b1, 'Condition')
f1 = g.set('bSafeInside')
lit(f1, 'bSafeInside', True)
link(b1, 'then', f1, 'execute')
iv2 = g.macro('IsValid')
link(fe, 'Completed', iv2, 'exec')
g.getv('TargetActor', iv2, 'InputObject')
b2 = g.branch()
link(iv2, 'Is Valid', b2, 'execute')
g.getv('bSafeInside', b2, 'Condition')
dc = g.call(BASE + '.DamageCircleAt')
link(b2, 'else', dc, 'execute')
g.getv('SafeAttack', dc, 'Attack')
tl2 = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl2, 'self')
link(tl2, 'ReturnValue', dc, 'Location')
g.getv('SafeHitRadius', dc, 'Radius')
ti = g.set('SafeTick')
for src, pn in ((dc, 'then'), (b2, 'then'), (iv2, 'Is Not Valid')):
    link(src, pn, ti, 'execute')
tai = g.pure(KML + 'Add_IntInt', B=1)
g.getv('SafeTick', tai, 'A')
link(tai, 'ReturnValue', ti, 'SafeTick')
tlt = g.pure(KML + 'Less_IntInt')
g.getv('SafeTick', tlt, 'A')
g.getv('SafeTicks', tlt, 'B')
tmore = g.branch()
chain(ti, tmore)
link(tlt, 'ReturnValue', tmore, 'Condition')
timer(g, tmore, 'then', etk, 'SafeTickInterval')
inc = g.set('SafeRound')
link(tmore, 'else', inc, 'execute')
ai = g.pure(KML + 'Add_IntInt', B=1)
g.getv('SafeRound', ai, 'A')
link(ai, 'ReturnValue', inc, 'SafeRound')
lt = g.pure(KML + 'Less_IntInt')
g.getv('SafeRound', lt, 'A')
g.getv('SafeRounds', lt, 'B')
more = g.branch()
chain(inc, more)
link(lt, 'ReturnValue', more, 'Condition')
timer(g, more, 'then', er, 'SafeGap')

# ---------------------------------------------------------------- OnAttackRelease dispatch
ed = bb.graph(art, 'OnAttackRelease')
en = bb.entry_of(ed)
old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(en, 'then', True).list_connected_pins()]
bb.pin(en, 'then', True).break_pin_links()
p = en.get_node_pos()
g = GB(ed, p.x + 200, p.y - 900)
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(en, 'Attack', brk, bb.input_pins(brk)[0])
aidp = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
eq = g.pure(KML + 'EqualEqual_NameName', B='SafeBlast')
link(brk, aidp, eq, 'A')
br = g.branch()
link(en, 'then', br, 'execute')
link(eq, 'ReturnValue', br, 'Condition')
cv = g.call(ART + '.CastSafeBlast')
link(br, 'then', cv, 'execute')
link(en, 'Attack', cv, 'Attack')
for tn, tp in old:
    link(br, 'else', tn, tp)

# ---------------------------------------------------------------- OnPhase2Start: usable SafeP2Delay after phase 2 starts
ed, entry, parent = bb.override(art, 'OnPhase2Start')
tail = parent
while True:
    t = tail.find_output_pin('then')
    nxt = t.list_connected_pins() if t.is_valid() else []
    if not nxt:
        break
    tail = nxt[0].get_owning_node()
p = tail.get_node_pos()
g = GB(ed, p.x + 360, p.y)
fe = g.macro('ForEachLoop')
chain(tail, fe, 'then', 'Exec')
g.getv('Attacks', fe, 'Array')
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(fe, 'Array Element', brk, bb.input_pins(brk)[0])
outs = bb.output_pins(brk)
eq = g.pure(KML + 'EqualEqual_NameName', B='SafeBlast')
link(brk, [x for x in outs if x.startswith('AttackId')][0], eq, 'A')
b = g.branch()
link(fe, 'LoopBody', b, 'execute')
link(eq, 'ReturnValue', b, 'Condition')
now = g.pure(KSL + 'GetGameTimeInSeconds')
ra = g.pure(KML + 'Add_DoubleDouble')
link(now, 'ReturnValue', ra, 'A')
g.getv('SafeP2Delay', ra, 'B')
rs = g.pure(KML + 'Subtract_DoubleDouble')
link(ra, 'ReturnValue', rs, 'A')
link(brk, [x for x in outs if x.startswith('Cooldown')][0], rs, 'B')
ma = g.call(MAPLIB + 'Map_Add')
link(b, 'then', ma, 'execute')
g.getv('LastAttackTimes', ma, 'TargetMap')
lit(ma, 'Key', 'SafeBlast')
link(rs, 'ReturnValue', ma, 'Value')

bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))

# ---------------------------------------------------------------- attack data + gates + cancel list
cdo = u.get_default_object(B.generated_class(art))
atks = list(cdo.get_editor_property('Attacks'))
need(not [a for a in atks if str(a.get_editor_property('AttackId')) == 'SafeBlast'], 'attack exists')
feat = [a for a in atks if str(a.get_editor_property('AttackId')) == 'Feathers']
need(len(feat) == 1, 'Feathers attack as template')
new = cdo.get_editor_property('Attacks')[0]
need(new.import_text(bb.make_attack(feat[0].export_text(), AttackId='SafeBlast', MinRange=0.0, MaxRange=5000.0, Cooldown=COOLDOWN,
                                    WindupSeconds=1.0, RecoverySeconds=RECOVERY, AttackPowerCoef=0.5, HalfAngle=0.0,
                                    bShowTelegraph=False)), 'import attack')
atks.append(new)
atks.sort(key=lambda a: -float(a.get_editor_property('Cooldown')))
cdo.set_editor_property('Attacks', atks)
for k, v in (('SkillIds', u.Name('SafeBlast')), ('SkillFirstDelays', 9999.0), ('SkillLocks', 2.0)):
    arr = list(cdo.get_editor_property(k))
    arr.append(v)
    cdo.set_editor_property(k, arr)
gce = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in gce + ['Evt_SafeRound', 'Evt_SafeBlast', 'Evt_SafeTick']])
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f"[SafeBlast] done recovery={RECOVERY} attacks={[str(a.get_editor_property('AttackId')) for a in cdo.get_editor_property('Attacks')]} "
              f"backup {bk}")
