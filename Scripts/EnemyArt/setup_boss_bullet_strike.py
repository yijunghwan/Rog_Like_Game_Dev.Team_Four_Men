"""Unreal Editor Python (editor closed): user-made bullet patterns for boss skills (2026-11-15, user '탄막류도 할 수 있게
따로나 같이').

New actor Base/BP_BossBulletWave (one volley, fires after its own Delay, then destroys itself) + BP_BossBase BulletStrike +
the boss OnAttackRelease hook extended: GridStrike -> BulletStrike -> Branch(grid used OR bullets used) -> else old routing.
A skill listed in both sheets fires both.
Data (per boss CDO, one entry per row of sheet '탄막'; rows with the same pattern number form one pattern):
  BulletPatIds (Int[] pattern number), BulletPatSkills (Name[] AttackId), BulletPatTime (s), BulletPatCount, BulletPatStart (deg),
  BulletPatSpread (deg; >= 360 = full ring, else a fan centred on the start angle), BulletPatSpeed, BulletPatAim (Bool[]: start angle
  is relative to the player direction, else to +X), BulletPatRepeat (Int[]), BulletPatGap (s between repeats), BulletPatRotate (deg added
  per repeat = spirals), BulletPatRange (Real, max distance, default 2000).
BulletStrike(Attack) -> bUsed: rows whose skill = AttackId; none -> false. Otherwise one random row decides the pattern
number; every row of that number (and skill) spawns Repeat waves: Delay = Time + r * Gap, Start = Start + r * Rotate.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, A, KML, KSL, ARR, GPS, BPS, TRACK, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BulletStrike]'
P = Path(u.Paths.project_dir()).resolve()
BOSSES = ('Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur')
bk = P / ('Saved/BulletStrikeBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Base/BP_BossBase',) + BOSSES:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
VEC = bb.types()
REAL, INT, BOOL = bb.T('real'), bb.T('int'), bb.T('bool')
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
ENEMY_T = B.get_object_reference_type(B.generated_class(base_bp))
ATTACK_T = bb.pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
PROJ = B.generated_class(bb.load(BPS + 'Base/BP_EnemyProjectile'))
WAVE_PATH = BPS + 'Base/BP_BossBulletWave'


def ops(g):
    def op(name, a, b):
        n = g.pure(KML + name)
        lits = []
        for pn, v in (('A', a), ('B', b)):
            if isinstance(v, tuple):
                link(v[0], v[1], n, pn)
            elif isinstance(v, str):
                g.getv(v, n, pn)
            else:
                lits.append((pn, v))
        for pn, v in lits:
            bb.lit_later(n, pn, v)
        return (n, 'ReturnValue')
    return op


# ================================================================ BP_BossBulletWave
if A.does_asset_exist(WAVE_PATH):
    wave = bb.load(WAVE_PATH)
else:
    wave = bb.recreate(WAVE_PATH, u.Actor)
    wev = bb.remove_default_events(wave)
    for n, t, d in (('Boss', ENEMY_T, ''), ('BulletAttack', ATTACK_T, ''), ('Count', INT, 8), ('StartAngle', REAL, 0),
                    ('Spread', REAL, 360), ('Speed', REAL, 600), ('MaxDistance', REAL, 2000), ('bAim', BOOL, 'false'),
                    ('Delay', REAL, 0.1), ('Height', REAL, 36)):
        bb.add_var(wave, wev, n, t, d, 'BulletWave', editable=True, expose=True)
    wev.add_custom_event_node('Evt_Fire')
    B.add_event_override(wave, 'ReceiveBeginPlay', u.IntPoint(0, 0))
    B.compile_blueprint(wave)
    wev = G.get_graph_editor(B.find_event_graph(wave))
    bp_ev = [n for n in wev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event'][0]
    fire = [n for n in wev.list_all_nodes() if bb.title(n).splitlines()[0].strip() == 'Evt_Fire'][0]
    g = GB(wev, 0, 0)
    op = ops(g)
    g._place(bp_ev, True)
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    chain(bp_ev, tm)
    link(fire, 'OutputDelegate', tm, 'Delegate')
    mx = op('FMax', 'Delay', 0.01)
    link(mx[0], mx[1], tm, 'Time')
    g.row(0, 500)
    g._place(fire, True)
    iv = g.macro('IsValid')
    chain(fire, iv, 'then', 'exec')
    g.getv('Boss', iv, 'InputObject')
    # base direction: toward the player (bAim) or +X
    bl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    g.getv('Boss', bl, 'self')
    pp = g.pure(GPS + 'GetPlayerPawn', PlayerIndex=0)
    pl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(pp, 'ReturnValue', pl, 'self')
    sub = g.pure(KML + 'Subtract_VectorVector')
    link(pl, 'ReturnValue', sub, 'A')
    link(bl, 'ReturnValue', sub, 'B')
    sbv = g.pure(KML + 'BreakVector')
    link(sub, 'ReturnValue', sbv, 'InVec')
    flat = g.pure(KML + 'MakeVector', Z=0.0)
    link(sbv, 'X', flat, 'X')
    link(sbv, 'Y', flat, 'Y')
    nrm = g.pure(KML + 'Normal')
    link(flat, 'ReturnValue', nrm, 'A')
    pv = g.pure(KSL + 'IsValid')
    link(pp, 'ReturnValue', pv, 'Object')
    useaim = g.pure(KML + 'BooleanAND')
    g.getv('bAim', useaim, 'A')
    link(pv, 'ReturnValue', useaim, 'B')
    base_dir = g.pure(KML + 'SelectVector', B='1,0,0')
    link(nrm, 'ReturnValue', base_dir, 'A')
    link(useaim, 'ReturnValue', base_dir, 'bPickA')
    # angle k: ring if Spread >= 359.9 else fan around StartAngle
    lp = g.macro('ForLoop')
    link(iv, 'Is Valid', lp, 'execute')
    lit(lp, 'FirstIndex', 0)
    last = op('Subtract_IntInt', 'Count', 1)
    link(last[0], last[1], lp, 'LastIndex')
    kd = g.pure(KML + 'Conv_IntToDouble')
    link(lp, 'Index', kd, 'InInt')
    cd = g.pure(KML + 'Conv_IntToDouble')
    g.getv('Count', cd, 'InInt')
    ring_a = op('Add_DoubleDouble', 'StartAngle', op('Multiply_DoubleDouble', (kd, 'ReturnValue'), op('SafeDivide', 360.0, (cd, 'ReturnValue'))))
    denom = op('FMax', op('Subtract_DoubleDouble', (cd, 'ReturnValue'), 1.0), 1.0)
    fan_a = op('Add_DoubleDouble', op('Subtract_DoubleDouble', 'StartAngle', op('Multiply_DoubleDouble', 'Spread', 0.5)),
               op('Multiply_DoubleDouble', 'Spread', op('SafeDivide', (kd, 'ReturnValue'), denom)))
    isring = op('GreaterEqual_DoubleDouble', 'Spread', 359.9)
    ang = g.pure(KML + 'SelectFloat')
    link(ring_a[0], ring_a[1], ang, 'A')
    link(fan_a[0], fan_a[1], ang, 'B')
    link(isring[0], isring[1], ang, 'bPickA')
    dirv = g.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
    link(base_dir, 'ReturnValue', dirv, 'InVect')
    link(ang, 'ReturnValue', dirv, 'AngleDeg')
    sp = g.spawn(PROJ)
    link(lp, 'LoopBody', sp, 'execute')
    gf = g.pure(BASE + '.GetFloorLocation')
    g.getv('Boss', gf, 'self')
    g.getv('Height', gf, 'Offset')
    mt = g.pure(KML + 'MakeTransform')
    link(gf, 'Location', mt, 'Location')
    link(mt, 'ReturnValue', sp, 'SpawnTransform')
    lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
    g.getv('BulletAttack', sp, 'Attack')
    g.getv('Boss', sp, 'Source')
    link(dirv, 'ReturnValue', sp, 'Facing')
    g.getv('Speed', sp, 'speed')
    g.getv('MaxDistance', sp, 'MaxDistance')
    if bb.has_pin(sp, 'BurnCoef'):
        lit(sp, 'BurnCoef', 0.0)
    tr = g.call(TRACK)
    chain(sp, tr)
    g.getv('Boss', tr, 'Source')
    link(sp, 'ReturnValue', tr, 'Effect')
    de = g.call('/Script/Engine.Actor.K2_DestroyActor')
    link(lp, 'Completed', de, 'execute')
    de2 = g.call('/Script/Engine.Actor.K2_DestroyActor')
    link(iv, 'Is Not Valid', de2, 'execute')
    bb.check_pending()
    B.compile_blueprint(wave)
    need(not bb.errors(wave), 'wave errors: ' + str(bb.errors(wave)))
    need(u.EditorAssetLibrary.save_loaded_asset(wave, False), 'save wave')
    log('BP_BossBulletWave built')
WAVE = B.generated_class(wave)

# ================================================================ BossBase BulletStrike
boss = bb.load(BPS + 'Base/BP_BossBase')
BOSS = bb.cls_path(boss)
need(not G.get_graph_editor_by_name(boss, 'BulletStrike'), 'already built')
for rel in BOSSES:
    taken = [str(v) for v in B.list_member_variable_names(bb.load(BPS + rel)) if str(v).startswith('BulletPat')]
    need(not taken, rel + ' already has ' + str(taken))
ev = G.get_graph_editor(B.find_event_graph(boss))
for n, t, d, e_ in (('BulletPatIds', B.get_array_type(INT), '', True), ('BulletPatSkills', B.get_array_type(bb.T('name')), '', True),
                    ('BulletPatTime', B.get_array_type(REAL), '', True), ('BulletPatCount', B.get_array_type(INT), '', True),
                    ('BulletPatStart', B.get_array_type(REAL), '', True), ('BulletPatSpread', B.get_array_type(REAL), '', True),
                    ('BulletPatSpeed', B.get_array_type(REAL), '', True), ('BulletPatAim', B.get_array_type(BOOL), '', True),
                    ('BulletPatRepeat', B.get_array_type(INT), '', True), ('BulletPatGap', B.get_array_type(REAL), '', True),
                    ('BulletPatRotate', B.get_array_type(REAL), '', True), ('BulletPatRange', REAL, 2000, True),
                    ('BulletPatPickList', B.get_array_type(INT), '', False), ('BulletPatPickId', INT, 0, False)):
    bb.add_var(boss, ev, n, t, d, 'Boss', editable=e_)
bb.new_function(boss, 'BulletStrike', (('Attack', ATTACK_T),), (('bUsed', BOOL),))
B.compile_blueprint(boss)
ed = bb.graph(boss, 'BulletStrike')
g = GB(ed, 0, 0)
op = ops(g)
e = g._place(bb.entry_of(ed), True)
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(e, 'Attack', brk, bb.input_pins(brk)[0])
aid = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
clr = g.call(ARR + 'Array_Clear')
chain(e, clr)
g.getv('BulletPatPickList', clr, 'TargetArray')
fe = g.macro('ForEachLoop')
chain(clr, fe, 'then', 'Exec')
g.getv('BulletPatSkills', fe, 'Array')
eq = g.pure(KML + 'EqualEqual_NameName')
link(fe, 'Array Element', eq, 'A')
link(brk, aid, eq, 'B')
b1 = g.branch()
link(fe, 'LoopBody', b1, 'execute')
link(eq, 'ReturnValue', b1, 'Condition')
ad = g.call(ARR + 'Array_Add')
link(b1, 'then', ad, 'execute')
g.getv('BulletPatPickList', ad, 'TargetArray')
link(fe, 'Array Index', ad, 'NewItem')
ln = g.pure(ARR + 'Array_Length')
g.getv('BulletPatPickList', ln, 'TargetArray')
has = op('Greater_IntInt', (ln, 'ReturnValue'), 0)
b2 = g.branch()
link(fe, 'Completed', b2, 'execute')
link(has[0], has[1], b2, 'Condition')
r0 = bb.result_of(ed)
link(b2, 'else', r0, 'execute')
lit(r0, 'bUsed', False)
rnd = g.pure(ARR + 'Array_Random')
g.getv('BulletPatPickList', rnd, 'TargetArray')
gid = g.pure(ARR + 'Array_Get')
g.getv('BulletPatIds', gid, 'TargetArray')
link(rnd, 'OutItem', gid, 'Index')
spk = g.set('BulletPatPickId')
link(b2, 'then', spk, 'execute')
link(gid, bb.output_pins(gid)[0], spk, 'BulletPatPickId')
# every row of that pattern (same id, same skill)
fe2 = g.macro('ForEachLoop')
chain(spk, fe2, 'then', 'Exec')
g.getv('BulletPatPickList', fe2, 'Array')
row = (fe2, 'Array Element')


def at(arr):
    n = g.pure(ARR + 'Array_Get')
    g.getv(arr, n, 'TargetArray')
    link(row[0], row[1], n, 'Index')
    return (n, bb.output_pins(n)[0])


same = op('EqualEqual_IntInt', at('BulletPatIds'), 'BulletPatPickId')
b3 = g.branch()
link(fe2, 'LoopBody', b3, 'execute')
link(same[0], same[1], b3, 'Condition')
rep = g.macro('ForLoop')
link(b3, 'then', rep, 'execute')
lit(rep, 'FirstIndex', 0)
rl = op('Subtract_IntInt', op('Max', at('BulletPatRepeat'), 1), 1)
link(rl[0], rl[1], rep, 'LastIndex')
rd = g.pure(KML + 'Conv_IntToDouble')
link(rep, 'Index', rd, 'InInt')
delay = op('Add_DoubleDouble', at('BulletPatTime'), op('Multiply_DoubleDouble', (rd, 'ReturnValue'), at('BulletPatGap')))
start = op('Add_DoubleDouble', at('BulletPatStart'), op('Multiply_DoubleDouble', (rd, 'ReturnValue'), at('BulletPatRotate')))
sw = g.spawn(WAVE)
link(rep, 'LoopBody', sw, 'execute')
loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', loc, 'self')
mt = g.pure(KML + 'MakeTransform')
link(loc, 'ReturnValue', mt, 'Location')
link(mt, 'ReturnValue', sw, 'SpawnTransform')
lit(sw, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', sw, 'Boss')
link(e, 'Attack', sw, 'BulletAttack')
for pn, src in (('Count', at('BulletPatCount')), ('StartAngle', start), ('Spread', at('BulletPatSpread')), ('Speed', at('BulletPatSpeed')),
                ('bAim', at('BulletPatAim')), ('Delay', delay)):
    link(src[0], src[1], sw, pn)
g.getv('BulletPatRange', sw, 'MaxDistance')
tr = g.call(TRACK)
chain(sw, tr)
link(g.self_(), 'self', tr, 'Source')
link(sw, 'ReturnValue', tr, 'Effect')
r1 = ed.add_return_node()
link(fe2, 'Completed', r1, 'execute')
lit(r1, 'bUsed', True)
bb.check_pending()
B.compile_blueprint(boss)
need(not bb.errors(boss), 'BossBase errors: ' + str(bb.errors(boss)))
need(u.EditorAssetLibrary.save_loaded_asset(boss, False), 'save BossBase')
log('BossBase BulletStrike')

# ================================================================ hook: GridStrike -> BulletStrike -> Branch(OR)
for rel in BOSSES:
    bp = bb.load(BPS + rel)
    red = bb.graph(bp, 'OnAttackRelease')
    if [n for n in red.list_all_nodes() if 'BulletStrike' in bb.title(n).replace(' ', '')]:
        continue
    gs = [n for n in red.list_all_nodes() if 'GridStrike' in bb.title(n).replace(' ', '')]
    need(len(gs) == 1, rel + ' GridStrike node')
    gs = gs[0]
    br = bb.pin(gs, 'then', True).list_connected_pins()[0].get_owning_node()
    entry = bb.entry_of(red)
    p = gs.get_node_pos()
    g = GB(red, p.x + 30, p.y + 260)
    bs = g.call(BOSS + '.BulletStrike')
    link(entry, 'Attack', bs, 'Attack')
    bb.pin(gs, 'then', True).break_pin_links()
    link(gs, 'then', bs, 'execute')
    link(bs, 'then', br, 'execute')
    bb.pin(br, 'Condition').break_pin_links()
    orr = g.pure(KML + 'BooleanOR')
    link(gs, 'bUsed', orr, 'A')
    link(bs, 'bUsed', orr, 'B')
    link(orr, 'ReturnValue', br, 'Condition')
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors: ' + str(bb.errors(bp)))
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
    log(rel + ' hooked')
log('done')
