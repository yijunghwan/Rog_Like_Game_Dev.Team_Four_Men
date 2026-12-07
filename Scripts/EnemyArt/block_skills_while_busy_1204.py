"""Unreal Editor Python (headless), 2026-12-04 user '보스 스킬들 전부 현재 스킬이 끝날 때까지 다른 스킬 못쓰게 하자'.
A skill's timer chain (volleys, repeats, slams ...) keeps running after the attack recovery ends, so FindUsableAttack could pick
the next skill while the previous one was still going.
 BP_BossBase:
  - new var SkillBusyUntil (real, 0): game time until which a skill part that is not a timer (spawned beam ...) still runs.
  - new var bSkillBusyNow (bool, internal).
  - new function BlockSkillsWhileBusy: busy = SkillBusyUntil > now OR any GroggyCancelEvents timer active (K2_IsTimerActive by
    name - the same list CancelBossEffects clears, every boss lists its skill chain events there). Busy -> for every attack whose
    AttackId is in SkillIds: PushAttackReady(Id, Cooldown, now + 0.05) (only pushes later, never earlier).
  - FindUsableAttack (BossBase override, the AI chase loop itself is unchanged): entry -> BlockSkillsWhileBusy -> the old body.
    Basic attacks (not in SkillIds) are not blocked.
 Arthur CastEnergyBeam: after the Root -> SkillBusyUntil = now + BeamWarn + BeamActive + 0.1 (the beam is an actor, not a timer).
 Ork lord CastWater (if it exists): SkillBusyUntil = now + WaterShots x WaterTurnDistance / WaterBallSpeed + 0.2 (next ball goes
   when the previous one turns, chained inside the ball actors).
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

bb.TAG[0] = '[SkillBusy]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SkillBusyBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
RELS = ('Base/BP_BossBase', 'Final/BP_Boss_Arthur', 'Ch2/BP_Boss_OrkLord', 'Ch1/BP_Boss_Wolf', 'Ch3/BP_Boss_DungeonCore')
for r in RELS:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
done = []

# no boss may override FindUsableAttack on its own (the hook sits in BossBase)
for r in RELS[1:]:
    gs = [str(g.get_name()) for g in B.list_graphs(bb.load(BPS + r))]
    need('FindUsableAttack' not in gs, r + ' overrides FindUsableAttack')

base = bb.load(BPS + 'Base/BP_BossBase')
BOSSP = bb.cls_path(base)
ev = G.get_graph_editor(B.find_event_graph(base))
bb.add_var(base, ev, 'SkillBusyUntil', bb.T('real'), 0.0, 'Boss', editable=False)
bb.add_var(base, ev, 'bSkillBusyNow', bb.T('bool'), 'false', 'Boss', editable=False)
B.compile_blueprint(base)

ed = bb.new_function(base, 'BlockSkillsWhileBusy')
entry = bb.entry_of(ed)
g = GB(ed, 300, 0)
now = g.pure(KSL + 'GetGameTimeInSeconds')
gt = g.pure(KML + 'Greater_DoubleDouble')
g.getv('SkillBusyUntil', gt, 'A')
link(now, 'ReturnValue', gt, 'B')
s0 = g.set('bSkillBusyNow')
link(gt, 'ReturnValue', s0, 'bSkillBusyNow')
chain(entry, s0)
fe = g.macro('ForEachLoop')
g.getv('GroggyCancelEvents', fe, 'Array')
chain(s0, fe, 'then', 'Exec')
ns = g.pure('/Script/Engine.KismetStringLibrary.Conv_NameToString')
link(fe, 'Array Element', ns, 'InName')
ia = g.pure(KSL + 'K2_IsTimerActive')
link(g.self_(), 'self', ia, 'Object')
link(ns, 'ReturnValue', ia, 'FunctionName')
br = g.branch()
link(fe, 'LoopBody', br, 'execute')
link(ia, 'ReturnValue', br, 'Condition')
s1 = g.set('bSkillBusyNow')
bb.lit(s1, 'bSkillBusyNow', True)
chain(br, s1)
g.row(300, 700)
b2 = g.branch()
link(fe, 'Completed', b2, 'execute')
g.getv('bSkillBusyNow', b2, 'Condition')
fa = g.macro('ForEachLoop')
g.getv('Attacks', fa, 'Array')
chain(b2, fa, 'then', 'Exec')
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(fa, 'Array Element', brk, bb.input_pins(brk)[0])
outs = bb.output_pins(brk)
fid = [x for x in outs if x.startswith('AttackId')][0]
fcd = [x for x in outs if x.startswith('Cooldown')][0]
has = g.pure(ARR + 'Array_Contains')
g.getv('SkillIds', has, 'TargetArray')
link(brk, fid, has, 'ItemToFind')
b3 = g.branch()
link(fa, 'LoopBody', b3, 'execute')
link(has, 'ReturnValue', b3, 'Condition')
pr = g.call(BOSSP + '.PushAttackReady')
chain(b3, pr)
link(brk, fid, pr, 'Id')
link(brk, fcd, pr, 'Cooldown')
ra = g.pure(KML + 'Add_DoubleDouble', B=0.05)
link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', ra, 'A')
link(ra, 'ReturnValue', pr, 'ReadyAt')
done.append('BossBase BlockSkillsWhileBusy')
bb.check_pending()
B.compile_blueprint(base)

fu = bb.graph(base, 'FindUsableAttack')
fe_ = bb.entry_of(fu)
outp = bb.pin(fe_, 'then', True)
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in outp.list_connected_pins()]
need(len(nxt) == 1 and t(nxt[0][0]) != 'BlockSkillsWhileBusy', 'FindUsableAttack first ' + str([t(o) for o, _ in nxt]))
outp.break_pin_links()
p = fe_.get_node_pos()
g = GB(fu, p.x + 60, p.y - 300)
call = g.call(BOSSP + '.BlockSkillsWhileBusy')
link(fe_, 'then', call, 'execute')
link(call, 'then', nxt[0][0], nxt[0][1])
done.append('BossBase FindUsableAttack entry -> BlockSkillsWhileBusy -> ' + t(nxt[0][0]))
bb.check_pending()
B.compile_blueprint(base)
need(not bb.errors(base), 'BossBase errors ' + str(bb.errors(base)))
need(A.save_loaded_asset(base, False), 'save BossBase')


def busy_after(bp, fn_name, build, label, after_root=False):
    ed = bb.graph(bp, fn_name)
    e = [n for n in ed.list_all_nodes() if t(n) == fn_name]
    need(len(e) == 1, 'entry ' + fn_name)
    node = e[0]
    if after_root:
        nx = [q.get_owning_node() for q in bb.pin(node, 'then', True).list_connected_pins()]
        need(len(nx) == 1 and t(nx[0]) == 'ApplyCrowdControl', label + ' root first')
        node = nx[0]
    outp = bb.pin(node, 'then', True)
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in outp.list_connected_pins()]
    need(len(nxt) == 1 and t(nxt[0][0]) != 'SetSkillBusyUntil', label + ' next ' + str([t(o) for o, _ in nxt]))
    outp.break_pin_links()
    p = node.get_node_pos()
    g = GB(ed, p.x + 40, p.y - 900)
    s = g.set('SkillBusyUntil')
    d = build(g)
    ad = g.pure(KML + 'Add_DoubleDouble')
    link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', ad, 'A')
    link(d[0], d[1], ad, 'B')
    link(ad, 'ReturnValue', s, 'SkillBusyUntil')
    link(node, 'then', s, 'execute')
    link(s, 'then', nxt[0][0], nxt[0][1])
    done.append(label + ' -> SkillBusyUntil')


def add2(g, a, b, c=0.0):
    n = g.pure(KML + 'Add_DoubleDouble')
    g.getv(a, n, 'A')
    g.getv(b, n, 'B')
    m = g.pure(KML + 'Add_DoubleDouble', B=c)
    link(n, 'ReturnValue', m, 'A')
    return m, 'ReturnValue'


art = bb.load(BPS + 'Final/BP_Boss_Arthur')
busy_after(art, 'CastEnergyBeam', lambda g: add2(g, 'BeamWarn', 'BeamActive', 0.1), 'Arthur CastEnergyBeam', True)
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')

ork = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
gs = [str(x.get_name()) for x in B.list_graphs(ork)]
water = [x for x in gs if 'Water' in x]
done.append('OrkLord water graphs ' + str(water))
if 'CastWater' in gs:
    def wdur(g):
        c = g.pure(KML + 'Conv_IntToDouble')
        g.getv('WaterShots', c, 'InInt')
        dv = g.pure(KML + 'SafeDivide')
        g.getv('WaterTurnDistance', dv, 'A')
        g.getv('WaterBallSpeed', dv, 'B')
        m = g.pure(KML + 'Multiply_DoubleDouble')
        link(c, 'ReturnValue', m, 'A')
        link(dv, 'ReturnValue', m, 'B')
        a = g.pure(KML + 'Add_DoubleDouble', B=0.2)
        link(m, 'ReturnValue', a, 'A')
        return a, 'ReturnValue'
    busy_after(ork, 'CastWater', wdur, 'OrkLord CastWater')
    bb.check_pending()
    B.compile_blueprint(ork)
    need(not bb.errors(ork), 'ork errors ' + str(bb.errors(ork)))
    need(A.save_loaded_asset(ork, False), 'save ork')
for r in RELS[1:]:
    c = u.get_default_object(B.generated_class(bb.load(BPS + r)))
    done.append(r + ' SkillIds ' + str([str(x) for x in c.get_editor_property('SkillIds')]))
done.append('backup ' + str(bk))
u.log_warning('[SkillBusy] DONE\n' + '\n'.join(done))
