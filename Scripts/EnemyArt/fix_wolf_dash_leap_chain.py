"""Unreal Editor Python (editor closed): werewolf dash / leap chains (2026-11-15, user '늑대 돌격 시간도 다시 조정, 중간에 끊겨',
'늑대 도약 범위도 늘리고 도착 시간 줄이고 2페에서 2회 반복').

BP_Boss_Wolf only, in place (backup). BP_EnemyBase is not changed.
Why the dash stopped early: the base dash does not turn off pawn collision (the base leap does), so the wolf ran into the
player's capsule and stopped there; and the attack action (windup + recovery, scaled by attack speed) could end before
the chain did (phase 2 roar doubles the attack speed).
  * StartDash override: Parent -> capsule ignores Pawn.  StopDash override: Parent -> capsule blocks Pawn again (first).
  * OnAttackCleanup override (wolf): Parent -> capsule blocks Pawn (safety when the dash is cancelled).
  * Chain end: when the dash chain finishes (StopDash with DashRemaining 0) or the last leap lands, WolfChainRest seconds
    later the wolf ends the attack itself (BP_EnemyBase Evt_RecoveryDone, the normal recovery end), so Dash / Leap
    RecoverySeconds are only a safety upper bound now.
  * Leap phase 2: LandLeap override -> after Parent: bPhase2 and LeapIndex + 1 < LeapRepeatsP2 -> LeapIndex++ ->
    Evt_LeapAgain -> LeapRepeatGap -> Evt_LeapPrep (PrepareLeap: re-aim + landing circle) -> LeapRepeatWarn ->
    Evt_LeapGo (ClearWindupTelegraph -> StartLeap); otherwise LeapIndex = 0 -> chain end.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfChain]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfChainBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
ACTIVE = '/Script/Action_RogueLike.ARActionComponent.IsActionActive'
SETRESP = '/Script/Engine.PrimitiveComponent.SetCollisionResponseToChannel'
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
WOLF = bb.cls_path(wolf)
ev = G.get_graph_editor(B.find_event_graph(wolf))
need('LeapRepeatsP2' not in [str(v) for v in B.list_member_variable_names(wolf)], 'already built')
for n, t, d, e_ in (('LeapRepeatsP2', bb.T('int'), 2, True), ('LeapRepeatGap', bb.T('real'), 0.4, True),
                    ('LeapRepeatWarn', bb.T('real'), 0.5, True), ('WolfChainRest', bb.T('real'), 1.0, True),
                    ('LeapIndex', bb.T('int'), 0, False)):
    bb.add_var(wolf, ev, n, t, d, 'Wolf', editable=e_)
for n in ('Evt_LeapAgain', 'Evt_LeapPrep', 'Evt_LeapGo', 'Evt_ArmChainEnd', 'Evt_ChainEnd'):
    ev.add_custom_event_node(n)
B.compile_blueprint(wolf)
ev = G.get_graph_editor(B.find_event_graph(wolf))
E = {n: [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == n][0]
     for n in ('Evt_LeapAgain', 'Evt_LeapPrep', 'Evt_LeapGo', 'Evt_ArmChainEnd', 'Evt_ChainEnd')}


def capsule(g, prev, prev_pin, response):
    c = g.call(SETRESP, Channel='ECC_Pawn', NewResponse=response)
    link(prev, prev_pin, c, 'execute')
    g.getv('CapsuleComponent', c, 'self')
    return c


def active(g):
    a = g.pure(ACTIVE)
    g.getv('ActionComp', a, 'self')
    g.getv('CurrentAttackHandle', a, 'Handle')
    return a


def insert_after_parent(fn):
    if G.get_graph_editor_by_name(wolf, fn):
        ed = bb.graph(wolf, fn)
        entry = bb.entry_of(ed)
        pars = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction']
        nxt0 = [q.get_owning_node() for q in bb.pin(entry, 'then', True).list_connected_pins()]
        names0 = {x.get_name() for x in nxt0}
        on_path = [n for n in pars if n.get_name() in names0] or pars
        need(on_path, fn + ' parent node: ' + str(len(pars)))
        parent = on_path[0]
    else:
        ed, entry, parent = bb.override(wolf, fn)
    if not bb.pin(entry, 'then', True).list_connected_pins():
        link(entry, 'then', parent, 'execute')
    nxt = list(bb.pin(parent, 'then', True).list_connected_pins())
    bb.pin(parent, 'then', True).break_pin_links()
    p = parent.get_node_pos()
    return ed, entry, parent, nxt, GB(ed, p.x + 60, p.y - 420)


# StartDash: ignore pawns while dashing
ed, entry, parent, nxt, g = insert_after_parent('StartDash')
c = capsule(g, parent, 'then', 'ECR_Ignore')
for q in nxt:
    link(c, 'then', q.get_owning_node(), str(q.get_pin_name()))

# StopDash: block pawns again first; chain finished -> chain end
ed, entry, parent, nxt, g = insert_after_parent('StopDash')
c = capsule(g, parent, 'then', 'ECR_Block')
for q in nxt:
    link(c, 'then', q.get_owning_node(), str(q.get_pin_name()))
brs = [q.get_owning_node() for q in nxt if q.get_owning_node().get_class().get_name() == 'K2Node_IfThenElse']
need(len(brs) == 1 and not bb.pin(brs[0], 'else', True).list_connected_pins(), 'StopDash chain branch')
g.row(brs[0].get_node_pos().x + 200, brs[0].get_node_pos().y + 500)
ab = g.branch()
link(brs[0], 'else', ab, 'execute')
link(active(g), 'ReturnValue', ab, 'Condition')
link(ab, 'then', g.call(WOLF + '.Evt_ArmChainEnd'), 'execute')

# OnAttackCleanup: block pawns (safety)
ed, entry, parent, nxt, g = insert_after_parent('OnAttackCleanup')
c = capsule(g, parent, 'then', 'ECR_Block')
for q in nxt:
    link(c, 'then', q.get_owning_node(), str(q.get_pin_name()))

# LandLeap: phase-2 repeat or chain end
ed, entry, parent, nxt, g = insert_after_parent('LandLeap')
nx = g.pure(KML + 'Add_IntInt', B=1)
g.getv('LeapIndex', nx, 'A')
lt = g.pure(KML + 'Less_IntInt')
link(nx, 'ReturnValue', lt, 'A')
g.getv('LeapRepeatsP2', lt, 'B')
both = g.pure(KML + 'BooleanAND')
g.getv('bPhase2', both, 'A')
link(lt, 'ReturnValue', both, 'B')
rb = g.branch()
link(parent, 'then', rb, 'execute')
link(both, 'ReturnValue', rb, 'Condition')
si = g.set('LeapIndex')
link(rb, 'then', si, 'execute')
link(nx, 'ReturnValue', si, 'LeapIndex')
again = g.call(WOLF + '.Evt_LeapAgain')
chain(si, again)
s0 = g.set('LeapIndex')
lit(s0, 'LeapIndex', 0)
link(rb, 'else', s0, 'execute')
ab = g.branch()
chain(s0, ab)
link(active(g), 'ReturnValue', ab, 'Condition')
arm = g.call(WOLF + '.Evt_ArmChainEnd')
link(ab, 'then', arm, 'execute')
join = g.branch()
lit(join, 'Condition', True)
for n_, p_ in ((again, 'then'), (arm, 'then'), (ab, 'else')):
    link(n_, p_, join, 'execute')
for q in nxt:
    link(join, 'then', q.get_owning_node(), str(q.get_pin_name()))

# event graph: leap repeat + chain end
g = GB(ev, 0, 14000)
g._place(E['Evt_LeapAgain'], True)
t1 = g.call(KSL + 'K2_SetTimerDelegate')
chain(E['Evt_LeapAgain'], t1)
link(E['Evt_LeapPrep'], 'OutputDelegate', t1, 'Delegate')
g.getv('LeapRepeatGap', t1, 'Time')
g.row(0, 14400)
g._place(E['Evt_LeapPrep'], True)
b1 = g.branch()
chain(E['Evt_LeapPrep'], b1)
link(active(g), 'ReturnValue', b1, 'Condition')
am = g.call(BASE + '.AimAtTarget')
link(b1, 'then', am, 'execute')
pl = g.call(BASE + '.PrepareLeap')
chain(am, pl)
g.getv('LeapAttack', pl, 'Attack')
t2 = g.call(KSL + 'K2_SetTimerDelegate')
chain(pl, t2)
link(E['Evt_LeapGo'], 'OutputDelegate', t2, 'Delegate')
g.getv('LeapRepeatWarn', t2, 'Time')
g.row(0, 14800)
g._place(E['Evt_LeapGo'], True)
b2 = g.branch()
chain(E['Evt_LeapGo'], b2)
link(active(g), 'ReturnValue', b2, 'Condition')
cw = g.call(BOSS + '.ClearWindupTelegraph')
link(b2, 'then', cw, 'execute')
sl = g.call(BASE + '.StartLeap')
chain(cw, sl)
g.getv('LeapAttack', sl, 'Attack')
g.row(0, 15200)
g._place(E['Evt_ArmChainEnd'], True)
t3 = g.call(KSL + 'K2_SetTimerDelegate')
chain(E['Evt_ArmChainEnd'], t3)
link(E['Evt_ChainEnd'], 'OutputDelegate', t3, 'Delegate')
g.getv('WolfChainRest', t3, 'Time')
g.row(0, 15600)
g._place(E['Evt_ChainEnd'], True)
b3 = g.branch()
chain(E['Evt_ChainEnd'], b3)
link(active(g), 'ReturnValue', b3, 'Condition')
link(b3, 'then', g.call(BASE + '.Evt_RecoveryDone'), 'execute')
bb.check_pending()

B.compile_blueprint(wolf)
cdo = u.get_default_object(B.generated_class(wolf))
cdo.set_editor_property('DashMaxSeconds', 1.5)
cdo.set_editor_property('LeapDuration', 0.35)
gce = list(cdo.get_editor_property('GroggyCancelEvents'))
cdo.set_editor_property('GroggyCancelEvents', gce + [u.Name(n) for n in ('Evt_LeapAgain', 'Evt_LeapPrep', 'Evt_LeapGo')])
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors: ' + str(bb.errors(wolf)))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
log('done')
