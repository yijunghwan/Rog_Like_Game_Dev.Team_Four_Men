"""Unreal Editor Python (editor closed): Arthur energy ball also hurts on contact (2026-11-18, user '아서 유도 구슬은 그 유도
구슬 자체에도 닿으면 데미지 입고, 좀 더 빠르게, 더 빨리 터지게'). Speed / life are changed in the balance sheet.

Final/BP_ArthurEnergyBall in place (backup). Tick, after the steering (SetVelocityInLocalSpace):
  Branch(player within BallContactRadius (70) of the ball AND GameTime >= NextContactTime AND Caster valid)
  -> Caster.DamageCircleAt(Attack, ball location, BallContactRadius) -> NextContactTime = now + BallContactInterval (0.5).
The ball keeps flying and still explodes at the end.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BallContact]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/BallContactBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurEnergyBall.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
ball = bb.load(BPS + 'Final/BP_ArthurEnergyBall')
need('BallContactRadius' not in [str(v) for v in B.list_member_variable_names(ball)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(ball))
for n, t, d, e_ in (('BallContactRadius', bb.T('real'), 70.0, True), ('BallContactInterval', bb.T('real'), 0.5, True),
                    ('NextContactTime', bb.T('real'), 0.0, False)):
    bb.add_var(ball, ev, n, t, d, 'EnergyBall', editable=e_)
B.compile_blueprint(ball)
ev = G.get_graph_editor(B.find_event_graph(ball))
sv = [n for n in ev.list_all_nodes() if 'SetVelocityinLocalSpace' in bb.title(n).replace(' ', '') or 'SetVelocityInLocalSpace' in bb.title(n).replace(' ', '')]
need(len(sv) == 1, 'SetVelocityInLocalSpace: ' + str([bb.title(n) for n in ev.list_all_nodes() if 'Velocity' in bb.title(n)]))
sv = sv[0]
need(not bb.pin(sv, 'then', True).list_connected_pins(), 'steer tail free')
p = sv.get_node_pos()
g = GB(ev, p.x + 360, p.y)
pp = g.pure('/Script/Engine.GameplayStatics.GetPlayerPawn', PlayerIndex=0)
pl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(pp, 'ReturnValue', pl, 'self')
me = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', me, 'self')
d2 = g.pure(KML + 'Vector_Distance2D')
link(pl, 'ReturnValue', d2, 'V1')
link(me, 'ReturnValue', d2, 'V2')
near = g.pure(KML + 'LessEqual_DoubleDouble')
link(d2, 'ReturnValue', near, 'A')
g.getv('BallContactRadius', near, 'B')
now = g.pure('/Script/Engine.KismetSystemLibrary.GetGameTimeInSeconds')
ready = g.pure(KML + 'GreaterEqual_DoubleDouble')
link(now, 'ReturnValue', ready, 'A')
g.getv('NextContactTime', ready, 'B')
cv = g.pure('/Script/Engine.KismetSystemLibrary.IsValid')
g.getv('Caster', cv, 'Object')
a1 = g.pure(KML + 'BooleanAND')
link(near, 'ReturnValue', a1, 'A')
link(ready, 'ReturnValue', a1, 'B')
a2 = g.pure(KML + 'BooleanAND')
link(a1, 'ReturnValue', a2, 'A')
link(cv, 'ReturnValue', a2, 'B')
br = g.branch()
link(sv, 'then', br, 'execute')
link(a2, 'ReturnValue', br, 'Condition')
dc = g.call(BASE + '.DamageCircleAt')
link(br, 'then', dc, 'execute')
g.getv('Caster', dc, 'self')
g.getv('Attack', dc, 'Attack')
link(me, 'ReturnValue', dc, 'Location')
g.getv('BallContactRadius', dc, 'Radius')
sn = g.set('NextContactTime')
chain(dc, sn)
ad = g.pure(KML + 'Add_DoubleDouble')
link(now, 'ReturnValue', ad, 'A')
g.getv('BallContactInterval', ad, 'B')
link(ad, 'ReturnValue', sn, 'NextContactTime')
bb.check_pending()
B.compile_blueprint(ball)
need(not bb.errors(ball), 'errors ' + str(bb.errors(ball)))
need(u.EditorAssetLibrary.save_loaded_asset(ball, False), 'save')
u.log_warning(f'[BallContact] done, backup {bk}')
