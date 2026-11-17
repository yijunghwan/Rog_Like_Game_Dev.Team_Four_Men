"""Unreal Editor Python (editor closed): Arthur energy ball skill (2026-11-16, user '아서 스킬에 에너지 볼 발사하는 거 넣고, 그 에너지
볼은 천천히 유저를 따라다니다가 일정 시간 지나면 폭발해 터진다'). Numbers are placeholders (sheet: 보스세부 / 공격).

New Final/BP_ArthurEnergyBall (child of Base/BP_EnemyProjectile, keeps its look):
  Tick: first frame -> Collision NoCollision (passes the player and walls), timers Evt_BallWarn (BallLife - BallWarn) and
        Evt_BallExplode (BallLife). Every frame while not stopped: turn toward the player (RInterpTo, BallTurnRate) and
        ProjectileMovement.SetVelocityInLocalSpace(speed, 0, 0).
  Evt_BallWarn: stop, spawn BP_BossTelegraph circle BallRadius for BallWarn here.
  Evt_BallExplode: Caster.DamageCircleAt(Attack, here, BallRadius) (Caster = Arthur, exposed on spawn) + orange BP_BossTelegraph flash -> DestroyActor.
BP_Boss_Arthur: attack EnergyBall (Magic x1.5, range 0..2000, cd 7, windup 0.75, recovery 0.8, first use 6 s, lock 1.5),
  OnAttackRelease entry -> Branch(EnergyBall) -> CastEnergyBall: AimAtTarget -> SpawnActor ball (EnergyBallSpeed 250,
  MaxDistance = speed * (BallLife + 2)) -> TrackSpawnedEffect.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[EnergyBall]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/EnergyBallBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
ATTACK_T = bb.pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
ENEMY_T = B.get_object_reference_type(B.generated_class(base_bp))
proj = bb.load(BPS + 'Base/BP_EnemyProjectile')
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
BALL = BPS + 'Final/BP_ArthurEnergyBall'
TELE_CLS = B.generated_class(bb.load(BPS + 'Base/BP_BossTelegraph'))
need(not A.does_asset_exist(BALL), 'already built')


def timer(g, prev, prev_pin, event_name, time_src):
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(prev, prev_pin, tm, 'execute')
    cd = g.node(g.find_action('createevent'), False)
    B.set_create_delegate_function(cd, event_name)
    link(cd, 'OutputDelegate', tm, 'Delegate')
    if isinstance(time_src, str):
        g.getv(time_src, tm, 'Time')
    else:
        link(time_src[0], time_src[1], tm, 'Time')
    return tm


# ================================================================ ball
ball = bb.recreate(BALL, B.generated_class(proj))
ev = bb.remove_default_events(ball)
for n, t, d in (('BallLife', bb.T('real'), 4.0), ('BallWarn', bb.T('real'), 0.8), ('BallRadius', bb.T('real'), 260.0),
                ('BallTurnRate', bb.T('real'), 2.0), ('bBallInit', bb.T('bool'), 'false'), ('bBallStopped', bb.T('bool'), 'false')):
    bb.add_var(ball, ev, n, t, d, 'EnergyBall', editable=not n.startswith('b'))
bb.add_var(ball, ev, 'Caster', ENEMY_T, '', 'EnergyBall', editable=True, expose=True)
for evn in ('Evt_BallWarn', 'Evt_BallExplode'):
    ev.add_custom_event_node(evn)
tick = B.add_event_override(ball, 'ReceiveTick', u.IntPoint(0, 0))
need(tick, 'tick override')
B.compile_blueprint(ball)
ev = G.get_graph_editor(B.find_event_graph(ball))
tick = [n for n in ev.list_all_nodes() if 'Tick' in bb.title(n) and n.get_class().get_name() == 'K2Node_Event'][0]
g = GB(ev, 0, 0)
g._place(tick, True)
b0 = g.branch()
chain(tick, b0)
g.getv('bBallInit', b0, 'Condition')
# first frame
si = g.set('bBallInit')
lit(si, 'bBallInit', True)
link(b0, 'else', si, 'execute')
col = g.call('/Script/Engine.PrimitiveComponent.SetCollisionEnabled', NewType='NoCollision')
chain(si, col)
g.getv('Collision', col, 'self')
wt = g.pure(KML + 'Subtract_DoubleDouble')
g.getv('BallLife', wt, 'A')
g.getv('BallWarn', wt, 'B')
t1 = timer(g, col, 'then', 'Evt_BallWarn', (wt, 'ReturnValue'))
t2 = timer(g, t1, 'then', 'Evt_BallExplode', 'BallLife')
# steering
g.row(0, 600)
nb = g.pure(KML + 'Not_PreBool')
g.getv('bBallStopped', nb, 'A')
pp = g.pure('/Script/Engine.GameplayStatics.GetPlayerPawn', PlayerIndex=0)
pv = g.pure('/Script/Engine.KismetSystemLibrary.IsValid')
link(pp, 'ReturnValue', pv, 'Object')
an = g.pure(KML + 'BooleanAND')
link(nb, 'ReturnValue', an, 'A')
link(pv, 'ReturnValue', an, 'B')
b1 = g.branch()
link(b0, 'then', b1, 'execute')
link(an, 'ReturnValue', b1, 'Condition')
me = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', me, 'self')
pl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(pp, 'ReturnValue', pl, 'self')
look = g.pure(KML + 'FindLookAtRotation')
link(me, 'ReturnValue', look, 'Start')
link(pl, 'ReturnValue', look, 'Target')
lbr = g.pure(KML + 'BreakRotator')
link(look, 'ReturnValue', lbr, 'InRot')
yaw_only = g.pure(KML + 'MakeRotator', Roll=0.0, Pitch=0.0)
link(lbr, 'Yaw', yaw_only, 'Yaw')
cur = g.pure('/Script/Engine.Actor.K2_GetActorRotation')
link(g.self_(), 'self', cur, 'self')
ri = g.pure(KML + 'RInterpTo')
link(cur, 'ReturnValue', ri, 'Current')
link(yaw_only, 'ReturnValue', ri, 'Target')
link(tick, 'DeltaSeconds', ri, 'DeltaTime')
g.getv('BallTurnRate', ri, 'InterpSpeed')
sr = g.call('/Script/Engine.Actor.K2_SetActorRotation')
link(b1, 'then', sr, 'execute')
link(ri, 'ReturnValue', sr, 'NewRotation')
vel = g.pure(KML + 'MakeVector', Y=0.0, Z=0.0)
g.getv('speed', vel, 'X')
sv = g.call('/Script/Engine.ProjectileMovementComponent.SetVelocityInLocalSpace')
chain(sr, sv)
g.getv('ProjectileMovement', sv, 'self')
link(vel, 'ReturnValue', sv, 'NewVelocity')
# warn
ewa = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_BallWarn'][0]
g.row(0, 1400)
ewa.set_node_pos(u.IntPoint(g.x, g.y))
ss = g.set('bBallStopped')
lit(ss, 'bBallStopped', True)
chain(ewa, ss)
st = g.call('/Script/Engine.MovementComponent.StopMovementImmediately')
chain(ss, st)
g.getv('ProjectileMovement', st, 'self')
def tele_here(g, prev, prev_pin, color, duration_var=None, duration=None, hold=0.05):
    tp = g.spawn(TELE_CLS)
    link(prev[0], prev[1], tp, 'execute') if prev_pin is None else link(prev, prev_pin, tp, 'execute')
    me2 = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', me2, 'self')
    zl = g.pure(KML + 'Add_VectorVector', B='0,0,-10')
    link(me2, 'ReturnValue', zl, 'A')
    mt2 = g.pure(KML + 'MakeTransform')
    link(zl, 'ReturnValue', mt2, 'Location')
    link(mt2, 'ReturnValue', tp, 'SpawnTransform')
    lit(tp, 'CollisionHandlingOverride', 'AlwaysSpawn')
    lit(tp, 'Shape', 0)
    lit(tp, 'HalfAngle', 0.0)
    g.getv('BallRadius', tp, 'Radius')
    if duration_var:
        g.getv(duration_var, tp, 'Duration')
    else:
        lit(tp, 'Duration', duration)
    lit(tp, 'Hold', hold)
    lit(tp, 'TeleColor', bb.TELE_COLORS[color])
    return tp


tele = tele_here(g, st, 'then', 'red', duration_var='BallWarn')
# explode
eex = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_BallExplode'][0]
g.row(0, 2000)
eex.set_node_pos(u.IntPoint(g.x, g.y))
loc2 = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', loc2, 'self')
iv = g.macro('IsValid')
chain(eex, iv, 'then', 'exec')
g.getv('Caster', iv, 'InputObject')
dc = g.call(BASE + '.DamageCircleAt')
link(iv, 'Is Valid', dc, 'execute')
g.getv('Caster', dc, 'self')
g.getv('Attack', dc, 'Attack')
link(loc2, 'ReturnValue', dc, 'Location')
g.getv('BallRadius', dc, 'Radius')
fl = tele_here(g, dc, 'then', 'orange', duration=0.01, hold=0.25)
de = g.call('/Script/Engine.Actor.K2_DestroyActor')
chain(fl, de)
link(iv, 'Is Not Valid', de, 'execute')
bb.check_pending()
B.compile_blueprint(ball)
need(not bb.errors(ball), 'ball errors ' + str(bb.errors(ball)))
need(A.save_loaded_asset(ball, False), 'save ball')
BALL_CLS = B.generated_class(ball)

# ================================================================ Arthur
ev = G.get_graph_editor(B.find_event_graph(art))
for n, t, d in (('EnergyBallSpeed', bb.T('real'), 250.0), ('EnergyBallCount', bb.T('int'), 1), ('EnergyBallSpread', bb.T('real'), 30.0)):
    bb.add_var(art, ev, n, t, d, 'Arthur', editable=True)
bb.new_function(art, 'CastEnergyBall', (('Attack', ATTACK_T),))
B.compile_blueprint(art)
ed = bb.graph(art, 'CastEnergyBall')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
aim = g.call(BASE + '.AimAtTarget')
chain(e, aim)
lp = g.macro('ForLoop')
link(aim, 'then', lp, 'execute')
lit(lp, 'FirstIndex', 0)
last = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('EnergyBallCount', last, 'A')
link(last, 'ReturnValue', lp, 'LastIndex')
idd = g.pure(KML + 'Conv_IntToDouble')
link(lp, 'Index', idd, 'InInt')
cnt = g.pure(KML + 'Conv_IntToDouble')
g.getv('EnergyBallCount', cnt, 'InInt')
c1 = g.pure(KML + 'Subtract_DoubleDouble', B=1.0)
link(cnt, 'ReturnValue', c1, 'A')
mid = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
link(c1, 'ReturnValue', mid, 'A')
rel = g.pure(KML + 'Subtract_DoubleDouble')
link(idd, 'ReturnValue', rel, 'A')
link(mid, 'ReturnValue', rel, 'B')
ang = g.pure(KML + 'Multiply_DoubleDouble')
link(rel, 'ReturnValue', ang, 'A')
g.getv('EnergyBallSpread', ang, 'B')
face = g.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
g.getv('AttackDirection', face, 'InVect')
link(ang, 'ReturnValue', face, 'AngleDeg')
sp = g.spawn(BALL_CLS)
link(lp, 'LoopBody', sp, 'execute')
fl = g.pure(BASE + '.GetFloorLocation', Offset=36.0)
mt = g.pure(KML + 'MakeTransform')
link(fl, 'Location', mt, 'Location')
link(mt, 'ReturnValue', sp, 'SpawnTransform')
lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(e, 'Attack', sp, 'Attack')
link(g.self_(), 'self', sp, 'Source')
link(g.self_(), 'self', sp, 'Caster')
link(face, 'ReturnValue', sp, 'Facing')
g.getv('EnergyBallSpeed', sp, 'speed')
md = g.pure(KML + 'Multiply_DoubleDouble', B=8.0)
g.getv('EnergyBallSpeed', md, 'A')
link(md, 'ReturnValue', sp, 'MaxDistance')
if bb.has_pin(sp, 'BurnCoef'):
    lit(sp, 'BurnCoef', 0.0)
tr = g.call(bb.TRACK)
chain(sp, tr)
link(g.self_(), 'self', tr, 'Source')
link(sp, 'ReturnValue', tr, 'Effect')
# release routing
red = bb.graph(art, 'OnAttackRelease')
re_ = bb.entry_of(red)
nxt = list(bb.pin(re_, 'then', True).list_connected_pins())
need(len(nxt) == 1, 'OnAttackRelease entry chain')
p = re_.get_node_pos()
g = GB(red, p.x + 100, p.y - 500)
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(re_, 'Attack', brk, bb.input_pins(brk)[0])
aid = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
eq = g.pure(KML + 'EqualEqual_NameName', B='EnergyBall')
link(brk, aid, eq, 'A')
br = g.branch()
bb.pin(re_, 'then', True).break_pin_links()
link(re_, 'then', br, 'execute')
link(eq, 'ReturnValue', br, 'Condition')
link(br, 'else', nxt[0].get_owning_node(), str(nxt[0].get_pin_name()))
ce = g.call(ART + '.CastEnergyBall')
link(br, 'then', ce, 'execute')
link(re_, 'Attack', ce, 'Attack')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'arthur errors ' + str(bb.errors(art)))
# attack entry + gate
cdo = u.get_default_object(B.generated_class(art))
attacks = list(cdo.get_editor_property('Attacks'))
if 'EnergyBall' not in [str(a.get_editor_property('AttackId')) for a in attacks]:
    s = cdo.get_editor_property('Attacks')[0]
    need(s.import_text(attacks[0].export_text()), 'copy attack')
    for k, v in (('AttackId', u.Name('EnergyBall')), ('MinRange', 0.0), ('MaxRange', 2000.0), ('Cooldown', 7.0), ('WindupSeconds', 0.75),
                 ('RecoverySeconds', 0.8), ('AttackPowerCoef', 1.5), ('HalfAngle', 0.0)):
        s.set_editor_property(k, v)
    for k, v in (('DamageName', u.Name('Arthur_EnergyBall')), ('bShowTelegraph', False), ('bAimOnRelease', True),
                 ('DamageAttribute', u.ARDamageAttribute.MAGIC)):
        try:
            s.set_editor_property(k, v)
        except Exception:
            pass
    attacks.append(s)
    cdo.set_editor_property('Attacks', attacks)
ids = [str(x) for x in cdo.get_editor_property('SkillIds')]
if 'EnergyBall' not in ids:
    cdo.set_editor_property('SkillIds', [u.Name(x) for x in ids + ['EnergyBall']])
    cdo.set_editor_property('SkillFirstDelays', list(cdo.get_editor_property('SkillFirstDelays')) + [6.0])
    cdo.set_editor_property('SkillLocks', list(cdo.get_editor_property('SkillLocks')) + [1.5])
B.compile_blueprint(art)
need(not bb.errors(art), 'arthur errors 2')
need(A.save_loaded_asset(art, False), 'save arthur')
u.log_warning(f'[EnergyBall] done attacks={len(attacks)} backup {bk}')
