"""Unreal Editor Python (editor closed), 2026-12-03 user requests (BP_Boss_Arthur only, backup; Excel updated with the same numbers):
 1 '회전베기를 지금 텀을 두고 ... 가렌 스킬처럼 텀 없이 계속 회전 공격 반복재생해놓고 이속을 조금 감소시키는 느낌으로':
   - Evt_WhirlHit: the per-slash lunge (LaunchCharacter toward the player) is cut off -> no stop-and-go.
   - steady walk instead: WhirlSpeed 0 -> 420 (Arthur move 525 x 0.8) through the existing Evt_WhirlMove (0.03 s tick,
     stops 120 cm from the player).
   - the spin picture: only the first slash spawns it, as a loop (LoopFB = the same P1/P2 WhirlActiveWorld, Life = WhirlHits x
     WhirlInterval, attached) instead of restarting a one-shot every slash. Damage ticks (WhirlHits 8 x 0.5 s) unchanged.
 2 '대신 원 전조를 좀 길게': Backstab (whirl) WindupSeconds 0.26 -> 0.6 (the circle telegraph lasts the windup).
 4 '늑대 돌진 속도는 5% 줄여': BP_Boss_Wolf DashSpeed x 0.95.
 3 '+자로 검이 솟는 공격 패턴을 x자 패턴도': new function SpikeX (copy of SpikePlus with the 4 diagonal directions, same
   SpikeArmCount / SpikeArmStep). Evt_SpikeMark start: bSpikeX = RandomBool (50 %, per round). Every SpikePlus call ->
   Branch(bSpikeX): SpikeX or SpikePlus (both fill SpikePlusPts) -> consumers read SpikePlusPts. The hit of a round uses the
   shape of its own warning.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WhirlSpikeX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/WhirlSpikeXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
VEC = bb.struct_t(u.Vector.static_struct())
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def cev(ed, name):
    m = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == name]
    need(len(m) == 1, name)
    return m[0]


need(not G.get_graph_editor_by_name(art, 'SpikeX'), 'already built')
ev = G.get_graph_editor(B.find_event_graph(art))
bb.add_var(art, ev, 'bSpikeX', bb.T('bool'), 'false', 'Arthur', editable=False)
bb.new_function(art, 'SpikeX', (('Center', VEC),), (('Points', B.get_array_type(VEC)),))
B.compile_blueprint(art)

# ---------------------------------------------------------------- SpikeX (diagonals)
ed = bb.graph(art, 'SpikeX')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
cl = g.call(ARR + 'Array_Clear')
chain(e, cl)
g.getv('SpikePlusPts', cl, 'TargetArray')
a0 = g.call(ARR + 'Array_Add')
chain(cl, a0)
g.getv('SpikePlusPts', a0, 'TargetArray')
link(e, 'Center', a0, 'NewItem')
lp = g.macro('ForLoop')
link(a0, 'then', lp, 'execute')
lit(lp, 'FirstIndex', 1)
g.getv('SpikeArmCount', lp, 'LastIndex')
kd = g.pure(KML + 'Conv_IntToDouble')
link(lp, 'Index', kd, 'InInt')
dist = g.pure(KML + 'Multiply_DoubleDouble')
link(kd, 'ReturnValue', dist, 'A')
g.getv('SpikeArmStep', dist, 'B')
prev = (lp, 'LoopBody')
D = 0.70710678
for dx, dy in ((D, D), (-D, D), (D, -D), (-D, -D)):
    dv = g.pure(KML + 'MakeVector', X=dx, Y=dy, Z=0.0)
    off = g.pure(KML + 'Multiply_VectorFloat')
    link(dv, 'ReturnValue', off, 'A')
    link(dist, 'ReturnValue', off, 'B')
    pt = g.pure(KML + 'Add_VectorVector')
    link(e, 'Center', pt, 'A')
    link(off, 'ReturnValue', pt, 'B')
    ad = g.call(ARR + 'Array_Add')
    link(prev[0], prev[1], ad, 'execute')
    g.getv('SpikePlusPts', ad, 'TargetArray')
    link(pt, 'ReturnValue', ad, 'NewItem')
    prev = (ad, 'then')
ret = g._place(bb.result_of(ed), True)
link(lp, 'Completed', ret, 'execute')
g.getv('SpikePlusPts', ret, 'Points')
B.compile_blueprint(art)
ev = G.get_graph_editor(B.find_event_graph(art))

# ---------------------------------------------------------------- every SpikePlus call -> Branch(bSpikeX)
graphs = [ev]
u.log_warning('[WhirlSpikeX] step spikex function ok')
nsites = 0
for ed in graphs:
    for sp in [n for n in ed.list_all_nodes() if t(n) == 'SpikePlus']:
        ins = list(bb.pin(sp, 'execute').list_connected_pins())
        outs = list(bb.pin(sp, 'then', True).list_connected_pins())
        users = list(bb.pin(sp, 'Points', True).list_connected_pins())
        csrc = bb.pin(sp, 'Center').list_connected_pins()
        need(ins and csrc, 'SpikePlus inputs')
        p = sp.get_node_pos()
        g = GB(ed, p.x, p.y - 400)
        br = g.branch()
        g.getv('bSpikeX', br, 'Condition')
        for q in ins:
            link(q.get_owning_node(), str(q.get_pin_name()), br, 'execute')
        bb.pin(sp, 'execute').break_pin_links()
        link(br, 'else', sp, 'execute')
        sx = g.call(ART + '.SpikeX')
        link(br, 'then', sx, 'execute')
        link(csrc[0].get_owning_node(), str(csrc[0].get_pin_name()), sx, 'Center')
        for q in outs:
            link(sx, 'then', q.get_owning_node(), str(q.get_pin_name()))
        bb.pin(sp, 'Points', True).break_pin_links()
        for q in users:
            g.getv('SpikePlusPts', q.get_owning_node(), str(q.get_pin_name()))
        nsites += 1
need(nsites >= 2, f'SpikePlus call sites {nsites}')
done.append(f'SpikeX + {nsites} SpikePlus call sites branched')
u.log_warning('[WhirlSpikeX] step call sites ok')

mk = cev(ev, 'Evt_SpikeMark')
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(mk, 'then', True).list_connected_pins()]
bb.pin(mk, 'then', True).break_pin_links()
g = GB(ev, mk.get_node_pos().x + 250, mk.get_node_pos().y - 250)
sv = g.set('bSpikeX')
link(mk, 'then', sv, 'execute')
rb = g.pure(KML + 'RandomBool')
link(rb, 'ReturnValue', sv, 'bSpikeX')
for o, op in nxt:
    link(sv, 'then', o, op)
done.append('Evt_SpikeMark: bSpikeX = RandomBool')

# ---------------------------------------------------------------- whirl: no lunge, one looping spin picture
wh = cev(ev, 'Evt_WhirlHit')
cands = []
for n in ev.list_all_nodes():
    if t(n) != 'LaunchCharacter':
        continue
    seen, stack, hit = set(), [n], False
    while stack and not hit:       # does WhirlLungeSpeed feed this launch?
        x = stack.pop()
        if x.get_name() in seen:
            continue
        seen.add(x.get_name())
        for pn in bb.input_pins(x):
            for q in bb.pin(x, pn).list_connected_pins():
                o = q.get_owning_node()
                if 'WhirlLungeSpeed' in t(o):
                    hit = True
                if not o.find_input_pin('execute').is_valid() if hasattr(o, 'find_input_pin') else True:
                    stack.append(o)
    if hit:
        cands.append(n)
need(len(cands) == 1, f'whirl lunge {len(cands)}')
bb.pin(cands[0], 'execute').break_pin_links()
done.append('whirl lunge cut')
u.log_warning('[WhirlSpikeX] step lunge ok')

# (spin picture loop: fix_arthur_whirl_spin_fx.py, separate process - node creation here crashed the commandlet)
# ---------------------------------------------------------------- values
B.compile_blueprint(art)
c = u.get_default_object(B.generated_class(art))
c.set_editor_property('WhirlSpeed', 420.0)
u.log_warning('[WhirlSpikeX] step F cdo')
atk = list(c.get_editor_property('Attacks'))
hit = 0
for a in atk:
    if str(a.get_editor_property('AttackId')) == 'Backstab':
        a.set_editor_property('WindupSeconds', 0.6)
        hit += 1
need(hit == 1, 'Backstab attack')
c.set_editor_property('Attacks', atk)
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save')
# 4 '늑대 돌진 속도는 5% 줄여': BP_Boss_Wolf DashSpeed x 0.95
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
wc = u.get_default_object(B.generated_class(wolf))
old = wc.get_editor_property('DashSpeed')
wc.set_editor_property('DashSpeed', round(old * 0.95))
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'wolf errors')
need(A.save_loaded_asset(wolf, False), 'save wolf')
done.append(f'wolf DashSpeed {old} -> {round(old * 0.95)}')
u.log_warning('[WhirlSpikeX] ' + ' | '.join(done) + f' | WhirlSpeed 420, Backstab windup 0.6 | backup {bk}')
