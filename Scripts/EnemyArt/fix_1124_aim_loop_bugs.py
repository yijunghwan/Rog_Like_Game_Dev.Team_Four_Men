"""Unreal Editor Python (editor closed): 2026-11-24 user bug reports.
 'Infinite loop detected. Blueprint: BP_WaterBounceBall Function: Evt_TurnArm'
 '아서쪽에 검으로 경로는 막히는데 그거 이미지도 깜빡거리고'
 '아서 스킬은 전조에 맞게 공격 ... 몇개가 전조 선이 아닌 방향으로 다시 타겟팅', '그림자 손길도 타겟팅 선이 다른데인데 ... 플레이어쪽으로 바로 끌더라고'
 '검기 날리는 것도 회전이 이상하고'

Causes / fixes:
 1) fix_water_turns.py found events by name prefix: 'Evt_Turn' matched 'Evt_TurnArm', so Evt_TurnArm ran the turn chain and called
    itself (infinite loop). Rebuilt: Evt_TurnArm -> Branch(TurnsLeft > 0) -> timer Evt_Turn (TurnDistance / speed);
    Evt_Turn -> the turn chain (-> TurnsLeft - 1 -> Evt_TurnArm). Orphan nodes removed.
 2) Same prefix bug in fix_arthur_pull_stun_delay.py ('Evt_PullStun' matched 'Evt_PullStunArm'): the stun ran at once, no warning.
    Rebuilt: Evt_PullStunArm -> timer Evt_PullStun (PullStunDelay); Evt_PullStun -> CastStunWave(PullStunAttack).
 3) BP_EnemyBase re-aims (UpdateAttackDirection) when the windup ends, so the release direction differs from the windup telegraph.
    Arthur only: override UpdateAttackDirection -> Branch(bAimLocked) -> skip, else Parent. bAimLocked = true at OnAttackWindupStart,
    false in OnAttackCleanup (end / cancel). Evt_CrescentVolley's per-shot AimAtTarget removed (all shots along the telegraph).
 4) CastShadowHand pulls only when the player is on the telegraph line: distance from the player to the segment
    Arthur -> Arthur + AttackDirection * PullRange <= PullTeleWidth / 2 + 34 (player capsule radius) (was: anywhere in range).
 5) Rain swords sat at floor + 88 (HomeFloorZ = floor + 18, +70) = the same depth as Arthur / player sprites -> flicker.
    Now HomeFloorZ + 30 (floor + 48 + per-sword lift): below every character, above floor telegraphs / FX.
 6) BP_ArthurCrescent FlightVis uses absolute rotation (the projectile turns the actor to its velocity, which doubled the turn).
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

bb.TAG[0] = '[Fix1124]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Fix1124Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Ch2/BP_WaterBounceBall', 'Final/BP_Boss_Arthur', 'Final/BP_ArthurCrescent'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
done = []


def title(n):
    return bb.title(n).splitlines()[0].strip()


def evx(ed, name):
    m = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and title(n) == name]
    need(len(m) == 1, name)
    return m[0]


def downstream(n):
    """all nodes reachable from n over every pin, except other custom events."""
    seen, todo = {}, [n]
    while todo:
        x = todo.pop()
        if x.get_path_name() in seen:
            continue
        seen[x.get_path_name()] = x
        for p in x.list_all_pins():
            for q in p.list_connected_pins():
                o = q.get_owning_node()
                if o.get_class().get_name() != 'K2Node_CustomEvent':
                    todo.append(o)
    return seen


def orphan_timers(ed, ev_node):
    """Set Timer nodes whose Delegate comes from ev_node and whose exec input is free -> remove with their pure inputs."""
    out = []
    for n in ed.list_all_nodes():
        if 'SetTimer' in title(n).replace(' ', '') and any(q.get_owning_node() == ev_node for q in bb.pin(n, 'Delegate').list_connected_pins()) \
                and not bb.pin(n, 'execute').list_connected_pins():
            out.append(n)
    return out


# ================================================================ 1) water ball
ball = bb.load(BPS + 'Ch2/BP_WaterBounceBall')
ev = G.get_graph_editor(B.find_event_graph(ball))
arm, turn = evx(ev, 'Evt_TurnArm'), evx(ev, 'Evt_Turn')
first = [q.get_owning_node() for q in bb.pin(arm, 'then', True).list_connected_pins()]
need(len(first) == 1 and 'IsValid' in title(first[0]).replace(' ', ''), 'TurnArm -> turn chain')
bb.pin(arm, 'then', True).break_pin_links()
link(turn, 'then', first[0], 'exec')
# old branch + timer (delegate was wired to Evt_TurnArm itself) are orphans now
junk = []
for n in ev.list_all_nodes():
    if n.get_class().get_name() == 'K2Node_IfThenElse' and not bb.pin(n, 'execute').list_connected_pins():
        junk.append(n)
        for p in n.list_all_pins():
            for q in p.list_connected_pins():
                o = q.get_owning_node()
                if 'SetTimer' in title(o).replace(' ', '') or o.get_class().get_name() in ('K2Node_CallFunction', 'K2Node_VariableGet'):
                    if o.get_class().get_name() != 'K2Node_CustomEvent':
                        junk.append(o)
ev.remove_nodes(list({n.get_path_name(): n for n in junk}.values()))
p = arm.get_node_pos()
g = GB(ev, p.x, p.y + 300)
gt = g.pure(KML + 'Greater_IntInt', B=0)
g.getv('TurnsLeft', gt, 'A')
br = g.branch()
chain(arm, br)
link(gt, 'ReturnValue', br, 'Condition')
tt = g.pure(KML + 'Divide_DoubleDouble')
g.getv('TurnDistance', tt, 'A')
g.getv('speed', tt, 'B')
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(br, 'then', tm, 'execute')
link(turn, 'OutputDelegate', tm, 'Delegate')
link(tt, 'ReturnValue', tm, 'Time')
bb.check_pending()
B.compile_blueprint(ball)
need(not bb.errors(ball), 'ball errors ' + str(bb.errors(ball)))
need(A.save_loaded_asset(ball, False), 'save ball')
done.append('water ball turn loop')

# ================================================================ Arthur
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
ev = G.get_graph_editor(B.find_event_graph(art))
# 2) pull stun warning
arm, st = evx(ev, 'Evt_PullStunArm'), evx(ev, 'Evt_PullStun')
cs = [q.get_owning_node() for q in bb.pin(arm, 'then', True).list_connected_pins()]
need(len(cs) == 1 and 'CastStunWave' in title(cs[0]).replace(' ', ''), 'PullStunArm -> CastStunWave')
bb.pin(arm, 'then', True).break_pin_links()
link(st, 'then', cs[0], 'execute')
ev.remove_nodes(orphan_timers(ev, arm))
p = arm.get_node_pos()
g = GB(ev, p.x, p.y + 300)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(arm, tm)
link(st, 'OutputDelegate', tm, 'Delegate')
g.getv('PullStunDelay', tm, 'Time')
done.append('pull stun warning')

# 3a) crescent volley: no re-aim per shot
for n in [n for n in ev.list_all_nodes() if title(n).replace(' ', '') == 'AimAtTarget']:
    cur = n
    for _ in range(60):
        ins = [q.get_owning_node() for p in cur.list_all_pins() if str(p.get_pin_name()) in ('execute', 'exec', 'Exec') for q in p.list_connected_pins()]
        if not ins:
            break
        cur = ins[0]
    if title(cur) == 'Evt_CrescentVolley':
        ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'execute').list_connected_pins()]
        outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'then', True).list_connected_pins()]
        for a, ap in ins:
            for b, bp_ in outs:
                link(a, ap, b, bp_)
        ev.remove_nodes([n])
        done.append('crescent volley re-aim removed')

# 3b) aim lock
bb.add_var(art, ev, 'bAimLocked', bb.T('bool'), 'false', 'Arthur', editable=False)
B.compile_blueprint(art)
ed, entry, parent = bb.override(art, 'UpdateAttackDirection')
old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(entry, 'then', True).list_connected_pins()]
bb.pin(entry, 'then', True).break_pin_links()
p = entry.get_node_pos()
g = GB(ed, p.x + 250, p.y + 200)
br = g.branch()
link(entry, 'then', br, 'execute')
g.getv('bAimLocked', br, 'Condition')
link(br, 'else', parent, 'execute')
for fn, val in (('OnAttackWindupStart', True), ('OnAttackCleanup', False)):
    if fn == 'OnAttackCleanup':
        ed, e2, par = bb.override(art, fn)
        src_node, src_pin = par, 'then'
    else:
        ed = bb.graph(art, fn)
        src_node, src_pin = bb.entry_of(ed), 'then'
    nx = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(src_node, src_pin, True).list_connected_pins()]
    bb.pin(src_node, src_pin, True).break_pin_links()
    p = src_node.get_node_pos()
    g = GB(ed, p.x + 150, p.y - 250)
    s = g.set('bAimLocked')
    lit(s, 'bAimLocked', val)
    link(src_node, src_pin, s, 'execute')
    for n, pn in nx:
        link(s, 'then', n, pn)
done.append('aim lock (windup -> cleanup)')

# 4) shadow hand: only on the telegraph line
ed = bb.graph(art, 'CastShadowHand')
brs = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_IfThenElse'
       and any(title(q.get_owning_node()) == 'Teleport' for q in bb.pin(n, 'then', True).list_connected_pins())]
need(len(brs) == 1, 'pull range branch')
br = brs[0]
bb.pin(br, 'Condition').break_pin_links()
p = br.get_node_pos()
g = GB(ed, p.x - 900, p.y + 300)
me = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', me, 'self')
pl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', pl, 'self')
pb = g.pure(KML + 'BreakVector')
link(pl, 'ReturnValue', pb, 'InVec')
mb = g.pure(KML + 'BreakVector')
link(me, 'ReturnValue', mb, 'InVec')
flat = g.pure(KML + 'MakeVector')
link(pb, 'X', flat, 'X')
link(pb, 'Y', flat, 'Y')
link(mb, 'Z', flat, 'Z')
ofs = g.pure(KML + 'Multiply_VectorFloat')
g.getv('AttackDirection', ofs, 'A')
g.getv('PullRange', ofs, 'B')
end = g.pure(KML + 'Add_VectorVector')
link(me, 'ReturnValue', end, 'A')
link(ofs, 'ReturnValue', end, 'B')
dist = g.pure(KML + 'GetPointDistanceToSegment')
link(flat, 'ReturnValue', dist, 'Point')
link(me, 'ReturnValue', dist, 'SegmentStart')
link(end, 'ReturnValue', dist, 'SegmentEnd')
hw = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
g.getv('PullTeleWidth', hw, 'A')
lim = g.pure(KML + 'Add_DoubleDouble', B=34.0)
link(hw, 'ReturnValue', lim, 'A')
le = g.pure(KML + 'LessEqual_DoubleDouble')
link(dist, 'ReturnValue', le, 'A')
link(lim, 'ReturnValue', le, 'B')
link(le, 'ReturnValue', br, 'Condition')
done.append('shadow hand line check')

# 5) rain sword height
ed = bb.graph(art, 'CastSwordRain')
adds = [n for n in ed.list_all_nodes() if title(n).replace(' ', '') in ('float+float', '+')
        and str(n.find_input_pin('B').get_pin_value()) in ('70', '70.0', '70.000000')
        and any('HomeFloorZ' in title(q.get_owning_node()) for q in bb.pin(n, 'A').list_connected_pins())]
need(len(adds) == 1, 'HomeFloorZ + 70: ' + str(len(adds)))
lit(adds[0], 'B', 30.0)
done.append('rain sword z')

bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')

# 6) crescent visual absolute rotation
cr = bb.load(BPS + 'Final/BP_ArthurCrescent')
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SDL = u.SubobjectDataBlueprintFunctionLibrary
n = 0
for h in S.k2_gather_subobject_data_for_blueprint(cr):
    if str(SDL.get_variable_name(SDL.get_data(h))) == 'FlightVis':
        SDL.get_object(SDL.get_data(h)).set_editor_property('absolute_rotation', True)
        n += 1
need(n == 1, 'FlightVis')
B.compile_blueprint(cr)
need(not bb.errors(cr), 'crescent errors')
need(A.save_loaded_asset(cr, False), 'save crescent')
done.append('crescent absolute rotation')
u.log_warning('[Fix1124] done ' + ' | '.join(done) + f' backup {bk}')
