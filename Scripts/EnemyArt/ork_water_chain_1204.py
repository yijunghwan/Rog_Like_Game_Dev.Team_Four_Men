"""Unreal Editor Python (editor closed), 2026-12-04 user '수속성은 한번에 여러갈래로 날리는데 이거를 한개씩 날리는거로 5연발로 바꿔줘
발사 타이밍은 물이 날라가고 방향 전환을 할 타이밍에 날리는 거로' + '처음 쏠 때는 첫 조준 방향으로 하고 그 다음은 다시 타겟팅하는거로'.
BP_Boss_OrkLord (backup) + BP_WaterBounceBall (backup):
 - WaterShots 8 -> 5 = shots per cast. Telegraph (PrepWater ShowFanLineTelegraph) Count -> 1 line (the first aim).
 - FireWaterFan: one ball per call (loop 0..0, angle 0) along WaterAimDir; after StartTurns the ball gets SetChainLord(self).
 - CastWater: WaterAttack = Attack, WaterChainLeft = WaterShots - 1, WaterAimDir = AttackDirection (first aim) -> FireWaterFan.
 - WaterChainNext (called by a ball): WaterChainLeft > 0 -> -1 -> WaterAimDir = Normal2D(player - self) (re-target; no player keeps the
   last direction) -> FireWaterFan(WaterAttack).
 - BP_WaterBounceBall: ChainLord (BP_Boss_OrkLord ref), SetChainLord(Lord), ChainFire = IsValid(ChainLord) -> ChainLord.WaterChainNext ->
   ChainLord = None. Called at the start of Evt_Turn (its first direction change) and at End Play (hit before turning -> chain goes on).
   Shaman water balls never get a ChainLord -> unchanged.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WaterChain]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/WaterChainBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Ch2/BP_Boss_OrkLord', 'Ch2/BP_WaterBounceBall'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
VEC = bb.struct_t(u.Vector.static_struct())


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


lord = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
LORD = bb.cls_path(lord)
need('WaterChainLeft' not in [str(v) for v in B.list_member_variable_names(lord)], 'already built')
ATTACK_T = bb.pin(bb.entry_of(bb.graph(lord, 'CastWater')), 'Attack', True).get_pin_type()
ev = G.get_graph_editor(B.find_event_graph(lord))
bb.add_var(lord, ev, 'WaterAttack', ATTACK_T, '', 'OrkLord', editable=False)
bb.add_var(lord, ev, 'WaterChainLeft', bb.T('int'), 0, 'OrkLord', editable=False)
bb.add_var(lord, ev, 'WaterAimDir', VEC, '', 'OrkLord', editable=False)
bb.new_function(lord, 'WaterChainNext')
B.compile_blueprint(lord)

# ---------------- ball
ball = bb.load(BPS + 'Ch2/BP_WaterBounceBall')
BALL = bb.cls_path(ball)
ev = G.get_graph_editor(B.find_event_graph(ball))
bb.add_var(ball, ev, 'ChainLord', B.get_object_reference_type(B.generated_class(lord)), '', 'Water', editable=False)
bb.new_function(ball, 'SetChainLord', (('Lord', B.get_object_reference_type(B.generated_class(lord))),))
bb.new_function(ball, 'ChainFire')
B.compile_blueprint(ball)
ed = bb.graph(ball, 'SetChainLord')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
s = g.set('ChainLord')
chain(e, s)
link(e, 'Lord', s, 'ChainLord')
ed = bb.graph(ball, 'ChainFire')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
iv = g.macro('IsValid')
link(e, 'then', iv, 'exec')
g.getv('ChainLord', iv, 'InputObject')
cl = g.set('ChainLord')                      # clear first (no double fire), then call
link(iv, 'Is Valid', cl, 'execute')
lr = g.get('ChainLord')
nx = g.call(LORD + '.WaterChainNext')
chain(cl, nx)
link(lr, 'ChainLord', nx, 'self')
B.compile_blueprint(ball)
ev = G.get_graph_editor(B.find_event_graph(ball))
for evname, kind in (('Evt_Turn', 'K2Node_CustomEvent'), ('EndPlay', 'K2Node_Event')):
    en = [n for n in ev.list_all_nodes() if n.get_class().get_name() == kind and (t(n) == evname if kind == 'K2Node_CustomEvent' else 'EndPlay' in t(n))]
    need(len(en) == 1, evname)
    en = en[0]
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(en, 'then', True).list_connected_pins()]
    bb.pin(en, 'then', True).break_pin_links()
    g = GB(ev, en.get_node_pos().x + 150, en.get_node_pos().y - 250)
    cf = g.call(BALL + '.ChainFire')
    link(en, 'then', cf, 'execute')
    for o, op in nxt:
        link(cf, 'then', o, op)
save(ball)
u.log_warning('[WaterChain] ball ok')

# ---------------- lord
B.compile_blueprint(lord)
ed = bb.graph(lord, 'FireWaterFan')
nodes = ed.list_all_nodes()
lp = [n for n in nodes if t(n) == 'ForLoop'][0]
bb.pin(lp, 'LastIndex').break_pin_links()
lit(lp, 'LastIndex', 0)
rv = [n for n in nodes if t(n) == 'RotateVectorAroundAxis'][0]
bb.pin(rv, 'AngleDeg').break_pin_links()
lit(rv, 'AngleDeg', 0.0)
bb.pin(rv, 'InVect').break_pin_links()
g = GB(ed, rv.get_node_pos().x - 300, rv.get_node_pos().y)
g.getv('WaterAimDir', rv, 'InVect')
sp = [n for n in nodes if n.get_class().get_name() == 'K2Node_SpawnActorFromClass'][0]
stt = [n for n in nodes if t(n) == 'StartTurns'][0]
after = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(stt, 'then', True).list_connected_pins()]
bb.pin(stt, 'then', True).break_pin_links()
g = GB(ed, stt.get_node_pos().x + 250, stt.get_node_pos().y + 250)
sc = g.call(BALL + '.SetChainLord')
link(stt, 'then', sc, 'execute')
link(sp, 'ReturnValue', sc, 'self')
link(g.self_(), 'self', sc, 'Lord')
for o, op in after:
    link(sc, 'then', o, op)

ed = bb.graph(lord, 'CastWater')
e = bb.entry_of(ed)
fw = [n for n in ed.list_all_nodes() if t(n) == 'FireWaterFan'][0]
bb.pin(e, 'then', True).break_pin_links()
g = GB(ed, 200, 300)
s1 = g.set('WaterAttack')
link(e, 'then', s1, 'execute')
link(e, 'Attack', s1, 'WaterAttack')
s2 = g.set('WaterChainLeft')
chain(s1, s2)
sub = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('WaterShots', sub, 'A')
link(sub, 'ReturnValue', s2, 'WaterChainLeft')
s3 = g.set('WaterAimDir')
chain(s2, s3)
g.getv('AttackDirection', s3, 'WaterAimDir')
link(s3, 'then', fw, 'execute')

ed = bb.graph(lord, 'WaterChainNext')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
gt = g.pure(KML + 'Greater_IntInt', B=0)
g.getv('WaterChainLeft', gt, 'A')
br = g.branch()
link(e, 'then', br, 'execute')
link(gt, 'ReturnValue', br, 'Condition')
dl = g.set('WaterChainLeft')
link(br, 'then', dl, 'execute')
sub = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('WaterChainLeft', sub, 'A')
link(sub, 'ReturnValue', dl, 'WaterChainLeft')
pp = g.pure('/Script/Engine.GameplayStatics.GetPlayerPawn', PlayerIndex=0)
iv = g.macro('IsValid')
link(dl, 'then', iv, 'exec')
link(pp, 'ReturnValue', iv, 'InputObject')
sd = g.set('WaterAimDir')
link(iv, 'Is Valid', sd, 'execute')
pl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(pp, 'ReturnValue', pl, 'self')
ml = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', ml, 'self')
df = g.pure(KML + 'Subtract_VectorVector')
link(pl, 'ReturnValue', df, 'A')
link(ml, 'ReturnValue', df, 'B')
nm = g.pure(KML + 'Normal2D')
link(df, 'ReturnValue', nm, 'A')
link(nm, 'ReturnValue', sd, 'WaterAimDir')
fw = g.call(LORD + '.FireWaterFan')
link(sd, 'then', fw, 'execute')
link(iv, 'Is Not Valid', fw, 'execute')
g.getv('WaterAttack', fw, 'Attack')

ed = bb.graph(lord, 'PrepWater')
ft = [n for n in ed.list_all_nodes() if t(n) == 'ShowFanLineTelegraph'][0]
bb.pin(ft, 'Count').break_pin_links()
lit(ft, 'Count', 1)
bb.check_pending()
B.compile_blueprint(lord)
c = u.get_default_object(B.generated_class(lord))
old = c.get_editor_property('WaterShots')
c.set_editor_property('WaterShots', 5)
save(lord)
u.log_warning(f'[WaterChain] lord ok: WaterShots {old} -> 5, one ball per turn, telegraph 1 line | backup {bk}')
