"""Unreal Editor Python (editor closed): Arthur only gets a phase 2 (2026-11-18, user '아서한테만 2페이즈 ... 체력이 0이 되면 변신 연출 ->
체력 100% -> 2페이즈', '부활 혹은 체력 1 제한 및 전체 회복으로 하든 2페가 되게', '내가 한 부분에서만 구현되게끔 하던가 아니면 담당자한테').
Only BP_Boss_Arthur is edited (existing C++ library calls, no C++ / shared-system change). Uses BP_BossBase's existing phase flow:
  Evt_HealthChanged: NOT bPhase2 AND HP/Max <= Phase2HpRatio -> EnterPhase2 (bPhase2 = true, CancelBossEffects, self stun
  Phase2GroggyTime = transformation time, GroggyFlipbook if set) -> Evt_EndPhase2Groggy -> OnPhase2Start.
Arthur:
  CDO bPhase2 = false (phase 1 at spawn); Phase2HpRatio / Phase2GroggyTime come from the sheet (0.03 / 3 s).
  Event On Damage Applied, first: bPhase2 AND NOT bTransforming AND NOT bTransformDone -> bTransforming, ApplyStatModifier(self,
     OverallDamageReduction 100 + bGuaranteeInvulnerability) -> P2InvulHandle   (invulnerable during the transformation).
  OnPhase2Start override: Parent -> RestoreHealth(max health) -> RemoveStatModifier(P2InvulHandle) -> bTransforming false,
     bTransformDone true  (= full health, phase 2 starts).
Limit: the shared health system marks death the moment HP reaches 0 (no undo in BP), so the switch happens at <= 3 % HP;
a single hit larger than the remaining HP while above 3 % still kills - an exact "HP 0 -> transform" needs a C++ option from
the health-system owner.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, lit, chain, GB, STATS  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurP2]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ArthurPhase2Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
CHAR = '/Script/Action_RogueLike.ARBaseCharacter.'
HC = '/Script/Action_RogueLike.ARHealthComponent.'
ev = G.get_graph_editor(B.find_event_graph(art))
probe = ev.add_call_function_node(STATS + 'ApplyStatModifier')
HANDLE_T = bb.pin(probe, 'ReturnValue', True).get_pin_type()
ev.remove_nodes([probe])
bb.add_var(art, ev, 'bTransforming', bb.T('bool'), 'false', 'Phase2', editable=False)
bb.add_var(art, ev, 'bTransformDone', bb.T('bool'), 'false', 'Phase2', editable=False)
bb.add_var(art, ev, 'P2InvulHandle', HANDLE_T, '', 'Phase2', editable=False)
B.compile_blueprint(art)

# ---- On Damage Applied: start invulnerability when the phase switch fired
ev = G.get_graph_editor(B.find_event_graph(art))
oda = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'damageapplied' in bb.title(n).replace(' ', '').lower()]
need(len(oda) == 1, 'On Damage Applied')
oda = oda[0]
old = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(oda, 'then', True).list_connected_pins()]
pos = oda.get_node_pos()
g = GB(ev, pos.x, pos.y - 700)
n1 = g.pure(KML + 'Not_PreBool')
g.getv('bTransforming', n1, 'A')
n2 = g.pure(KML + 'Not_PreBool')
g.getv('bTransformDone', n2, 'A')
a1 = g.pure(KML + 'BooleanAND')
g.getv('bPhase2', a1, 'A')
link(n1, 'ReturnValue', a1, 'B')
a2 = g.pure(KML + 'BooleanAND')
link(a1, 'ReturnValue', a2, 'A')
link(n2, 'ReturnValue', a2, 'B')
br = g.branch()
link(oda, 'then', br, 'execute')
link(a2, 'ReturnValue', br, 'Condition')
st = g.set('bTransforming')
lit(st, 'bTransforming', True)
link(br, 'then', st, 'execute')
inv = g.call(STATS + 'ApplyStatModifier')
chain(st, inv)
link(g.self_(), 'self', inv, 'Target')
spec = g.node('Utilities|Struct|MakeARStatModifierSpec', False)
lit(spec, 'StatType', 'OverallDamageReduction')
lit(spec, 'Operation', 'Flat')
lit(spec, 'Value', 100.0)
lit(spec, 'bGuaranteeInvulnerability', True)
link(spec, 'ARStatModifierSpec', inv, 'Spec')
sh = g.set('P2InvulHandle')
chain(inv, sh)
link(inv, 'ReturnValue', sh, 'P2InvulHandle')
for tn, tp in old:
    link(sh, 'then', tn, tp)
    link(br, 'else', tn, tp)

# ---- OnPhase2Start: full health, invulnerability off
ed, entry, parent = bb.override(art, 'OnPhase2Start')
old = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(parent, 'then', True).list_connected_pins()]
g = GB(ed, 400, 0)
hcn = g.pure(CHAR + 'GetHealthComponent')
link(g.self_(), 'self', hcn, 'self')
mx = g.pure(HC + 'GetMaxHealth')
link(hcn, 'ReturnValue', mx, 'self')
rh = g.call(HC + 'RestoreHealth')
link(parent, 'then', rh, 'execute')
link(hcn, 'ReturnValue', rh, 'self')
link(mx, 'ReturnValue', rh, 'Amount')
srcn = g.node('Utilities|Struct|MakeARSourceInfo', False)
link(srcn, bb.output_pins(srcn)[0], rh, 'Source')
rm = g.call(STATS + 'RemoveStatModifier')
chain(rh, rm)
link(g.self_(), 'self', rm, 'Target')
g.getv('P2InvulHandle', rm, 'Handle')
s1 = g.set('bTransforming')
lit(s1, 'bTransforming', False)
chain(rm, s1)
s2 = g.set('bTransformDone')
lit(s2, 'bTransformDone', True)
chain(s1, s2)
for tn, tp in old:
    link(s2, 'then', tn, tp)
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
cdo = u.get_default_object(B.generated_class(art))
cdo.set_editor_property('bPhase2', False)
need(A.save_loaded_asset(art, False), 'save')
u.log_warning(f"[ArthurP2] done bPhase2={cdo.get_editor_property('bPhase2')} ratio={cdo.get_editor_property('Phase2HpRatio')} "
              f"groggy={cdo.get_editor_property('Phase2GroggyTime')} backup {bk}")
