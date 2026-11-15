"""Unreal Editor Python (editor closed): create BP_Boss_DungeonCore + BP_CoreLaser + BP_CoreSplitOrb (2026-11-14 rules).

New assets only (Blueprints/Ch3). No C++ / BP_EnemyBase / BP_BossBase / AI loop changes. Numbers are placeholder
Instance Editable variables (category Core / CoreLaser / CoreOrb).

BP_Boss_DungeonCore (parent BP_BossBase): invulnerable from BeginPlay (OverallDamageReduction + bGuaranteeInvulnerability),
  does not move (BaseStats MoveSpeed 0), no phase (never takes damage).
  Waves: WaveCount waves of WaveSize enemies spawned directly (works in a test level and in a dungeon room),
    alternating floor-3 classes and boosted floor-1/2 classes (AttackPower / MaxHealth +WaveBoostPercent),
    SpawnDefaultController, RegisterSummon. Evt_CheckWave timer: no living wave enemy -> next wave after WaveInterval.
    After the last wave: remove invulnerability, lethal self damage (destroy if still alive) = energy depleted.
  Attacks: Concentric (rings), Spiral (two arms), Radial (one volley), Lasers (LaserCount rotating, random direction),
    LineLasers (map-crossing lines at random spots), DropLasers (circles from above at random spots),
    SplitOrb (orb toward the player, splits into 4 projectiles up/down/left/right where it ends).
BP_CoreLaser (Actor): warn (no damage) -> active (rotating, damage every DamageInterval inside Width) -> destroy.
  Visual = BP_EnemyTelegraphLine turned with FaceTo every tick.
BP_CoreSplitOrb (parent BP_EnemyProjectile): on Destroyed spawns 4 BP_EnemyProjectile.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, A, KML, KSL, ARR, GPS, STATS, COMBAT, TRACK, BPS, log, need, link, lit, chain, pin, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Core]'
CORE_PATH, LASER_PATH, ORB_PATH = BPS + 'Ch3/BP_Boss_DungeonCore', BPS + 'Ch3/BP_CoreLaser', BPS + 'Ch3/BP_CoreSplitOrb'

VEC = bb.types()
REAL, INT, BOOL, NAME = bb.T('real'), bb.T('int'), bb.T('bool'), bb.T('name')
ACTOR = B.get_object_reference_type(u.Actor)
base_bp, boss_bp, wolf_bp = bb.load(BPS + 'Base/BP_EnemyBase'), bb.load(BPS + 'Base/BP_BossBase'), bb.load(BPS + 'Ch1/BP_Boss_Wolf')
proj_bp, line_bp = bb.load(BPS + 'Base/BP_EnemyProjectile'), bb.load(BPS + 'Base/BP_EnemyTelegraphLine')
BASE, BOSS = bb.cls_path(base_bp), bb.cls_path(boss_bp)
ATTACK_T = pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
probe = G.get_graph_editor(B.find_event_graph(wolf_bp)).add_call_function_node(STATS + 'RemoveStatModifier')
HANDLE_T = pin(probe, 'Handle').get_pin_type()
TIMER_T = bb.struct_t(u.TimerHandle.static_struct())
CHAR_T = B.get_object_reference_type(u.load_class(None, '/Script/Action_RogueLike.ARBaseCharacter'))
ENEMY_CLASS_T = B.get_class_reference_type(B.generated_class(base_bp))
PROJ_CLASS_T = B.get_class_reference_type(B.generated_class(proj_bp))
tele_bp = bb.load(BPS + 'Base/BP_BossTelegraph')
LINE_T = B.get_object_reference_type(B.generated_class(tele_bp))
TEMP_FB = u.load_asset('/Game/Game/Objects/Characters/Enemies/Data/FB_Enemy_Temp')
GETHC = '/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent'
ISDEAD = '/Script/Action_RogueLike.ARHealthComponent.IsDead'


def make_request(gb, **lits):
    n = gb.node('Utilities|Struct|MakeARCombatDamageRequest', False)
    for k, v in lits.items():
        lit(n, k, v)
    return n


def self_loc(gb):
    al = gb.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(gb.self_(), 'self', al, 'self')
    return al


# ================================================================ BP_CoreLaser
laser = bb.recreate(LASER_PATH, u.Actor)
lev = bb.remove_default_events(laser)
for name, t, d, exp in (('Core', ACTOR, '', True), ('AttackCoef', REAL, 1.0, True), ('DamageName', NAME, 'Core_Laser', True),
                        ('Origin', VEC, '', True), ('StartDirection', VEC, '1,0,0', True), ('Length', REAL, 1600, True),
                        ('Width', REAL, 80, True), ('WarnTime', REAL, 1.0, True), ('ActiveTime', REAL, 4.0, True),
                        ('RotateSpeed', REAL, 40, True), ('DamageInterval', REAL, 0.3, False),
                        ('Elapsed', REAL, 0, False), ('Angle', REAL, 0, False), ('NextDamageTime', REAL, 0, False),
                        ('Player', ACTOR, '', False), ('Line', LINE_T, '', False), ('Dir', VEC, '', False)):
    bb.add_var(laser, lev, name, t, d, 'CoreLaser', editable=True, expose=exp)
B.compile_blueprint(laser)
lev = G.get_graph_editor(B.find_event_graph(laser))

g = GB(lev, 0, 0)
bp_ev = B.add_event_override(laser, 'ReceiveBeginPlay', u.IntPoint(0, 0))
g._place(bp_ev, True)
sp = g.set('Player')
chain(bp_ev, sp)
link(g.pure(GPS + 'GetPlayerCharacter', PlayerIndex=0), 'ReturnValue', sp, 'Player')
sd = g.set('Dir')
chain(sp, sd)
g.getv('StartDirection', sd, 'Dir')
ls = g.spawn(B.generated_class(tele_bp))
chain(sd, ls)
mt = g.pure(KML + 'MakeTransform')
g.getv('Origin', mt, 'Location')
link(mt, 'ReturnValue', ls, 'SpawnTransform')
lit(ls, 'CollisionHandlingOverride', 'AlwaysSpawn')
lit(ls, 'Shape', 2)
lit(ls, 'HalfAngle', 0.0)
lit(ls, 'TeleColor', bb.TELE_COLORS['purple'])
g.getv('Length', ls, 'Length')
g.getv('Width', ls, 'Width')
g.getv('Width', ls, 'Radius')
g.getv('WarnTime', ls, 'Duration')
g.getv('ActiveTime', ls, 'Hold')
g.getv('StartDirection', ls, 'Facing')
sl = g.set('Line')
chain(ls, sl)
link(ls, 'ReturnValue', sl, 'Line')
tr = g.call(TRACK)
chain(sl, tr)
g.getv('Core', tr, 'Source')
link(ls, 'ReturnValue', tr, 'Effect')

g.row(0, 900)
tk = B.add_event_override(laser, 'ReceiveTick', u.IntPoint(0, 900))
g._place(tk, True)
se = g.set('Elapsed')
chain(tk, se)
ae = g.pure(KML + 'Add_DoubleDouble')
g.getv('Elapsed', ae, 'A')
link(tk, 'DeltaSeconds', ae, 'B')
link(ae, 'ReturnValue', se, 'Elapsed')
tot2 = g.pure(KML + 'Add_DoubleDouble')
g.getv('WarnTime', tot2, 'A')
g.getv('ActiveTime', tot2, 'B')
ge = g.pure(KML + 'GreaterEqual_DoubleDouble')
g.getv('Elapsed', ge, 'A')
link(tot2, 'ReturnValue', ge, 'B')
endb = g.branch()
chain(se, endb)
link(ge, 'ReturnValue', endb, 'Condition')
# end: destroy line + self
lv = g.macro('IsValid')
link(endb, 'then', lv, 'exec')
g.getv('Line', lv, 'InputObject')
ld = g.call('/Script/Engine.Actor.K2_DestroyActor')
link(lv, 'Is Valid', ld, 'execute')
g.getv('Line', ld, 'self')
me = g.call('/Script/Engine.Actor.K2_DestroyActor')
chain(ld, me)
link(lv, 'Is Not Valid', me, 'execute')
link(g.self_(), 'self', me, 'self')
# active?
g.row(320, 1500)
gw = g.pure(KML + 'GreaterEqual_DoubleDouble')
g.getv('Elapsed', gw, 'A')
g.getv('WarnTime', gw, 'B')
actb = g.branch()
link(endb, 'else', actb, 'execute')
link(gw, 'ReturnValue', actb, 'Condition')
sa = g.set('Angle')
link(actb, 'then', sa, 'execute')
mul = g.pure(KML + 'Multiply_DoubleDouble')
g.getv('RotateSpeed', mul, 'A')
link(tk, 'DeltaSeconds', mul, 'B')
aa = g.pure(KML + 'Add_DoubleDouble')
g.getv('Angle', aa, 'A')
link(mul, 'ReturnValue', aa, 'B')
link(aa, 'ReturnValue', sa, 'Angle')
sdir = g.set('Dir')
chain(sa, sdir)
rot = g.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
g.getv('StartDirection', rot, 'InVect')
g.getv('Angle', rot, 'AngleDeg')
link(rot, 'ReturnValue', sdir, 'Dir')
lv2 = g.macro('IsValid')
chain(sdir, lv2, 'then', 'exec')
g.getv('Line', lv2, 'InputObject')
ft = g.call(bb.cls_path(tele_bp) + '.FaceTo')
link(lv2, 'Is Valid', ft, 'execute')
g.getv('Line', ft, 'self')
g.getv('Dir', ft, 'Dir')
# damage check
pv = g.macro('IsValid')
link(ft, 'then', pv, 'exec')
link(lv2, 'Is Not Valid', pv, 'exec')
g.getv('Player', pv, 'InputObject')
now = g.pure(GPS + 'GetTimeSeconds')
ready = g.pure(KML + 'GreaterEqual_DoubleDouble')
link(now, 'ReturnValue', ready, 'A')
g.getv('NextDamageTime', ready, 'B')
plc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('Player', plc, 'self')
pbv = g.pure(KML + 'BreakVector')
link(plc, 'ReturnValue', pbv, 'InVec')
obv = g.pure(KML + 'BreakVector')
g.getv('Origin', obv, 'InVec')
flat = g.pure(KML + 'MakeVector')
link(pbv, 'X', flat, 'X')
link(pbv, 'Y', flat, 'Y')
link(obv, 'Z', flat, 'Z')
seg_end = g.pure(KML + 'Add_VectorVector')
g.getv('Origin', seg_end, 'A')
dl = g.pure(KML + 'Multiply_VectorFloat')
g.getv('Dir', dl, 'A')
g.getv('Length', dl, 'B')
link(dl, 'ReturnValue', seg_end, 'B')
dist = g.pure(KML + 'GetPointDistanceToSegment')
link(flat, 'ReturnValue', dist, 'Point')
g.getv('Origin', dist, 'SegmentStart')
link(seg_end, 'ReturnValue', dist, 'SegmentEnd')
half = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
g.getv('Width', half, 'A')
inside = g.pure(KML + 'LessEqual_DoubleDouble')
link(dist, 'ReturnValue', inside, 'A')
link(half, 'ReturnValue', inside, 'B')
both = g.pure(KML + 'BooleanAND')
link(ready, 'ReturnValue', both, 'A')
link(inside, 'ReturnValue', both, 'B')
hb = g.branch()
link(pv, 'Is Valid', hb, 'execute')
link(both, 'ReturnValue', hb, 'Condition')
dmg = g.call(COMBAT + 'ApplyCombatDamage')
link(hb, 'then', dmg, 'execute')
req = make_request(g, Attribute='Magic')
g.getv('Core', req, 'Attacker')
g.getv('Player', req, 'Target')
g.getv('AttackCoef', req, 'AttackPowerCoefficient')
g.getv('DamageName', req, 'DamageName')
link(req, 'ARCombatDamageRequest', dmg, 'Request')
snd = g.set('NextDamageTime')
chain(dmg, snd)
nd = g.pure(KML + 'Add_DoubleDouble')
link(g.pure(GPS + 'GetTimeSeconds'), 'ReturnValue', nd, 'A')
g.getv('DamageInterval', nd, 'B')
link(nd, 'ReturnValue', snd, 'NextDamageTime')
bb.check_pending()
B.compile_blueprint(laser)
need(not bb.errors(laser), 'laser errors ' + str(bb.errors(laser)))
need(A.save_loaded_asset(laser, False), 'save laser')
log('BP_CoreLaser saved')

# ================================================================ BP_CoreSplitOrb
orb = bb.recreate(ORB_PATH, B.generated_class(proj_bp))
oev = bb.remove_default_events(orb)
for name, d in (('SplitSpeed', 450), ('SplitDistance', 900)):
    bb.add_var(orb, oev, name, REAL, d, 'CoreOrb')
B.compile_blueprint(orb)
oev = G.get_graph_editor(B.find_event_graph(orb))
g = GB(oev, 0, 0)
de = B.add_event_override(orb, 'ReceiveDestroyed', u.IntPoint(0, 0))
need(de, 'orb Destroyed')
g._place(de, True)
prev = (de, 'then')
parents = [n for n in oev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction' and 'Destroyed' in bb.title(n)]
if parents:
    prev = (parents[0], 'then')
for dvec in ('1,0,0', '-1,0,0', '0,1,0', '0,-1,0'):
    s = g.spawn(B.generated_class(proj_bp))
    link(prev[0], prev[1], s, 'execute')
    m = g.pure(KML + 'MakeTransform')
    link(self_loc(g), 'ReturnValue', m, 'Location')
    link(m, 'ReturnValue', s, 'SpawnTransform')
    lit(s, 'CollisionHandlingOverride', 'AlwaysSpawn')
    g.getv('Attack', s, 'Attack')
    g.getv('Source', s, 'Source')
    lit(s, 'Facing', dvec)
    g.getv('SplitSpeed', s, 'speed')
    g.getv('SplitDistance', s, 'MaxDistance')
    lit(s, 'BurnCoef', 0.0)
    t = g.call(TRACK)
    chain(s, t)
    g.getv('Source', t, 'Source')
    link(s, 'ReturnValue', t, 'Effect')
    prev = (t, 'then')
bb.check_pending()
B.compile_blueprint(orb)
need(not bb.errors(orb), 'orb errors ' + str(bb.errors(orb)))
need(A.save_loaded_asset(orb, False), 'save orb')
log('BP_CoreSplitOrb saved')

# ================================================================ BP_Boss_DungeonCore
core = bb.recreate(CORE_PATH, B.generated_class(boss_bp))
cev = G.get_graph_editor(B.find_event_graph(core))
VARS = [
    ('ArenaRadius', REAL, 900), ('ArenaMinRadius', REAL, 250), ('bHomeSet', BOOL, 'false'), ('HomeLocation', VEC, ''),
    ('HomeFloorZ', REAL, 0), ('CoreAttack', ATTACK_T, ''), ('InvulHandle', HANDLE_T, ''),
    ('BulletSpeed', REAL, 450), ('BulletMaxDistance', REAL, 1800), ('BulletHeight', REAL, 36), ('BulletTelegraphRadius', REAL, 320),
    ('ConcCount', INT, 20), ('ConcRings', INT, 3), ('ConcInterval', REAL, 0.5), ('ConcStagger', REAL, 9), ('ConcIndex', INT, 0),
    ('SpiralShots', INT, 36), ('SpiralStep', REAL, 15), ('SpiralInterval', REAL, 0.08), ('SpiralShot', INT, 0),
    ('RadialCount', INT, 16), ('RadialOffset', REAL, 0),
    ('LaserCount', INT, 3), ('LaserLength', REAL, 1600), ('LaserWidth', REAL, 80), ('LaserWarn', REAL, 1.0),
    ('LaserActive', REAL, 4.0), ('LaserRotateSpeed', REAL, 40), ('LaserCoef', REAL, 0.5),
    ('LineLaserCount', INT, 4), ('LineLaserLength', REAL, 3000), ('LineLaserWidth', REAL, 90), ('LineLaserWarn', REAL, 1.0),
    ('LineLaserActive', REAL, 0.4),
    ('DropCount', INT, 5), ('DropRadius', REAL, 160), ('DropPoints', B.get_array_type(VEC), ''),
    ('OrbSpeed', REAL, 500), ('OrbClass', PROJ_CLASS_T, ''), ('OrbTelegraphLength', REAL, 900),
    ('WaveCount', INT, 3), ('WaveSize', INT, 4), ('WaveIndex', INT, 0), ('WaveInterval', REAL, 2.0),
    ('WaveStartDelay', REAL, 2.0), ('WaveCheckInterval', REAL, 0.5), ('WaveBoostPercent', REAL, 50),
    ('WaveNativeClasses', B.get_array_type(ENEMY_CLASS_T), ''), ('WaveBoostedClasses', B.get_array_type(ENEMY_CLASS_T), ''),
    ('PendingClass', ENEMY_CLASS_T, ''), ('WaveAlive', B.get_array_type(CHAR_T), ''), ('AliveCount', INT, 0),
    ('bWaveActive', BOOL, 'false'), ('bDepleted', BOOL, 'false'), ('WaveTimer', TIMER_T, ''),
]
for name, t, d in VARS:
    bb.add_var(core, cev, name, t, d, 'Core')
B.compile_blueprint(core)
CORE = bb.cls_path(core)
bb.build_random_arena_point(core, BASE)
bb.build_show_tele(core, BASE)
ATK = (('Attack', ATTACK_T),)
for fname, ins in (('PrepBullets', ATK), ('CastConcentric', ATK), ('CastSpiral', ATK), ('CastRadial', ATK),
                   ('SpawnLaser', (('LaserOrigin', VEC), ('LaserDir', VEC), ('LaserLen', REAL), ('LaserW', REAL),
                                   ('Warn', REAL), ('Active', REAL), ('Speed', REAL))),
                   ('CastLasers', ATK), ('CastLineLasers', ATK), ('PrepDrop', ATK), ('CastDrop', ATK),
                   ('PrepOrb', ATK), ('CastOrb', ATK), ('SpawnWaveEnemy', (('bBoosted', BOOL),))):
    bb.new_function(core, fname, ins)
cev = G.get_graph_editor(B.find_event_graph(core))
for evn in ('Evt_ConcRing', 'Evt_SpiralShot', 'Evt_NextWave', 'Evt_CheckWave', 'Evt_CoreDepleted'):
    cev.add_custom_event_node(evn)
B.compile_blueprint(core)


def body(name):
    ed = bb.graph(core, name)
    g = GB(ed, 0, 0)
    return ed, g, g._place(bb.entry_of(ed), True)


def evt(name, y):
    ev = G.get_graph_editor(B.find_event_graph(core))
    n = [x for x in ev.list_all_nodes() if bb.title(x).startswith(name)][0]
    g = GB(ev, 0, y)
    g._place(n, True)
    return g, n


def fire_at(g, prev, prev_pin, angle_node, angle_pin='ReturnValue', attack_var='CoreAttack'):
    fa = g.call(BASE + '.FireAtAngle')
    link(prev, prev_pin, fa, 'execute')
    g.getv(attack_var, fa, 'Attack')
    g.getv('BulletSpeed', fa, 'Speed')
    g.getv('BulletMaxDistance', fa, 'MaxDistance')
    g.getv('BulletHeight', fa, 'Height')
    link(angle_node, angle_pin, fa, 'AngleOffset')
    return fa


# PrepBullets: ring around the core (bullets burst outward), fills over the real windup time
ed, g, e = body('PrepBullets')
bb.show_tele(g, e, 'then', CORE, 1, location=(self_loc(g), 'ReturnValue'), radius='BulletTelegraphRadius',
             inner=100.0, duration=(bb.windup_time(g, e, 'Attack', BASE), 'Result'), color='purple')

# CastConcentric -> Evt_ConcRing
ed, g, e = body('CastConcentric')
s1 = g.set('CoreAttack')
chain(e, s1)
link(e, 'Attack', s1, 'CoreAttack')
s2 = g.set('ConcIndex')
lit(s2, 'ConcIndex', 0)
chain(s1, s2)
chain(s2, g.call(CORE + '.Evt_ConcRing'))
g, ev = evt('Evt_ConcRing', 0)
lp = bb.counted_loop(g, 'ConcCount', ev)
stag = g.pure(KML + 'Multiply_DoubleDouble')
ci = g.pure(KML + 'Conv_IntToDouble')
g.getv('ConcIndex', ci, 'InInt')
link(ci, 'ReturnValue', stag, 'A')
g.getv('ConcStagger', stag, 'B')
ang = bb.evenly(g, lp, 'Index', 'ConcCount', stag)
fire_at(g, lp, 'LoopBody', ang)
g.row(320, 500)
inc = g.set('ConcIndex')
link(lp, 'Completed', inc, 'execute')
ai = g.pure(KML + 'Add_IntInt', B=1)
g.getv('ConcIndex', ai, 'A')
link(ai, 'ReturnValue', inc, 'ConcIndex')
lt = g.pure(KML + 'Less_IntInt')
g.getv('ConcIndex', lt, 'A')
g.getv('ConcRings', lt, 'B')
br = g.branch()
chain(inc, br)
link(lt, 'ReturnValue', br, 'Condition')
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(br, 'then', tm, 'execute')
link(ev, 'OutputDelegate', tm, 'Delegate')
g.getv('ConcInterval', tm, 'Time')

# CastSpiral -> Evt_SpiralShot (two arms)
ed, g, e = body('CastSpiral')
s1 = g.set('CoreAttack')
chain(e, s1)
link(e, 'Attack', s1, 'CoreAttack')
s2 = g.set('SpiralShot')
lit(s2, 'SpiralShot', 0)
chain(s1, s2)
chain(s2, g.call(CORE + '.Evt_SpiralShot'))
g, ev = evt('Evt_SpiralShot', 1200)
si = g.pure(KML + 'Conv_IntToDouble')
g.getv('SpiralShot', si, 'InInt')
a1 = g.pure(KML + 'Multiply_DoubleDouble')
link(si, 'ReturnValue', a1, 'A')
g.getv('SpiralStep', a1, 'B')
f1 = fire_at(g, ev, 'then', a1)
a2 = g.pure(KML + 'Add_DoubleDouble', B=180.0)
link(a1, 'ReturnValue', a2, 'A')
f2 = fire_at(g, f1, 'then', a2)
inc = g.set('SpiralShot')
chain(f2, inc)
ai = g.pure(KML + 'Add_IntInt', B=1)
g.getv('SpiralShot', ai, 'A')
link(ai, 'ReturnValue', inc, 'SpiralShot')
lt = g.pure(KML + 'Less_IntInt')
g.getv('SpiralShot', lt, 'A')
g.getv('SpiralShots', lt, 'B')
br = g.branch()
chain(inc, br)
link(lt, 'ReturnValue', br, 'Condition')
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(br, 'then', tm, 'execute')
link(ev, 'OutputDelegate', tm, 'Delegate')
g.getv('SpiralInterval', tm, 'Time')

# CastRadial
ed, g, e = body('CastRadial')
s1 = g.set('CoreAttack')
chain(e, s1)
link(e, 'Attack', s1, 'CoreAttack')
so = g.set('RadialOffset')
chain(s1, so)
link(g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=360.0), 'ReturnValue', so, 'RadialOffset')
lp = bb.counted_loop(g, 'RadialCount', so)
ang = bb.evenly(g, lp, 'Index', 'RadialCount', g.get('RadialOffset'), 'RadialOffset')
fire_at(g, lp, 'LoopBody', ang)

# SpawnLaser(origin, dir, len, w, warn, active, speed)
ed, g, e = body('SpawnLaser')
s = g.spawn(B.generated_class(laser))
chain(e, s)
mt = g.pure(KML + 'MakeTransform')
link(e, 'LaserOrigin', mt, 'Location')
link(mt, 'ReturnValue', s, 'SpawnTransform')
lit(s, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', s, 'Core')
g.getv('LaserCoef', s, 'AttackCoef')
lit(s, 'DamageName', 'Core_Laser')
for src, dst in (('LaserOrigin', 'Origin'), ('LaserDir', 'StartDirection'), ('LaserLen', 'Length'), ('LaserW', 'Width'),
                 ('Warn', 'WarnTime'), ('Active', 'ActiveTime'), ('Speed', 'RotateSpeed')):
    link(e, src, s, dst)
t = g.call(TRACK)
chain(s, t)
link(g.self_(), 'self', t, 'Source')
link(s, 'ReturnValue', t, 'Effect')

# CastLasers: LaserCount rotating lasers from the core, one random rotation direction per cast
ed, g, e = body('CastLasers')
spd = g.pure(KML + 'SelectFloat')
g.getv('LaserRotateSpeed', spd, 'A')
neg = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
g.getv('LaserRotateSpeed', neg, 'A')
link(neg, 'ReturnValue', spd, 'B')
link(g.pure(KML + 'RandomBool'), 'ReturnValue', spd, 'bPickA')
lp = bb.counted_loop(g, 'LaserCount', e)
dirn = g.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
g.getv('AttackDirection', dirn, 'InVect')
link(bb.evenly(g, lp, 'Index', 'LaserCount'), 'ReturnValue', dirn, 'AngleDeg')
sl = g.call(CORE + '.SpawnLaser')
link(lp, 'LoopBody', sl, 'execute')
link(g.pure(BASE + '.GetFloorLocation', Offset=26.0), 'Location', sl, 'LaserOrigin')
link(dirn, 'ReturnValue', sl, 'LaserDir')
for v, p in (('LaserLength', 'LaserLen'), ('LaserWidth', 'LaserW'), ('LaserWarn', 'Warn'), ('LaserActive', 'Active')):
    g.getv(v, sl, p)
link(spd, 'ReturnValue', sl, 'Speed')

# CastLineLasers: lines crossing the arena at random spots (no rotation)
ed, g, e = body('CastLineLasers')
lp = bb.counted_loop(g, 'LineLaserCount', e)
rp = g.call(CORE + '.RandomArenaPoint')
link(lp, 'LoopBody', rp, 'execute')
dirn = g.pure(KML + 'RotateAngleAxis', InVect='1,0,0', Axis='0,0,1')
link(g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=180.0), 'ReturnValue', dirn, 'AngleDeg')
back = g.pure(KML + 'Multiply_VectorFloat')
link(dirn, 'ReturnValue', back, 'A')
hl = g.pure(KML + 'Multiply_DoubleDouble', B=-0.5)
g.getv('LineLaserLength', hl, 'A')
link(hl, 'ReturnValue', back, 'B')
org = g.pure(KML + 'Add_VectorVector')
link(rp, 'Point', org, 'A')
link(back, 'ReturnValue', org, 'B')
sl = g.call(CORE + '.SpawnLaser', Speed=0.0)
chain(rp, sl)
link(org, 'ReturnValue', sl, 'LaserOrigin')
link(dirn, 'ReturnValue', sl, 'LaserDir')
for v, p in (('LineLaserLength', 'LaserLen'), ('LineLaserWidth', 'LaserW'), ('LineLaserWarn', 'Warn'), ('LineLaserActive', 'Active')):
    g.getv(v, sl, p)

# PrepDrop / CastDrop: circles from above at random spots
ed, g, e = body('PrepDrop')
clr = g.call(ARR + 'Array_Clear')
chain(e, clr)
g.getv('DropPoints', clr, 'TargetArray')
lp = bb.counted_loop(g, 'DropCount', clr)
rp = g.call(CORE + '.RandomArenaPoint')
link(lp, 'LoopBody', rp, 'execute')
add = g.call(ARR + 'Array_Add')
chain(rp, add)
g.getv('DropPoints', add, 'TargetArray')
link(rp, 'Point', add, 'NewItem')
bb.show_tele(g, add, 'then', CORE, 0, location=(rp, 'Point'), radius='DropRadius',
             duration=(bb.windup_time(g, e, 'Attack', BASE), 'Result'), color='purple')
ed, g, e = body('CastDrop')
fe = g.macro('ForEachLoop')
chain(e, fe, 'then', 'Exec')
g.getv('DropPoints', fe, 'Array')
dc = g.call(BASE + '.DamageCircleAt')
link(fe, 'LoopBody', dc, 'execute')
link(e, 'Attack', dc, 'Attack')
link(fe, 'Array Element', dc, 'Location')
g.getv('DropRadius', dc, 'Radius')

# PrepOrb / CastOrb
ed, g, e = body('PrepOrb')
bb.show_tele(g, e, 'then', CORE, 2, location=(self_loc(g), 'ReturnValue'), length='OrbTelegraphLength', width=80.0,
             facing='AttackDirection', duration=(bb.windup_time(g, e, 'Attack', BASE), 'Result'), color='purple')
ed, g, e = body('CastOrb')
sp = g.set('ProjectileClass')
chain(e, sp)
g.getv('OrbClass', sp, 'ProjectileClass')
fp = g.call(BASE + '.FireProjectile', Height=36.0, BurnCoef=0.0)
chain(sp, fp)
link(e, 'Attack', fp, 'Attack')
g.getv('OrbSpeed', fp, 'Speed')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
d2 = g.pure(KML + 'Vector_Distance2D')
link(tl, 'ReturnValue', d2, 'V1')
link(self_loc(g), 'ReturnValue', d2, 'V2')
mx = g.pure(KML + 'FMax', B=300.0)
link(d2, 'ReturnValue', mx, 'A')
link(mx, 'ReturnValue', fp, 'MaxDistance')
rs = g.set('ProjectileClass')
chain(fp, rs)
lit(rs, 'ProjectileClass', B.generated_class(proj_bp))

# SpawnWaveEnemy(bBoosted)
ed, g, e = body('SpawnWaveEnemy')
cb = g.branch()
chain(e, cb)
link(e, 'bBoosted', cb, 'Condition')
for out_pin, arr in (('then', 'WaveBoostedClasses'), ('else', 'WaveNativeClasses')):
    spc = g.set('PendingClass')
    link(cb, out_pin, spc, 'execute')
    gt = g.pure(ARR + 'Array_Get')
    g.getv(arr, gt, 'TargetArray')
    ln = g.pure(ARR + 'Array_Length')
    g.getv(arr, ln, 'TargetArray')
    mx = g.pure(KML + 'Subtract_IntInt', B=1)
    link(ln, 'ReturnValue', mx, 'A')
    ri = g.pure(KML + 'RandomIntegerInRange', Min=0)
    link(mx, 'ReturnValue', ri, 'Max')
    link(ri, 'ReturnValue', gt, 'Index')
    link(gt, bb.output_pins(gt)[0], spc, 'PendingClass')
    if out_pin == 'then':
        first_set = spc
    else:
        second_set = spc
rp = g.call(CORE + '.RandomArenaPoint')
chain(first_set, rp)
chain(second_set, rp)
s = g.spawn(B.generated_class(base_bp))
pin(s, 'Class').break_pin_links()
chain(rp, s)
g.getv('PendingClass', s, 'Class')
lit(s, 'CollisionHandlingOverride', 'AdjustIfPossibleButAlwaysSpawn')
pbv = g.pure(KML + 'BreakVector')
link(rp, 'Point', pbv, 'InVec')
hbv = g.pure(KML + 'BreakVector')
g.getv('HomeLocation', hbv, 'InVec')
sv = g.pure(KML + 'MakeVector')
link(pbv, 'X', sv, 'X')
link(pbv, 'Y', sv, 'Y')
link(hbv, 'Z', sv, 'Z')
mt = g.pure(KML + 'MakeTransform')
link(sv, 'ReturnValue', mt, 'Location')
link(mt, 'ReturnValue', s, 'SpawnTransform')
ctrl = g.call('/Script/Engine.Pawn.SpawnDefaultController')
chain(s, ctrl)
link(s, 'ReturnValue', ctrl, 'self')
add = g.call(ARR + 'Array_Add')
chain(ctrl, add)
g.getv('WaveAlive', add, 'TargetArray')
link(s, 'ReturnValue', add, 'NewItem')
reg = g.call(BOSS + '.RegisterSummon')
chain(add, reg)
link(s, 'ReturnValue', reg, 'Summon')
bb2 = g.branch()
chain(reg, bb2)
link(e, 'bBoosted', bb2, 'Condition')
prev = (bb2, 'then')
for stat in ('AttackPower', 'MaxHealth'):
    ap = g.call(STATS + 'ApplyStatModifier')
    link(prev[0], prev[1], ap, 'execute')
    spec = g.node('Utilities|Struct|MakeARStatModifierSpec', False)
    lit(spec, 'StatType', stat)
    lit(spec, 'Operation', 'AdditivePercent')
    g.getv('WaveBoostPercent', spec, 'Value')
    link(spec, 'ARStatModifierSpec', ap, 'Spec')
    link(s, 'ReturnValue', ap, 'Target')
    prev = (ap, 'then')

# Evt_NextWave
g, ev = evt('Evt_NextWave', 2400)
inc = g.set('WaveIndex')
chain(ev, inc)
ai = g.pure(KML + 'Add_IntInt', B=1)
g.getv('WaveIndex', ai, 'A')
link(ai, 'ReturnValue', inc, 'WaveIndex')
gt = g.pure(KML + 'Greater_IntInt')
g.getv('WaveIndex', gt, 'A')
g.getv('WaveCount', gt, 'B')
done = g.branch()
chain(inc, done)
link(gt, 'ReturnValue', done, 'Condition')
dep = g.call(CORE + '.Evt_CoreDepleted')
link(done, 'then', dep, 'execute')
lp = bb.counted_loop(g, 'WaveSize', done, 'else')
sw = g.call(CORE + '.SpawnWaveEnemy')
link(lp, 'LoopBody', sw, 'execute')
odd = g.pure(KML + 'Percent_IntInt', B=2)
link(lp, 'Index', odd, 'A')
isodd = g.pure(KML + 'EqualEqual_IntInt', B=1)
link(odd, 'ReturnValue', isodd, 'A')
link(isodd, 'ReturnValue', sw, 'bBoosted')
act = g.set('bWaveActive')
lit(act, 'bWaveActive', True)
link(lp, 'Completed', act, 'execute')

# Evt_CheckWave
g, ev = evt('Evt_CheckWave', 3400)
wa = g.branch()
chain(ev, wa)
g.getv('bWaveActive', wa, 'Condition')
z = g.set('AliveCount')
lit(z, 'AliveCount', 0)
link(wa, 'then', z, 'execute')
fe = g.macro('ForEachLoop')
chain(z, fe, 'then', 'Exec')
g.getv('WaveAlive', fe, 'Array')
iv = g.macro('IsValid')
link(fe, 'LoopBody', iv, 'exec')
link(fe, 'Array Element', iv, 'InputObject')
hc = g.pure(GETHC)
link(fe, 'Array Element', hc, 'self')
dead = g.pure(ISDEAD)
link(hc, 'ReturnValue', dead, 'self')
nb = g.branch()
link(iv, 'Is Valid', nb, 'execute')
link(dead, 'ReturnValue', nb, 'Condition')
ac = g.set('AliveCount')
link(nb, 'else', ac, 'execute')
ai = g.pure(KML + 'Add_IntInt', B=1)
g.getv('AliveCount', ai, 'A')
link(ai, 'ReturnValue', ac, 'AliveCount')
g.row(640, 4000)
zero = g.pure(KML + 'EqualEqual_IntInt', B=0)
g.getv('AliveCount', zero, 'A')
cleared = g.branch()
link(fe, 'Completed', cleared, 'execute')
link(zero, 'ReturnValue', cleared, 'Condition')
off = g.set('bWaveActive')
lit(off, 'bWaveActive', False)
link(cleared, 'then', off, 'execute')
ca = g.call(ARR + 'Array_Clear')
chain(off, ca)
g.getv('WaveAlive', ca, 'TargetArray')
nt = g.call(KSL + 'K2_SetTimerDelegate')
chain(ca, nt)
nw = [x for x in G.get_graph_editor(B.find_event_graph(core)).list_all_nodes() if bb.title(x).startswith('Evt_NextWave')][0]
link(nw, 'OutputDelegate', nt, 'Delegate')
g.getv('WaveInterval', nt, 'Time')

# Evt_CoreDepleted: stop checks, drop invulnerability, lethal self damage, destroy if still alive
g, ev = evt('Evt_CoreDepleted', 4800)
sd = g.set('bDepleted')
lit(sd, 'bDepleted', True)
chain(ev, sd)
ct = g.call(KSL + 'K2_ClearAndInvalidateTimerHandle')
chain(sd, ct)
g.getv('WaveTimer', ct, 'Handle')
rm = g.call(STATS + 'RemoveStatModifier')
chain(ct, rm)
link(g.self_(), 'self', rm, 'Target')
g.getv('InvulHandle', rm, 'Handle')
dmg = g.call(COMBAT + 'ApplyCombatDamage')
chain(rm, dmg)
req = make_request(g, BaseDamage=999999999.0, bGuaranteedHit=True, bApplyEvasion=False, bCanCrit=False,
                   bIgnoreDefense=True, bIgnoreShield=True, bApplyOnHitEffects=False, bApplyGroggyDamage=False,
                   DamageName='Core_Depleted')
link(g.self_(), 'self', req, 'Target')
link(req, 'ARCombatDamageRequest', dmg, 'Request')
dl = g.call(KSL + 'Delay', Duration=0.3)
chain(dmg, dl)
hc = g.pure(GETHC)
dd = g.pure(ISDEAD)
link(hc, 'ReturnValue', dd, 'self')
db = g.branch()
chain(dl, db)
link(dd, 'ReturnValue', db, 'Condition')
kill = g.call('/Script/Engine.Actor.K2_DestroyActor')
link(db, 'else', kill, 'execute')

# BeginPlay (after Parent): invulnerable, check timer, first wave
ev_graph = G.get_graph_editor(B.find_event_graph(core))
bpn = [x for x in ev_graph.list_all_nodes() if bb.title(x) == 'Event BeginPlay']
if not bpn:
    bpn = [B.add_event_override(core, 'ReceiveBeginPlay', u.IntPoint(0, 6000))]
par = [x for x in ev_graph.list_all_nodes() if bb.title(x) == 'Parent: BeginPlay']
need(par, 'Parent: BeginPlay in core')
g = GB(ev_graph, par[0].get_node_pos().x + 320, par[0].get_node_pos().y)
pin(par[0], 'then', True).break_pin_links()
inv = g.call(STATS + 'ApplyStatModifier')
chain(par[0], inv)
link(g.self_(), 'self', inv, 'Target')
spec = g.node('Utilities|Struct|MakeARStatModifierSpec', False)
lit(spec, 'StatType', 'OverallDamageReduction')
lit(spec, 'Operation', 'Flat')
lit(spec, 'Value', 100.0)
lit(spec, 'bGuaranteeInvulnerability', True)
link(spec, 'ARStatModifierSpec', inv, 'Spec')
sh = g.set('InvulHandle')
chain(inv, sh)
link(inv, 'ReturnValue', sh, 'InvulHandle')
home = g.call(CORE + '.RandomArenaPoint')
chain(sh, home)
cw = [x for x in ev_graph.list_all_nodes() if bb.title(x).startswith('Evt_CheckWave')][0]
t1 = g.call(KSL + 'K2_SetTimerDelegate', bLooping=True)
chain(home, t1)
link(cw, 'OutputDelegate', t1, 'Delegate')
g.getv('WaveCheckInterval', t1, 'Time')
swt = g.set('WaveTimer')
chain(t1, swt)
link(t1, 'ReturnValue', swt, 'WaveTimer')
t2 = g.call(KSL + 'K2_SetTimerDelegate')
chain(swt, t2)
link(nw, 'OutputDelegate', t2, 'Delegate')
g.getv('WaveStartDelay', t2, 'Time')

# ---------------------------------------------------------------- windup / release
IDS = ['Concentric', 'Spiral', 'Radial', 'Lasers', 'LineLasers', 'DropLasers', 'SplitOrb']
WINDUP = {'Concentric': 'PrepBullets', 'Spiral': 'PrepBullets', 'Radial': 'PrepBullets', 'DropLasers': 'PrepDrop', 'SplitOrb': 'PrepOrb'}
RELEASE = {'Concentric': 'CastConcentric', 'Spiral': 'CastSpiral', 'Radial': 'CastRadial', 'Lasers': 'CastLasers',
           'LineLasers': 'CastLineLasers', 'DropLasers': 'CastDrop', 'SplitOrb': 'CastOrb'}


def name_dispatch(fn, table):
    ed, entry, parent = bb.override(core, fn)
    g = GB(ed, 320, 0)
    brk = g.node(g.find_action('break', 'enemyattack'), False)
    link(entry, 'Attack', brk, bb.input_pins(brk)[0])
    idp = [p for p in bb.output_pins(brk) if p.startswith('AttackId')][0]
    pin(entry, 'then', True).break_pin_links()
    prev = (entry, 'then')
    for i, aid in enumerate(IDS):
        eq = g.pure(KML + 'EqualEqual_NameName', B=aid)
        link(brk, idp, eq, 'A')
        br = g.branch()
        link(prev[0], prev[1], br, 'execute')
        link(eq, 'ReturnValue', br, 'Condition')
        if aid in table:
            g2 = GB(ed, br.get_node_pos().x + 320, 400 + i * 260)
            c = g2.call(CORE + '.' + table[aid])
            link(br, 'then', c, 'execute')
            link(entry, 'Attack', c, 'Attack')
        prev = (br, 'else')
    parent.set_node_pos(u.IntPoint(g.x + 320, 0))
    link(prev[0], prev[1], parent, 'execute')


name_dispatch('OnAttackWindupStart', WINDUP)
name_dispatch('OnAttackRelease', RELEASE)

# ---------------------------------------------------------------- defaults
bb.check_pending()
B.compile_blueprint(core)
cdo = u.get_default_object(B.generated_class(core))
rows = []
for aid, cd, wind, rec in (('Concentric', 7, 0.9, 1.0), ('Spiral', 8, 0.9, 1.0), ('Radial', 5, 0.7, 0.6),
                           ('Lasers', 12, 0.6, 1.0), ('LineLasers', 8, 0.5, 0.8), ('DropLasers', 7, 1.0, 0.6),
                           ('SplitOrb', 6, 0.8, 0.6)):
    rows.append(dict(AttackId=aid, MinRange=0.0, MaxRange=5000.0, Cooldown=float(cd), WindupSeconds=wind,
                     RecoverySeconds=rec, bAimOnRelease=False, DamageName='Core_' + aid, AttackPowerCoef=0.6,
                     bShowTelegraph=True, HalfAngle=0.0, DamageAttribute='Magic'))
cdo.set_editor_property('Attacks', bb.attacks_from(wolf_bp, rows))
cdo.set_editor_property('OrbClass', B.generated_class(orb))
native = ['Ch3/BP_StoneGolem', 'Ch3/BP_Golem_Archer', 'Ch3/BP_purple_Slime']
boosted = ['Ch1/BP_Goblin', 'Ch1/BP_Goblin_Archer', 'Ch1/BP_Wolf', 'Ch1/BP_Blue_Slime',
           'Ch2/BP_Ork', 'Ch2/BP_Ork_Archer', 'Ch2/BP_Ork_Shaman', 'Ch2/BP_Green_Slime']
cdo.set_editor_property('WaveNativeClasses', [B.generated_class(bb.load(BPS + r)) for r in native])
cdo.set_editor_property('WaveBoostedClasses', [B.generated_class(bb.load(BPS + r)) for r in boosted])
try:
    sc = cdo.get_editor_property('stats_component')
    stats = dict(sc.get_editor_property('BaseStats'))
    stats[u.ARStatType.MOVE_SPEED] = 0.0
    sc.set_editor_property('BaseStats', stats)
except Exception as ex:
    log('core stats: ' + str(ex))
try:
    cdo.get_editor_property('sprite').set_editor_property('source_flipbook', TEMP_FB)
except Exception as ex:
    log('core sprite: ' + str(ex))
try:
    log('enemy auto possess: ' + str(u.get_default_object(B.generated_class(base_bp)).get_editor_property('auto_possess_ai')))
except Exception as ex:
    log('auto possess: ' + str(ex))
B.compile_blueprint(core)
errs = bb.errors(core)
need(not errs, 'core errors ' + str(errs))
need(A.save_loaded_asset(core, False), 'save core')
log('BP_Boss_DungeonCore saved, attacks ' + str([str(a.get_editor_property('AttackId')) for a in cdo.get_editor_property('Attacks')]))
log('done')
