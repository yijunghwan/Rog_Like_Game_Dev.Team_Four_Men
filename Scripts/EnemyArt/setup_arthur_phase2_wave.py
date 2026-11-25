"""Unreal Editor Python (editor closed): Arthur phase 2 as a second room wave, swap not visible (2026-11-19, user '그냥 죽는 거로 하고
죽었던 위치에 새로 소환', '방에 기본적으로 웨이브 개념', '보스방에는 2개 넣어달라 하면 돼', '새로 소환한 게 티가 나지 않게').
Replaces the 11-18 '<= 3 % HP' version (BP_Boss_Arthur restored from Saved/ArthurPhase2Backup_20261118_235223 before this runs).
Map side (room data, map owner): wave 1 = BP_Boss_Arthur (death reward none), wave 2 = BP_Boss_ArthurP2, start 'previous wave
cleared', delay 0, no spawn effect.

BP_Boss_Arthur (both phases, bIsPhase2Form tells them apart; bPhase2 stays true = the BossBase HP phase switch is not used):
  ReceiveCharacterDeath override (no parent call - headless cannot add one): bIsPhase2Form -> same as the parents did
     (bDeadHandled, OnAttackCleanup, CancelBossEffects, KillSummons, DestroyActor).
     phase 1 -> bDeadHandled, OnAttackCleanup, CancelBossEffects, KillSummons, the body STAYS (no destroy), SetLifeSpan(TransformTime
     + 10) only as a fallback when no phase 2 comes (test maps without waves).
  GetFacingRight / GetShownFlipbook: read by the phase-2 body.
  BeginPlay (after Parent): bIsPhase2Form -> Evt_P2Arrive: the dead Arthur in the world -> same location (teleport), same facing,
     same flipbook, then that body is destroyed - all in the spawn frame, before anything is drawn.
     -> invulnerable (OverallDamageReduction 100 + guarantee) + self stun TransformTime (+ TransformFlipbook when set)
     -> Evt_P2Ready after TransformTime: invulnerability off.
New Final/BP_Boss_ArthurP2 = child of BP_Boss_Arthur, CDO bIsPhase2Form true (its own skill list later).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB, STATS, COMBAT  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurWave]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ArthurWaveBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
P2_PATH = BPS + 'Final/BP_Boss_ArthurP2'
need(not A.does_asset_exist(P2_PATH), 'BP_Boss_ArthurP2 exists')
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
CHAR = '/Script/Action_RogueLike.ARBaseCharacter.'
HC = '/Script/Action_RogueLike.ARHealthComponent.'
PFC = '/Script/Paper2D.PaperFlipbookComponent.'
ACT = '/Script/Engine.Actor.'
ev = G.get_graph_editor(B.find_event_graph(art))
probe = ev.add_call_function_node(STATS + 'ApplyStatModifier')
HANDLE_T = bb.pin(probe, 'ReturnValue', True).get_pin_type()
ev.remove_nodes([probe])
FB_T = B.get_object_reference_type(u.PaperFlipbook)
for n, t, d, ed_ in (('bIsPhase2Form', bb.T('bool'), 'false', True), ('TransformTime', bb.T('real'), 3.0, True),
                     ('TransformFlipbook', FB_T, '', True), ('P2InvulHandle', HANDLE_T, '', False)):
    bb.add_var(art, ev, n, t, d, 'Arthur', editable=ed_)
ev.add_custom_event_node('Evt_P2Arrive')
ev.add_custom_event_node('Evt_P2Ready')
bb.new_function(art, 'GetFacingRight', (), (('bRight', bb.T('bool')),))
bb.new_function(art, 'GetShownFlipbook', (), (('Shown', FB_T),))
B.compile_blueprint(art)

# ---- getters for the phase-2 body
ed = bb.graph(art, 'GetFacingRight')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
r = bb.result_of(ed)
chain(e, r)
g.getv('bFacingRight', r, 'bRight')
ed = bb.graph(art, 'GetShownFlipbook')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
r = bb.result_of(ed)
chain(e, r)
gf = g.pure(PFC + 'GetFlipbook')
g.getv('Sprite', gf, 'self')
link(gf, 'ReturnValue', r, 'Shown')

# ---- death: phase 1 body stays
ev = G.get_graph_editor(B.find_event_graph(art))
de = B.add_event_override(art, 'ReceiveCharacterDeath', u.IntPoint(0, 9000))
need(de, 'death override')
B.compile_blueprint(art)
ev = G.get_graph_editor(B.find_event_graph(art))
de = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'characterdeath' in bb.title(n).replace(' ', '').lower()]
need(len(de) == 1, 'death event')
de = de[0]
g = GB(ev, 300, 9300)
br = g.branch()
link(de, 'then', br, 'execute')
g.getv('bIsPhase2Form', br, 'Condition')
# phase 2: what the parents did (BP_BossBase KillSummons, BP_EnemyBase bDeadHandled -> OnAttackCleanup -> DestroyActor)
g.row(600, 8700)
dd = g.set('bDeadHandled')
lit(dd, 'bDeadHandled', True)
link(br, 'then', dd, 'execute')
d1 = g.call(BASE + '.OnAttackCleanup')
chain(dd, d1)
d2 = g.call(BOSS + '.CancelBossEffects')
chain(d1, d2)
d3 = g.call(BOSS + '.KillSummons')
chain(d2, d3)
d4 = g.call(ACT + 'K2_DestroyActor')
chain(d3, d4)
# phase 1: the body stays
g.row(600, 9300)
sd = g.set('bDeadHandled')
lit(sd, 'bDeadHandled', True)
link(br, 'else', sd, 'execute')
c1 = g.call(BASE + '.OnAttackCleanup')
chain(sd, c1)
c2 = g.call(BOSS + '.CancelBossEffects')
chain(c1, c2)
c3 = g.call(BOSS + '.KillSummons')
chain(c2, c3)
lf = g.pure(KML + 'Add_DoubleDouble', B=10.0)
g.getv('TransformTime', lf, 'A')
ls = g.call(ACT + 'SetLifeSpan')
chain(c3, ls)
link(lf, 'ReturnValue', ls, 'InLifespan')

# ---- BeginPlay: phase 2 takes over the dead body
bpn = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction' and 'beginplay' in bb.title(n).replace(' ', '').lower()]
need(len(bpn) == 1, 'Parent BeginPlay')
bpn = bpn[0]
old = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(bpn, 'then', True).list_connected_pins()]
g = GB(ev, bpn.get_node_pos().x, bpn.get_node_pos().y - 600)
b0 = g.branch()
link(bpn, 'then', b0, 'execute')
g.getv('bIsPhase2Form', b0, 'Condition')
arrive = g.call(ART + '.Evt_P2Arrive')
link(b0, 'then', arrive, 'execute')
for tn, tp in old:
    link(arrive, 'then', tn, tp)
    link(b0, 'else', tn, tp)

ev = G.get_graph_editor(B.find_event_graph(art))
ea = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith('Evt_P2Arrive')][0]
g = GB(ev, 0, 10500)
g._place(ea, True)
ga = g.call('/Script/Engine.GameplayStatics.GetAllActorsOfClass', ActorClass=B.generated_class(art))
chain(ea, ga)
fe = g.macro('ForEachLoop')
link(ga, 'then', fe, 'exec')
link(ga, 'OutActors', fe, 'Array')
el = (fe, 'Array Element')
ne = g.pure(KML + 'NotEqual_ObjectObject')
link(el[0], el[1], ne, 'A')
link(g.self_(), 'self', ne, 'B')
hcn = g.pure(CHAR + 'GetHealthComponent')
link(el[0], el[1], hcn, 'self')
dead = g.pure(HC + 'IsDead')
link(hcn, 'ReturnValue', dead, 'self')
an = g.pure(KML + 'BooleanAND')
link(ne, 'ReturnValue', an, 'A')
link(dead, 'ReturnValue', an, 'B')
bf = g.branch()
link(fe, 'Loop Body', bf, 'execute')
link(an, 'ReturnValue', bf, 'Condition')
loc = g.pure(ACT + 'K2_GetActorLocation')
link(el[0], el[1], loc, 'self')
sl = g.call(ACT + 'K2_SetActorLocation', bSweep=False, bTeleport=True)
link(bf, 'then', sl, 'execute')
link(g.self_(), 'self', sl, 'self')
link(loc, 'ReturnValue', sl, 'NewLocation')
fr = g.pure(ART + '.GetFacingRight')
link(el[0], el[1], fr, 'self')
sf = g.set('bFacingRight')
chain(sl, sf)
link(fr, 'bRight', sf, 'bFacingRight')
sh = g.pure(ART + '.GetShownFlipbook')
link(el[0], el[1], sh, 'self')
sfb = g.call(PFC + 'SetFlipbook')
chain(sf, sfb)
g.getv('Sprite', sfb, 'self')
link(sh, 'Shown', sfb, 'NewFlipbook')
kill = g.call(ACT + 'K2_DestroyActor')
chain(sfb, kill)
link(el[0], el[1], kill, 'self')
# after the loop: transformation (invulnerable + stopped)
g.row(g.x + 200, 10500)
inv = g.call(STATS + 'ApplyStatModifier')
link(fe, 'Completed', inv, 'execute')
link(g.self_(), 'self', inv, 'Target')
spec = g.node('Utilities|Struct|MakeARStatModifierSpec', False)
lit(spec, 'StatType', 'OverallDamageReduction')
lit(spec, 'Operation', 'Flat')
lit(spec, 'Value', 100.0)
lit(spec, 'bGuaranteeInvulnerability', True)
link(spec, 'ARStatModifierSpec', inv, 'Spec')
shd = g.set('P2InvulHandle')
chain(inv, shd)
link(inv, 'ReturnValue', shd, 'P2InvulHandle')
cc = g.call(COMBAT + 'ApplyCrowdControl', CCType='Stun', bAffectedByTenacity=False)
chain(shd, cc)
link(g.self_(), 'self', cc, 'Target')
g.getv('TransformTime', cc, 'Duration')
iv = g.pure(KSL + 'IsValid')
g.getv('TransformFlipbook', iv, 'Object')
bt = g.branch()
chain(cc, bt)
link(iv, 'ReturnValue', bt, 'Condition')
sa = g.call(BASE + '.SetAttackAnim')
link(bt, 'then', sa, 'execute')
for p in [p for p in bb.input_pins(sa) if p not in ('execute', 'self')]:
    g.getv('TransformFlipbook', sa, p)
ready = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith('Evt_P2Ready')][0]
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(sa, 'then', tm, 'execute')
link(bt, 'else', tm, 'execute')
link(ready, 'OutputDelegate', tm, 'Delegate')
g.getv('TransformTime', tm, 'Time')
g.row(0, 11400)
g._place(ready, True)
rm = g.call(STATS + 'RemoveStatModifier')
chain(ready, rm)
link(g.self_(), 'self', rm, 'Target')
g.getv('P2InvulHandle', rm, 'Handle')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
cdo = u.get_default_object(B.generated_class(art))
cdo.set_editor_property('bIsPhase2Form', False)
cdo.set_editor_property('bPhase2', True)
need(A.save_loaded_asset(art, False), 'save Arthur')

# ---- phase 2 class
f = u.BlueprintFactory()
f.set_editor_property('parent_class', B.generated_class(art))
p2 = u.AssetToolsHelpers.get_asset_tools().create_asset('BP_Boss_ArthurP2', BPS.rstrip('/') + '/Final', u.Blueprint, f)
need(p2, 'create P2')
B.compile_blueprint(p2)
need(not bb.errors(p2), 'P2 errors ' + str(bb.errors(p2)))
c2 = u.get_default_object(B.generated_class(p2))
c2.set_editor_property('bIsPhase2Form', True)
need(A.save_loaded_asset(p2, False), 'save P2')
u.log_warning(f'[ArthurWave] done P1 form={cdo.get_editor_property("bIsPhase2Form")} P2 form={c2.get_editor_property("bIsPhase2Form")} backup {bk}')
