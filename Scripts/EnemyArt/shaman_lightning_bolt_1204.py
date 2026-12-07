"""Unreal Editor Python (editor closed), 2026-12-04 user '오크 주술사 번개 스킬을 오크 로드꺼 플레이어 위치에 1개 소환을 2번 반복하는거로 변경'.
BP_Ork_Shaman (backup), Lightning only (Fire / Water / Wind unchanged):
 - windup: instead of ShowSectorTelegraph -> ShamanBoltIndex = 0 -> ShamanBoltMark(Scaled windup): point = player XY on the shaman's floor,
   the ork lord's lightning warning (FB_LordLightningWarningWorld loop, scale BoltRadius / 137.5 like the lord) for that time.
 - release: instead of SpawnMeleeHitbox (+ ground FX) -> ShamanBoltStrike: DamageCircleAt(point, BoltRadius) + the lord's strike and contact
   pictures + Stun LightningStun if the player is inside (same as the lord). Then ShamanBoltIndex + 1 < BoltRepeats (2) -> BoltRepeatGap (0.4,
   lord LightningRepeatGap) -> Evt_ShamanBoltAgain: mark the player's new position for BoltRepeatWarn (0.8 = the shaman's lightning windup)
   -> Evt_ShamanBoltHit -> strike again. BoltRadius 150 = lord LightningRadius. Damage name / coefficient = the shaman's Lightning attack.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, COMBAT, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ShamanBolt]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ShamanBoltBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Ork_Shaman.uasset', bk)
FX = '/Game/Game/Art/Characters/Enemies/Ch2/OrcLord/FX/'
WARN, STRIKE, CONTACT = (u.load_asset(FX + n) for n in ('FB_LordLightningWarningWorld', 'FB_LordLightningStrike', 'FB_LordLightningContactWorld'))
need(WARN and STRIKE and CONTACT, 'lord lightning flipbooks')
VEC = bb.struct_t(u.Vector.static_struct())


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


sh = bb.load(BPS + 'Ch2/BP_Ork_Shaman')
SH = bb.cls_path(sh)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
need('BoltRepeats' not in [str(v) for v in B.list_member_variable_names(sh)], 'already built')
ATTACK_T = bb.pin(bb.entry_of(bb.graph(sh, 'OnAttackRelease')), 'Attack', True).get_pin_type()
ev = G.get_graph_editor(B.find_event_graph(sh))
for name, typ, dv, edit in (('BoltRadius', bb.T('real'), 150.0, True), ('BoltRepeats', bb.T('int'), 2, True),
                            ('BoltRepeatGap', bb.T('real'), 0.4, True), ('BoltRepeatWarn', bb.T('real'), 0.8, True),
                            ('ShamanBoltIndex', bb.T('int'), 0, False), ('ShamanBoltPoint', VEC, '', False),
                            ('ShamanBoltAttack', ATTACK_T, '', False)):
    bb.add_var(sh, ev, name, typ, dv, 'Shaman', editable=edit)
bb.new_function(sh, 'ShamanBoltMark', (('Life', bb.T('real')),))
bb.new_function(sh, 'ShamanBoltStrike', (('Attack', ATTACK_T),))
ev.add_custom_event_node('Evt_ShamanBoltAgain')
ev.add_custom_event_node('Evt_ShamanBoltHit')
ev.add_custom_event_node('Evt_ShamanBoltNext')
B.compile_blueprint(sh)


def ground_fx(g, prev, prev_pin, start=None, loop=None, life=None, scale_r=True):
    n = g.call(BASE + '.SpawnGroundFX', StretchY=1.0)
    link(prev, prev_pin, n, 'execute')
    if start:
        lit(n, 'StartFB', start)
    if loop:
        lit(n, 'LoopFB', loop)
    if life is not None:
        link(life[0], life[1], n, 'Life')
    else:
        lit(n, 'Life', 0.0)
    if scale_r:
        dv = g.pure(KML + 'Divide_DoubleDouble', B=137.5)
        g.getv('BoltRadius', dv, 'A')
        link(dv, 'ReturnValue', n, 'Scale')
    else:
        lit(n, 'Scale', 1.0)
    g.getv('ShamanBoltPoint', n, 'Location')
    return n


# ShamanBoltMark(Life)
ed = bb.graph(sh, 'ShamanBoltMark')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
sp = g.set('ShamanBoltPoint')
chain(e, sp)
iv = g.pure('/Script/Engine.KismetSystemLibrary.IsValid')
g.getv('TargetActor', iv, 'Object')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
fl = g.pure(BASE + '.GetFloorLocation', Offset=2.0)
bt = g.pure(KML + 'BreakVector')
link(tl, 'ReturnValue', bt, 'InVec')
bf = g.pure(KML + 'BreakVector')
link(fl, 'Location', bf, 'InVec')
mv = g.pure(KML + 'MakeVector')
link(bt, 'X', mv, 'X')
link(bt, 'Y', mv, 'Y')
link(bf, 'Z', mv, 'Z')
sel = g.pure(KML + 'SelectVector')
link(mv, 'ReturnValue', sel, 'A')
link(fl, 'Location', sel, 'B')
link(iv, 'ReturnValue', sel, 'bPickA')
link(sel, 'ReturnValue', sp, 'ShamanBoltPoint')
ground_fx(g, sp, 'then', loop=WARN, life=(e, 'Life'))

# ShamanBoltStrike(Attack)
ed = bb.graph(sh, 'ShamanBoltStrike')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
sa = g.set('ShamanBoltAttack')
chain(e, sa)
link(e, 'Attack', sa, 'ShamanBoltAttack')
dc = g.call(BASE + '.DamageCircleAt')
chain(sa, dc)
link(e, 'Attack', dc, 'Attack')
g.getv('ShamanBoltPoint', dc, 'Location')
g.getv('BoltRadius', dc, 'Radius')
f1 = ground_fx(g, dc, 'then', start=STRIKE, scale_r=False)
f2 = ground_fx(g, f1, 'then', start=CONTACT)
iv = g.macro('IsValid')
link(f2, 'then', iv, 'exec')
g.getv('TargetActor', iv, 'InputObject')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
d2 = g.pure(KML + 'Distance2D')
link(tl, 'ReturnValue', d2, 'V1')
g.getv('ShamanBoltPoint', d2, 'V2')
le = g.pure(KML + 'LessEqual_DoubleDouble')
link(d2, 'ReturnValue', le, 'A')
g.getv('BoltRadius', le, 'B')
br = g.branch()
link(iv, 'Is Valid', br, 'execute')
link(le, 'ReturnValue', br, 'Condition')
cc = g.call(COMBAT + 'ApplyCrowdControl', CCType='Stun', bAffectedByTenacity=True)
link(br, 'then', cc, 'execute')
g.getv('TargetActor', cc, 'Target')
g.getv('LightningStun', cc, 'Duration')
# repeat?
nxt = g.pure(KML + 'Add_IntInt', B=1)
g.getv('ShamanBoltIndex', nxt, 'A')
lt = g.pure(KML + 'Less_IntInt')
link(nxt, 'ReturnValue', lt, 'A')
g.getv('BoltRepeats', lt, 'B')
br2 = g.branch()
for src in ((cc, 'then'), (br, 'else'), (iv, 'Is Not Valid')):
    link(src[0], src[1], br2, 'execute')
link(lt, 'ReturnValue', br2, 'Condition')
si = g.set('ShamanBoltIndex')
link(br2, 'then', si, 'execute')
link(nxt, 'ReturnValue', si, 'ShamanBoltIndex')
B.compile_blueprint(sh)
ed_s = bb.graph(sh, 'ShamanBoltStrike')
si = [n for n in ed_s.list_all_nodes() if n.get_class().get_name() == 'K2Node_VariableSet' and 'ShamanBoltIndex' in t(n)][0]
gs = GB(ed_s, si.get_node_pos().x + 300, si.get_node_pos().y)
cn = gs.call(SH + '.Evt_ShamanBoltNext')
chain(si, cn)
B.compile_blueprint(sh)

ev = G.get_graph_editor(B.find_event_graph(sh))
ag = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_ShamanBoltAgain'][0]
hi = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_ShamanBoltHit'][0]
nxe = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_ShamanBoltNext'][0]
g = GB(ev, 0, 138000)
g._place(nxe, True)
tm = g.call(KSL + 'K2_SetTimerDelegate', bLooping=False)
link(nxe, 'then', tm, 'execute')
g.getv('BoltRepeatGap', tm, 'Time')
link(ag, 'OutputDelegate', tm, 'Delegate')
g = GB(ev, 0, 140000)
g._place(ag, True)
mk = g.call(SH + '.ShamanBoltMark')
link(ag, 'then', mk, 'execute')
g.getv('BoltRepeatWarn', mk, 'Life')
tm2 = g.call(KSL + 'K2_SetTimerDelegate', bLooping=False)
chain(mk, tm2)
g.getv('BoltRepeatWarn', tm2, 'Time')
link(hi, 'OutputDelegate', tm2, 'Delegate')
g._place(hi, True)
stv = g.call(SH + '.ShamanBoltStrike')
link(hi, 'then', stv, 'execute')
g.getv('ShamanBoltAttack', stv, 'Attack')

# windup / release Lightning branches
ed = bb.graph(sh, 'OnAttackWindupStart')
st = [n for n in ed.list_all_nodes() if t(n) == 'ShowSectorTelegraph']
need(len(st) == 1, 'sector telegraph')
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(st[0], 'execute').list_connected_pins()]
entry = bb.entry_of(ed)
ed.remove_nodes([st[0]])
g = GB(ed, 0, 60000)
s0 = g.set('ShamanBoltIndex')
lit(s0, 'ShamanBoltIndex', 0)
for o, op in src:
    link(o, op, s0, 'execute')
mk = g.call(SH + '.ShamanBoltMark')
chain(s0, mk)
sc = bb.windup_time(g, entry, 'Attack', BASE)
link(sc, 'Result', mk, 'Life')

ed = bb.graph(sh, 'OnAttackRelease')
mh = [n for n in ed.list_all_nodes() if t(n) == 'SpawnMeleeHitbox']
need(len(mh) == 1, 'melee hitbox')
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(mh[0], 'execute').list_connected_pins()]
gfx = [q.get_owning_node() for q in bb.pin(mh[0], 'then', True).list_connected_pins()]
entry = bb.entry_of(ed)
ed.remove_nodes([mh[0]] + [x for x in gfx if 'SpawnGroundFX' in t(x)])
g = GB(ed, 0, 60000)
stv = g.call(SH + '.ShamanBoltStrike')
for o, op in src:
    link(o, op, stv, 'execute')
link(entry, 'Attack', stv, 'Attack')
bb.check_pending()
B.compile_blueprint(sh)
errs = bb.errors(sh)
need(not errs, 'errors ' + str(errs))
need(A.save_loaded_asset(sh, False), 'save')
u.log_warning(f'[ShamanBolt] lightning = player-position bolt x2 | backup {bk}')
