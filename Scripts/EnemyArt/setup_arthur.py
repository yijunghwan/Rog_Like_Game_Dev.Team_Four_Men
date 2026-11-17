"""Unreal Editor Python (editor closed): create BP_Boss_Arthur + BP_ArthurSword (2026-11-14 confirmed rules).

New assets only (Blueprints/Final). No C++ / BP_EnemyBase / BP_BossBase / AI loop changes. Numbers are placeholder
Instance Editable variables (category Arthur).

BP_Boss_Arthur (parent BP_BossBase), phase 2 = BossBase groggy -> phase 2.
  Slash      : sector hitbox, then AfterImageHits(3) more hitboxes in the same place every AfterImageInterval
  Crescent   : CrescentShots volleys of CrescentCount big crescents in a fan (CrescentClass = BP_WolfSlash placeholder)
  Backstab   : blink to the far side of the player (behind, seen from Arthur), face, hitbox after BackstabDelay,
               BackstabCount times in a row (BackstabGap apart, small circle warning before each)
  ShadowHand : no damage, pulls the player in front of Arthur at once (teleport) if within PullRange
  StunWave   : no damage, stun if within StunRadius around Arthur
  Feathers   : (swords appear at the ring points during the aim warning, then fly)
               FeatherVolleys x (FeatherCount swords summoned in a ring around Arthur, aim lines toward the player
               -> after FeatherWarn each sword flies from its spot along its line), any phase
  SwordRain  : arena lanes (BP_CoreLaser), random pattern: grid cycle (X, Y, both) / sweep from one edge /
               safe cell (all lanes but one row+column) / pinch from both edges
  Flurry     : FlurryBursts x (lunge toward the player -> FlurryHits circle hits around Arthur)
  Reflect    : On Damage Applied -> ReflectChance -> AttackPower x ReflectRatio damage to the attacker, Arthur heals the hit back
BP_ArthurSword (parent BP_EnemyProjectile): straight sword projectile (art later).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
import boss_shapes  # noqa: E402
import lane_patterns  # noqa: E402
from bpbuild import B, G, A, KML, KSL, ARR, GPS, STATS, COMBAT, TRACK, BPS, log, need, link, lit, chain, pin, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Arthur]'
ARTHUR_PATH, SWORD_PATH = BPS + 'Final/BP_Boss_Arthur', BPS + 'Final/BP_ArthurSword'
VEC = bb.types()
REAL, INT, BOOL = bb.T('real'), bb.T('int'), bb.T('bool')
base_bp, boss_bp, wolf_bp = bb.load(BPS + 'Base/BP_EnemyBase'), bb.load(BPS + 'Base/BP_BossBase'), bb.load(BPS + 'Ch1/BP_Boss_Wolf')
proj_bp = bb.load(BPS + 'Base/BP_EnemyProjectile')
BASE, BOSS = bb.cls_path(base_bp), bb.cls_path(boss_bp)
ATTACK_T = pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
PROJ_CLASS_T = B.get_class_reference_type(B.generated_class(proj_bp))
TEMP_FB = u.load_asset('/Game/Game/Objects/Characters/Enemies/Data/FB_Enemy_Temp')
GETHC = '/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent'


def self_loc(g):
    al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    return al


def actor_loc(g, var):
    al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    g.getv(var, al, 'self')
    return al


# ================================================================ BP_ArthurSword
sword = bb.recreate(SWORD_PATH, B.generated_class(proj_bp))
B.compile_blueprint(sword)
need(not bb.errors(sword), 'sword errors ' + str(bb.errors(sword)))
need(A.save_loaded_asset(sword, False), 'save sword')
log('BP_ArthurSword saved (straight, no homing)')
CRESCENT_CLASS = B.generated_class(bb.load(BPS + 'Base/BP_WolfSlash'))
LASER_CLASS = B.generated_class(bb.load(BPS + 'Ch3/BP_CoreLaser'))
LINE_CLASS = B.generated_class(bb.load(BPS + 'Base/BP_EnemyTelegraphLine'))

# ================================================================ BP_Boss_Arthur
art = bb.recreate(ARTHUR_PATH, B.generated_class(boss_bp))
aev = G.get_graph_editor(B.find_event_graph(art))
VARS = [
    ('AfterImageHits', INT, 3), ('AfterImageInterval', REAL, 0.25), ('AfterImageIndex', INT, 0), ('SlashAttack', ATTACK_T, ''),
    ('MeleeLifetime', REAL, 0.12),
    ('CrescentShots', INT, 6), ('CrescentInterval', REAL, 0.4), ('CrescentSpeed', REAL, 800),
    ('CrescentDistance', REAL, 1600), ('CrescentHeight', REAL, 36), ('CrescentClass', PROJ_CLASS_T, ''),
    ('CrescentCount', INT, 3), ('CrescentSpread', REAL, 40), ('CrescentTeleWidth', REAL, 260), ('CrescentIndex', INT, 0), ('CrescentAttack', ATTACK_T, ''),
    ('BackstabDistance', REAL, 130), ('BackstabDelay', REAL, 0.2), ('BackstabAttack', ATTACK_T, ''),
    ('PullRange', REAL, 900), ('PullStopDistance', REAL, 140),
    ('StunRadius', REAL, 350), ('StunDuration', REAL, 1.5),
    ('FeatherVolleys', INT, 4), ('FeatherCount', INT, 6), ('FeatherRingRadius', REAL, 150), ('FeatherWarn', REAL, 0.6),
    ('FeatherSpeed', REAL, 1400), ('FeatherDistance', REAL, 1800), ('FeatherLineWidth', REAL, 40),
    ('FeatherVolleyInterval', REAL, 0.6), ('FeatherVolleyIndex', INT, 0), ('FeatherRingOffset', REAL, 0),
    ('FeatherPoints', B.get_array_type(VEC), ''), ('FeatherDirs', B.get_array_type(VEC), ''),
    ('SwordClass', PROJ_CLASS_T, ''), ('SwordAttack', ATTACK_T, ''),
    ('ArenaRadius', REAL, 900), ('ArenaMinRadius', REAL, 0), ('bHomeSet', BOOL, 'false'), ('HomeLocation', VEC, ''),
    ('HomeFloorZ', REAL, 0), ('ArenaHalf', REAL, 1200), ('RainLaneCount', INT, 9), ('RainLaneWidth', REAL, 100),
    ('RainWarn', REAL, 1.0), ('RainActive', REAL, 0.3), ('RainCoef', REAL, 1.0), ('RainPick', INT, 0),
    ('RainWaves', INT, 3), ('RainWaveInterval', REAL, 1.5), ('RainWave', INT, 0),
    ('RainPattern', INT, 0), ('RainOrient', INT, 0), ('bRainReverse', BOOL, 'false'), ('RainSafeX', INT, 0),
    ('RainSafeY', INT, 0), ('RainSweepInterval', REAL, 0.4), ('RainSafeWaves', INT, 3), ('RainVariant', INT, 0),
    ('FlurryAttack', ATTACK_T, ''), ('FlurryBursts', INT, 3), ('FlurryHits', INT, 5), ('FlurryHitInterval', REAL, 0.2),
    ('FlurryGap', REAL, 0.35), ('FlurryRadius', REAL, 220), ('FlurryStopDist', REAL, 90), ('FlurryLungeMax', REAL, 700),
    ('FlurryBurst', INT, 0), ('FlurryHit', INT, 0), ('FlurryDest', VEC, ''), ('FlurryTele', REAL, 0.3),
    ('SlashLines', INT, 10), ('SlashStagger', REAL, 0.06), ('SlashFinalWarn', REAL, 0.6), ('SlashActive', REAL, 0.25),
    ('SlashLength', REAL, 3400), ('SlashWidth', REAL, 50), ('SlashCoef', REAL, 1.0), ('SlashIndex', INT, 0),
    ('SlashRounds', INT, 3), ('SlashRoundGap', REAL, 1.0), ('SlashRound', INT, 0),
    ('BackstabCount', INT, 3), ('BackstabGap', REAL, 0.5), ('BackstabIndex', INT, 0),
    ('ReflectChance', REAL, 0.2), ('ReflectRatio', REAL, 1.0),
]
for name, t, d in VARS:
    bb.add_var(art, aev, name, t, d, 'Arthur')
B.compile_blueprint(art)
ART = bb.cls_path(art)
bb.build_random_arena_point(art, BASE)
bb.build_show_tele(art, BASE)
ATK = (('Attack', ATTACK_T),)
for fname in ('CastSlash', 'CastCrescent', 'PrepCrescent', 'PrepBackstab', 'CastBackstab', 'PrepShadowHand', 'CastShadowHand',
              'PrepStunWave', 'CastStunWave', 'CastFeathers', 'CastSwordRain', 'CastFlurry', 'CastSlashStorm',
              'StartBackstab'):
    bb.new_function(art, fname, ATK)
bb.new_function(art, 'LaneOrigin', (('Orientation', INT), ('Index', INT)), (('Origin', VEC), ('Dir', VEC)))
bb.new_function(art, 'SpawnRainLane', (('LaneStart', VEC), ('LaneDir', VEC), ('Warn', REAL)))
bb.new_function(art, 'SpawnRainWave')
bb.new_function(art, 'SpawnLaneAt', (('Orientation', INT), ('Index', INT), ('Warn', REAL)))
bb.new_function(art, 'RainShapeWave')
aev = G.get_graph_editor(B.find_event_graph(art))
for evn in ('Evt_AfterImage', 'Evt_Backstab', 'Evt_FeatherAim', 'Evt_FeatherFire', 'Evt_FlurryBurst', 'Evt_FlurryHit',
            'Evt_SlashLine', 'Evt_CrescentVolley', 'Evt_FlurryLunge', 'Evt_RainWave', 'Evt_SlashRound',
            'Evt_BackstabAgain'):
    aev.add_custom_event_node(evn)
B.compile_blueprint(art)


def body(name):
    ed = bb.graph(art, name)
    g = GB(ed, 0, 0)
    return ed, g, g._place(bb.entry_of(ed), True)


def evt(name, y):
    ev = G.get_graph_editor(B.find_event_graph(art))
    n = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == name][0]
    g = GB(ev, 0, y)
    g._place(n, True)
    return g, n


def hitbox(g, prev, prev_pin, attack_src, attack_pin):
    h = g.call(BASE + '.SpawnMeleeHitbox')
    link(prev, prev_pin, h, 'execute')
    link(attack_src, attack_pin, h, 'Attack')
    g.getv('MeleeLifetime', h, 'Lifetime')
    return h


def repeat_timer(g, after, index_var, limit_var, event_node, interval_var, after_pin='then'):
    inc = g.set(index_var)
    chain(after, inc, after_pin)
    ai = g.pure(KML + 'Add_IntInt', B=1)
    g.getv(index_var, ai, 'A')
    link(ai, 'ReturnValue', inc, index_var)
    lt = g.pure(KML + 'Less_IntInt')
    g.getv(index_var, lt, 'A')
    if isinstance(limit_var, str):
        g.getv(limit_var, lt, 'B')
    else:
        link(limit_var[0], limit_var[1], lt, 'B')
    br = g.branch()
    chain(inc, br)
    link(lt, 'ReturnValue', br, 'Condition')
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(br, 'then', tm, 'execute')
    link(event_node, 'OutputDelegate', tm, 'Delegate')
    g.getv(interval_var, tm, 'Time')
    return br


# CastSlash: first hit + after images
ed, g, e = body('CastSlash')
h = hitbox(g, e, 'then', e, 'Attack')
s1 = g.set('SlashAttack')
chain(h, s1)
link(e, 'Attack', s1, 'SlashAttack')
s2 = g.set('AfterImageIndex')
lit(s2, 'AfterImageIndex', 0)
chain(s1, s2)
ai_evt = [x for x in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes() if bb.title(x).startswith('Evt_AfterImage')][0]
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(s2, tm)
cd = g.node(g.find_action('createevent'), False)
B.set_create_delegate_function(cd, 'Evt_AfterImage')
link(cd, 'OutputDelegate', tm, 'Delegate')
g.getv('AfterImageInterval', tm, 'Time')
g, ev = evt('Evt_AfterImage', 0)
h = g.call(BASE + '.SpawnMeleeHitbox')
chain(ev, h)
g.getv('SlashAttack', h, 'Attack')
g.getv('MeleeLifetime', h, 'Lifetime')
repeat_timer(g, h, 'AfterImageIndex', 'AfterImageHits', ev, 'AfterImageInterval')

# CastCrescent -> Evt_CrescentVolley: re-aim, CrescentCount crescents in a fan (CrescentSpread), CrescentShots volleys
# PrepCrescent: rectangle telegraph along the aim (user 2026-11-15 '검기 발사 전조 부채꼴 -> 직사각형'), windup long
ed, g, e = body('PrepCrescent')
bb.show_tele(g, e, 'then', ART, 2, location=(self_loc(g), 'ReturnValue'), length='CrescentDistance',
             width='CrescentTeleWidth', facing='AttackDirection', duration=(bb.windup_time(g, e, 'Attack', BASE), 'Result'),
             color='red')

ed, g, e = body('CastCrescent')
s1 = g.set('CrescentAttack')
chain(e, s1)
link(e, 'Attack', s1, 'CrescentAttack')
s2 = g.set('CrescentIndex')
lit(s2, 'CrescentIndex', 0)
chain(s1, s2)
chain(s2, g.call(ART + '.Evt_CrescentVolley'))
g, ev_cr = evt('Evt_CrescentVolley', 7000)
am = g.call(BASE + '.AimAtTarget')
chain(ev_cr, am)
lp = bb.counted_loop(g, 'CrescentCount', am)
cm1 = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('CrescentCount', cm1, 'A')
cmx = g.pure(KML + 'Max', B=1)
link(cm1, 'ReturnValue', cmx, 'A')
cf = g.pure(KML + 'Conv_IntToDouble')
link(cmx, 'ReturnValue', cf, 'InInt')
stp = g.pure(KML + 'SafeDivide')
g.getv('CrescentSpread', stp, 'A')
link(cf, 'ReturnValue', stp, 'B')
idx = g.pure(KML + 'Conv_IntToDouble')
link(lp, 'Index', idx, 'InInt')
m = g.pure(KML + 'Multiply_DoubleDouble')
link(idx, 'ReturnValue', m, 'A')
link(stp, 'ReturnValue', m, 'B')
half = g.pure(KML + 'Multiply_DoubleDouble', B=-0.5)
g.getv('CrescentSpread', half, 'A')
ang = g.pure(KML + 'Add_DoubleDouble')
link(m, 'ReturnValue', ang, 'A')
link(half, 'ReturnValue', ang, 'B')
fa = g.call(BASE + '.FireAtAngle')
link(lp, 'LoopBody', fa, 'execute')
g.getv('CrescentAttack', fa, 'Attack')
g.getv('CrescentSpeed', fa, 'Speed')
g.getv('CrescentDistance', fa, 'MaxDistance')
g.getv('CrescentHeight', fa, 'Height')
link(ang, 'ReturnValue', fa, 'AngleOffset')
g.row(320, 7600)
repeat_timer(g, lp, 'CrescentIndex', 'CrescentShots', ev_cr, 'CrescentInterval', 'Completed')


def dir_to_target(g, from_target=True):
    """normalized (Target - Self) on XY."""
    sub = g.pure(KML + 'Subtract_VectorVector')
    link(actor_loc(g, 'TargetActor'), 'ReturnValue', sub, 'A')
    link(self_loc(g), 'ReturnValue', sub, 'B')
    bv = g.pure(KML + 'BreakVector')
    link(sub, 'ReturnValue', bv, 'InVec')
    flat = g.pure(KML + 'MakeVector', Z=0.0)
    link(bv, 'X', flat, 'X')
    link(bv, 'Y', flat, 'Y')
    nrm = g.pure(KML + 'Normal')
    link(flat, 'ReturnValue', nrm, 'A')
    return nrm


# PrepBackstab: small circle where the player is now
ed, g, e = body('PrepBackstab')
v = g.macro('IsValid')
chain(e, v, 'then', 'exec')
g.getv('TargetActor', v, 'InputObject')
bt = g.pure(KML + 'Add_DoubleDouble')
link(bb.windup_time(g, e, 'Attack', BASE), 'Result', bt, 'A')
g.getv('BackstabDelay', bt, 'B')
bb.show_tele(g, v, 'Is Valid', ART, 0, location=(actor_loc(g, 'TargetActor'), 'ReturnValue'), radius=140.0,
             duration=(bt, 'ReturnValue'), color='purple')

# CastBackstab: blink behind the player, face, delayed hitbox
ed, g, e = body('CastBackstab')
v = g.macro('IsValid')
chain(e, v, 'then', 'exec')
g.getv('TargetActor', v, 'InputObject')
nrm = dir_to_target(g)
off = g.pure(KML + 'Multiply_VectorFloat')
link(nrm, 'ReturnValue', off, 'A')
g.getv('BackstabDistance', off, 'B')
tl = actor_loc(g, 'TargetActor')
dst = g.pure(KML + 'Add_VectorVector')
link(tl, 'ReturnValue', dst, 'A')
link(off, 'ReturnValue', dst, 'B')
dbv = g.pure(KML + 'BreakVector')
link(dst, 'ReturnValue', dbv, 'InVec')
sbv = g.pure(KML + 'BreakVector')
link(self_loc(g), 'ReturnValue', sbv, 'InVec')
fin = g.pure(KML + 'MakeVector')
link(dbv, 'X', fin, 'X')
link(dbv, 'Y', fin, 'Y')
link(sbv, 'Z', fin, 'Z')
tp = g.call('/Script/Engine.Actor.K2_TeleportTo')
link(v, 'Is Valid', tp, 'execute')
link(g.self_(), 'self', tp, 'self')
link(fin, 'ReturnValue', tp, 'DestLocation')
rot = g.pure('/Script/Engine.Actor.K2_GetActorRotation')
link(g.self_(), 'self', rot, 'self')
link(rot, 'ReturnValue', tp, 'DestRotation')
aim = g.call(BASE + '.AimAtTarget')
chain(tp, aim)
sa = g.set('BackstabAttack')
chain(aim, sa)
link(e, 'Attack', sa, 'BackstabAttack')
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(sa, tm)
cd = g.node(g.find_action('createevent'), False)
B.set_create_delegate_function(cd, 'Evt_Backstab')
link(cd, 'OutputDelegate', tm, 'Delegate')
g.getv('BackstabDelay', tm, 'Time')
g, ev = evt('Evt_Backstab', 900)
h = g.call(BASE + '.SpawnMeleeHitbox')
chain(ev, h)
g.getv('BackstabAttack', h, 'Attack')
g.getv('MeleeLifetime', h, 'Lifetime')
# repeat (user 2026-11-15 '순간이동해서 기습은 3회'): BackstabGap later blink + strike again, BackstabCount in total
nb = g.pure(KML + 'Add_IntInt', B=1)
g.getv('BackstabIndex', nb, 'A')
lb = g.pure(KML + 'Less_IntInt')
link(nb, 'ReturnValue', lb, 'A')
g.getv('BackstabCount', lb, 'B')
bbr = g.branch()
chain(h, bbr)
link(lb, 'ReturnValue', bbr, 'Condition')
sbi = g.set('BackstabIndex')
link(bbr, 'then', sbi, 'execute')
link(nb, 'ReturnValue', sbi, 'BackstabIndex')
ev_ba = [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes() if bb.title(n).startswith('Evt_BackstabAgain')][0]
bt2 = g.call(KSL + 'K2_SetTimerDelegate')
chain(sbi, bt2)
link(ev_ba, 'OutputDelegate', bt2, 'Delegate')
g.getv('BackstabGap', bt2, 'Time')
g, ev_ba = evt('Evt_BackstabAgain', 1300)
# small warning circle at the player for the next blink, then the same blink + delayed strike
vv = g.macro('IsValid')
chain(ev_ba, vv, 'then', 'exec')
g.getv('TargetActor', vv, 'InputObject')
tw = bb.show_tele(g, vv, 'Is Valid', ART, 0, location=(actor_loc(g, 'TargetActor'), 'ReturnValue'), radius=140.0,
                  duration='BackstabDelay', color='purple')
cb = g.call(ART + '.CastBackstab')
chain(tw, cb)
g.getv('BackstabAttack', cb, 'Attack')

# StartBackstab(Attack): first blink of the chain
ed, g, e = body('StartBackstab')
z = g.set('BackstabIndex')
lit(z, 'BackstabIndex', 0)
chain(e, z)
cb = g.call(ART + '.CastBackstab')
chain(z, cb)
link(e, 'Attack', cb, 'Attack')

# PrepShadowHand / CastShadowHand: pull in front of Arthur, no damage
ed, g, e = body('PrepShadowHand')
bb.show_tele(g, e, 'then', ART, 2, location=(self_loc(g), 'ReturnValue'), length='PullRange', width=100.0,
             facing='AttackDirection', duration=(bb.windup_time(g, e, 'Attack', BASE), 'Result'), color='purple')
ed, g, e = body('CastShadowHand')
v = g.macro('IsValid')
chain(e, v, 'then', 'exec')
g.getv('TargetActor', v, 'InputObject')
d2 = g.pure(KML + 'Vector_Distance2D')
link(actor_loc(g, 'TargetActor'), 'ReturnValue', d2, 'V1')
link(self_loc(g), 'ReturnValue', d2, 'V2')
le = g.pure(KML + 'LessEqual_DoubleDouble')
link(d2, 'ReturnValue', le, 'A')
g.getv('PullRange', le, 'B')
br = g.branch()
link(v, 'Is Valid', br, 'execute')
link(le, 'ReturnValue', br, 'Condition')
nrm = dir_to_target(g)
off = g.pure(KML + 'Multiply_VectorFloat')
link(nrm, 'ReturnValue', off, 'A')
g.getv('PullStopDistance', off, 'B')
dst = g.pure(KML + 'Add_VectorVector')
link(self_loc(g), 'ReturnValue', dst, 'A')
link(off, 'ReturnValue', dst, 'B')
tbv = g.pure(KML + 'BreakVector')
link(actor_loc(g, 'TargetActor'), 'ReturnValue', tbv, 'InVec')
dbv = g.pure(KML + 'BreakVector')
link(dst, 'ReturnValue', dbv, 'InVec')
fin = g.pure(KML + 'MakeVector')
link(dbv, 'X', fin, 'X')
link(dbv, 'Y', fin, 'Y')
link(tbv, 'Z', fin, 'Z')
tp = g.call('/Script/Engine.Actor.K2_TeleportTo')
link(br, 'then', tp, 'execute')
g.getv('TargetActor', tp, 'self')
link(fin, 'ReturnValue', tp, 'DestLocation')
rot = g.pure('/Script/Engine.Actor.K2_GetActorRotation')
g.getv('TargetActor', rot, 'self')
link(rot, 'ReturnValue', tp, 'DestRotation')

# PrepStunWave / CastStunWave: no damage, stun inside the circle
ed, g, e = body('PrepStunWave')
bb.show_tele(g, e, 'then', ART, 0, location=(self_loc(g), 'ReturnValue'), radius='StunRadius',
             duration=(bb.windup_time(g, e, 'Attack', BASE), 'Result'), color='purple')
ed, g, e = body('CastStunWave')
v = g.macro('IsValid')
chain(e, v, 'then', 'exec')
g.getv('TargetActor', v, 'InputObject')
d2 = g.pure(KML + 'Vector_Distance2D')
link(actor_loc(g, 'TargetActor'), 'ReturnValue', d2, 'V1')
link(self_loc(g), 'ReturnValue', d2, 'V2')
le = g.pure(KML + 'LessEqual_DoubleDouble')
link(d2, 'ReturnValue', le, 'A')
g.getv('StunRadius', le, 'B')
br = g.branch()
link(v, 'Is Valid', br, 'execute')
link(le, 'ReturnValue', br, 'Condition')
cc = g.call(COMBAT + 'ApplyCrowdControl', CCType='Stun', bAffectedByTenacity=True)
link(br, 'then', cc, 'execute')
g.getv('TargetActor', cc, 'Target')
g.getv('StunDuration', cc, 'Duration')

# CastFeathers -> Evt_FeatherAim: summon FeatherCount swords in a ring around Arthur, each with an aim line toward the player
#              -> Evt_FeatherFire (after FeatherWarn): every sword flies from its own spot along its line. FeatherVolleys times
ed, g, e = body('CastFeathers')
s1 = g.set('SwordAttack')
chain(e, s1)
link(e, 'Attack', s1, 'SwordAttack')
s2 = g.set('FeatherVolleyIndex')
lit(s2, 'FeatherVolleyIndex', 0)
chain(s1, s2)
chain(s2, g.call(ART + '.Evt_FeatherAim'))

g, ev_aim = evt('Evt_FeatherAim', 1800)
tv = g.macro('IsValid')
chain(ev_aim, tv, 'then', 'exec')
g.getv('TargetActor', tv, 'InputObject')
c1 = g.call(ARR + 'Array_Clear')
link(tv, 'Is Valid', c1, 'execute')
g.getv('FeatherPoints', c1, 'TargetArray')
c2 = g.call(ARR + 'Array_Clear')
chain(c1, c2)
g.getv('FeatherDirs', c2, 'TargetArray')
ro = g.set('FeatherRingOffset')
chain(c2, ro)
link(g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=360.0), 'ReturnValue', ro, 'FeatherRingOffset')
lp = bb.counted_loop(g, 'FeatherCount', ro)
# point = floor(+36) + rotate((RingRadius,0,0), Index*360/Count + offset)
ring = g.pure(KML + 'MakeVector', Y=0.0, Z=0.0)
g.getv('FeatherRingRadius', ring, 'X')
rot = g.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
link(ring, 'ReturnValue', rot, 'InVect')
link(bb.evenly(g, lp, 'Index', 'FeatherCount', g.get('FeatherRingOffset'), 'FeatherRingOffset'), 'ReturnValue', rot, 'AngleDeg')
pt = g.pure(KML + 'Add_VectorVector')
link(g.pure(BASE + '.GetFloorLocation', Offset=36.0), 'Location', pt, 'A')
link(rot, 'ReturnValue', pt, 'B')
# dir = normalize(XY of player - point)
tl = actor_loc(g, 'TargetActor')
tbv = g.pure(KML + 'BreakVector')
link(tl, 'ReturnValue', tbv, 'InVec')
pbv = g.pure(KML + 'BreakVector')
link(pt, 'ReturnValue', pbv, 'InVec')
dx = g.pure(KML + 'Subtract_DoubleDouble')
link(tbv, 'X', dx, 'A')
link(pbv, 'X', dx, 'B')
dy = g.pure(KML + 'Subtract_DoubleDouble')
link(tbv, 'Y', dy, 'A')
link(pbv, 'Y', dy, 'B')
dv = g.pure(KML + 'MakeVector', Z=0.0)
link(dx, 'ReturnValue', dv, 'X')
link(dy, 'ReturnValue', dv, 'Y')
nrm = g.pure(KML + 'Normal')
link(dv, 'ReturnValue', nrm, 'A')
a1 = g.call(ARR + 'Array_Add')
link(lp, 'LoopBody', a1, 'execute')
g.getv('FeatherPoints', a1, 'TargetArray')
link(pt, 'ReturnValue', a1, 'NewItem')
a2 = g.call(ARR + 'Array_Add')
chain(a1, a2)
g.getv('FeatherDirs', a2, 'TargetArray')
link(nrm, 'ReturnValue', a2, 'NewItem')
ftl = a2   # no aim line (user 2026-11-15 '이기어검은 전조 선 없애줘'): only the hovering sword warns
# summoned sword hangs there during the warning (user 2026-11-15 '이기어검은 전조 때 검 소환, 시전할 때 발사'): a sword
# projectile with speed 1 and no Source (touching it does nothing) living exactly FeatherWarn (lifespan = MaxDistance / speed),
# replaced by the flying sword at the same spot when Evt_FeatherFire runs
hs = g.spawn(B.generated_class(sword))
chain(ftl, hs)
hmt = g.pure(KML + 'MakeTransform')
link(pt, 'ReturnValue', hmt, 'Location')
link(hmt, 'ReturnValue', hs, 'SpawnTransform')
lit(hs, 'CollisionHandlingOverride', 'AlwaysSpawn')
g.getv('SwordAttack', hs, 'Attack')
link(nrm, 'ReturnValue', hs, 'Facing')
lit(hs, 'speed', 1.0)
g.getv('FeatherWarn', hs, 'MaxDistance')
lit(hs, 'BurnCoef', 0.0)
htr = g.call(TRACK)
chain(hs, htr)
link(g.self_(), 'self', htr, 'Source')
link(hs, 'ReturnValue', htr, 'Effect')
g.row(320, 2400)
fire_evt = [x for x in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes() if bb.title(x).startswith('Evt_FeatherFire')][0]
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(lp, 'Completed', tm, 'execute')
link(fire_evt, 'OutputDelegate', tm, 'Delegate')
g.getv('FeatherWarn', tm, 'Time')

g, ev = evt('Evt_FeatherFire', 2900)
fe = g.macro('ForEachLoop')
chain(ev, fe, 'then', 'Exec')
g.getv('FeatherPoints', fe, 'Array')
gd = g.pure(ARR + 'Array_Get')
g.getv('FeatherDirs', gd, 'TargetArray')
link(fe, 'Array Index', gd, 'Index')
sw = g.spawn(B.generated_class(sword))
link(fe, 'LoopBody', sw, 'execute')
mt = g.pure(KML + 'MakeTransform')
link(fe, 'Array Element', mt, 'Location')
link(mt, 'ReturnValue', sw, 'SpawnTransform')
lit(sw, 'CollisionHandlingOverride', 'AlwaysSpawn')
g.getv('SwordAttack', sw, 'Attack')
link(g.self_(), 'self', sw, 'Source')
# aim at the player when firing (user 2026-11-15 '이기어검은 발사할 때 조준으로'); falls back to the warned direction
ftv = g.pure(KSL + 'IsValid')
g.getv('TargetActor', ftv, 'Object')
ftl = actor_loc(g, 'TargetActor')
fdx = g.pure(KML + 'Subtract_VectorVector')
link(ftl, 'ReturnValue', fdx, 'A')
link(fe, 'Array Element', fdx, 'B')
fbv = g.pure(KML + 'BreakVector')
link(fdx, 'ReturnValue', fbv, 'InVec')
fmv = g.pure(KML + 'MakeVector', Z=0.0)
link(fbv, 'X', fmv, 'X')
link(fbv, 'Y', fmv, 'Y')
fnr = g.pure(KML + 'Normal')
link(fmv, 'ReturnValue', fnr, 'A')
fsel = g.pure(KML + 'SelectVector')
link(fnr, 'ReturnValue', fsel, 'A')
link(gd, bb.output_pins(gd)[0], fsel, 'B')
link(ftv, 'ReturnValue', fsel, 'bPickA')
link(fsel, 'ReturnValue', sw, 'Facing')
g.getv('FeatherSpeed', sw, 'speed')
g.getv('FeatherDistance', sw, 'MaxDistance')
lit(sw, 'BurnCoef', 0.0)
tr = g.call(TRACK)
chain(sw, tr)
link(g.self_(), 'self', tr, 'Source')
link(sw, 'ReturnValue', tr, 'Effect')
g.row(320, 3500)
repeat_timer(g, fe, 'FeatherVolleyIndex', 'FeatherVolleys', ev_aim, 'FeatherVolleyInterval', 'Completed')

# LaneOrigin(Orientation, Index) -> Origin (lane start at the arena edge), Dir. Orientation 0 = lanes along X, 1 = along Y
ed, g, e = body('LaneOrigin')
ret = bb.result_of(ed)
g._place(ret, True)
link(e, 'then', ret, 'execute')
ci = g.pure(KML + 'Conv_IntToDouble')
link(e, 'Index', ci, 'InInt')
ch = g.pure(KML + 'Add_DoubleDouble', B=0.5)
link(ci, 'ReturnValue', ch, 'A')
cnt = g.pure(KML + 'Conv_IntToDouble')
g.getv('RainLaneCount', cnt, 'InInt')
full = g.pure(KML + 'Multiply_DoubleDouble', B=2.0)
g.getv('ArenaHalf', full, 'A')
cell = g.pure(KML + 'SafeDivide')
link(full, 'ReturnValue', cell, 'A')
link(cnt, 'ReturnValue', cell, 'B')
pos = g.pure(KML + 'Multiply_DoubleDouble')
link(ch, 'ReturnValue', pos, 'A')
link(cell, 'ReturnValue', pos, 'B')
neg = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
g.getv('ArenaHalf', neg, 'A')
t = g.pure(KML + 'Add_DoubleDouble')
link(neg, 'ReturnValue', t, 'A')
link(pos, 'ReturnValue', t, 'B')
hv = g.pure(KML + 'BreakVector')
g.getv('HomeLocation', hv, 'InVec')
x_edge = g.pure(KML + 'Add_DoubleDouble')
link(hv, 'X', x_edge, 'A')
link(neg, 'ReturnValue', x_edge, 'B')
y_edge = g.pure(KML + 'Add_DoubleDouble')
link(hv, 'Y', y_edge, 'A')
link(neg, 'ReturnValue', y_edge, 'B')
x_t = g.pure(KML + 'Add_DoubleDouble')
link(hv, 'X', x_t, 'A')
link(t, 'ReturnValue', x_t, 'B')
y_t = g.pure(KML + 'Add_DoubleDouble')
link(hv, 'Y', y_t, 'A')
link(t, 'ReturnValue', y_t, 'B')
z = g.pure(KML + 'Add_DoubleDouble', B=8.0)
g.getv('HomeFloorZ', z, 'A')
o0 = g.pure(KML + 'MakeVector')
link(x_edge, 'ReturnValue', o0, 'X')
link(y_t, 'ReturnValue', o0, 'Y')
link(z, 'ReturnValue', o0, 'Z')
o1 = g.pure(KML + 'MakeVector')
link(x_t, 'ReturnValue', o1, 'X')
link(y_edge, 'ReturnValue', o1, 'Y')
link(z, 'ReturnValue', o1, 'Z')
is1 = g.pure(KML + 'EqualEqual_IntInt', B=1)
link(e, 'Orientation', is1, 'A')
so = g.pure(KML + 'SelectVector')
link(o1, 'ReturnValue', so, 'A')
link(o0, 'ReturnValue', so, 'B')
link(is1, 'ReturnValue', so, 'bPickA')
link(so, 'ReturnValue', ret, 'Origin')
sdv = g.pure(KML + 'SelectVector', A='0,1,0', B='1,0,0')
link(is1, 'ReturnValue', sdv, 'bPickA')
link(sdv, 'ReturnValue', ret, 'Dir')

# SpawnRainLane(LaneStart, LaneDir): a BP_CoreLaser lane = telegraph then blades for RainActive
ed, g, e = body('SpawnRainLane')
s = g.spawn(LASER_CLASS)
chain(e, s)
mt = g.pure(KML + 'MakeTransform')
link(e, 'LaneStart', mt, 'Location')
link(mt, 'ReturnValue', s, 'SpawnTransform')
lit(s, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', s, 'Core')
g.getv('RainCoef', s, 'AttackCoef')
lit(s, 'DamageName', 'Arthur_SwordRain')
link(e, 'LaneStart', s, 'Origin')
link(e, 'LaneDir', s, 'StartDirection')
ln2 = g.pure(KML + 'Multiply_DoubleDouble', B=2.0)
g.getv('ArenaHalf', ln2, 'A')
link(ln2, 'ReturnValue', s, 'Length')
g.getv('RainLaneWidth', s, 'Width')
link(e, 'Warn', s, 'WarnTime')
g.getv('RainActive', s, 'ActiveTime')
lit(s, 'RotateSpeed', 0.0)
tr = g.call(TRACK)
chain(s, tr)
link(g.self_(), 'self', tr, 'Source')
link(s, 'ReturnValue', tr, 'Effect')

# SpawnLaneAt(Orientation, Index) = LaneOrigin -> SpawnRainLane
ed, g, e = body('SpawnLaneAt')
lo = g.call(ART + '.LaneOrigin')
chain(e, lo)
link(e, 'Orientation', lo, 'Orientation')
link(e, 'Index', lo, 'Index')
sl = g.call(ART + '.SpawnRainLane')
chain(lo, sl)
link(lo, 'Origin', sl, 'LaneStart')
link(lo, 'Dir', sl, 'LaneDir')
link(e, 'Warn', sl, 'Warn')

# RainShapeWave: one random shape (rows + columns at once) from RainShapeRows/RainShapeCols (boss_shapes.py)
boss_shapes.add_shape_vars(art, G.get_graph_editor(B.find_event_graph(art)), 'Rain', 'Arthur')
B.compile_blueprint(art)
boss_shapes.build_shape_fn(art, ART, 'RainShapeWave', 'Rain', 'RainLaneCount', 'SpawnLaneAt', 'Orientation', 'Index')
for c in [n for n in bb.graph(art, 'RainShapeWave').list_all_nodes() if 'SpawnLaneAt' in bb.title(n).replace(' ', '')]:
    GB(bb.graph(art, 'RainShapeWave'), 0, 900).getv('RainWarn', c, 'Warn')

# CastSwordRain: random pattern (user 2026-11-14/15), all lanes are BP_CoreLaser (warn RainWarn -> blades RainActive)
#   0 shapes     : random shape of rows + columns at once (RainShapeRows/Cols), RainWaves waves, RainWaveInterval apart
#   1 sweep / 2 safe / 3 pinch: 4 variants each, random per wave (lane_patterns.py)
#   2 safe cell  : every X lane but RainSafeX + every Y lane but RainSafeY at once -> one safe cell, new cell each wave,
#                  RainSafeWaves waves, RainWaveInterval apart
#   3 pinch      : all shown at once, outer pair fires first, then inward (staggered); center safe when odd
ed, g, e = body('CastSwordRain')
rp = g.call(ART + '.RandomArenaPoint')
chain(e, rp)
s0 = g.set('RainWave')
lit(s0, 'RainWave', 0)
chain(rp, s0)
sp = g.set('RainPattern')
chain(s0, sp)
link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=3), 'ReturnValue', sp, 'RainPattern')
so = g.set('RainOrient')
chain(sp, so)
link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=1), 'ReturnValue', so, 'RainOrient')
sr = g.set('bRainReverse')
chain(so, sr)
link(g.pure(KML + 'RandomBool'), 'ReturnValue', sr, 'bRainReverse')
chain(sr, g.call(ART + '.Evt_RainWave'))

g, ev_rain = evt('Evt_RainWave', 8200)


def lane_count_minus(g, k):
    n = g.pure(KML + 'Subtract_IntInt', B=k)
    g.getv('RainLaneCount', n, 'A')
    return n


def pat_grid(br, out):
    # shapes (user 2026-11-15 image: rows and columns at once): RainWaves waves, each a random shape
    sw = g.call(ART + '.RainShapeWave')
    link(br, out, sw, 'execute')
    repeat_timer(g, sw, 'RainWave', 'RainWaves', ev_rain, 'RainWaveInterval')


def rain_lane(gg, prev, prev_pin, orient, index, warn):
    c = gg.call(ART + '.SpawnLaneAt')
    link(prev, prev_pin, c, 'execute')
    for pname, v in (('Orientation', orient), ('Index', index), ('Warn', warn)):
        if isinstance(v, tuple):
            link(v[0], v[1], c, pname)
        elif isinstance(v, str):
            gg.getv(v, c, pname)
        else:
            lit(c, pname, v)
    return c


RAIN_CFG = dict(count='RainLaneCount', orient='RainOrient', reverse='bRainReverse', warn='RainWarn',
                step='RainSweepInterval', safe_i='RainSafeX', safe_j='RainSafeY', wave='RainWave',
                safe_waves='RainSafeWaves', interval='RainWaveInterval', variant='RainVariant', ev=ev_rain,
                lane=rain_lane, repeat_timer=repeat_timer)


def pat_sweep(br, out):
    lane_patterns.sweep(lane_patterns.Ctx(g, RAIN_CFG), br, out)


def pat_safe(br, out):
    lane_patterns.safe(lane_patterns.Ctx(g, RAIN_CFG), br, out)


def pat_pinch(br, out):
    lane_patterns.pinch(lane_patterns.Ctx(g, RAIN_CFG), br, out)


bb.int_dispatch(g, lambda: g.get('RainPattern'), 'RainPattern', [pat_grid, pat_sweep, pat_safe, pat_pinch])

# SpawnRainWave: RainPick 0 = lanes along X, 1 = along Y, 2 = both, all lanes of the wave at once
ed, g, e = body('SpawnRainWave')
pk = e
n1 = g.pure(KML + 'NotEqual_IntInt', B=1)
g.getv('RainPick', n1, 'A')
b1 = g.branch()
chain(pk, b1)
link(n1, 'ReturnValue', b1, 'Condition')
l1 = bb.counted_loop(g, 'RainLaneCount', b1)
la = g.call(ART + '.SpawnLaneAt', Orientation=0)
link(l1, 'LoopBody', la, 'execute')
link(l1, 'Index', la, 'Index')
g.getv('RainWarn', la, 'Warn')
g.row(320, 600)
n0 = g.pure(KML + 'NotEqual_IntInt', B=0)
g.getv('RainPick', n0, 'A')
b2 = g.branch()
link(l1, 'Completed', b2, 'execute')
link(b1, 'else', b2, 'execute')
link(n0, 'ReturnValue', b2, 'Condition')
l2 = bb.counted_loop(g, 'RainLaneCount', b2)
la = g.call(ART + '.SpawnLaneAt', Orientation=1)
link(l2, 'LoopBody', la, 'execute')
link(l2, 'Index', la, 'Index')
g.getv('RainWarn', la, 'Warn')

# PrepFlurry / CastFlurry -> Evt_FlurryBurst (lunge toward the player) -> Evt_FlurryHit x FlurryHits, FlurryBursts times
ed, g, e = body('CastFlurry')
s1 = g.set('FlurryAttack')
chain(e, s1)
link(e, 'Attack', s1, 'FlurryAttack')
s2 = g.set('FlurryBurst')
lit(s2, 'FlurryBurst', 0)
chain(s1, s2)
chain(s2, g.call(ART + '.Evt_FlurryBurst'))

g, ev_burst = evt('Evt_FlurryBurst', 4200)
v = g.macro('IsValid')
chain(ev_burst, v, 'then', 'exec')
g.getv('TargetActor', v, 'InputObject')
am = g.call(BASE + '.AimAtTarget')
link(v, 'Is Valid', am, 'execute')
d2 = g.pure(KML + 'Vector_Distance2D')
link(actor_loc(g, 'TargetActor'), 'ReturnValue', d2, 'V1')
link(self_loc(g), 'ReturnValue', d2, 'V2')
sub = g.pure(KML + 'Subtract_DoubleDouble')
link(d2, 'ReturnValue', sub, 'A')
g.getv('FlurryStopDist', sub, 'B')
mx0 = g.pure(KML + 'FMax', B=0.0)
link(sub, 'ReturnValue', mx0, 'A')
mn = g.pure(KML + 'FMin')
link(mx0, 'ReturnValue', mn, 'A')
g.getv('FlurryLungeMax', mn, 'B')
nrm = dir_to_target(g)
off = g.pure(KML + 'Multiply_VectorFloat')
link(nrm, 'ReturnValue', off, 'A')
link(mn, 'ReturnValue', off, 'B')
dst = g.pure(KML + 'Add_VectorVector')
link(self_loc(g), 'ReturnValue', dst, 'A')
link(off, 'ReturnValue', dst, 'B')
sdst = g.set('FlurryDest')
chain(am, sdst)
link(dst, 'ReturnValue', sdst, 'FlurryDest')
tele = bb.show_tele(g, sdst, 'then', ART, 0, location='FlurryDest', radius='FlurryRadius', duration='FlurryTele',
                    color='red')
lunge_evt = [x for x in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes() if bb.title(x).startswith('Evt_FlurryLunge')][0]
tml = g.call(KSL + 'K2_SetTimerDelegate')
chain(tele, tml)
link(lunge_evt, 'OutputDelegate', tml, 'Delegate')
g.getv('FlurryTele', tml, 'Time')

g, _ = evt('Evt_FlurryLunge', 4700)
tp = g.call('/Script/Engine.Actor.K2_TeleportTo')
chain(lunge_evt, tp)
link(g.self_(), 'self', tp, 'self')
g.getv('FlurryDest', tp, 'DestLocation')
rot = g.pure('/Script/Engine.Actor.K2_GetActorRotation')
link(g.self_(), 'self', rot, 'self')
link(rot, 'ReturnValue', tp, 'DestRotation')
fh = g.set('FlurryHit')
lit(fh, 'FlurryHit', 0)
chain(tp, fh)
chain(fh, g.call(ART + '.Evt_FlurryHit'))

g, ev_hit = evt('Evt_FlurryHit', 5000)
dc = g.call(BASE + '.DamageCircleAt')
chain(ev_hit, dc)
g.getv('FlurryAttack', dc, 'Attack')
link(self_loc(g), 'ReturnValue', dc, 'Location')
g.getv('FlurryRadius', dc, 'Radius')
more = repeat_timer(g, dc, 'FlurryHit', 'FlurryHits', ev_hit, 'FlurryHitInterval')
g.row(more.get_node_pos().x + 320, 5500)
nb = g.set('FlurryBurst')
link(more, 'else', nb, 'execute')
ai = g.pure(KML + 'Add_IntInt', B=1)
g.getv('FlurryBurst', ai, 'A')
link(ai, 'ReturnValue', nb, 'FlurryBurst')
lt = g.pure(KML + 'Less_IntInt')
g.getv('FlurryBurst', lt, 'A')
g.getv('FlurryBursts', lt, 'B')
bb2 = g.branch()
chain(nb, bb2)
link(lt, 'ReturnValue', bb2, 'Condition')
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(bb2, 'then', tm, 'execute')
link(ev_burst, 'OutputDelegate', tm, 'Delegate')
g.getv('FlurryGap', tm, 'Time')

# CastSlashStorm -> Evt_SlashLine: one random slash line every SlashStagger (telegraph), every line hits at the same moment
ed, g, e = body('CastSlashStorm')
rp = g.call(ART + '.RandomArenaPoint')
chain(e, rp)
sr0 = g.set('SlashRound')
lit(sr0, 'SlashRound', 0)
chain(rp, sr0)
rp = sr0
si = g.set('SlashIndex')
lit(si, 'SlashIndex', 0)
chain(rp, si)
chain(si, g.call(ART + '.Evt_SlashLine'))
g, ev_sl = evt('Evt_SlashLine', 6200)
pt = g.call(ART + '.RandomArenaPoint')
chain(ev_sl, pt)
dirn = g.pure(KML + 'RotateAngleAxis', InVect='1,0,0', Axis='0,0,1')
link(g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=180.0), 'ReturnValue', dirn, 'AngleDeg')
back = g.pure(KML + 'Multiply_VectorFloat')
link(dirn, 'ReturnValue', back, 'A')
hl = g.pure(KML + 'Multiply_DoubleDouble', B=-0.5)
g.getv('SlashLength', hl, 'A')
link(hl, 'ReturnValue', back, 'B')
org = g.pure(KML + 'Add_VectorVector')
link(pt, 'Point', org, 'A')
link(back, 'ReturnValue', org, 'B')
# warn = (Lines - 1 - Index) * Stagger + FinalWarn  -> all lines become active together
rem = g.pure(KML + 'Subtract_IntInt')
g.getv('SlashLines', rem, 'A')
r1 = g.pure(KML + 'Add_IntInt', B=1)
g.getv('SlashIndex', r1, 'A')
link(r1, 'ReturnValue', rem, 'B')
remf = g.pure(KML + 'Conv_IntToDouble')
link(rem, 'ReturnValue', remf, 'InInt')
wm = g.pure(KML + 'Multiply_DoubleDouble')
link(remf, 'ReturnValue', wm, 'A')
g.getv('SlashStagger', wm, 'B')
warn = g.pure(KML + 'Add_DoubleDouble')
link(wm, 'ReturnValue', warn, 'A')
g.getv('SlashFinalWarn', warn, 'B')
s = g.spawn(LASER_CLASS)
chain(pt, s)
mt = g.pure(KML + 'MakeTransform')
link(org, 'ReturnValue', mt, 'Location')
link(mt, 'ReturnValue', s, 'SpawnTransform')
lit(s, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', s, 'Core')
g.getv('SlashCoef', s, 'AttackCoef')
lit(s, 'DamageName', 'Arthur_SlashStorm')
link(org, 'ReturnValue', s, 'Origin')
link(dirn, 'ReturnValue', s, 'StartDirection')
g.getv('SlashLength', s, 'Length')
g.getv('SlashWidth', s, 'Width')
link(warn, 'ReturnValue', s, 'WarnTime')
g.getv('SlashActive', s, 'ActiveTime')
lit(s, 'RotateSpeed', 0.0)
tr = g.call(TRACK)
chain(s, tr)
link(g.self_(), 'self', tr, 'Source')
link(s, 'ReturnValue', tr, 'Effect')
sl_br = repeat_timer(g, tr, 'SlashIndex', 'SlashLines', ev_sl, 'SlashStagger')
# rounds (user 2026-11-15 '난도질도 여러 번 반복'): after the last line of a round, SlashRoundGap later the next round
ev_round = [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes() if bb.title(n).startswith('Evt_SlashRound')][0]
rt = g.call(KSL + 'K2_SetTimerDelegate')
link(sl_br, 'else', rt, 'execute')
link(ev_round, 'OutputDelegate', rt, 'Delegate')
g.getv('SlashRoundGap', rt, 'Time')
g, ev_round = evt('Evt_SlashRound', 6800)
nr = g.pure(KML + 'Add_IntInt', B=1)
g.getv('SlashRound', nr, 'A')
lt = g.pure(KML + 'Less_IntInt')
link(nr, 'ReturnValue', lt, 'A')
g.getv('SlashRounds', lt, 'B')
rb = g.branch()
chain(ev_round, rb)
link(lt, 'ReturnValue', rb, 'Condition')
sr = g.set('SlashRound')
link(rb, 'then', sr, 'execute')
link(nr, 'ReturnValue', sr, 'SlashRound')
s0 = g.set('SlashIndex')
lit(s0, 'SlashIndex', 0)
chain(sr, s0)
chain(s0, g.call(ART + '.Evt_SlashLine'))

# Reflect: On Damage Applied (after Parent) -> chance -> damage back to the attacker, heal it back
rev = G.get_graph_editor(B.find_event_graph(art))
dn = B.add_event_override(art, 'ReceiveDamageApplied', u.IntPoint(0, 3200))
need(dn, 'On Damage Applied override')
rpar = [x for x in rev.list_all_nodes() if bb.title(x) == 'Parent: On Damage Applied']
g = GB(rev, 0, 3200)
g._place(dn, True)
start = (dn, 'then')
if rpar:
    rpar[0].set_node_pos(u.IntPoint(g.x, g.y))
    g.x += 320
    if not pin(dn, 'then', True).list_connected_pins():
        link(dn, 'then', rpar[0], 'execute')
    for p in bb.output_pins(dn):
        if p not in ('then', 'OutputDelegate') and bb.has_pin(rpar[0], p) and not pin(rpar[0], p).list_connected_pins():
            link(dn, p, rpar[0], p)
    start = (rpar[0], 'then')
res_pin = [p for p in bb.output_pins(dn) if p not in ('then', 'OutputDelegate')][0]
brk = g.node(g.find_action('break', 'arcombatdamageresult'), False)
link(dn, res_pin, brk, bb.input_pins(brk)[0])
ctx = g.node(g.find_action('break', 'ardamagehitcontext'), False)
link(brk, 'HitContext', ctx, bb.input_pins(ctx)[0])
chance = g.pure(KML + 'RandomBoolWithWeight')
g.getv('ReflectChance', chance, 'Weight')
pos = g.pure(KML + 'Greater_IntInt', B=0)
link(brk, 'HealthDamage', pos, 'A')
both = g.pure(KML + 'BooleanAND')
link(chance, 'ReturnValue', both, 'A')
link(pos, 'ReturnValue', both, 'B')
av = g.macro('IsValid')
link(start[0], start[1], av, 'exec')
link(ctx, 'Attacker', av, 'InputObject')
br = g.branch()
link(av, 'Is Valid', br, 'execute')
link(both, 'ReturnValue', br, 'Condition')
dmg = g.call(COMBAT + 'ApplyCombatDamage')
link(br, 'then', dmg, 'execute')
req = g.node('Utilities|Struct|MakeARCombatDamageRequest', False)
link(g.self_(), 'self', req, 'Attacker')
link(ctx, 'Attacker', req, 'Target')
link(ctx, 'Attribute', req, 'Attribute')
amt = g.pure(KML + 'Conv_IntToDouble')
link(brk, 'HealthDamage', amt, 'InInt')
# reflected damage = Arthur's attack power x ReflectRatio (user 2026-11-15 '반사는 아서 공격력의 1배로')
sc_ = g.pure('/Script/Action_RogueLike.ARBaseCharacter.GetStatsComponent')
ap = g.pure('/Script/Action_RogueLike.ARStatsComponent.GetFinalStat', StatType='AttackPower')
link(sc_, 'ReturnValue', ap, 'self')
mul = g.pure(KML + 'Multiply_DoubleDouble')
link(ap, 'ReturnValue', mul, 'A')
g.getv('ReflectRatio', mul, 'B')
link(mul, 'ReturnValue', req, 'BaseDamage')
for k, val in (('bApplyOnHitEffects', False), ('bApplyGroggyDamage', False), ('DamageName', 'Arthur_Reflect')):
    lit(req, k, val)
link(req, 'ARCombatDamageRequest', dmg, 'Request')
heal = g.call('/Script/Action_RogueLike.ARHealthComponent.RestoreHealth')
chain(dmg, heal)
link(g.pure(GETHC), 'ReturnValue', heal, 'self')
link(amt, 'ReturnValue', heal, 'Amount')
src = g.node('Utilities|Struct|MakeARSourceInfo', False)
for k, val in (('SourceId', 'Arthur_Reflect'),):
    if bb.has_pin(src, k):
        lit(src, k, val)
link(src, bb.output_pins(src)[0], heal, 'Source')

# ---------------------------------------------------------------- windup / release
IDS = ['Slash', 'Crescent', 'Backstab', 'ShadowHand', 'StunWave', 'Feathers', 'SwordRain', 'Flurry', 'SlashStorm']
WINDUP = {'Crescent': 'PrepCrescent', 'Backstab': 'PrepBackstab', 'ShadowHand': 'PrepShadowHand', 'StunWave': 'PrepStunWave'}
WINDUP_BASE = {'Slash': 'ShowSectorTelegraph'}
RELEASE = {'Slash': 'CastSlash', 'Crescent': 'CastCrescent', 'Backstab': 'StartBackstab', 'ShadowHand': 'CastShadowHand',
           'StunWave': 'CastStunWave', 'Feathers': 'CastFeathers', 'SwordRain': 'CastSwordRain', 'Flurry': 'CastFlurry',
           'SlashStorm': 'CastSlashStorm'}


def name_dispatch(fn, table, base_table):
    ed, entry, parent = bb.override(art, fn)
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
        target = (ART + '.' + table[aid]) if aid in table else (BASE + '.' + base_table[aid]) if aid in base_table else None
        if target:
            g2 = GB(ed, br.get_node_pos().x + 320, 400 + i * 260)
            c = g2.call(target)
            link(br, 'then', c, 'execute')
            link(entry, 'Attack', c, 'Attack')
        prev = (br, 'else')
    parent.set_node_pos(u.IntPoint(g.x + 320, 0))
    link(prev[0], prev[1], parent, 'execute')


name_dispatch('OnAttackWindupStart', WINDUP, WINDUP_BASE)
name_dispatch('OnAttackRelease', RELEASE, {})

# ---------------------------------------------------------------- defaults
bb.check_pending()
B.compile_blueprint(art)
cdo = u.get_default_object(B.generated_class(art))
rows = []
for aid, mn, mx, cd, wind, rec, half, attr, coef in (
        ('Slash', 0, 250, 2.5, 0.6, 0.6, 60.0, 'Physical', 1.0),
        ('Crescent', 0, 1500, 6, 0.7, 2.6, 0.0, 'Physical', 1.0),
        ('Backstab', 300, 1200, 8, 0.5, 0.8, 50.0, 'Physical', 1.3),
        ('ShadowHand', 400, 900, 12, 0.8, 0.6, 0.0, 'Magic', 0.0),
        ('StunWave', 0, 300, 12, 0.9, 0.8, 0.0, 'Magic', 0.0),
        ('Feathers', 0, 2000, 10, 0.6, 4.5, 0.0, 'Physical', 0.6),
        ('SwordRain', 0, 2500, 12, 0.6, 1.3, 0.0, 'Physical', 1.0),
        ('Flurry', 0, 1200, 14, 0.8, 4.2, 0.0, 'Physical', 0.5),
        ('SlashStorm', 0, 2500, 14, 0.5, 1.8, 0.0, 'Physical', 1.0)):
    rows.append(dict(AttackId=aid, MinRange=float(mn), MaxRange=float(mx), Cooldown=float(cd), WindupSeconds=wind,
                     RecoverySeconds=rec, bAimOnRelease=aid == 'Slash', DamageName='Arthur_' + aid,
                     AttackPowerCoef=coef, bShowTelegraph=aid != 'Crescent', HalfAngle=half, DamageAttribute=attr))
boss_shapes.set_shapes(art, 'Rain', 9)
cdo.set_editor_property('Attacks', bb.attacks_from(wolf_bp, rows))
cdo.set_editor_property('SwordClass', B.generated_class(sword))
cdo.set_editor_property('CrescentClass', CRESCENT_CLASS)
cdo.set_editor_property('ProjectileClass', CRESCENT_CLASS)
try:
    cdo.get_editor_property('sprite').set_editor_property('source_flipbook', TEMP_FB)
except Exception as ex:
    log('arthur sprite: ' + str(ex))
B.compile_blueprint(art)
errs = bb.errors(art)
need(not errs, 'arthur errors ' + str(errs))
need(A.save_loaded_asset(art, False), 'save arthur')
log('BP_Boss_Arthur saved, attacks ' + str([str(a.get_editor_property('AttackId')) for a in cdo.get_editor_property('Attacks')]))
log('done')
