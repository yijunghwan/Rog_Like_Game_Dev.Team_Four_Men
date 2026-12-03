"""Unreal Editor Python (editor closed), 2026-11-26 user '아서 검의 비가 지금 검 하나하나가 따로 판정이 되는데 5~6개의 검을 하나의
묶음으로 ... 흡혈이 너무 밸류가 높아지지 않도록'.
One rain zone = one bundle of RainZoneSwords (6) swords. The first (centre) sword is the bundle's leader = the only damageable
one; the others get Leader = that sword and on BeginPlay a permanent guaranteed-invulnerability stat modifier (DecorSpec:
OverallDamageReduction, bGuaranteeInvulnerability, duration -1) -> hits on them are blocked (no damage -> no lifesteal value).
They keep the picture, landing hit and the (smaller) block wall. Evt_DecorWatch (0.2 s loop): leader gone / dead / expired
(actor collision off) -> the follower breaks too (collision off, break picture once, life span BreakTime).
BP_Boss_Arthur CastSwordRain: RainLeader = None at each zone start, spawn pin Leader <- RainLeader, after the spawn chain:
RainLeader invalid -> RainLeader = this sword. Evt_RainAuto: RainZoneSwords literal 2 -> 6.
Values (Excel 보스세부): RainZoneCount 4 -> 3, RainZoneSwords 6, RainZoneRadius 160 -> 260, RainSwordBlockRadius 60 -> 35.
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

bb.TAG[0] = '[RainBundle]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/RainBundleBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_ArthurRainSword', 'Final/BP_Boss_Arthur'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


# ------------------------------------------------------------------ rain sword
rs = bb.load(BPS + 'Final/BP_ArthurRainSword')
ev = G.get_graph_editor(B.find_event_graph(rs))
need('Leader' not in [str(v) for v in B.list_member_variable_names(rs)], 'already built')
rs_cls = B.generated_class(rs)
bb.add_var(rs, ev, 'Leader', B.get_object_reference_type(rs_cls), '', 'RainSword', editable=True, expose=True)
bb.add_var(rs, ev, 'DecorSpec', bb.struct_t(u.ARStatModifierSpec.static_struct()), '', 'RainSword', editable=True)
bb.add_var(rs, ev, 'DecorWatchTimer', bb.struct_t(u.TimerHandle.static_struct()), '', 'RainSword', editable=False)
ev.add_custom_event_node('Evt_DecorWatch')
B.compile_blueprint(rs)
spec = u.ARStatModifierSpec()
spec.set_editor_property('stat_type', u.ARStatType.OVERALL_DAMAGE_REDUCTION)
spec.set_editor_property('operation', u.ARStatModifierOperation.FLAT)
spec.set_editor_property('value', 0.0)
spec.set_editor_property('duration', -1.0)
for _n in ('guarantee_invulnerability', 'bGuaranteeInvulnerability', 'b_guarantee_invulnerability'):
    try:
        spec.set_editor_property(_n, True)
        break
    except Exception:
        pass
need('GuaranteeInvulnerability=True' in spec.export_text().replace('b', '', 0) or 'Invulnerability=True' in spec.export_text(), 'spec ' + spec.export_text())
u.get_default_object(B.generated_class(rs)).set_editor_property('DecorSpec', spec)
ev = G.get_graph_editor(B.find_event_graph(rs))
nodes = ev.list_all_nodes()
bp_ev = [n for n in nodes if n.get_class().get_name() == 'K2Node_Event' and 'BeginPlay' in t(n)]
need(len(bp_ev) == 1, 'BeginPlay')
bp_ev = bp_ev[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(bp_ev, 'then', True).list_connected_pins()]
bb.pin(bp_ev, 'then', True).break_pin_links()
g = GB(ev, bp_ev.get_node_pos().x, bp_ev.get_node_pos().y - 900)
iv = g.macro('IsValid')
g.getv('Leader', iv, 'InputObject')
link(bp_ev, 'then', iv, 'exec')
ap = g.call('/Script/Action_RogueLike.ARStatsBlueprintLibrary.ApplyStatModifier')
link(g.self_(), 'self', ap, 'Target')
g.getv('DecorSpec', ap, 'Spec')
link(iv, 'Is Valid', ap, 'execute')
wt = g.call(KSL + 'K2_SetTimerDelegate', Time=0.2, bLooping=True)
chain(ap, wt)
ste = g.set('DecorWatchTimer')
link(wt, 'ReturnValue', ste, 'DecorWatchTimer')
chain(wt, ste)
for n, pn in nxt:
    link(ste, 'then', n, pn)
    link(iv, 'Is Not Valid', n, pn)
B.compile_blueprint(rs)
ev = G.get_graph_editor(B.find_event_graph(rs))
dw = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_DecorWatch']
need(len(dw) == 1, 'Evt_DecorWatch')
dw = dw[0]
wt = [n for n in ev.list_all_nodes() if 'SetTimerbyEvent' in t(n) and not bb.pin(n, 'Delegate').list_connected_pins()]
need(len(wt) == 1, 'new watch timer')
link(dw, 'OutputDelegate', wt[0], 'Delegate')
g = GB(ev, 0, 46000)
g._place(dw, True)
iv2 = g.macro('IsValid')
g.getv('Leader', iv2, 'InputObject')
chain(dw, iv2, 'then', 'exec')
hc = g.pure('/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent')
g.getv('Leader', hc, 'self')
dead = g.pure('/Script/Action_RogueLike.ARHealthComponent.IsDead')
link(hc, 'ReturnValue', dead, 'self')
col = g.pure('/Script/Engine.Actor.GetActorEnableCollision')
g.getv('Leader', col, 'self')
nc = g.pure(KML + 'Not_PreBool')
link(col, 'ReturnValue', nc, 'A')
orn = g.pure(KML + 'BooleanOR')
link(dead, 'ReturnValue', orn, 'A')
link(nc, 'ReturnValue', orn, 'B')
br = g.branch()
link(orn, 'ReturnValue', br, 'Condition')
link(iv2, 'Is Valid', br, 'execute')
clr = g.call(KSL + 'K2_ClearAndInvalidateTimerHandle')
g.getv('DecorWatchTimer', clr, 'Handle')
link(br, 'then', clr, 'execute')
link(iv2, 'Is Not Valid', clr, 'execute')
ce = g.call('/Script/Engine.Actor.SetActorEnableCollision', bNewActorEnableCollision=False)
chain(clr, ce)
ag = g.pure(ARR + 'Array_Get')
g.getv('RainBreak', ag, 'TargetArray')
g.getv('RainVariant', ag, 'Index')
sf = g.call('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook')
g.getv('Sprite', sf, 'self')
link(ag, bb.output_pins(ag)[0], sf, 'NewFlipbook')
chain(ce, sf)
lp = g.call('/Script/Paper2D.PaperFlipbookComponent.SetLooping', bNewLooping=False)
g.getv('Sprite', lp, 'self')
chain(sf, lp)
pl = g.call('/Script/Paper2D.PaperFlipbookComponent.PlayFromStart')
g.getv('Sprite', pl, 'self')
chain(lp, pl)
ls = g.call('/Script/Engine.Actor.SetLifeSpan')
g.getv('BreakTime', ls, 'InLifespan')
chain(pl, ls)
bb.check_pending()
save(rs)

# ------------------------------------------------------------------ Arthur
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
bb.add_var(ar, ev, 'RainLeader', B.get_object_reference_type(B.generated_class(rs)), '', 'Boss', editable=False)
B.compile_blueprint(ar)
if hasattr(B, 'refresh_all_nodes'):
    B.refresh_all_nodes(ar)
ed = bb.graph(ar, 'CastSwordRain')
sp = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass']
need(len(sp) == 1, 'rain spawn')
sp = sp[0]
if not sp.find_input_pin('Leader').is_valid() and hasattr(sp, 'reconstruct_node'):
    sp.reconstruct_node()
need(sp.find_input_pin('Leader').is_valid(), 'spawn Leader pin (refresh failed)')
g = GB(ed, sp.get_node_pos().x - 300, sp.get_node_pos().y + 500)
g.getv('RainLeader', sp, 'Leader')
# end of the spawn chain
x = sp
while True:
    nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if x.find_output_pin('then').is_valid() else []
    if not nx:
        break
    x = nx[0]
iv = g.macro('IsValid')
g.getv('RainLeader', iv, 'InputObject')
chain(x, iv, 'then', 'exec')
sl = g.set('RainLeader')
link(sp, 'ReturnValue', sl, 'RainLeader')
link(iv, 'Is Not Valid', sl, 'execute')
# RainLeader = None before the inner (per sword) loop: the zone's SpawnGroundFX -> inner For Loop
gfx = [n for n in ed.list_all_nodes() if t(n) == 'SpawnGroundFX']
need(len(gfx) == 1, 'zone warning fx')
gfx = gfx[0]
inner = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(gfx, 'then', True).list_connected_pins()]
need(len(inner) == 1 and 'ForLoop' in t(inner[0][0]), 'inner loop')
bb.pin(gfx, 'then', True).break_pin_links()
g = GB(ed, gfx.get_node_pos().x + 100, gfx.get_node_pos().y + 400)
clr = g.set('RainLeader')
link(gfx, 'then', clr, 'execute')
link(clr, 'then', inner[0][0], inner[0][1])
# auto rain: 6 swords per bundle
ev = G.get_graph_editor(B.find_event_graph(ar))
sz = [n for n in ev.list_all_nodes() if t(n) == 'SetRainZoneSwords']
need(len(sz) == 1, 'auto RainZoneSwords set')
lit(sz[0], 'RainZoneSwords', 6)
bb.check_pending()
save(ar)
u.log_warning(f'[RainBundle] leader + invulnerable followers, auto bundle 6, backup {bk}')
