"""Unreal Editor Python (editor closed): Arthur phase 2 at half health, same actor (2026-11-19, user '피 절반일 때 2페로 바꾸고
새로 소환이 아니라'; answers: '무적하고 연출 끝나면 제자리에 잠깐', health stays at half, 'P2 BP까지 삭제').

Replaces the 11-19 room-wave version (setup_arthur_phase2_wave.py):
  removed from BP_Boss_Arthur: ReceiveCharacterDeath override (body stays) -> the parents' normal death again,
    BeginPlay Branch(bIsPhase2Form) -> Evt_P2Arrive, Evt_P2Arrive / Evt_P2Ready chains, GetFacingRight / GetShownFlipbook,
    vars bIsPhase2Form / TransformTime.  Final/BP_Boss_ArthurP2 deleted (only when nothing references it).
New flow (BP_BossBase phase flow, no shared change):
  CDO bPhase2 false, Phase2HpRatio 0.5, Phase2GroggyTime 3 (= transformation time, Excel).
  BossBase Evt_HealthChanged: HP/Max <= 0.5 -> EnterPhase2 (cancel skills, self stun Phase2GroggyTime) -> OnPhase2Start.
  Arthur On Damage Applied, first: bPhase2 AND NOT bTransforming AND NOT bTransformDone -> bTransforming, invulnerable
     (OverallDamageReduction 100 + guarantee) -> P2InvulHandle, TransformFlipbook (when set) -> the old chain.
  Arthur OnPhase2Start: Parent -> RemoveStatModifier(P2InvulHandle) -> bTransforming false, bTransformDone true
     -> self stun TransformPause (1 s, Excel; still hittable) -> the old chain.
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

bb.TAG[0] = '[ArthurHalf]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ArthurHalfPhaseBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for f in ('BP_Boss_Arthur', 'BP_Boss_ArthurP2'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/Final/{f}.uasset', bk)
P2_PATH = BPS + 'Final/BP_Boss_ArthurP2'
refs = [str(r) for r in A.find_package_referencers_for_asset(P2_PATH, True)]
need(not refs, 'BP_Boss_ArthurP2 is referenced by ' + str(refs))

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))


def ev_ed():
    return G.get_graph_editor(B.find_event_graph(art))


def flood(start, stop_titles=('BeginPlay',)):
    seen, todo = {}, [start]
    while todo:
        n = todo.pop()
        k = n.get_path_name()
        if k in seen:
            continue
        need(not any(s in bb.title(n).replace(' ', '') for s in stop_titles) or n == start, 'flood reached ' + bb.title(n))
        seen[k] = n
        for p in n.list_all_pins():
            for q in p.list_connected_pins():
                todo.append(q.get_owning_node())
    return list(seen.values())


# ---------------------------------------------------------------- remove the room-wave version
ev = ev_ed()
nodes = ev.list_all_nodes()
death = [n for n in nodes if n.get_class().get_name() == 'K2Node_Event' and 'characterdeath' in bb.title(n).replace(' ', '').lower()]
need(len(death) == 1, 'death override')
ev.remove_nodes(flood(death[0]))

ev = ev_ed()
bpn = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction' and 'beginplay' in bb.title(n).replace(' ', '').lower()]
need(len(bpn) == 1, 'Parent BeginPlay')
bpn = bpn[0]
b0 = [p.get_owning_node() for p in bb.pin(bpn, 'then', True).list_connected_pins()]
need(len(b0) == 1 and b0[0].get_class().get_name() == 'K2Node_IfThenElse', 'BeginPlay phase branch')
b0 = b0[0]
cond = [p.get_owning_node() for p in bb.pin(b0, 'Condition').list_connected_pins()]
need(cond and 'bIsPhase2Form' in bb.title(cond[0]), 'branch condition ' + (bb.title(cond[0]) if cond else 'none'))
old = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(b0, 'else', True).list_connected_pins()]
arrive_call = [p.get_owning_node() for p in bb.pin(b0, 'then', True).list_connected_pins()]
# before the wave version nothing followed Parent BeginPlay, so the branch's else may be empty (reconnect whatever is there)
for n in [b0] + cond + arrive_call:
    for p in n.list_all_pins():
        p.break_pin_links()
ev.remove_nodes([b0] + cond + arrive_call)
for tn, tp in old:
    link(bpn, 'then', tn, tp)
for name in ('Evt_P2Arrive', 'Evt_P2Ready'):
    ev = ev_ed()
    ce = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith(name)]
    if ce:
        ev.remove_nodes(flood(ce[0]))
B.compile_blueprint(art)
for fn in ('GetFacingRight', 'GetShownFlipbook'):
    try:
        B.remove_function_graph(art, fn)
    except Exception as ex:
        bb.log(f'remove {fn}: {ex}')
B.compile_blueprint(art)
for var in ('bIsPhase2Form', 'TransformTime'):
    try:
        ev_ed().remove_member_variable(var)
    except Exception as ex:
        bb.log(f'remove var {var}: {ex}')
B.compile_blueprint(art)
left = [str(v) for v in B.list_member_variable_names(art)]
need('bIsPhase2Form' not in left and 'TransformTime' not in left, 'old vars left')
need(not bb.errors(art), 'after cleanup ' + str(bb.errors(art)))

# ---------------------------------------------------------------- new flow
ev = ev_ed()
for n, t, d, e_ in (('bTransforming', bb.T('bool'), 'false', False), ('bTransformDone', bb.T('bool'), 'false', False),
                    ('TransformPause', bb.T('real'), 1.0, True)):
    bb.add_var(art, ev, n, t, d, 'Arthur', editable=e_)
need('P2InvulHandle' in [str(v) for v in B.list_member_variable_names(art)], 'P2InvulHandle var')
B.compile_blueprint(art)

ev = ev_ed()
oda = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'damageapplied' in bb.title(n).replace(' ', '').lower()]
need(len(oda) == 1, 'On Damage Applied')
oda = oda[0]
old = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(oda, 'then', True).list_connected_pins()]
bb.pin(oda, 'then', True).break_pin_links()
pos = oda.get_node_pos()
g = GB(ev, pos.x, pos.y - 900)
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
iv = g.pure(KSL + 'IsValid')
g.getv('TransformFlipbook', iv, 'Object')
bt = g.branch()
chain(sh, bt)
link(iv, 'ReturnValue', bt, 'Condition')
sa = g.call(BASE + '.SetAttackAnim')
link(bt, 'then', sa, 'execute')
for p in [p for p in bb.input_pins(sa) if p not in ('execute', 'self')]:
    g.getv('TransformFlipbook', sa, p)
for tn, tp in old:
    link(sa, 'then', tn, tp)
    link(bt, 'else', tn, tp)
    link(br, 'else', tn, tp)

ed, entry, parent = bb.override(art, 'OnPhase2Start')
old = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(parent, 'then', True).list_connected_pins()]
bb.pin(parent, 'then', True).break_pin_links()
g = GB(ed, 400, 0)
rm = g.call(STATS + 'RemoveStatModifier')
link(parent, 'then', rm, 'execute')
link(g.self_(), 'self', rm, 'Target')
g.getv('P2InvulHandle', rm, 'Handle')
s1 = g.set('bTransforming')
lit(s1, 'bTransforming', False)
chain(rm, s1)
s2 = g.set('bTransformDone')
lit(s2, 'bTransformDone', True)
chain(s1, s2)
cc = g.call(COMBAT + 'ApplyCrowdControl', CCType='Stun', bAffectedByTenacity=False)
chain(s2, cc)
link(g.self_(), 'self', cc, 'Target')
g.getv('TransformPause', cc, 'Duration')
for tn, tp in old:
    link(cc, 'then', tn, tp)
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
cdo = u.get_default_object(B.generated_class(art))
cdo.set_editor_property('bPhase2', False)
cdo.set_editor_property('Phase2HpRatio', 0.5)
cdo.set_editor_property('Phase2GroggyTime', 3.0)
need(A.save_loaded_asset(art, False), 'save Arthur')

# ---------------------------------------------------------------- delete the phase-2 class
need(A.delete_asset(P2_PATH), 'delete BP_Boss_ArthurP2')

errs = {}
for path in A.list_assets(BPS, recursive=True, include_folder=False):
    b = u.load_asset(path)
    if isinstance(b, u.Blueprint):
        B.compile_blueprint(b)
        if bb.errors(b):
            errs[path] = bb.errors(b)
fns = [str(gr.get_name()) for gr in B.list_graphs(art)]
u.log_warning(f"[ArthurHalf] done bPhase2={cdo.get_editor_property('bPhase2')} ratio={cdo.get_editor_property('Phase2HpRatio')} "
              f"transform={cdo.get_editor_property('Phase2GroggyTime')} pause={cdo.get_editor_property('TransformPause')} "
              f"p2_exists={A.does_asset_exist(P2_PATH)} old_fns_left={[f for f in fns if f in ('GetFacingRight', 'GetShownFlipbook')]} "
              f"errors={errs} backup {bk}")
