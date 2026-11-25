"""Unreal Editor Python (editor closed): Arthur lifesteal passive (2026-11-19, user '아서에 흡혈기능 추가 기본 패시브 데미지 10%로',
'1, 2 둘다' = phase 1 and phase 2).

BP_Boss_Arthur only (BP_Boss_ArthurP2 is its child, so both phases get it). Common C++ / BP_EnemyBase / BP_BossBase untouched.
  New variable LifestealRatio (category Arthur, 0.1 = 10 % of the damage Arthur deals) -> Excel 보스세부.
  BeginPlay: Parent BeginPlay -> Get ARCombatSubsystem -> Assign On Damage Received (new custom event) -> the old chain.
  Event (Subject, Result): Attacker of the hit is Arthur (or an actor Arthur owns / instigated: projectiles, hitboxes, lanes)
     AND FinalDamage > 0 AND Subject != Arthur -> RestoreHealth(FinalDamage x LifestealRatio, Source 'Arthur_Lifesteal').
  RestoreHealth does not revive (dead phase-1 body gets nothing); invulnerable / full HP just clamps.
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

bb.TAG[0] = '[ArthurLifesteal]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ArthurLifestealBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for f in ('BP_Boss_Arthur', 'BP_Boss_ArthurP2'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/Final/{f}.uasset', bk)
ACT = '/Script/Engine.Actor.'
GETHC = '/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent'

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
need('LifestealRatio' not in [str(n) for n in B.list_member_variable_names(art)], 'LifestealRatio already exists')
ev = G.get_graph_editor(B.find_event_graph(art))
bb.add_var(art, ev, 'LifestealRatio', bb.T('real'), 0.1, 'Arthur', editable=True)
B.compile_blueprint(art)
ev = G.get_graph_editor(B.find_event_graph(art))

# ---- BeginPlay: Parent -> bind -> old chain
bpn = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction' and 'beginplay' in bb.title(n).replace(' ', '').lower()]
need(len(bpn) == 1, 'Parent BeginPlay')
bpn = bpn[0]
old = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(bpn, 'then', True).list_connected_pins()]
need(old, 'Parent BeginPlay has no chain')
bb.pin(bpn, 'then', True).break_pin_links()
pos = bpn.get_node_pos()
g = GB(ev, pos.x, pos.y - 1400)
before = set(n.get_path_name() for n in ev.list_all_nodes())
sub = g.node('WorldSubsystems|GetARCombatSubsystem', False)
sub_pin = bb.pin(sub, bb.output_pins(sub)[0], True)
asg = ev.create_node_from_name('AR|Combat|AssignOnDamageReceived', u.Vector2D(g.x, g.y), [sub_pin])
need(asg, 'Assign On Damage Received')
new = [n for n in ev.list_all_nodes() if n.get_path_name() not in before]
add = [n for n in new if n.get_class().get_name() in ('K2Node_AddDelegate', 'K2Node_AssignDelegate')]
cev = [n for n in new if n.get_class().get_name() == 'K2Node_CustomEvent']
need(len(add) == 1 and len(cev) == 1, 'assign made ' + str([(n.get_class().get_name(), bb.title(n)) for n in new]))
add, cev = add[0], cev[0]
g._place(add, True)
if not bb.pin(add, 'self').list_connected_pins():
    link(sub, bb.output_pins(sub)[0], add, 'self')
link(bpn, 'then', add, 'execute')
for tn, tp in old:
    link(add, 'then', tn, tp)

# ---- handler
g = GB(ev, 0, 12400)
g._place(cev, True)
outs = [p for p in bb.output_pins(cev) if p not in ('then', 'OutputDelegate')]
need(len(outs) == 2, 'event pins ' + str(outs))
subj_pin, res_pin = outs
brk = g.node(g.find_action('break', 'arcombatdamageresult'), False)
link(cev, res_pin, brk, bb.input_pins(brk)[0])
ctx = g.node(g.find_action('break', 'ardamagehitcontext'), False)
link(brk, 'HitContext', ctx, bb.input_pins(ctx)[0])


def is_self(src, src_pin):
    eq = g.pure(KML + 'EqualEqual_ObjectObject')
    link(src, src_pin, eq, 'A')
    link(g.self_(), 'self', eq, 'B')
    return eq


att = (ctx, 'Attacker')
e0 = is_self(*att)
own = g.pure(ACT + 'GetOwner')
link(att[0], att[1], own, 'self')
e1 = is_self(own, 'ReturnValue')
ins = g.pure(ACT + 'GetInstigator')
link(att[0], att[1], ins, 'self')
e2 = is_self(ins, 'ReturnValue')
or1 = g.pure(KML + 'BooleanOR')
link(e0, 'ReturnValue', or1, 'A')
link(e1, 'ReturnValue', or1, 'B')
or2 = g.pure(KML + 'BooleanOR')
link(or1, 'ReturnValue', or2, 'A')
link(e2, 'ReturnValue', or2, 'B')
pos_ = g.pure(KML + 'Greater_IntInt', B=0)
link(brk, 'FinalDamage', pos_, 'A')
ns = g.pure(KML + 'NotEqual_ObjectObject')
link(cev, subj_pin, ns, 'A')
link(g.self_(), 'self', ns, 'B')
and1 = g.pure(KML + 'BooleanAND')
link(or2, 'ReturnValue', and1, 'A')
link(pos_, 'ReturnValue', and1, 'B')
and2 = g.pure(KML + 'BooleanAND')
link(and1, 'ReturnValue', and2, 'A')
link(ns, 'ReturnValue', and2, 'B')
# a destroyed projectile/hitbox can arrive as None: IsValid first so GetOwner/GetInstigator never read a null actor
av = g.macro('IsValid')
link(cev, 'then', av, 'exec')
link(att[0], att[1], av, 'InputObject')
br = g.branch()
link(av, 'Is Valid', br, 'execute')
link(and2, 'ReturnValue', br, 'Condition')
heal = g.call('/Script/Action_RogueLike.ARHealthComponent.RestoreHealth')
link(br, 'then', heal, 'execute')
link(g.pure(GETHC), 'ReturnValue', heal, 'self')
amt = g.pure(KML + 'Conv_IntToDouble')
link(brk, 'FinalDamage', amt, 'InInt')
mul = g.pure(KML + 'Multiply_DoubleDouble')
link(amt, 'ReturnValue', mul, 'A')
g.getv('LifestealRatio', mul, 'B')
link(mul, 'ReturnValue', heal, 'Amount')
src = g.node('Utilities|Struct|MakeARSourceInfo', False)
if bb.has_pin(src, 'SourceId'):
    lit(src, 'SourceId', 'Arthur_Lifesteal')
link(src, bb.output_pins(src)[0], heal, 'Source')
try:
    ev.add_comment_to_nodes([cev, av, br, heal], '아서 흡혈: 아서(또는 아서가 만든 투사체·판정)가 준 피해 × LifestealRatio 회복')
except Exception as ex:
    bb.log('comment skipped: ' + str(ex))

bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')
p2 = bb.load(BPS + 'Final/BP_Boss_ArthurP2')
B.compile_blueprint(p2)
need(not bb.errors(p2), 'P2 errors ' + str(bb.errors(p2)))
need(A.save_loaded_asset(p2, False), 'save P2')
c1 = u.get_default_object(B.generated_class(art)).get_editor_property('LifestealRatio')
c2 = u.get_default_object(B.generated_class(p2)).get_editor_property('LifestealRatio')
u.log_warning(f'[ArthurLifesteal] done P1 ratio={c1} P2 ratio={c2} bind={bb.title(add)} event={bb.title(cev)} backup {bk}')
