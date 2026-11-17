"""Unreal Editor Python (editor closed): new boss skills added onto the existing BPs (2026-11-15, user
'아서 쪽에 발자국 지연 폭발로 플레이어 자리에 전조 깔고 거기서 검이 올라오는 거로 3연속',
'코어 쪽에 아서 검의 비처럼 구역에 폭발이랑 수렴 레이저 추가 따로따로').

Boss BPs only, in place (backup). No BP_EnemyBase / C++ / AI loop changes. Each skill is a new Attacks row
(bShowTelegraph off, own boss telegraphs) routed by a Branch(AttackId == ...) inserted in OnAttackRelease right after
ClearWindupTelegraph. Re-run after setup_dungeon_core.py / setup_arthur.py rebuild those BPs.

Arthur  SwordSpike : SpikeCount (3) marks at the player's position every SpikeInterval: circle telegraph (SpikeWarn)
                     -> blades rise there = DamageCircleAt(SpikeRadius) SpikeWarn later (no blade art yet).
Core    ZoneBlast  : lines of chained circles around the core with sword-rain patterns (see core_zone_lines.py).
Core    Converge   : ConvergeCount lasers start ConvergeDist away around the player's position (evenly, random
                     rotation) and point through it (BP_CoreLaser, no rotation), ConvergeWaves waves (re-aimed).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from core_zone_lines import build_zone_lines, set_zone_shapes  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, log, need, link, lit, chain, pin, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Addons]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/BossAddonsBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Final/BP_Boss_Arthur', 'Ch3/BP_Boss_DungeonCore'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
log('backup ' + str(bk))

VEC = bb.types()
REAL, INT, BOOL = bb.T('real'), bb.T('int'), bb.T('bool')
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
wolf_bp = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
ATTACK_T = pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()


def evg(bp):
    return G.get_graph_editor(B.find_event_graph(bp))


def event(bp, name, y):
    ev = evg(bp)
    n = [x for x in ev.list_all_nodes() if bb.title(x).startswith(name)][0]
    g = GB(ev, 0, y)
    g._place(n, True)
    return g, n


def body(bp, name):
    ed = bb.graph(bp, name)
    g = GB(ed, 0, 0)
    return ed, g, g._place(bb.entry_of(ed), True)


def repeat_timer(g, after, index_var, limit, event_node, interval_var, after_pin='then'):
    inc = g.set(index_var)
    chain(after, inc, after_pin)
    ai = g.pure(KML + 'Add_IntInt', B=1)
    g.getv(index_var, ai, 'A')
    link(ai, 'ReturnValue', inc, index_var)
    lt = g.pure(KML + 'Less_IntInt')
    g.getv(index_var, lt, 'A')
    if isinstance(limit, str):
        g.getv(limit, lt, 'B')
    else:
        link(limit[0], limit[1], lt, 'B')
    br = g.branch()
    chain(inc, br)
    link(lt, 'ReturnValue', br, 'Condition')
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(br, 'then', tm, 'execute')
    link(event_node, 'OutputDelegate', tm, 'Delegate')
    g.getv(interval_var, tm, 'Time')
    return br


def actor_loc(g, var):
    al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    g.getv(var, al, 'self')
    return al


def self_loc(g):
    al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    return al


def add_attack(bp, **f):
    cdo = u.get_default_object(B.generated_class(bp))
    attacks = list(cdo.get_editor_property('Attacks'))
    need(f['AttackId'] not in [str(a.get_editor_property('AttackId')) for a in attacks], 'attack exists ' + f['AttackId'])
    new = bb.attacks_from(wolf_bp, [f])[0]
    attacks.append(new)
    attacks.sort(key=lambda a: -float(a.get_editor_property('Cooldown')))
    cdo.set_editor_property('Attacks', attacks)


def route_release(bp, owner_cls, attack_id, cast_fn):
    ed = bb.graph(bp, 'OnAttackRelease')
    entry = bb.entry_of(ed)
    clear = [n for n in ed.list_all_nodes() if 'ClearWindupTelegraph' in bb.title(n).replace(' ', '')]
    head = clear[0] if clear else entry
    nxt = list(bb.pin(head, 'then', True).list_connected_pins())
    p = head.get_node_pos()
    g = GB(ed, p.x + 60, p.y - 600 - 300 * len([n for n in ed.list_all_nodes() if 'Branch' in bb.title(n)]) % 900)
    brk = g.node(g.find_action('break', 'enemyattack'), False)
    link(entry, 'Attack', brk, bb.input_pins(brk)[0])
    idp = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
    eq = g.pure(KML + 'EqualEqual_NameName', B=attack_id)
    link(brk, idp, eq, 'A')
    br = g.branch()
    bb.pin(head, 'then', True).break_pin_links()
    link(head, 'then', br, 'execute')
    link(eq, 'ReturnValue', br, 'Condition')
    c = g.call(owner_cls + '.' + cast_fn)
    link(br, 'then', c, 'execute')
    link(entry, 'Attack', c, 'Attack')
    for q in nxt:
        link(br, 'else', q.get_owning_node(), str(q.get_pin_name()))


def finish(bp, rel):
    bb.check_pending()
    B.compile_blueprint(bp)
    err = bb.errors(bp)
    need(not err, rel + ' errors: ' + str(err))
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
    log(rel + ' saved')


# ================================================================ Arthur SwordSpike
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
need(not G.get_graph_editor_by_name(art, 'CastSwordSpike'), 'Arthur SwordSpike already built')
ev = evg(art)
for name, t, d, ed_ in (('SpikeCount', INT, 3, True), ('SpikeInterval', REAL, 0.5, True), ('SpikeWarn', REAL, 0.8, True),
                        ('SpikeRadius', REAL, 180, True), ('SpikeIndex', INT, 0, False), ('SpikeHitIndex', INT, 0, False),
                        ('SpikePoints', B.get_array_type(VEC), '', False), ('SpikeAttack', ATTACK_T, '', False)):
    bb.add_var(art, ev, name, t, d, 'Arthur', editable=ed_)
bb.new_function(art, 'CastSwordSpike', (('Attack', ATTACK_T),))
for n in ('Evt_SpikeStart', 'Evt_SpikeMark', 'Evt_SpikeHit'):
    ev.add_custom_event_node(n)
B.compile_blueprint(art)

ed, g, e = body(art, 'CastSwordSpike')
s1 = g.set('SpikeAttack')
chain(e, s1)
link(e, 'Attack', s1, 'SpikeAttack')
s2 = g.set('SpikeIndex')
lit(s2, 'SpikeIndex', 0)
chain(s1, s2)
s3 = g.set('SpikeHitIndex')
lit(s3, 'SpikeHitIndex', 0)
chain(s2, s3)
cl = g.call(ARR + 'Array_Clear')
chain(s3, cl)
g.getv('SpikePoints', cl, 'TargetArray')
chain(cl, g.call(ART + '.Evt_SpikeStart'))

g, ev_mark = event(art, 'Evt_SpikeMark', 12000)
iv = g.macro('IsValid')
chain(ev_mark, iv, 'then', 'exec')
g.getv('TargetActor', iv, 'InputObject')
tl = actor_loc(g, 'TargetActor')
ad = g.call(ARR + 'Array_Add')
link(iv, 'Is Valid', ad, 'execute')
g.getv('SpikePoints', ad, 'TargetArray')
link(tl, 'ReturnValue', ad, 'NewItem')
te = bb.show_tele(g, ad, 'then', ART, 0, location=(tl, 'ReturnValue'), radius='SpikeRadius', duration='SpikeWarn',
                  color='red')
repeat_timer(g, te, 'SpikeIndex', 'SpikeCount', ev_mark, 'SpikeInterval')

g, ev_hit = event(art, 'Evt_SpikeHit', 12600)
vi = g.pure(ARR + 'Array_IsValidIndex')
g.getv('SpikePoints', vi, 'TargetArray')
g.getv('SpikeHitIndex', vi, 'IndexToTest')
br = g.branch()
chain(ev_hit, br)
link(vi, 'ReturnValue', br, 'Condition')
gp = g.pure(ARR + 'Array_Get')
g.getv('SpikePoints', gp, 'TargetArray')
g.getv('SpikeHitIndex', gp, 'Index')
dc = g.call(BASE + '.DamageCircleAt')
link(br, 'then', dc, 'execute')
g.getv('SpikeAttack', dc, 'Attack')
link(gp, bb.output_pins(gp)[0], dc, 'Location')
g.getv('SpikeRadius', dc, 'Radius')
repeat_timer(g, dc, 'SpikeHitIndex', 'SpikeCount', ev_hit, 'SpikeInterval')

g, ev_start = event(art, 'Evt_SpikeStart', 11600)
cm = g.call(ART + '.Evt_SpikeMark')
chain(ev_start, cm)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(cm, tm)
link(ev_hit, 'OutputDelegate', tm, 'Delegate')
g.getv('SpikeWarn', tm, 'Time')

route_release(art, ART, 'SwordSpike', 'CastSwordSpike')
B.compile_blueprint(art)
add_attack(art, AttackId='SwordSpike', MinRange=0.0, MaxRange=1500.0, Cooldown=9.0, WindupSeconds=0.5, RecoverySeconds=0.8,
           bAimOnRelease=False, DamageName='Arthur_SwordSpike', AttackPowerCoef=1.2, bShowTelegraph=False, HalfAngle=0.0,
           DamageAttribute='Physical')
cdo = u.get_default_object(B.generated_class(art))
cdo.set_editor_property('GroggyCancelEvents', list(cdo.get_editor_property('GroggyCancelEvents'))
                        + [u.Name('Evt_SpikeStart'), u.Name('Evt_SpikeMark'), u.Name('Evt_SpikeHit')])
finish(art, 'Final/BP_Boss_Arthur')

# ================================================================ Core ZoneBlast + Converge
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
if G.get_graph_editor_by_name(core, 'CastZoneBlast'):
    log('core addons already built: skipped (use fix_core_zone_lines.py to rebuild the zone patterns)')
else:
    ev = evg(core)
    for name, t, d, ed_ in (('ZoneGrid', INT, 5, True), ('ZoneHalf', REAL, 1200, True), ('ZoneRadius', REAL, 110, True),
                            ('ZoneWarn', REAL, 1.0, True), ('ZoneWaveInterval', REAL, 1.3, True), ('ZoneWaves', INT, 4, True),
                            ('ZoneSafeWaves', INT, 3, True), ('ZonePattern', INT, 0, False), ('ZoneWave', INT, 0, False),
                            ('ZoneOrient', INT, 0, False), ('bZoneReverse', BOOL, 'false', False), ('ZoneSafeI', INT, 0, False),
                            ('ZoneSafeJ', INT, 0, False), ('ZonePoints', B.get_array_type(VEC), '', False),
                            ('ZoneAttack', ATTACK_T, '', False), ('ZoneCenter', VEC, '', False),
                            ('ConvergeCount', INT, 6, True), ('ConvergeDist', REAL, 1400, True), ('ConvergeWidth', REAL, 70, True),
                            ('ConvergeWarn', REAL, 1.0, True), ('ConvergeActive', REAL, 0.3, True), ('ConvergeWaves', INT, 2, True),
                            ('ConvergeInterval', REAL, 1.2, True), ('ConvergeWave', INT, 0, False)):
        bb.add_var(core, ev, name, t, d, 'Core', editable=ed_)
    bb.new_function(core, 'CastZoneBlast', (('Attack', ATTACK_T),))
    bb.new_function(core, 'CastConverge', (('Attack', ATTACK_T),))
    for n in ('Evt_ZoneWave', 'Evt_ZoneHit', 'Evt_ConvergeWave'):
        ev.add_custom_event_node(n)
    B.compile_blueprint(core)

    # CastZoneBlast: pattern / orientation / side, center = core
    ed, g, e = body(core, 'CastZoneBlast')
    s1 = g.set('ZoneAttack')
    chain(e, s1)
    link(e, 'Attack', s1, 'ZoneAttack')
    s2 = g.set('ZoneWave')
    lit(s2, 'ZoneWave', 0)
    chain(s1, s2)
    s3 = g.set('ZonePattern')
    chain(s2, s3)
    link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=4), 'ReturnValue', s3, 'ZonePattern')
    s4 = g.set('ZoneOrient')
    chain(s3, s4)
    link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=1), 'ReturnValue', s4, 'ZoneOrient')
    s5 = g.set('bZoneReverse')
    chain(s4, s5)
    link(g.pure(KML + 'RandomBool'), 'ReturnValue', s5, 'bZoneReverse')
    s6 = g.set('ZoneCenter')
    chain(s5, s6)
    link(self_loc(g), 'ReturnValue', s6, 'ZoneCenter')
    chain(s6, g.call(CORE + '.Evt_ZoneWave'))

    # Evt_ZoneHit: damage every marked cell
    g, ev_zhit = event(core, 'Evt_ZoneHit', 14000)
    fe = g.macro('ForEachLoop')
    chain(ev_zhit, fe, 'then', 'Exec')
    g.getv('ZonePoints', fe, 'Array')
    dc = g.call(BASE + '.DamageCircleAt')
    link(fe, 'LoopBody', dc, 'execute')
    g.getv('ZoneAttack', dc, 'Attack')
    link(fe, 'Array Element', dc, 'Location')
    g.getv('ZoneRadius', dc, 'Radius')

    # Evt_ZoneWave: lines of chained circles with sword-rain patterns (core_zone_lines.py)
    build_zone_lines(core, CORE, BASE, evg, event, body, repeat_timer, ATTACK_T)

    # Converge
    ed, g, e = body(core, 'CastConverge')
    s1 = g.set('ConvergeWave')
    lit(s1, 'ConvergeWave', 0)
    chain(e, s1)
    chain(s1, g.call(CORE + '.Evt_ConvergeWave'))

    g, ev_cv = event(core, 'Evt_ConvergeWave', 15000)
    iv = g.macro('IsValid')
    chain(ev_cv, iv, 'then', 'exec')
    g.getv('TargetActor', iv, 'InputObject')
    tl = actor_loc(g, 'TargetActor')
    base_ang = g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=360.0)
    lp = bb.counted_loop(g, 'ConvergeCount', iv, 'Is Valid')
    ang = bb.evenly(g, lp, 'Index', 'ConvergeCount', base_ang)
    dirv = g.pure(KML + 'RotateAngleAxis', InVect='1,0,0', Axis='0,0,1')
    link(ang, 'ReturnValue', dirv, 'AngleDeg')
    off = g.pure(KML + 'Multiply_VectorFloat')
    link(dirv, 'ReturnValue', off, 'A')
    g.getv('ConvergeDist', off, 'B')
    org = g.pure(KML + 'Add_VectorVector')
    link(tl, 'ReturnValue', org, 'A')
    link(off, 'ReturnValue', org, 'B')
    inward = g.pure(KML + 'Multiply_VectorFloat', B=-1.0)
    link(dirv, 'ReturnValue', inward, 'A')
    ln = g.pure(KML + 'Multiply_DoubleDouble', B=2.0)
    g.getv('ConvergeDist', ln, 'A')
    sl = g.call(CORE + '.SpawnLaser', Speed=0.0)
    link(lp, 'LoopBody', sl, 'execute')
    link(org, 'ReturnValue', sl, 'LaserOrigin')
    link(inward, 'ReturnValue', sl, 'LaserDir')
    link(ln, 'ReturnValue', sl, 'LaserLen')
    g.getv('ConvergeWidth', sl, 'LaserW')
    g.getv('ConvergeWarn', sl, 'Warn')
    g.getv('ConvergeActive', sl, 'Active')
    repeat_timer(g, lp, 'ConvergeWave', 'ConvergeWaves', ev_cv, 'ConvergeInterval', 'Completed')

    route_release(core, CORE, 'ZoneBlast', 'CastZoneBlast')
    route_release(core, CORE, 'Converge', 'CastConverge')
    B.compile_blueprint(core)
    add_attack(core, AttackId='ZoneBlast', MinRange=0.0, MaxRange=5000.0, Cooldown=10.0, WindupSeconds=0.6, RecoverySeconds=0.8,
               bAimOnRelease=False, DamageName='Core_ZoneBlast', AttackPowerCoef=0.8, bShowTelegraph=False, HalfAngle=0.0,
               DamageAttribute='Magic')
    add_attack(core, AttackId='Converge', MinRange=0.0, MaxRange=5000.0, Cooldown=9.0, WindupSeconds=0.5, RecoverySeconds=0.8,
               bAimOnRelease=False, DamageName='Core_Converge', AttackPowerCoef=0.6, bShowTelegraph=False, HalfAngle=0.0,
               DamageAttribute='Magic')
    cdo = u.get_default_object(B.generated_class(core))
    cdo.set_editor_property('GroggyCancelEvents', list(cdo.get_editor_property('GroggyCancelEvents'))
                            + [u.Name('Evt_ZoneWave'), u.Name('Evt_ZoneHit'), u.Name('Evt_ConvergeWave')])
    set_zone_shapes(core)
    finish(core, 'Ch3/BP_Boss_DungeonCore')
log('all done')
