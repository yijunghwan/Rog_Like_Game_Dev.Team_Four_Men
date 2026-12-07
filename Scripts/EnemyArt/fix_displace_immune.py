"""Unreal Editor Python (editor closed), 2026-12-03 user '아서 끌어당기기랑 넉백, 토네이도 같이 플레이어의 위치를 직접 이동 시키는 스킬들을
플레이어가 경직저항 같은 상태인지 확인하고 아닐 때만 이동 시키게'.
Skills that move the player directly (enemy BP scan): Arthur CastShadowHand Teleport(target), Arthur Evt_P2Knock LaunchCharacter(player),
BP_Tornado AddImpulse(player). (Evt_P2KnockClamp only pulls a player that is already outside the room back in - left as is.)
 - BP_EnemyBase new function IsDisplaceImmune(Target) -> Immune: target's ARStaggerComponent IsSuperArmorActive OR IsStaggerImmune,
   or ARStatusEffectComponent IsCCImmunityActive (missing components = not immune).
 - Arthur pull: IsDisplaceImmune(TargetActor) before the pull branch; Condition = in line AND in range AND NOT immune (the stun
   warning that follows still runs).
 - Arthur P2 knock: IsDisplaceImmune(player) -> Branch: immune -> skip LaunchCharacter (its follow-up chain still runs).
 - BP_Tornado: the existing NOT(super armor OR CC immunity) check also includes IsStaggerImmune.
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

bb.TAG[0] = '[DisplaceImmune]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/DisplaceImmuneBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Base/BP_EnemyBase', 'Final/BP_Boss_Arthur', 'Base/BP_Tornado'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
SC = '/Script/Action_RogueLike.ARStaggerComponent.'
STC = '/Script/Action_RogueLike.ARStatusEffectComponent.'
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


# ---------------------------------------------------------------- EnemyBase IsDisplaceImmune
eb = bb.load(BPS + 'Base/BP_EnemyBase')
EB = bb.cls_path(eb)
need(not any(g.get_name() == 'IsDisplaceImmune' for g in B.list_graphs(eb)), 'already built')
ed = bb.new_function(eb, 'IsDisplaceImmune', inputs=(('Target', B.get_object_reference_type(u.Actor.static_class())),),
                     outputs=(('Immune', bb.T('bool')),))
en, r1 = bb.entry_of(ed), bb.result_of(ed)
g = GB(ed, en.get_node_pos().x + 300, en.get_node_pos().y)
gs = g.pure('/Script/Engine.Actor.GetComponentByClass', ComponentClass=u.ARStaggerComponent.static_class())
link(en, 'Target', gs, 'self')
ge = g.pure('/Script/Engine.Actor.GetComponentByClass', ComponentClass=u.ARStatusEffectComponent.static_class())
link(en, 'Target', ge, 'self')
v0 = g.macro('IsValid')
link(en, 'then', v0, 'exec')
link(en, 'Target', v0, 'InputObject')
v1 = g.macro('IsValid')
link(v0, 'Is Valid', v1, 'exec')
link(gs, 'ReturnValue', v1, 'InputObject')
sa = g.pure(SC + 'IsSuperArmorActive')
link(gs, 'ReturnValue', sa, 'self')
si = g.pure(SC + 'IsStaggerImmune')
link(gs, 'ReturnValue', si, 'self')
o1 = g.pure(KML + 'BooleanOR')
link(sa, 'ReturnValue', o1, 'A')
link(si, 'ReturnValue', o1, 'B')
b1 = g.branch()
link(v1, 'Is Valid', b1, 'execute')
link(o1, 'ReturnValue', b1, 'Condition')
rt = ed.add_return_node()
lit(rt, 'Immune', True)
link(b1, 'then', rt, 'execute')
v2 = g.macro('IsValid')
link(b1, 'else', v2, 'exec')
link(v1, 'Is Not Valid', v2, 'exec')
link(ge, 'ReturnValue', v2, 'InputObject')
ci = g.pure(STC + 'IsCCImmunityActive')
link(ge, 'ReturnValue', ci, 'self')
b2 = g.branch()
link(v2, 'Is Valid', b2, 'execute')
link(ci, 'ReturnValue', b2, 'Condition')
link(b2, 'then', rt, 'execute')
lit(r1, 'Immune', False)
for o, op in ((b2, 'else'), (v2, 'Is Not Valid'), (v0, 'Is Not Valid')):
    link(o, op, r1, 'execute')
bb.check_pending()
save(eb)
done.append('EnemyBase IsDisplaceImmune')

# ---------------------------------------------------------------- Arthur
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ed = bb.graph(ar, 'CastShadowHand')
nodes = ed.list_all_nodes()
tp = [n for n in nodes if t(n) == 'Teleport']
need(len(tp) == 1, 'pull teleport')
br = [q.get_owning_node() for q in bb.pin(tp[0], 'execute').list_connected_pins()]
need(len(br) == 1 and t(br[0]) == 'Branch', 'pull branch')
br = br[0]
an = [q.get_owning_node() for q in bb.pin(br, 'Condition').list_connected_pins()]
need(len(an) == 1 and 'AND' in t(an[0]), 'pull AND (in line, in range)')
an = an[0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(br, 'execute').list_connected_pins()]
bb.pin(br, 'execute').break_pin_links()
p = br.get_node_pos()
g = GB(ed, p.x - 260, p.y - 260)
im = g.call(EB + '.IsDisplaceImmune')
g.getv('TargetActor', im, 'Target')
for o, op in src:
    link(o, op, im, 'execute')
chain(im, br)
nt = g.pure(KML + 'Not_PreBool')
link(im, 'Immune', nt, 'A')
a2 = g.pure(KML + 'BooleanAND')
link(an, 'ReturnValue', a2, 'A')
link(nt, 'ReturnValue', a2, 'B')
bb.pin(br, 'Condition').break_pin_links()
link(a2, 'ReturnValue', br, 'Condition')
done.append('Arthur pull checks IsDisplaceImmune')
ev = G.get_graph_editor(B.find_event_graph(ar))
lc = [n for n in ev.list_all_nodes() if t(n) == 'LaunchCharacter'
      and any('GetPlayerCharacter' in t(q.get_owning_node()) for q in bb.pin(n, 'self').list_connected_pins())]
need(len(lc) == 1, f'P2 knock launch {len(lc)}')
lc = lc[0]
pc = [q for q in bb.pin(lc, 'self').list_connected_pins()][0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(lc, 'execute').list_connected_pins()]
after = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(lc, 'then', True).list_connected_pins()]
bb.pin(lc, 'execute').break_pin_links()
p = lc.get_node_pos()
g = GB(ev, p.x - 300, p.y + 300)
im = g.call(EB + '.IsDisplaceImmune')
link(pc.get_owning_node(), str(pc.get_pin_name()), im, 'Target')
for o, op in src:
    link(o, op, im, 'execute')
b3 = g.branch()
chain(im, b3)
link(im, 'Immune', b3, 'Condition')
link(b3, 'else', lc, 'execute')
for o, op in after:
    link(b3, 'then', o, op)
bb.check_pending()
save(ar)
done.append(f'Arthur P2 knock checks IsDisplaceImmune (after-launch links {len(after)})')

# ---------------------------------------------------------------- Tornado
tn = bb.load(BPS + 'Base/BP_Tornado')
ev = G.get_graph_editor(B.find_event_graph(tn))
sa = [n for n in ev.list_all_nodes() if t(n) == 'IsSuperArmorActive']
need(len(sa) == 1, 'tornado super armor check')
sa = sa[0]
orn = [q.get_owning_node() for q in bb.pin(sa, 'ReturnValue', True).list_connected_pins()][0]
comp = bb.pin(sa, 'self').list_connected_pins()[0]
p = sa.get_node_pos()
g = GB(ev, p.x, p.y + 200)
si = g.pure(SC + 'IsStaggerImmune')
link(comp.get_owning_node(), str(comp.get_pin_name()), si, 'self')
o2 = g.pure(KML + 'BooleanOR')
link(sa, 'ReturnValue', o2, 'A')
link(si, 'ReturnValue', o2, 'B')
bb.pin(orn, 'A').break_pin_links()
link(o2, 'ReturnValue', orn, 'A')
bb.check_pending()
save(tn)
done.append('tornado pull also skips stagger immunity')
u.log_warning('[DisplaceImmune] ' + ' | '.join(done) + f' backup {bk}')
