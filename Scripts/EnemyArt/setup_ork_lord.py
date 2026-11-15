"""Unreal Editor Python (editor closed): create BP_Boss_OrkLord (+ BP_OrkTotem) from the 2026-11-14 confirmed rules.

New assets only (Blueprints/Ch2). No C++ / BP_EnemyBase / BP_BossBase / AI loop changes. All numbers are
placeholder Instance Editable variables (category OrkLord / Totem).

BP_Boss_OrkLord (parent BP_BossBase). Attacks: Fire, Water, Wind, Lightning, Earth, Totem.
  windup  -> Prep<Element>(Attack)   release -> Cast<Element>(Attack) -> phase 2: StartComboCast(element index)
  Fire     : ring FireRingCount(12) shots at 360/12 apart, FireVolleys(4) volleys, each volley start +15 deg,
             FireProjectile with burn (FireBurnCoef). Evt_FireVolley timer loop.
  Water    : WaterCount random arena points: circle telegraph (prep) -> DamageCircleAt + SpawnGroundZone slow (cast)
  Wind     : TornadoCount random points (telegraph) -> SpawnTornado, random straight direction
  Lightning: LightningCount random points (telegraph) -> DamageCircleAt + Stun if the target is inside,
             LightningRepeats strikes in a row (new points, LightningRepeatGap + LightningRepeatWarn apart)
  Earth    : EarthCount projectiles from self toward the player, random within +-EarthSpread/2 (shotgun, FireAtAngle),
             one fan telegraph (BP_EnemyTelegraph) over the spread
  Totem    : phase 1 one random empty slot, phase 2 every empty slot of 3 (TotemSlots), RegisterSummon
  Combo    : after a cast, ComboExtraP1 (phase 1) / ComboExtraP2 (phase 2) more random elements, each different from
             the previous one: Prep now, Cast after ComboCastDelay (2026-11-14: 1페 2개, 2페 3개)
BP_OrkTotem (parent AARBaseEnemy, no AI): while alive, one random global debuff on the player
  (CooldownReduction flat / ManaRecoveryPerSecond % / AttackSpeed %), plus a ground zone around it whose
  debuff depends on its slot (0 AttackPower, 1 SpellPower, 2 MagicDefense) while the player stands inside.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, A, KML, KSL, ARR, GPS, STATS, COMBAT, TRACK, BPS, log, need, link, lit, chain, pin, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[OrkLord]'
LORD_PATH, TOTEM_PATH = BPS + 'Ch2/BP_Boss_OrkLord', BPS + 'Ch2/BP_OrkTotem'
ELEMENTS = ['Fire', 'Water', 'Wind', 'Lightning', 'Earth']

VEC = bb.types()
REAL, INT, BOOL, NAME = bb.T('real'), bb.T('int'), bb.T('bool'), bb.T('name')
ACTOR = B.get_object_reference_type(u.Actor)
base_bp, boss_bp, wolf_bp = bb.load(BPS + 'Base/BP_EnemyBase'), bb.load(BPS + 'Base/BP_BossBase'), bb.load(BPS + 'Ch1/BP_Boss_Wolf')
BASE, BOSS = bb.cls_path(base_bp), bb.cls_path(boss_bp)
ATTACK_T = pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
probe = G.get_graph_editor(B.find_event_graph(wolf_bp)).add_call_function_node(STATS + 'RemoveStatModifier')
HANDLE_T = pin(probe, 'Handle').get_pin_type()
TEMPLATE = u.get_default_object(B.generated_class(wolf_bp)).get_editor_property('Attacks')[0].export_text()
GROUND_ZONE = B.generated_class(bb.load(BPS + 'Base/BP_GroundZone'))
TELE_SECTOR = B.generated_class(bb.load(BPS + 'Base/BP_EnemyTelegraph'))
TEMP_FB = u.load_asset('/Game/Game/Objects/Characters/Enemies/Data/FB_Enemy_Temp')

# ================================================================ BP_OrkTotem
totem = bb.recreate(TOTEM_PATH, u.load_class(None, '/Script/Action_RogueLike.ARBaseEnemy'))
tev = bb.remove_default_events(totem)
for name, t, d, exp in (('TotemKind', INT, 0, True), ('Lord', ACTOR, '', True), ('ZoneRadius', REAL, 250, False),
                        ('ZonePercent', REAL, -20, False), ('GlobalCooldownFlat', REAL, -20, False),
                        ('GlobalManaRegenPercent', REAL, -50, False), ('GlobalAttackSpeedPercent', REAL, -30, False),
                        ('Player', ACTOR, '', False), ('GlobalHandle', HANDLE_T, '', False), ('ZoneHandle', HANDLE_T, '', False),
                        ('bZoneApplied', BOOL, 'false', False), ('ZoneActor', ACTOR, '', False), ('GlobalPick', INT, 0, False)):
    bb.add_var(totem, tev, name, t, d, 'Totem', editable=True, expose=exp)
B.compile_blueprint(totem)
TOTEM = bb.cls_path(totem)


def stat_apply(gb, prev, target_var, stat, op, value_var, handle_var, hud='Debuff'):
    ap = gb.call(STATS + 'ApplyStatModifier')
    link(prev[0], prev[1], ap, 'execute')
    spec = gb.node('Utilities|Struct|MakeARStatModifierSpec', False)
    lit(spec, 'StatType', stat)
    lit(spec, 'Operation', op)
    gb.getv(value_var, spec, 'Value')
    try:
        lit(spec, 'HUDDisplay', hud)
    except RuntimeError:
        pass
    link(spec, 'ARStatModifierSpec', ap, 'Spec')
    gb.getv(target_var, ap, 'Target')
    st = gb.set(handle_var)
    chain(ap, st)
    link(ap, 'ReturnValue', st, handle_var)
    return st


# BeginPlay: Player, zone visual, random global debuff
gb = GB(tev, 0, 0)
ev = B.add_event_override(totem, 'ReceiveBeginPlay', u.IntPoint(0, 0))
need(ev, 'totem BeginPlay')
gb._place(ev, True)
sp = gb.set('Player')
chain(ev, sp)
link(gb.pure(GPS + 'GetPlayerCharacter', PlayerIndex=0), 'ReturnValue', sp, 'Player')
zs = gb.spawn(GROUND_ZONE)
chain(sp, zs)
mt = gb.pure(KML + 'MakeTransform')
link(mt, 'ReturnValue', zs, 'SpawnTransform')
loc = gb.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(gb.self_(), 'self', loc, 'self')
link(loc, 'ReturnValue', mt, 'Location')
gb.getv('ZoneRadius', zs, 'Radius')
for pname, val in (('Lifetime', 99999.0), ('BaseDamage', 0.0), ('ZoneColor', '(R=0.6,G=0.1,B=0.8,A=0.35)')):
    if bb.has_pin(zs, pname):
        lit(zs, pname, val)
zset = gb.set('ZoneActor')
chain(zs, zset)
link(zs, 'ReturnValue', zset, 'ZoneActor')


def make_global(stat, op, var):
    def build(br, out):
        stat_apply(gb, (br, out), 'Player', stat, op, var, 'GlobalHandle')
    return build


pick = gb.set('GlobalPick')
chain(zset, pick)
link(gb.pure(KML + 'RandomIntegerInRange', Min=0, Max=2), 'ReturnValue', pick, 'GlobalPick')
head, _ = bb.int_dispatch(gb, lambda: gb.get('GlobalPick'), 'GlobalPick', [
    make_global('CooldownReduction', 'Flat', 'GlobalCooldownFlat'),
    make_global('ManaRecoveryPerSecond', 'AdditivePercent', 'GlobalManaRegenPercent'),
    make_global('AttackSpeed', 'AdditivePercent', 'GlobalAttackSpeedPercent')])
chain(pick, head)

# Tick: zone debuff by kind while the player is inside
gb.row(0, 1400)
tk = B.add_event_override(totem, 'ReceiveTick', u.IntPoint(0, 1400))
gb._place(tk, True)
vb = gb.macro('IsValid')
chain(tk, vb, 'then', 'exec')
gb.getv('Player', vb, 'InputObject')
dist = gb.pure(KML + 'Vector_Distance2D')
pl = gb.pure('/Script/Engine.Actor.K2_GetActorLocation')
gb.getv('Player', pl, 'self')
link(pl, 'ReturnValue', dist, 'V1')
sl = gb.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(gb.self_(), 'self', sl, 'self')
link(sl, 'ReturnValue', dist, 'V2')
le = gb.pure(KML + 'LessEqual_DoubleDouble')
link(dist, 'ReturnValue', le, 'A')
gb.getv('ZoneRadius', le, 'B')
inside = gb.branch()
link(vb, 'Is Valid', inside, 'execute')
link(le, 'ReturnValue', inside, 'Condition')
# inside & not applied -> apply by kind
na = gb.branch()
link(inside, 'then', na, 'execute')
gb.getv('bZoneApplied', na, 'Condition')
seta = gb.set('bZoneApplied')
lit(seta, 'bZoneApplied', True)
link(na, 'else', seta, 'execute')


def make_zone(stat):
    def build(br, out):
        stat_apply(gb, (br, out), 'Player', stat, 'AdditivePercent', 'ZonePercent', 'ZoneHandle')
    return build


head, _ = bb.int_dispatch(gb, lambda: gb.get('TotemKind'), 'TotemKind',
                          [make_zone('AttackPower'), make_zone('SpellPower'), make_zone('MagicDefense')])
chain(seta, head)
# outside & applied -> remove
gb.row(900, 2000)
oa = gb.branch()
link(inside, 'else', oa, 'execute')
gb.getv('bZoneApplied', oa, 'Condition')
rm = gb.call(STATS + 'RemoveStatModifier')
link(oa, 'then', rm, 'execute')
gb.getv('Player', rm, 'Target')
gb.getv('ZoneHandle', rm, 'Handle')
clr = gb.set('bZoneApplied')
lit(clr, 'bZoneApplied', False)
chain(rm, clr)

# EndPlay: remove both debuffs, destroy zone
gb.row(0, 2600)
ep = B.add_event_override(totem, 'ReceiveEndPlay', u.IntPoint(0, 2600))
gb._place(ep, True)
r1 = gb.call(STATS + 'RemoveStatModifier')
chain(ep, r1)
gb.getv('Player', r1, 'Target')
gb.getv('GlobalHandle', r1, 'Handle')
r2 = gb.call(STATS + 'RemoveStatModifier')
chain(r1, r2)
gb.getv('Player', r2, 'Target')
gb.getv('ZoneHandle', r2, 'Handle')
zv = gb.macro('IsValid')
chain(r2, zv, 'then', 'exec')
gb.getv('ZoneActor', zv, 'InputObject')
zd = gb.call('/Script/Engine.Actor.K2_DestroyActor')
link(zv, 'Is Valid', zd, 'execute')
gb.getv('ZoneActor', zd, 'self')

# Death -> destroy (EndPlay cleans up)
gb.row(0, 3200)
de = B.add_event_override(totem, 'ReceiveCharacterDeath', u.IntPoint(0, 3200))
gb._place(de, True)
dd = gb.call('/Script/Engine.Actor.K2_DestroyActor')
chain(de, dd)
link(gb.self_(), 'self', dd, 'self')

B.compile_blueprint(totem)
tcdo = u.get_default_object(B.generated_class(totem))
try:
    sc = tcdo.get_editor_property('stats_component')
    stats = dict(sc.get_editor_property('BaseStats'))
    log('totem base stats before: ' + str({str(k): v for k, v in stats.items()}))
    stats[u.ARStatType.MAX_HEALTH] = 300.0
    sc.set_editor_property('BaseStats', stats)
except Exception as e:
    log('totem stats: ' + str(e))
try:
    tcdo.get_editor_property('sprite').set_editor_property('source_flipbook', TEMP_FB)
except Exception as e:
    log('totem sprite: ' + str(e))
bb.check_pending()
need(not bb.errors(totem), 'totem errors ' + str(bb.errors(totem)))
need(A.save_loaded_asset(totem, False), 'save totem')
log('BP_OrkTotem saved')

# ================================================================ BP_Boss_OrkLord
lord = bb.recreate(LORD_PATH, B.generated_class(boss_bp))
lev = bb.remove_default_events(lord)
VARS = [
    ('ArenaRadius', REAL, 900), ('ArenaMinRadius', REAL, 150), ('bHomeSet', BOOL, 'false'), ('HomeLocation', VEC, ''),
    ('HomeFloorZ', REAL, 0),
    ('FireRingCount', INT, 18), ('FireScale', REAL, 0.6), ('FireVolleys', INT, 4), ('FireVolleyInterval', REAL, 0.4), ('FireVolleyAngleStep', REAL, 15),
    ('FireSpeed', REAL, 600), ('FireMaxDistance', REAL, 1500), ('FireHeight', REAL, 36), ('FireBurnCoef', REAL, 0.2),
    ('FireTelegraphRadius', REAL, 400), ('FireVolleyIndex', INT, 0), ('FireBaseDirection', VEC, ''), ('FireAttack', ATTACK_T, ''),
    ('WaterCount', INT, 8), ('WaterRadius', REAL, 200), ('WaterSlowPercent', REAL, -40), ('WaterZoneLifetime', REAL, 3),
    ('WaterPoints', B.get_array_type(VEC), ''),
    ('TornadoCount', INT, 4), ('TornadoPoints', B.get_array_type(VEC), ''),
    ('LightningCount', INT, 8), ('LightningRadius', REAL, 150), ('LightningStun', REAL, 1.0),
    ('LightningRepeats', INT, 3), ('LightningRepeatGap', REAL, 0.4), ('LightningRepeatWarn', REAL, 0.8),
    ('LightningIndex', INT, 0), ('LightningAttack', ATTACK_T, ''),
    ('LightningPoints', B.get_array_type(VEC), ''),
    ('ScatterOffset', REAL, 0), ('ScatterJitter', REAL, 80), ('EarthCount', INT, 12), ('EarthSpread', REAL, 60), ('EarthRepeats', INT, 3), ('EarthRepeatGap', REAL, 0.3),
    ('EarthRepeatWarn', REAL, 0.4), ('EarthIndex', INT, 0), ('EarthAttack', ATTACK_T, ''), ('EarthSpeed', REAL, 700), ('EarthMaxDistance', REAL, 1200), ('EarthHeight', REAL, 36),
    ('EarthTeleWidth', REAL, 60), ('EarthAngles', B.get_array_type(REAL), ''), ('EarthBaseDir', VEC, ''),
    ('FireTeleInner', REAL, 120),
    ('CurseCount', INT, 3), ('CurseRadius', REAL, 300), ('CurseLifetime', REAL, 6), ('CurseDamageCoef', REAL, 0.2),
    ('CurseInterval', REAL, 0.5), ('CurseStamina', REAL, 10), ('CursePoints', B.get_array_type(VEC), ''),
    ('CurseActive', B.get_array_type(VEC), ''), ('CurseEndTime', REAL, 0),
    ('CurseTimer', bb.struct_t(u.TimerHandle.static_struct()), ''),
    ('TotemRingRadius', REAL, 500), ('TotemSlots', B.get_array_type(ACTOR), ''),
    ('ComboCastDelay', REAL, 0.6), ('ComboExtraP1', INT, 1), ('ComboExtraP2', INT, 2), ('ComboRemaining', INT, 0),
    ('ComboLast', INT, 0), ('ComboIndex', INT, 0), ('ComboAttack', ATTACK_T, ''),
    ('ElementIds', B.get_array_type(NAME), ''),
]
for name, t, d in VARS:
    bb.add_var(lord, lev, name, t, d, 'OrkLord')
B.compile_blueprint(lord)
LORD = bb.cls_path(lord)


def fn(name, inputs=(), outputs=()):
    ed = bb.new_function(lord, name, inputs, outputs)
    return ed


# ---------------------------------------------------------------- RandomArenaPoint -> Point
ed = fn('RandomArenaPoint', outputs=(('Point', VEC),))
B.compile_blueprint(lord)
ed = bb.graph(lord, 'RandomArenaPoint')
gb = GB(ed, 0, 0)
en = gb._place(bb.entry_of(ed), True)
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
fl = gb.pure(BASE + '.GetFloorLocation', Offset=18.0)
bv = gb.pure(KML + 'BreakVector')
link(fl, 'Location', bv, 'InVec')
link(bv, 'Z', sz, 'HomeFloorZ')
sb = gb.set('bHomeSet')
lit(sb, 'bHomeSet', True)
chain(sz, sb)
ret = gb._place(bb.result_of(ed), True)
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

# ---------------------------------------------------------------- Prep/Cast functions (signature first, then bodies)
bb.build_show_tele(lord, BASE)
ATK = (('Attack', ATTACK_T),)
bb.build_even_arena_point(lord, LORD)
for el in ELEMENTS:
    fn('Prep' + el, ATK + (('TeleTime', REAL),))
    fn('Cast' + el, ATK)
fn('PrepCurse', ATK + (('TeleTime', REAL),))
fn('CastCurse', ATK)
fn('CastTotem')
fn('SpawnTotemSlot', (('Slot', INT),))
fn('StartComboCast', (('Element', INT),))
fn('SpawnFireball')
fn('ComboStep')
cev = G.get_graph_editor(B.find_event_graph(lord))
fire_evt = cev.add_custom_event_node('Evt_FireVolley')
combo_evt = cev.add_custom_event_node('Evt_ComboCast')
for _n in ('Evt_LightningAgain', 'Evt_LightningPrep', 'Evt_LightningStrike', 'Evt_EarthAgain', 'Evt_EarthPrep',
           'Evt_EarthStrike'):
    cev.add_custom_event_node(_n)
curse_evt = cev.add_custom_event_node('Evt_CurseTick')
B.compile_blueprint(lord)


def body(name):
    ed = bb.graph(lord, name)
    g = GB(ed, 0, 0)
    e = g._place(bb.entry_of(ed), True)
    return ed, g, e


def scatter_prep(el, points_var, count_var, radius_var, color):
    ed, g, e = body('Prep' + el)
    clr = g.call(ARR + 'Array_Clear')
    chain(e, clr)
    g.getv(points_var, clr, 'TargetArray')
    so = g.set('ScatterOffset')
    chain(clr, so)
    link(g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=360.0), 'ReturnValue', so, 'ScatterOffset')
    lp = g.macro('ForLoop')
    chain(so, lp)
    lit(lp, 'FirstIndex', 0)
    sub = g.pure(KML + 'Subtract_IntInt', B=1)
    g.getv(count_var, sub, 'A')
    link(sub, 'ReturnValue', lp, 'LastIndex')
    # even spread over the arena (sunflower layout + small jitter), user 2026-11-15
    rp = g.call(LORD + '.EvenArenaPoint')
    link(lp, 'LoopBody', rp, 'execute')
    link(lp, 'Index', rp, 'Index')
    g.getv(count_var, rp, 'Count')
    g.getv('ScatterOffset', rp, 'Offset')
    add = g.call(ARR + 'Array_Add')
    chain(rp, add)
    g.getv(points_var, add, 'TargetArray')
    link(rp, 'Point', add, 'NewItem')
    bb.show_tele(g, add, 'then', LORD, 0, location=(rp, 'Point'), radius=radius_var, duration=(e, 'TeleTime'), color=color)


scatter_prep('Water', 'WaterPoints', 'WaterCount', 'WaterRadius', 'blue')
scatter_prep('Lightning', 'LightningPoints', 'LightningCount', 'LightningRadius', 'yellow')
scatter_prep('Wind', 'TornadoPoints', 'TornadoCount', 'TornadoRadius', 'green')
scatter_prep('Curse', 'CursePoints', 'CurseCount', 'CurseRadius', 'purple')

# CastCurse: damage zones at the telegraphed points + stamina drain checked by Evt_CurseTick while they last
ed, g, e = body('CastCurse')
fe = g.macro('ForEachLoop')
chain(e, fe, 'then', 'Exec')
g.getv('CursePoints', fe, 'Array')
gz = g.call(BASE + '.SpawnGroundZone')
link(fe, 'LoopBody', gz, 'execute')
link(fe, 'Array Element', gz, 'Location')
g.getv('CurseRadius', gz, 'Radius')
g.getv('CurseLifetime', gz, 'Lifetime')
g.getv('CurseDamageCoef', gz, 'DamageCoef')
g.getv('CurseInterval', gz, 'DamageInterval')
for pname, val in (('DamageName', 'OrkLord_Curse'), ('DamageAttribute', 'Magic'),
                   ('ZoneColor', '(R=0.55,G=0.1,B=0.8,A=0.45)'), ('SlowPercent', 0.0)):
    if bb.has_pin(gz, pname):
        lit(gz, pname, val)
g.row(320, 500)
ca = g.set('CurseActive')
link(fe, 'Completed', ca, 'execute')
g.getv('CursePoints', ca, 'CurseActive')
ce = g.set('CurseEndTime')
chain(ca, ce)
nt = g.pure(KML + 'Add_DoubleDouble')
link(g.pure(GPS + 'GetTimeSeconds'), 'ReturnValue', nt, 'A')
g.getv('CurseLifetime', nt, 'B')
link(nt, 'ReturnValue', ce, 'CurseEndTime')
ct = g.call(KSL + 'K2_ClearAndInvalidateTimerHandle')
chain(ce, ct)
g.getv('CurseTimer', ct, 'Handle')
st = g.call(KSL + 'K2_SetTimerDelegate', bLooping=True)
chain(ct, st)
cd = g.node(g.find_action('createevent'), False)
B.set_create_delegate_function(cd, 'Evt_CurseTick')
link(cd, 'OutputDelegate', st, 'Delegate')
g.getv('CurseInterval', st, 'Time')
sv = g.set('CurseTimer')
chain(st, sv)
link(st, 'ReturnValue', sv, 'CurseTimer')

# Evt_CurseTick: expired -> stop; else the player inside any active zone loses CurseStamina
cev = G.get_graph_editor(B.find_event_graph(lord))
curse_evt = [n for n in cev.list_all_nodes() if bb.title(n).startswith('Evt_CurseTick')][0]
g = GB(cev, 0, 3600)
g._place(curse_evt, True)
ex = g.pure(KML + 'Greater_DoubleDouble')
link(g.pure(GPS + 'GetTimeSeconds'), 'ReturnValue', ex, 'A')
g.getv('CurseEndTime', ex, 'B')
eb = g.branch()
chain(curse_evt, eb)
link(ex, 'ReturnValue', eb, 'Condition')
stop = g.call(KSL + 'K2_ClearAndInvalidateTimerHandle')
link(eb, 'then', stop, 'execute')
g.getv('CurseTimer', stop, 'Handle')
tv = g.macro('IsValid')
link(eb, 'else', tv, 'exec')
g.getv('TargetActor', tv, 'InputObject')
fe = g.macro('ForEachLoop')
link(tv, 'Is Valid', fe, 'Exec')
g.getv('CurseActive', fe, 'Array')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
d2 = g.pure(KML + 'Vector_Distance2D')
link(tl, 'ReturnValue', d2, 'V1')
link(fe, 'Array Element', d2, 'V2')
le = g.pure(KML + 'LessEqual_DoubleDouble')
link(d2, 'ReturnValue', le, 'A')
g.getv('CurseRadius', le, 'B')
ib = g.branch()
link(fe, 'LoopBody', ib, 'execute')
link(le, 'ReturnValue', ib, 'Condition')
drain = g.call('/Script/Action_RogueLike.ARResourceBlueprintLibrary.TryConsumeStamina')
link(ib, 'then', drain, 'execute')
g.getv('TargetActor', drain, 'Target')
g.getv('CurseStamina', drain, 'Amount')
src = g.node('Utilities|Struct|MakeARSourceInfo', False)
link(src, bb.output_pins(src)[0], drain, 'Source')

# PrepFire: ring around self (projectiles burst outward)
ed, g, e = body('PrepFire')
al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', al, 'self')
bb.show_tele(g, e, 'then', LORD, 1, location=(al, 'ReturnValue'), radius='FireTelegraphRadius', inner='FireTeleInner',
             duration=(e, 'TeleTime'), color='orange')

# PrepEarth: pick the random angles now and show each shot direction as a box lane
ed, g, e = body('PrepEarth')
# shotgun toward the player (user 2026-11-15): aim, then random angles within +-EarthSpread/2 of that direction
am = g.call(BASE + '.AimAtTarget')
chain(e, am)
sb = g.set('EarthBaseDir')
chain(am, sb)
g.getv('AttackDirection', sb, 'EarthBaseDir')
clr = g.call(ARR + 'Array_Clear')
chain(sb, clr)
g.getv('EarthAngles', clr, 'TargetArray')
lp = bb.counted_loop(g, 'EarthCount', clr)
half = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
g.getv('EarthSpread', half, 'A')
neg = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
link(half, 'ReturnValue', neg, 'A')
ang = g.pure(KML + 'RandomFloatInRange')
link(neg, 'ReturnValue', ang, 'Min')
link(half, 'ReturnValue', ang, 'Max')
add = g.call(ARR + 'Array_Add')
link(lp, 'LoopBody', add, 'execute')
g.getv('EarthAngles', add, 'TargetArray')
link(ang, 'ReturnValue', add, 'NewItem')
gi = g.pure(ARR + 'Array_Get')
g.getv('EarthAngles', gi, 'TargetArray')
link(lp, 'Index', gi, 'Index')
dr = g.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
g.getv('EarthBaseDir', dr, 'InVect')
link(gi, bb.output_pins(gi)[0], dr, 'AngleDeg')
al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', al, 'self')
# fan telegraph over the whole spread (user 2026-11-15 '전조선 각각 하지 말고 퍼지는 범위에 부채꼴'):
# BP_EnemyTelegraph (Radius EarthMaxDistance, HalfAngle EarthSpread/2) living TeleTime, not tied to the attack action
g.row(g.x + 320, 0)
ft = g.spawn(TELE_SECTOR)
link(lp, 'Completed', ft, 'execute')
gf = g.pure(BASE + '.GetFloorLocation', Offset=2.0)
mt = g.pure(KML + 'MakeTransform')
link(gf, 'Location', mt, 'Location')
link(mt, 'ReturnValue', ft, 'SpawnTransform')
lit(ft, 'CollisionHandlingOverride', 'AlwaysSpawn')
g.getv('EarthMaxDistance', ft, 'Radius')
link(half, 'ReturnValue', ft, 'HalfAngle')
g.getv('EarthBaseDir', ft, 'Facing')
link(e, 'TeleTime', ft, 'Duration')
ls = g.call('/Script/Engine.Actor.SetLifeSpan')
chain(ft, ls)
link(ft, 'ReturnValue', ls, 'self')
link(e, 'TeleTime', ls, 'InLifespan')

# CastWater
ed, g, e = body('CastWater')
fe = g.macro('ForEachLoop')
chain(e, fe, 'then', 'Exec')
g.getv('WaterPoints', fe, 'Array')
dc = g.call(BASE + '.DamageCircleAt')
link(fe, 'LoopBody', dc, 'execute')
link(e, 'Attack', dc, 'Attack')
link(fe, 'Array Element', dc, 'Location')
g.getv('WaterRadius', dc, 'Radius')
gz = g.call(BASE + '.SpawnGroundZone')
chain(dc, gz)
link(fe, 'Array Element', gz, 'Location')
g.getv('WaterRadius', gz, 'Radius')
g.getv('WaterZoneLifetime', gz, 'Lifetime')
for pname, val in (('DamageCoef', 0.0), ('DamageInterval', 1.0), ('DamageName', 'OrkLord_WaterZone'),
                   ('DamageAttribute', 'Magic'), ('ZoneColor', '(R=0.2,G=0.55,B=1.0,A=0.4)')):
    if bb.has_pin(gz, pname):
        lit(gz, pname, val)
g.getv('WaterSlowPercent', gz, 'SlowPercent')

# CastLightning
ed, g, e = body('CastLightning')
sla = g.set('LightningAttack')
chain(e, sla)
link(e, 'Attack', sla, 'LightningAttack')
fe = g.macro('ForEachLoop')
chain(sla, fe, 'then', 'Exec')
g.getv('LightningPoints', fe, 'Array')
dc = g.call(BASE + '.DamageCircleAt')
link(fe, 'LoopBody', dc, 'execute')
link(e, 'Attack', dc, 'Attack')
link(fe, 'Array Element', dc, 'Location')
g.getv('LightningRadius', dc, 'Radius')
tv = g.macro('IsValid')
chain(dc, tv, 'then', 'exec')
g.getv('TargetActor', tv, 'InputObject')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
d2 = g.pure(KML + 'Vector_Distance2D')
link(tl, 'ReturnValue', d2, 'V1')
link(fe, 'Array Element', d2, 'V2')
le = g.pure(KML + 'LessEqual_DoubleDouble')
link(d2, 'ReturnValue', le, 'A')
g.getv('LightningRadius', le, 'B')
ib = g.branch()
link(tv, 'Is Valid', ib, 'execute')
link(le, 'ReturnValue', ib, 'Condition')
cc = g.call(COMBAT + 'ApplyCrowdControl', CCType='Stun', bAffectedByTenacity=True)
link(ib, 'then', cc, 'execute')
g.getv('TargetActor', cc, 'Target')
g.getv('LightningStun', cc, 'Duration')
# repeat: LightningRepeats strikes in a row (user 2026-11-15 '번개는 3번 연속'), each with new points + telegraph
g.row(g.x + 320, 900)
nx = g.pure(KML + 'Add_IntInt', B=1)
g.getv('LightningIndex', nx, 'A')
more = g.pure(KML + 'Less_IntInt')
link(nx, 'ReturnValue', more, 'A')
g.getv('LightningRepeats', more, 'B')
rb = g.branch()
link(fe, 'Completed', rb, 'execute')
link(more, 'ReturnValue', rb, 'Condition')
si = g.set('LightningIndex')
link(rb, 'then', si, 'execute')
link(nx, 'ReturnValue', si, 'LightningIndex')
chain(si, g.call(LORD + '.Evt_LightningAgain'))
s0 = g.set('LightningIndex')
lit(s0, 'LightningIndex', 0)
link(rb, 'else', s0, 'execute')

cev = G.get_graph_editor(B.find_event_graph(lord))
ev_again, ev_prep, ev_strike = [[n for n in cev.list_all_nodes() if bb.title(n).startswith(x)][0]
                                for x in ('Evt_LightningAgain', 'Evt_LightningPrep', 'Evt_LightningStrike')]
g = GB(cev, 0, 9000)
g._place(ev_again, True)
t1 = g.call(KSL + 'K2_SetTimerDelegate')
chain(ev_again, t1)
link(ev_prep, 'OutputDelegate', t1, 'Delegate')
g.getv('LightningRepeatGap', t1, 'Time')
g.row(0, 9400)
g._place(ev_prep, True)
pl = g.call(LORD + '.PrepLightning')
chain(ev_prep, pl)
g.getv('LightningAttack', pl, 'Attack')
g.getv('LightningRepeatWarn', pl, 'TeleTime')
t2 = g.call(KSL + 'K2_SetTimerDelegate')
chain(pl, t2)
link(ev_strike, 'OutputDelegate', t2, 'Delegate')
g.getv('LightningRepeatWarn', t2, 'Time')
g.row(0, 9800)
g._place(ev_strike, True)
cs = g.call(LORD + '.CastLightning')
chain(ev_strike, cs)
g.getv('LightningAttack', cs, 'Attack')

# CastWind
ed, g, e = body('CastWind')
fe = g.macro('ForEachLoop')
chain(e, fe, 'then', 'Exec')
g.getv('TornadoPoints', fe, 'Array')
st = g.call(BASE + '.SpawnTornado')
link(fe, 'LoopBody', st, 'execute')
link(fe, 'Array Element', st, 'Location')
dr = g.pure(KML + 'RotateAngleAxis', InVect='1,0,0', Axis='0,0,1')
link(g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=360.0), 'ReturnValue', dr, 'AngleDeg')
link(dr, 'ReturnValue', st, 'MoveDir')
for var, pname in (('TornadoMoveSpeed', 'MoveSpeed'), ('TornadoPullSpeed', 'PullSpeed'), ('TornadoPullRadius', 'PullRadius'),
                   ('TornadoRadius', 'Radius'), ('TornadoLifetime', 'Lifetime'), ('TornadoDamageCoef', 'DamageCoef'),
                   ('TornadoColor', 'ZoneColor')):
    g.getv(var, st, pname)
for pname, val in (('DamageInterval', 0.5), ('DamageName', 'OrkLord_Wind'), ('DamageAttribute', 'Magic')):
    if bb.has_pin(st, pname):
        lit(st, pname, val)

# CastEarth
ed, g, e = body('CastEarth')
sea = g.set('EarthAttack')
chain(e, sea)
link(e, 'Attack', sea, 'EarthAttack')
sd = g.set('AttackDirection')
chain(sea, sd)
g.getv('EarthBaseDir', sd, 'AttackDirection')
fe = g.macro('ForEachLoop')
chain(sd, fe, 'then', 'Exec')
g.getv('EarthAngles', fe, 'Array')
fa = g.call(BASE + '.FireAtAngle')
link(fe, 'LoopBody', fa, 'execute')
link(e, 'Attack', fa, 'Attack')
g.getv('EarthSpeed', fa, 'Speed')
g.getv('EarthMaxDistance', fa, 'MaxDistance')
g.getv('EarthHeight', fa, 'Height')
link(fe, 'Array Element', fa, 'AngleOffset')
# repeat (user 2026-11-15 '오크 토속성도 3회 반복'): new aim + fan telegraph + volley, EarthRepeats in total
nx = g.pure(KML + 'Add_IntInt', B=1)
g.getv('EarthIndex', nx, 'A')
more = g.pure(KML + 'Less_IntInt')
link(nx, 'ReturnValue', more, 'A')
g.getv('EarthRepeats', more, 'B')
rb = g.branch()
link(fe, 'Completed', rb, 'execute')
link(more, 'ReturnValue', rb, 'Condition')
si = g.set('EarthIndex')
link(rb, 'then', si, 'execute')
link(nx, 'ReturnValue', si, 'EarthIndex')
chain(si, g.call(LORD + '.Evt_EarthAgain'))
s0 = g.set('EarthIndex')
lit(s0, 'EarthIndex', 0)
link(rb, 'else', s0, 'execute')
cev = G.get_graph_editor(B.find_event_graph(lord))
ev_ea, ev_ep, ev_es = [[n for n in cev.list_all_nodes() if bb.title(n).splitlines()[0].strip() == x][0]
                       for x in ('Evt_EarthAgain', 'Evt_EarthPrep', 'Evt_EarthStrike')]
g = GB(cev, 0, 10400)
g._place(ev_ea, True)
t1 = g.call(KSL + 'K2_SetTimerDelegate')
chain(ev_ea, t1)
link(ev_ep, 'OutputDelegate', t1, 'Delegate')
g.getv('EarthRepeatGap', t1, 'Time')
g.row(0, 10800)
g._place(ev_ep, True)
pe = g.call(LORD + '.PrepEarth')
chain(ev_ep, pe)
g.getv('EarthAttack', pe, 'Attack')
g.getv('EarthRepeatWarn', pe, 'TeleTime')
t2 = g.call(KSL + 'K2_SetTimerDelegate')
chain(pe, t2)
link(ev_es, 'OutputDelegate', t2, 'Delegate')
g.getv('EarthRepeatWarn', t2, 'Time')
g.row(0, 11200)
g._place(ev_es, True)
ce = g.call(LORD + '.CastEarth')
chain(ev_es, ce)
g.getv('EarthAttack', ce, 'Attack')

# CastFire -> save, Evt_FireVolley
ed, g, e = body('CastFire')
s1 = g.set('FireAttack')
chain(e, s1)
link(e, 'Attack', s1, 'FireAttack')
s2 = g.set('FireBaseDirection')
chain(s1, s2)
g.getv('AttackDirection', s2, 'FireBaseDirection')
s3 = g.set('FireVolleyIndex')
lit(s3, 'FireVolleyIndex', 0)
chain(s2, s3)
cv = g.call(LORD + '.Evt_FireVolley')
chain(s3, cv)

# Evt_FireVolley (event graph)
cev = G.get_graph_editor(B.find_event_graph(lord))
fire_evt = [n for n in cev.list_all_nodes() if bb.title(n).startswith('Evt_FireVolley')][0]
g = GB(cev, 0, 0)
g._place(fire_evt, True)
lp = g.macro('ForLoop')
chain(fire_evt, lp)
lit(lp, 'FirstIndex', 0)
sub = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('FireRingCount', sub, 'A')
link(sub, 'ReturnValue', lp, 'LastIndex')
sa = g.set('AttackDirection')
link(lp, 'LoopBody', sa, 'execute')
rot = g.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
g.getv('FireBaseDirection', rot, 'InVect')
cnt = g.pure(KML + 'Conv_IntToDouble')
g.getv('FireRingCount', cnt, 'InInt')
stp = g.pure(KML + 'SafeDivide', A=360.0)
link(cnt, 'ReturnValue', stp, 'B')
idx = g.pure(KML + 'Conv_IntToDouble')
link(lp, 'Index', idx, 'InInt')
m1 = g.pure(KML + 'Multiply_DoubleDouble')
link(idx, 'ReturnValue', m1, 'A')
link(stp, 'ReturnValue', m1, 'B')
vi = g.pure(KML + 'Conv_IntToDouble')
g.getv('FireVolleyIndex', vi, 'InInt')
m2 = g.pure(KML + 'Multiply_DoubleDouble')
link(vi, 'ReturnValue', m2, 'A')
g.getv('FireVolleyAngleStep', m2, 'B')
ad = g.pure(KML + 'Add_DoubleDouble')
link(m1, 'ReturnValue', ad, 'A')
link(m2, 'ReturnValue', ad, 'B')
link(ad, 'ReturnValue', rot, 'AngleDeg')
link(rot, 'ReturnValue', sa, 'AttackDirection')
# own copy of BP_EnemyBase.FireProjectile with Scale = FireScale (user 2026-11-14 '화염구는 크기를 줄이고 개수를 늘리고')
fp = g.call(LORD + '.SpawnFireball')
chain(sa, fp)
g.row(320, 600)
inc = g.set('FireVolleyIndex')
link(lp, 'Completed', inc, 'execute')
ai = g.pure(KML + 'Add_IntInt', B=1)
g.getv('FireVolleyIndex', ai, 'A')
link(ai, 'ReturnValue', inc, 'FireVolleyIndex')
lt = g.pure(KML + 'Less_IntInt')
g.getv('FireVolleyIndex', lt, 'A')
g.getv('FireVolleys', lt, 'B')
mb = g.branch()
chain(inc, mb)
link(lt, 'ReturnValue', mb, 'Condition')
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(mb, 'then', tm, 'execute')
link(fire_evt, 'OutputDelegate', tm, 'Delegate')
g.getv('FireVolleyInterval', tm, 'Time')
rs = g.set('AttackDirection')
link(mb, 'else', rs, 'execute')
g.getv('FireBaseDirection', rs, 'AttackDirection')

# SpawnFireball = FireProjectile copy (SpawnActor ProjectileClass at GetFloorLocation(FireHeight), Scale FireScale,
#   Attack/Source/Facing/speed/MaxDistance/BurnCoef from Fire vars) -> TrackEnemyEffect
ed, g, e = body('SpawnFireball')
sp = g.node('Game|SpawnActorfromClass')
chain(e, sp)
g.getv('ProjectileClass', sp, 'Class')
need(bb.has_pin(sp, 'BurnCoef'), 'projectile spawn pins: ' + str(bb.input_pins(sp)))
gf = g.pure(BASE + '.GetFloorLocation')
g.getv('FireHeight', gf, 'Offset')
mv = g.pure(KML + 'MakeVector')
for c in ('X', 'Y', 'Z'):
    g.getv('FireScale', mv, c)
mt = g.pure(KML + 'MakeTransform')
link(gf, 'Location', mt, 'Location')
link(mv, 'ReturnValue', mt, 'Scale')
link(mt, 'ReturnValue', sp, 'SpawnTransform')
lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', sp, 'Source')
g.getv('AttackDirection', sp, 'Facing')
for var, pname in (('FireAttack', 'Attack'), ('FireSpeed', 'speed'), ('FireMaxDistance', 'MaxDistance'), ('FireBurnCoef', 'BurnCoef')):
    g.getv(var, sp, pname)
tr = g.call(TRACK)
chain(sp, tr)
link(g.self_(), 'self', tr, 'Source')
link(sp, 'ReturnValue', tr, 'Effect')

# CastTotem
ed, g, e = body('CastTotem')
rs = g.call(ARR + 'Array_Resize')
chain(e, rs)
g.getv('TotemSlots', rs, 'TargetArray')
lit(rs, 'Size', 3)
pb = g.branch()
chain(rs, pb)
g.getv('bPhase2', pb, 'Condition')
lp = g.macro('ForLoop')
link(pb, 'then', lp, 'execute')
lit(lp, 'FirstIndex', 0)
lit(lp, 'LastIndex', 2)
s_all = g.call(LORD + '.SpawnTotemSlot')
link(lp, 'LoopBody', s_all, 'execute')
link(lp, 'Index', s_all, 'Slot')
s_one = g.call(LORD + '.SpawnTotemSlot')
link(pb, 'else', s_one, 'execute')
link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=2), 'ReturnValue', s_one, 'Slot')

# SpawnTotemSlot(Slot)
ed, g, e = body('SpawnTotemSlot')
gt = g.pure(ARR + 'Array_Get')
g.getv('TotemSlots', gt, 'TargetArray')
link(e, 'Slot', gt, 'Index')
v = g.macro('IsValid')
chain(e, v, 'then', 'exec')
item_pin = [p for p in gt.list_all_pins() if not gt.find_input_pin(str(p.get_pin_name())).is_valid()][0]
link(gt, str(item_pin.get_pin_name()), v, 'InputObject')
rp = g.call(LORD + '.RandomArenaPoint')
link(v, 'Is Not Valid', rp, 'execute')
sp = g.spawn(B.generated_class(totem))
chain(rp, sp)
lit(sp, 'CollisionHandlingOverride', 'AdjustIfPossibleButAlwaysSpawn')
loc = g.pure(KML + 'Add_VectorVector')
g.getv('HomeLocation', loc, 'A')
off = g.pure(KML + 'RotateAngleAxis', InVect='1,0,0', Axis='0,0,1')
sang = g.pure(KML + 'Conv_IntToDouble')
link(e, 'Slot', sang, 'InInt')
mang = g.pure(KML + 'Multiply_DoubleDouble', B=120.0)
link(sang, 'ReturnValue', mang, 'A')
aang = g.pure(KML + 'Add_DoubleDouble', B=90.0)
link(mang, 'ReturnValue', aang, 'A')
link(aang, 'ReturnValue', off, 'AngleDeg')
sc = g.pure(KML + 'Multiply_VectorFloat')
link(off, 'ReturnValue', sc, 'A')
g.getv('TotemRingRadius', sc, 'B')
link(sc, 'ReturnValue', loc, 'B')
mt = g.pure(KML + 'MakeTransform')
link(loc, 'ReturnValue', mt, 'Location')
link(mt, 'ReturnValue', sp, 'SpawnTransform')
link(e, 'Slot', sp, 'TotemKind')
link(g.self_(), 'self', sp, 'Lord')
aset = g.call(ARR + 'Array_Set', bSizeToFit=True)
chain(sp, aset)
g.getv('TotemSlots', aset, 'TargetArray')
link(e, 'Slot', aset, 'Index')
link(sp, 'ReturnValue', aset, 'Item')
reg = g.call(BOSS + '.RegisterSummon')
chain(aset, reg)
link(sp, 'ReturnValue', reg, 'Summon')

# StartComboCast(Element): extra casts after the first one = ComboExtraP1 (phase 1) / ComboExtraP2 (phase 2)
#   (user 2026-11-14: '1페에 2개 캐스팅 2페에 3개 캐스팅'), each a different element from the previous cast
ed, g, e = body('StartComboCast')
sr = g.set('ComboRemaining')
chain(e, sr)
sel = g.pure(KML + 'SelectInt')
g.getv('ComboExtraP2', sel, 'A')
g.getv('ComboExtraP1', sel, 'B')
g.getv('bPhase2', sel, 'bPickA')
link(sel, 'ReturnValue', sr, 'ComboRemaining')
sl = g.set('ComboLast')
chain(sr, sl)
link(e, 'Element', sl, 'ComboLast')
chain(sl, g.call(LORD + '.ComboStep'))

# ComboStep: ComboRemaining > 0 -> -1 -> pick element != ComboLast -> find its attack data -> Prep now -> Evt_ComboCast
ed, g, e = body('ComboStep')
gt0 = g.pure(KML + 'Greater_IntInt', B=0)
g.getv('ComboRemaining', gt0, 'A')
pb = g.branch()
chain(e, pb)
link(gt0, 'ReturnValue', pb, 'Condition')
dec = g.set('ComboRemaining')
link(pb, 'then', dec, 'execute')
sub = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('ComboRemaining', sub, 'A')
link(sub, 'ReturnValue', dec, 'ComboRemaining')
si = g.set('ComboIndex')
chain(dec, si)
r4 = g.pure(KML + 'RandomIntegerInRange', Min=1, Max=len(ELEMENTS) - 1)
ad = g.pure(KML + 'Add_IntInt')
g.getv('ComboLast', ad, 'A')
link(r4, 'ReturnValue', ad, 'B')
md = g.pure(KML + 'Percent_IntInt', B=len(ELEMENTS))
link(ad, 'ReturnValue', md, 'A')
link(md, 'ReturnValue', si, 'ComboIndex')
fe = g.macro('ForEachLoop')
chain(si, fe, 'then', 'Exec')
g.getv('Attacks', fe, 'Array')
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(fe, 'Array Element', brk, bb.input_pins(brk)[0])
idp = [p for p in bb.output_pins(brk) if p.startswith('AttackId')][0]
gid = g.pure(ARR + 'Array_Get')
g.getv('ElementIds', gid, 'TargetArray')
g.getv('ComboIndex', gid, 'Index')
gid_out = bb.output_pins(gid)[0]
eqn = g.pure(KML + 'EqualEqual_NameName')
link(brk, idp, eqn, 'A')
link(gid, gid_out, eqn, 'B')
mb = g.branch()
link(fe, 'LoopBody', mb, 'execute')
link(eqn, 'ReturnValue', mb, 'Condition')
sa = g.set('ComboAttack')
link(mb, 'then', sa, 'execute')
link(fe, 'Array Element', sa, 'ComboAttack')
g.row(320, 700)


def prep_call(k):
    def build(br, out):
        c = g.call(LORD + '.Prep' + ELEMENTS[k])
        link(br, out, c, 'execute')
        g.getv('ComboAttack', c, 'Attack')
        g.getv('ComboCastDelay', c, 'TeleTime')
    return build


head, _ = bb.int_dispatch(g, lambda: g.get('ComboIndex'), 'ComboIndex', [prep_call(k) for k in range(len(ELEMENTS))])
link(fe, 'Completed', head, 'execute')
go = g.call(LORD + '.Evt_ComboCast')
for n in [n for n in ed.list_all_nodes() if bb.title(n).startswith('Prep')]:
    link(n, 'then', go, 'execute')

# Evt_ComboCast (event graph): Delay(ComboCastDelay) -> Cast<ComboIndex>(ComboAttack) -> ComboLast = ComboIndex -> ComboStep
cev = G.get_graph_editor(B.find_event_graph(lord))
combo_evt = [n for n in cev.list_all_nodes() if bb.title(n).startswith('Evt_ComboCast')][0]
g = GB(cev, 0, 1200)
g._place(combo_evt, True)
dl = g.call(KSL + 'Delay')
chain(combo_evt, dl)
g.getv('ComboCastDelay', dl, 'Duration')


combo_casts = []


def cast_call(k):
    def build(br, out):
        c = g.call(LORD + '.Cast' + ELEMENTS[k])
        link(br, out, c, 'execute')
        g.getv('ComboAttack', c, 'Attack')
        combo_casts.append(c)
    return build


head, _ = bb.int_dispatch(g, lambda: g.get('ComboIndex'), 'ComboIndex', [cast_call(k) for k in range(len(ELEMENTS))])
chain(dl, head)
g.row(g.x + 320, 1200)
cl = g.set('ComboLast')
g.getv('ComboIndex', cl, 'ComboLast')
for c in combo_casts:
    link(c, 'then', cl, 'execute')
chain(cl, g.call(LORD + '.ComboStep'))


# ---------------------------------------------------------------- OnAttackWindupStart / OnAttackRelease overrides
def name_dispatch(ed, entry, parent, ids, build_case):
    g = GB(ed, 320, 0)
    brk = g.node(g.find_action('break', 'enemyattack'), False)
    link(entry, 'Attack', brk, bb.input_pins(brk)[0])
    idp = [p for p in bb.output_pins(brk) if p.startswith('AttackId')][0]
    pin(entry, 'then', True).break_pin_links()
    prev = (entry, 'then')
    for i, aid in enumerate(ids):
        eq = g.pure(KML + 'EqualEqual_NameName', B=aid)
        link(brk, idp, eq, 'A')
        br = g.branch()
        link(*prev, br, 'execute')
        link(eq, 'ReturnValue', br, 'Condition')
        g2 = GB(ed, br.get_node_pos().x + 320, 400 + i * 300)
        build_case(g2, br, aid)
        prev = (br, 'else')
    parent.set_node_pos(u.IntPoint(g.x + 320, 0))
    link(*prev, parent, 'execute')


ed, en, par = bb.override(lord, 'OnAttackWindupStart')


def windup_case(g2, br, aid):
    if aid == 'Totem':
        return
    c = g2.call(LORD + '.Prep' + aid)
    link(br, 'then', c, 'execute')
    link(en, 'Attack', c, 'Attack')
    link(bb.windup_time(g2, en, 'Attack', BASE), 'Result', c, 'TeleTime')


name_dispatch(ed, en, par, ELEMENTS + ['Totem', 'Curse'], windup_case)

ed, en, par = bb.override(lord, 'OnAttackRelease')


def release_case(g2, br, aid):
    if aid == 'Totem':
        c = g2.call(LORD + '.CastTotem')
        link(br, 'then', c, 'execute')
        return
    if aid == 'Curse':
        c = g2.call(LORD + '.CastCurse')
        link(br, 'then', c, 'execute')
        link(en, 'Attack', c, 'Attack')
        return
    c = g2.call(LORD + '.Cast' + aid)
    link(br, 'then', c, 'execute')
    link(en, 'Attack', c, 'Attack')
    cc = g2.call(LORD + '.StartComboCast', Element=ELEMENTS.index(aid))
    chain(c, cc)


name_dispatch(ed, en, par, ELEMENTS + ['Totem', 'Curse'], release_case)

# ---------------------------------------------------------------- defaults
B.compile_blueprint(lord)
cdo = u.get_default_object(B.generated_class(lord))
rows = []
for aid, cd, wind, rec in (('Fire', 7, 0.9, 1.0), ('Water', 6, 0.9, 0.8), ('Wind', 7, 0.8, 0.8),
                           ('Lightning', 6, 0.9, 0.8), ('Earth', 5, 0.6, 0.6), ('Totem', 18, 0.8, 0.8),
                           ('Curse', 9, 0.9, 0.8)):
    rows.append(dict(AttackId=aid, MinRange=0.0, MaxRange=2500.0, Cooldown=float(cd), WindupSeconds=wind,
                     RecoverySeconds=rec, bAimOnRelease=False, DamageName='OrkLord_' + aid, AttackPowerCoef=1.0,
                     bShowTelegraph=True, HalfAngle=0.0, DamageAttribute='Magic'))
cdo.set_editor_property('Attacks', bb.attacks_from(wolf_bp, rows))
cdo.set_editor_property('ElementIds', ELEMENTS)
for k, v in (('TornadoRadius', 250.0), ('TornadoPullRadius', 500.0)):
    try:
        cdo.set_editor_property(k, v)
    except Exception as ex:
        log(f'{k}: {ex}')
try:
    cdo.get_editor_property('sprite').set_editor_property('source_flipbook', TEMP_FB)
except Exception as ex:
    log('lord sprite: ' + str(ex))
B.compile_blueprint(lord)
bb.check_pending()
errs = bb.errors(lord)
need(not errs, 'lord errors ' + str(errs))
need(A.save_loaded_asset(lord, False), 'save lord')
log('BP_Boss_OrkLord saved, attacks ' + str([str(a.get_editor_property('AttackId')) for a in cdo.get_editor_property('Attacks')]))
log('done')
