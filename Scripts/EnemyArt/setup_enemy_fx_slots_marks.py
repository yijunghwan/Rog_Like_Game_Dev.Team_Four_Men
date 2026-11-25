"""Unreal Editor Python (editor closed): BP_EnemyBase gets two more attack-FX slots and a head status mark (2026-11-25, user
'다 해줘' - connect the new combat readability art).

Attack FX slots 3 and 4 (same idea as slots 1 / 2 from setup_enemy_attack_fx.py, category FX):
  AttackFX3R / AttackFX3L (Flipbook), AttackFX3Delay, AttackFX3Depth, AttackFX3Attach (bool), AttackFX3OnlyId (Name, None = all)
  Evt_AttackFX3: Delay(AttackFX3Delay) -> Branch(IsActionActive(CurrentAttackHandle)) -> PlayAttackFX(R, L, Depth, Attach)
  OnAttackWindupStart (after slot 2): Branch(IsValid(AttackFX3R) AND (OnlyId == None OR OnlyId == Attack.AttackId)) -> Evt_AttackFX3
  (slot 4 the same).
Head status mark: new component StatusMark (PaperFlipbook, child of Sprite, no collision, hidden) + StatusMarkUntil.
  ShowStatusMark(FB, HeadZ, Seconds): SetFlipbook -> SetRelativeLocation(0, 1, HeadZ) (sprite space: Z = image up, Y = toward
     camera) -> SetLooping -> PlayFromStart -> SetVisibility(true) -> StatusMarkUntil = Seconds > 0 ? now + Seconds : 0
  HideStatusMark: SetVisibility(false), StatusMarkUntil = 0
  Event Tick start: StatusMarkUntil > 0 and now >= StatusMarkUntil -> HideStatusMark.
The mark is a component, so it goes away with the enemy.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[FXSlots]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/FXSlotsBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.uasset', bk)
bb.types()
bp = bb.load(BPS + 'Base/BP_EnemyBase')
GEN = bb.cls_path(bp)
PFC = '/Script/Paper2D.PaperFlipbookComponent.'
SC = '/Script/Engine.SceneComponent.'
names = [str(v) for v in B.list_member_variable_names(bp)]
need('AttackFX3R' not in names, 'already built')
ev = G.get_graph_editor(B.find_event_graph(bp))
REAL, BOOL, NAME = bb.T('real'), bb.T('bool'), bb.T('name')
FBT = B.get_object_reference_type(u.PaperFlipbook.static_class())
for n in (3, 4):
    p = f'AttackFX{n}'
    for name, t, d in ((p + 'R', FBT, ''), (p + 'L', FBT, ''), (p + 'Delay', REAL, 0.0), (p + 'Depth', REAL, -0.3),
                       (p + 'Attach', BOOL, True), (p + 'OnlyId', NAME, 'None')):
        bb.add_var(bp, ev, name, t, d, 'FX', editable=True)
    ev.add_custom_event_node(f'Evt_AttackFX{n}')
bb.add_var(bp, ev, 'StatusMarkUntil', REAL, 0.0, 'FX', editable=False)

# StatusMark component under Sprite
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
L = u.SubobjectDataBlueprintFunctionLibrary
hs = S.k2_gather_subobject_data_for_blueprint(bp)
spr = [h for h in hs if str(L.get_variable_name(L.get_data(h))) == 'Sprite']
need(len(spr) == 1, 'Sprite handle')
h, why = S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=spr[0], new_class=u.PaperFlipbookComponent, blueprint_context=bp))
need(not str(why), 'StatusMark ' + str(why))
S.rename_subobject(h, u.Text('StatusMark'))
mk = L.get_object(L.get_data(h))
mk.set_collision_profile_name('NoCollision')
mk.set_editor_property('visible', False)
mk.set_editor_property('relative_location', u.Vector(0, 1, 200))
B.compile_blueprint(bp)

# functions
FBT2 = FBT
bb.new_function(bp, 'ShowStatusMark', (('FB', FBT2), ('HeadZ', REAL), ('Seconds', REAL)))
bb.new_function(bp, 'HideStatusMark', ())
B.compile_blueprint(bp)
ed = bb.graph(bp, 'ShowStatusMark')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
sf = g.call(PFC + 'SetFlipbook')
g.getv('StatusMark', sf, 'self')
link(e, 'FB', sf, 'NewFlipbook')
chain(e, sf)
mv = g.pure(KML + 'MakeVector', X=0.0, Y=1.0)
link(e, 'HeadZ', mv, 'Z')
rl = g.call(SC + 'K2_SetRelativeLocation', bSweep=False, bTeleport=True)
g.getv('StatusMark', rl, 'self')
link(mv, 'ReturnValue', rl, 'NewLocation')
chain(sf, rl)
lp = g.call(PFC + 'SetLooping', bNewLooping=True)
g.getv('StatusMark', lp, 'self')
chain(rl, lp)
pl = g.call(PFC + 'PlayFromStart')
g.getv('StatusMark', pl, 'self')
chain(lp, pl)
vs = g.call(SC + 'SetVisibility', bNewVisibility=True, bPropagateToChildren=False)
g.getv('StatusMark', vs, 'self')
chain(pl, vs)
now = g.pure('/Script/Engine.KismetSystemLibrary.GetGameTimeInSeconds')
until = g.pure(KML + 'Add_DoubleDouble')
link(now, 'ReturnValue', until, 'A')
link(e, 'Seconds', until, 'B')
pos = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
link(e, 'Seconds', pos, 'A')
sel = g.pure(KML + 'SelectFloat', B=0.0)
link(until, 'ReturnValue', sel, 'A')
link(pos, 'ReturnValue', sel, 'bPickA')
su = g.set('StatusMarkUntil')
link(sel, 'ReturnValue', su, 'StatusMarkUntil')
chain(vs, su)

ed = bb.graph(bp, 'HideStatusMark')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
vs = g.call(SC + 'SetVisibility', bNewVisibility=False, bPropagateToChildren=False)
g.getv('StatusMark', vs, 'self')
chain(e, vs)
su = g.set('StatusMarkUntil')
lit(su, 'StatusMarkUntil', 0.0)
chain(vs, su)
B.compile_blueprint(bp)


def evx(name):
    m = [n for n in G.get_graph_editor(B.find_event_graph(bp)).list_all_nodes()
         if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name]
    need(len(m) == 1, name + ' ' + str(len(m)))
    return m[0]


# Evt_AttackFX3 / 4 bodies
ev = G.get_graph_editor(B.find_event_graph(bp))
for i, n in enumerate((3, 4)):
    p = f'AttackFX{n}'
    g = GB(ev, 0, 72000 + i * 600)
    ce = g._place(evx(f'Evt_AttackFX{n}'), True)
    d = g.call(KSL + 'Delay')
    g.getv(p + 'Delay', d, 'Duration')
    chain(ce, d)
    act = g.pure('/Script/Action_RogueLike.ARActionComponent.IsActionActive')
    g.getv('ActionComp', act, 'self')
    g.getv('CurrentAttackHandle', act, 'Handle')
    br = g.branch()
    link(act, 'ReturnValue', br, 'Condition')
    chain(d, br)
    pa = g.call(GEN + '.PlayAttackFX')
    g.getv(p + 'R', pa, 'Right')
    g.getv(p + 'L', pa, 'Left')
    g.getv(p + 'Depth', pa, 'Depth')
    g.getv(p + 'Attach', pa, 'bAttach')
    link(br, 'then', pa, 'execute')

# OnAttackWindupStart guards after slot 2
ow = bb.graph(bp, 'OnAttackWindupStart')
calls2 = [n for n in ow.list_all_nodes() if 'Evt_AttackFX2' in bb.title(n).replace(' ', '')]
need(len(calls2) == 1, 'Evt_AttackFX2 call ' + str(len(calls2)))
c2 = calls2[0]
br2 = [q.get_owning_node() for q in bb.pin(c2, 'execute').list_connected_pins()]
need(len(br2) == 1 and br2[0].get_class().get_name() == 'K2Node_IfThenElse', 'slot2 branch')
br2 = br2[0]
after = [(q.get_owning_node(), str(q.get_pin_name())) for pn in ((c2, 'then'), (br2, 'else'))
         for q in bb.pin(pn[0], pn[1], True).list_connected_pins()]
bb.pin(c2, 'then', True).break_pin_links()
bb.pin(br2, 'else', True).break_pin_links()
entry = bb.entry_of(ow)
apin = [x for x in bb.output_pins(entry) if x != 'then']
need(len(apin) == 1, 'windup entry attack pin ' + str(apin))
prev = [(c2, 'then'), (br2, 'else')]
p0 = c2.get_node_pos()
g = GB(ow, p0.x + 400, p0.y)
for n in (3, 4):
    p = f'AttackFX{n}'
    brk = g.node(g.find_action('break', 'enemyattack'), False)
    link(entry, apin[0], brk, bb.input_pins(brk)[0])
    fid = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
    iv = g.pure(KSL + 'IsValid')
    g.getv(p + 'R', iv, 'Object')
    none = g.pure(KML + 'EqualEqual_NameName', B='None')
    g.getv(p + 'OnlyId', none, 'A')
    same = g.pure(KML + 'EqualEqual_NameName')
    g.getv(p + 'OnlyId', same, 'A')
    link(brk, fid, same, 'B')
    orr = g.pure(KML + 'BooleanOR')
    link(none, 'ReturnValue', orr, 'A')
    link(same, 'ReturnValue', orr, 'B')
    andd = g.pure(KML + 'BooleanAND')
    link(iv, 'ReturnValue', andd, 'A')
    link(orr, 'ReturnValue', andd, 'B')
    br = g.branch()
    link(andd, 'ReturnValue', br, 'Condition')
    for nd, pn in prev:
        link(nd, pn, br, 'execute')
    c = g.call(GEN + f'.Evt_AttackFX{n}')
    link(br, 'then', c, 'execute')
    prev = [(c, 'then'), (br, 'else')]
for nd, pn in prev:
    for tn, tp in after:
        link(nd, pn, tn, tp)

# status mark timeout at the start of Event Tick
uf = [n for n in G.get_graph_editor(B.find_event_graph(bp)).list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Tick' in bb.title(n)]
need(len(uf) == 1, 'tick')
uf = uf[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(uf, 'then', True).list_connected_pins()]
bb.pin(uf, 'then', True).break_pin_links()
p0 = uf.get_node_pos()
g = GB(ev, p0.x + 200, p0.y - 600)
now = g.pure('/Script/Engine.KismetSystemLibrary.GetGameTimeInSeconds')
a1 = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
g.getv('StatusMarkUntil', a1, 'A')
a2 = g.pure(KML + 'GreaterEqual_DoubleDouble')
link(now, 'ReturnValue', a2, 'A')
g.getv('StatusMarkUntil', a2, 'B')
an = g.pure(KML + 'BooleanAND')
link(a1, 'ReturnValue', an, 'A')
link(a2, 'ReturnValue', an, 'B')
br = g.branch()
link(an, 'ReturnValue', br, 'Condition')
chain(uf, br)
hd = g.call(GEN + '.HideStatusMark')
link(br, 'then', hd, 'execute')
for tn, tp in nxt:
    link(hd, 'then', tn, tp)
    link(br, 'else', tn, tp)
bb.check_pending()
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors ' + str(bb.errors(bp)))
need(A.save_loaded_asset(bp, False), 'save')
u.log_warning(f'[FXSlots] done, windup chain rejoined to {len(after)} pins, facing loop next {len(nxt)}, backup {bk}')
