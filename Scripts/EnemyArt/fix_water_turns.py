"""Unreal Editor Python (editor closed): orc water balls turn toward the player 3 times, fired on the windup aim (2026-11-21, user
'오크의 물 스킬을 일정거리 가면 플레이어 쪽으로 방향이 훅 바뀌는 거로 ... 방향 전환을 한 3번 ... 처음 조준한대로 가게 지금은 새로 조준').

Ch2/BP_WaterBounceBall (water ball, shaman + orc lord share it):
  vars TurnsLeft, TurnDistance.  StartTurns(Count, Distance): set them -> Evt_TurnArm.
  Evt_TurnArm: TurnsLeft > 0 -> timer Evt_Turn after TurnDistance / speed.
  Evt_Turn: player pawn valid -> actor yaw = flat direction to the player -> ProjectileMovement.SetVelocityInLocalSpace(speed, 0, 0)
    (instant turn) -> TurnsLeft - 1 -> Evt_TurnArm.  Walls still bounce it in between.
BP_Ork_Shaman / BP_Boss_OrkLord FireWaterFan: the AimAtTarget at release is removed (fires along the windup AttackDirection, same
  as the fan telegraph); after each ball spawn -> StartTurns(WaterTurnCount 3, WaterTurnDistance 500) (new caster vars, Excel).
  Shaman windup: AimAtTarget in front of its water fan telegraph (the lord's PrepWater already aims).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, GPS, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WaterTurn]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/WaterTurnBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Ch2/BP_WaterBounceBall', 'Ch2/BP_Ork_Shaman', 'Ch2/BP_Boss_OrkLord'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
REAL, INT = bb.T('real'), bb.T('int')

# ================================================================ ball
ball = bb.load(BPS + 'Ch2/BP_WaterBounceBall')
BALL = bb.cls_path(ball)
need('TurnsLeft' not in [str(v) for v in B.list_member_variable_names(ball)], 'already built')
sds = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SDL = u.SubobjectDataBlueprintFunctionLibrary
pm_name = None
for h in sds.k2_gather_subobject_data_for_blueprint(ball):
    d = SDL.get_data(h)
    if isinstance(SDL.get_object(d), u.ProjectileMovementComponent):
        pm_name = str(SDL.get_variable_name(d))
need(pm_name, 'ProjectileMovement variable')
ev = G.get_graph_editor(B.find_event_graph(ball))
bb.add_var(ball, ev, 'TurnsLeft', INT, 0, 'Water', editable=False)
bb.add_var(ball, ev, 'TurnDistance', REAL, 500, 'Water', editable=False)
ev.add_custom_event_node('Evt_TurnArm')
ev.add_custom_event_node('Evt_Turn')
bb.new_function(ball, 'StartTurns', (('Count', INT), ('Distance', REAL)))
B.compile_blueprint(ball)


def evn(bp, name):
    return [n for n in G.get_graph_editor(B.find_event_graph(bp)).list_all_nodes()
            if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith(name)][0]


ed = bb.graph(ball, 'StartTurns')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
s1 = g.set('TurnsLeft')
chain(e, s1)
link(e, 'Count', s1, 'TurnsLeft')
s2 = g.set('TurnDistance')
chain(s1, s2)
link(e, 'Distance', s2, 'TurnDistance')
chain(s2, g.call(BALL + '.Evt_TurnArm'))

evg = G.get_graph_editor(B.find_event_graph(ball))
g = GB(evg, 0, 3000)
ea = evn(ball, 'Evt_TurnArm')
g._place(ea, True)
gt = g.pure(KML + 'Greater_IntInt', B=0)
g.getv('TurnsLeft', gt, 'A')
br = g.branch()
chain(ea, br)
link(gt, 'ReturnValue', br, 'Condition')
tt = g.pure(KML + 'Divide_DoubleDouble')
g.getv('TurnDistance', tt, 'A')
g.getv('speed', tt, 'B')
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(br, 'then', tm, 'execute')
link(evn(ball, 'Evt_Turn'), 'OutputDelegate', tm, 'Delegate')
link(tt, 'ReturnValue', tm, 'Time')

g = GB(evg, 0, 3600)
et = evn(ball, 'Evt_Turn')
g._place(et, True)
pp = g.pure(GPS + 'GetPlayerPawn', PlayerIndex=0)
iv = g.macro('IsValid')
chain(et, iv, 'then', 'exec')
link(pp, 'ReturnValue', iv, 'InputObject')
pl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(pp, 'ReturnValue', pl, 'self')
me = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', me, 'self')
dv = g.pure(KML + 'Subtract_VectorVector')
link(pl, 'ReturnValue', dv, 'A')
link(me, 'ReturnValue', dv, 'B')
bv = g.pure(KML + 'BreakVector')
link(dv, 'ReturnValue', bv, 'InVec')
flat = g.pure(KML + 'MakeVector', Z=0.0)
link(bv, 'X', flat, 'X')
link(bv, 'Y', flat, 'Y')
rot = g.pure(KML + 'MakeRotFromX')
link(flat, 'ReturnValue', rot, 'X')
sr = g.call('/Script/Engine.Actor.K2_SetActorRotation')
link(iv, 'Is Valid', sr, 'execute')
link(rot, 'ReturnValue', sr, 'NewRotation')
vel = g.pure(KML + 'MakeVector', Y=0.0, Z=0.0)
g.getv('speed', vel, 'X')
sv = g.call('/Script/Engine.ProjectileMovementComponent.SetVelocityInLocalSpace')
chain(sr, sv)
g.getv(pm_name, sv, 'self')
link(vel, 'ReturnValue', sv, 'NewVelocity')
dec = g.set('TurnsLeft')
for src, pn in ((sv, 'then'), (iv, 'Is Not Valid')):
    link(src, pn, dec, 'execute')
sb = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('TurnsLeft', sb, 'A')
link(sb, 'ReturnValue', dec, 'TurnsLeft')
chain(dec, g.call(BALL + '.Evt_TurnArm'))
bb.check_pending()
B.compile_blueprint(ball)
need(not bb.errors(ball), 'ball errors ' + str(bb.errors(ball)))
need(A.save_loaded_asset(ball, False), 'save ball')


# ================================================================ casters
def fix_caster(rel, aim_windup):
    bp = bb.load(BPS + rel)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    bb.add_var(bp, ev, 'WaterTurnCount', INT, 3, 'Water', editable=True)
    bb.add_var(bp, ev, 'WaterTurnDistance', REAL, 500, 'Water', editable=True)
    B.compile_blueprint(bp)
    ed = bb.graph(bp, 'FireWaterFan')
    e = bb.entry_of(ed)
    aims = [n for n in ed.list_all_nodes() if 'AimAtTarget' in bb.title(n).replace(' ', '')]
    need(len(aims) == 1, rel + ' release aim')
    after = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(aims[0], 'then', True).list_connected_pins()]
    ed.remove_nodes(aims)
    for n, pn in after:
        link(e, 'then', n, pn)
    sps = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass']
    need(len(sps) == 1, rel + ' ball spawn')
    sp = sps[0]
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sp, 'then', True).list_connected_pins()]
    bb.pin(sp, 'then', True).break_pin_links()
    p = sp.get_node_pos()
    g = GB(ed, p.x + 60, p.y + 450)
    st = g.call(BALL + '.StartTurns')
    chain(sp, st)
    link(sp, 'ReturnValue', st, 'self')
    g.getv('WaterTurnCount', st, 'Count')
    g.getv('WaterTurnDistance', st, 'Distance')
    for n, pn in nxt:
        link(st, 'then', n, pn)
    if aim_windup:
        wd = bb.graph(bp, 'OnAttackWindupStart')
        tel = [n for n in wd.list_all_nodes() if 'ShowFanLineTelegraph' in bb.title(n).replace(' ', '')
               and any('WaterTeleLength' in bb.title(q.get_owning_node()).replace(' ', '') for q in bb.pin(n, 'Length').list_connected_pins())]
        need(len(tel) == 1, rel + ' water telegraph')
        ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tel[0], 'execute').list_connected_pins()]
        bb.pin(tel[0], 'execute').break_pin_links()
        p = tel[0].get_node_pos()
        g = GB(wd, p.x - 100, p.y - 250)
        aim = g.call(BASE + '.AimAtTarget')
        for n, pn in ins:
            link(n, pn, aim, 'execute')
        chain(aim, tel[0])
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)


fix_caster('Ch2/BP_Ork_Shaman', True)
fix_caster('Ch2/BP_Boss_OrkLord', False)
u.log_warning(f'[WaterTurn] done pm={pm_name} backup {bk}')
