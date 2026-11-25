"""Unreal Editor Python (editor closed): orc lord + Arthur keep moving while they cast (2026-11-25, user '오크족장이랑 아서는 이동하면서도
스킬을 쓸 수 있게'). The user asked to change the chase / attack loop, so BP_EnemyBase gets an opt-in (default off = the other
enemies are unchanged):
  bMoveWhileAttacking (bool), NoMoveAttacks (Name array: skills that must stay in place).
  StartAttack: StopMovement only when not bMoveWhileAttacking; the action request's bBlockBasicMovementWhileActive =
     NOT bMoveWhileAttacking.
  Event Tick, branch 'attack action active' (did nothing): bMoveWhileAttacking AND the current attack id not in NoMoveAttacks AND
     0.25 s since LastPathRequestTime -> ARAIMoveToActor(TargetActor, StopDistance) + LastPathRequestTime.
Orc lord: on, no exceptions. Arthur: on, NoMoveAttacks = SafeBlast (stands still charging), EnergyBeam (does not move), Slash
(teleport), Backstab (whirl lunges), ShadowHand (pull).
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

bb.TAG[0] = '[MoveCast]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/MoveCastBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Base/BP_EnemyBase', 'Final/BP_Boss_Arthur', 'Ch2/BP_Boss_OrkLord'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
eb = bb.load(BPS + 'Base/BP_EnemyBase')
ev = G.get_graph_editor(B.find_event_graph(eb))
need('bMoveWhileAttacking' not in [str(v) for v in B.list_member_variable_names(eb)], 'already built')
bb.add_var(eb, ev, 'bMoveWhileAttacking', bb.T('bool'), False, 'AI', editable=True)
bb.add_var(eb, ev, 'NoMoveAttacks', B.get_array_type(bb.T('name')), '', 'AI', editable=True)
B.compile_blueprint(eb)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


# StartAttack (graph 01_AttackFlow)
af = bb.graph(eb, '01_AttackFlow')
sa = [n for n in af.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'StartAttack']
need(len(sa) == 1, 'StartAttack')
stop = [n for n in af.list_all_nodes() if t(n) == 'StopMovement']
need(len(stop) == 1, 'StartAttack StopMovement')
stop = stop[0]
cast = [q.get_owning_node() for q in bb.pin(stop, 'execute').list_connected_pins()][0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(stop, 'then', True).list_connected_pins()]
ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(cast, 'execute').list_connected_pins()]
bb.pin(cast, 'execute').break_pin_links()
g = GB(af, cast.get_node_pos().x - 300, cast.get_node_pos().y + 300)
br = g.branch()
g.getv('bMoveWhileAttacking', br, 'Condition')
for n, pn in ins:
    link(n, pn, br, 'execute')
link(br, 'else', cast, 'execute')
for n, pn in nxt:
    link(br, 'then', n, pn)
mk = [n for n in af.list_all_nodes() if 'MakeARActionRequest' in t(n)]
need(len(mk) == 1, 'action request')
if bb.has_pin(mk[0], 'bBlockBasicMovementWhileActive'):
    bb.pin(mk[0], 'bBlockBasicMovementWhileActive').break_pin_links()
    nt = g.pure(KML + 'Not_PreBool')
    g.getv('bMoveWhileAttacking', nt, 'A')
    link(nt, 'ReturnValue', mk[0], 'bBlockBasicMovementWhileActive')

# Tick: attacking branch
ev = G.get_graph_editor(B.find_event_graph(eb))
brs = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_IfThenElse' and any(
    'IsActionActive' in t(q.get_owning_node()) for q in bb.pin(n, 'Condition').list_connected_pins())
    and not bb.pin(n, 'then', True).list_connected_pins()
    and any('CanBasicMove' in t(c.get_owning_node()) for q in bb.pin(n, 'else', True).list_connected_pins()
            if q.get_owning_node().find_input_pin('Condition').is_valid()
            for c in q.get_owning_node().find_input_pin('Condition').list_connected_pins())]
need(len(brs) == 1, 'tick attacking branch ' + str(len(brs)))
br = brs[0]
g = GB(ev, br.get_node_pos().x + 320, br.get_node_pos().y - 500)
ag = g.pure(ARR + 'Array_Get')
g.getv('Attacks', ag, 'TargetArray')
g.getv('CurrentAttackIndex', ag, 'Index')
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(ag, bb.output_pins(ag)[0], brk, bb.input_pins(brk)[0])
fid = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
has = g.pure(ARR + 'Array_Contains')
g.getv('NoMoveAttacks', has, 'TargetArray')
link(brk, fid, has, 'ItemToFind')
nh = g.pure(KML + 'Not_PreBool')
link(has, 'ReturnValue', nh, 'A')
el = g.pure(KML + 'Subtract_DoubleDouble')
link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', el, 'A')
g.getv('LastPathRequestTime', el, 'B')
ok = g.pure(KML + 'GreaterEqual_DoubleDouble', B=0.25)
link(el, 'ReturnValue', ok, 'A')
a1 = g.pure(KML + 'BooleanAND')
g.getv('bMoveWhileAttacking', a1, 'A')
link(nh, 'ReturnValue', a1, 'B')
a2 = g.pure(KML + 'BooleanAND')
link(a1, 'ReturnValue', a2, 'A')
link(ok, 'ReturnValue', a2, 'B')
b2 = g.branch()
link(a2, 'ReturnValue', b2, 'Condition')
link(br, 'then', b2, 'execute')
c2 = g.node(g.find_action('castto', 'araicontroller'))
link(b2, 'then', c2, 'execute')
gc = g.pure('/Script/Engine.Pawn.GetController')
link(g.self_(), 'self', gc, 'self')
link(gc, 'ReturnValue', c2, 'Object')
aic = [x for x in bb.output_pins(c2) if x.startswith('As')][0]
mv = g.call('/Script/Action_RogueLike.ARAIController.ARMoveToActor')
link(c2, 'then', mv, 'execute')
link(c2, aic, mv, 'self')
g.getv('TargetActor', mv, 'Goal')
g.getv('StopDistance', mv, 'AcceptanceRadius')
sl = g.set('LastPathRequestTime')
link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', sl, 'LastPathRequestTime')
chain(mv, sl)
bb.check_pending()
B.compile_blueprint(eb)
need(not bb.errors(eb), 'enemy base errors ' + str(bb.errors(eb)))
need(A.save_loaded_asset(eb, False), 'save enemy base')
for rel, nomove in (('Ch2/BP_Boss_OrkLord', []), ('Final/BP_Boss_Arthur', ['SafeBlast', 'EnergyBeam', 'Slash', 'Backstab', 'ShadowHand'])):
    bp = bb.load(BPS + rel)
    B.compile_blueprint(bp)
    cdo = u.get_default_object(B.generated_class(bp))
    cdo.set_editor_property('bMoveWhileAttacking', True)
    cdo.set_editor_property('NoMoveAttacks', nomove)
    B.compile_blueprint(bp)
    need(not bb.errors(bp) and A.save_loaded_asset(bp, False), rel)
u.log_warning(f'[MoveCast] enemy base opt-in, orc lord + Arthur on, backup {bk}')
