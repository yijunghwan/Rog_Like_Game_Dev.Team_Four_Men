"""Unreal Editor Python (editor closed): Arthur, 2026-11-25 user requests.
 1 '맵 전체에 검 소환하는거도 5번 반복 그동안 다른 스킬 사용가능': SwordVolley rounds (VolleyRounds 5, VolleyRoundGap 0.6): the
   last fired sword (Evt_VolleyFire repeat Branch else) -> VolleyRound + 1 < VolleyRounds ? reset counters / points -> timer
   Evt_VolleySpawn. CastSwordVolley sets VolleyRound 0. Short recovery = other skills meanwhile.
 2 '검의비를 1초에 8개씩': RainAutoMin = RainAutoMax = 1 s (RainZoneCount 4 x 2 swords in Excel).
 3 '2페이즈에서는 모든 스킬 시전속도, 스킬 자체속도, 전조 속도, 투사체 수 반복 수 등 강화': OnPhase2Start tail ->
   ApplyStatModifier(AttackSpeed +P2AttackSpeedPercent 50 %: windups / recoveries / telegraph times through Scaled),
   counts x P2CountScale 1.5 (rounded), projectile / move speeds x P2SpeedScale 1.3, intervals and warning times x P2TimeScale
   0.7; Phase2LockScale 0.5 (shorter lock between skills).
 4 '2페이즈 전환할 때 변신 중간에 플레이어를 넉백': transform start (On Damage Applied, Set AnimLockUntil = now +
   Phase2GroggyTime) -> timer Evt_P2Knock at Phase2GroggyTime x 0.5 -> player LaunchCharacter(away from Arthur x
   P2KnockForce 2600, +300 up, overrides XY) + a white burst (SafeImpactWorld) at Arthur.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, STATS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Fix1125h]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Fix1125hBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ARTC = bb.cls_path(art)
EB = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
ACT = '/Script/Engine.Actor.'
INT, REAL = bb.T('int'), bb.T('real')
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def evx(name):
    m = [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes()
         if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name]
    need(len(m) == 1, name)
    return m[0]


ev = G.get_graph_editor(B.find_event_graph(art))
names = [str(v) for v in B.list_member_variable_names(art)]
need('P2CountScale' not in names, 'already built')
for nm, ty, d in (('VolleyRounds', INT, 5), ('VolleyRound', INT, 0), ('VolleyRoundGap', REAL, 0.6), ('P2CountScale', REAL, 1.5),
                  ('P2SpeedScale', REAL, 1.3), ('P2TimeScale', REAL, 0.7), ('P2AttackSpeedPercent', REAL, 50.0),
                  ('P2KnockForce', REAL, 2600.0)):
    if nm not in names:
        bb.add_var(art, ev, nm, ty, d, 'Arthur', editable=nm not in ('VolleyRound',))
ev.add_custom_event_node('Evt_P2Knock')
B.compile_blueprint(art)
ev = G.get_graph_editor(B.find_event_graph(art))

# ---------------------------------------------------------------- 1 volley rounds
brs = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_IfThenElse'
       and not bb.pin(n, 'else', True).list_connected_pins() and any(
    'SetTimerbyEvent' in t(q.get_owning_node()) and any('Evt_VolleyFire' in bb.title(d.get_owning_node())
                                                        for d in bb.pin(q.get_owning_node(), 'Delegate').list_connected_pins())
    for q in bb.pin(n, 'then', True).list_connected_pins())]
need(len(brs) == 1, 'volley fire repeat branch ' + str(len(brs)))
br = brs[0]
g = GB(ev, br.get_node_pos().x + 320, br.get_node_pos().y + 400)
inc = g.set('VolleyRound')
ad = g.pure(KML + 'Add_IntInt', B=1)
g.getv('VolleyRound', ad, 'A')
link(ad, 'ReturnValue', inc, 'VolleyRound')
link(br, 'else', inc, 'execute')
lt = g.pure(KML + 'Less_IntInt')
g.getv('VolleyRound', lt, 'A')
g.getv('VolleyRounds', lt, 'B')
b2 = g.branch()
link(lt, 'ReturnValue', b2, 'Condition')
chain(inc, b2)
s1 = g.set('VolleySpawned')
lit(s1, 'VolleySpawned', 0)
link(b2, 'then', s1, 'execute')
s2 = g.set('VolleyFired')
lit(s2, 'VolleyFired', 0)
chain(s1, s2)
cl = g.call(ARR + 'Array_Clear')
g.getv('VolleyPoints', cl, 'TargetArray')
chain(s2, cl)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(cl, tm)
link(evx('Evt_VolleySpawn'), 'OutputDelegate', tm, 'Delegate')
g.getv('VolleyRoundGap', tm, 'Time')
ed = bb.graph(art, 'CastSwordVolley')
sa = [n for n in ed.list_all_nodes() if t(n) == 'SetSwordAttack']
need(len(sa) == 1, 'cast volley head')
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sa[0], 'then', True).list_connected_pins()]
bb.pin(sa[0], 'then', True).break_pin_links()
g = GB(ed, sa[0].get_node_pos().x + 320, sa[0].get_node_pos().y - 300)
r0 = g.set('VolleyRound')
lit(r0, 'VolleyRound', 0)
chain(sa[0], r0)
for n, pn in nxt:
    link(r0, 'then', n, pn)
done.append('volley rounds')

# ---------------------------------------------------------------- 2 rain every second
cdo = u.get_default_object(B.generated_class(art))
cdo.set_editor_property('RainAutoMin', 1.0)
cdo.set_editor_property('RainAutoMax', 1.0)
cdo.set_editor_property('Phase2LockScale', 0.5)
done.append('rain every 1 s, phase-2 lock x0.5')

# ---------------------------------------------------------------- 3 phase-2 boost
COUNTS = ['CrescentShots', 'FeatherVolleys', 'FeatherCount', 'SlashLines', 'SlashRounds', 'SpikeCount', 'SpikeArmCount',
          'BlinkSlashCount', 'VolleyCount', 'VolleyRounds', 'WhirlHits', 'RainZoneCount']
SPEEDS = ['CrescentSpeed', 'FeatherSpeed', 'VolleySpeed', 'WhirlSpeed']
TIMES = ['CrescentInterval', 'FeatherVolleyInterval', 'SlashStagger', 'SpikeInterval', 'VolleyInterval', 'WhirlInterval',
         'VolleyAim', 'RainAutoMin', 'RainAutoMax', 'ArthurSlashTele', 'FeatherWarn', 'SlashFinalWarn', 'SpikeWarn', 'RainSwordWarn',
         'BeamWarn', 'SlashRoundGap', 'BlinkSlashGap']
names = [str(v) for v in B.list_member_variable_names(art)]
ed = bb.graph(art, 'OnPhase2Start')
tail = [n for n in ed.list_all_nodes() if t(n) == 'SetGroggyLoopL']
need(len(tail) == 1 and not bb.pin(tail[0], 'then', True).list_connected_pins(), 'OnPhase2Start tail')
g = GB(ed, tail[0].get_node_pos().x + 320, tail[0].get_node_pos().y)
ap = g.call(STATS + 'ApplyStatModifier')
chain(tail[0], ap)
spec = g.node('Utilities|Struct|MakeARStatModifierSpec', False)
lit(spec, 'StatType', 'AttackSpeed')
lit(spec, 'Operation', 'AdditivePercent')
g.getv('P2AttackSpeedPercent', spec, 'Value')
link(spec, 'ARStatModifierSpec', ap, 'Spec')
link(g.self_(), 'self', ap, 'Target')
prev = ap
for var, scale, is_int in ([(v, 'P2CountScale', True) for v in COUNTS] + [(v, 'P2SpeedScale', False) for v in SPEEDS]
                           + [(v, 'P2TimeScale', False) for v in TIMES]):
    if var not in names:
        done.append('skip ' + var)
        continue
    s_ = g.set(var)
    m = g.pure(KML + 'Multiply_DoubleDouble')
    if is_int:
        cv = g.pure(KML + 'Conv_IntToDouble')
        g.getv(var, cv, 'InInt')
        link(cv, 'ReturnValue', m, 'A')
        g.getv(scale, m, 'B')
        rd = g.pure(KML + 'Round')
        link(m, 'ReturnValue', rd, 'A')
        link(rd, 'ReturnValue', s_, var)
    else:
        g.getv(var, m, 'A')
        g.getv(scale, m, 'B')
        link(m, 'ReturnValue', s_, var)
    chain(prev, s_)
    prev = s_
done.append('phase-2 boost')

# ---------------------------------------------------------------- 4 knockback in the middle of the transform
locks = [n for n in ev.list_all_nodes() if t(n) == 'SetAnimLockUntil' and any(
    'Phase2GroggyTime' in bb.title(x.get_owning_node()).replace(' ', '')
    for q in bb.pin(n, 'AnimLockUntil').list_connected_pins() for x in bb.pin(q.get_owning_node(), 'B').list_connected_pins())]
need(len(locks) == 1, 'transform lock ' + str(len(locks)))
lk = locks[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(lk, 'then', True).list_connected_pins()]
bb.pin(lk, 'then', True).break_pin_links()
g = GB(ev, lk.get_node_pos().x + 320, lk.get_node_pos().y - 400)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(lk, tm)
link(evx('Evt_P2Knock'), 'OutputDelegate', tm, 'Delegate')
half = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
g.getv('Phase2GroggyTime', half, 'A')
link(half, 'ReturnValue', tm, 'Time')
for n, pn in nxt:
    link(tm, 'then', n, pn)
kn = evx('Evt_P2Knock')
g = GB(ev, 0, 99000)
g._place(kn, True)
pc = g.pure('/Script/Engine.GameplayStatics.GetPlayerCharacter', PlayerIndex=0)
iv = g.macro('IsValid')
chain(kn, iv, 'then', 'exec')
link(pc, 'ReturnValue', iv, 'InputObject')
pl = g.pure(ACT + 'K2_GetActorLocation')
link(pc, 'ReturnValue', pl, 'self')
me = g.pure(ACT + 'K2_GetActorLocation')
link(g.self_(), 'self', me, 'self')
dv = g.pure(KML + 'Subtract_VectorVector')
link(pl, 'ReturnValue', dv, 'A')
link(me, 'ReturnValue', dv, 'B')
bv = g.pure(KML + 'BreakVector')
link(dv, 'ReturnValue', bv, 'InVec')
flat = g.pure(KML + 'MakeVector', Z=0.0)
link(bv, 'X', flat, 'X')
link(bv, 'Y', flat, 'Y')
nm_ = g.pure(KML + 'Normal')
link(flat, 'ReturnValue', nm_, 'A')
sc = g.pure(KML + 'Multiply_VectorFloat')
link(nm_, 'ReturnValue', sc, 'A')
g.getv('P2KnockForce', sc, 'B')
up = g.pure(KML + 'Add_VectorVector', B='0,0,300')
link(sc, 'ReturnValue', up, 'A')
la = g.call('/Script/Engine.Character.LaunchCharacter', bXYOverride=True, bZOverride=False)
link(pc, 'ReturnValue', la, 'self')
link(up, 'ReturnValue', la, 'LaunchVelocity')
link(iv, 'Is Valid', la, 'execute')
fx = g.call(EB + '.SpawnGroundFX', StartFB=u.load_asset('/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/P2/FB_Arthur_P2_SafeImpactWorld'),
            Scale=2.0, StretchY=1.0, Life=0.0)
chain(la, fx)
link(me, 'ReturnValue', fx, 'Location')
done.append('transform knockback')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save')
u.log_warning('[Fix1125h] ' + ' | '.join(done) + f' backup {bk}')
