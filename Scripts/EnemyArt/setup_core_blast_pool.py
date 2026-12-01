"""Unreal Editor Python (editor closed), 2026-11-28 user '폭발 원 재사용도 진행해줘' (actor pooling).
BP_CoreBlast: bFree / ReuseLoc vars; function IsFree() -> bFree; function Reuse(Loc, NewDelay) -> Delay / ReuseLoc set, bFree false,
Evt_Restart (SetActorLocation, unhide, both pictures cleared, timer Evt_Blast after Delay). After the blast, instead of
SetLifeSpan: timer Evt_Done after (longest picture + 0..0.25 s) -> hide, pictures cleared, bFree true (no destroy).
BP_Boss_DungeonCore: ZAll (all blast actors made so far) + ZNext (round-robin index). The zone drain (Event Tick) first looks at
ZAll[ZNext % len]: valid and IsFree -> Reuse(location, remaining) and ZNext + 1; otherwise the old SpawnActor path and the new
actor is added to ZAll. OnBossDeathCleanup destroys every pooled blast. The warning picture (BP_BossTelegraph, shared by every
boss) is not pooled.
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

bb.TAG[0] = '[CoreBlastPool]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/CoreBlastPoolBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Ch3/BP_CoreBlast', 'Ch3/BP_Boss_DungeonCore'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
PFC = '/Script/Paper2D.PaperFlipbookComponent.'
VEC = bb.struct_t(u.Vector.static_struct())


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


def evx(ev, name):
    m = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name]
    need(len(m) == 1, name)
    return m[0]


# ================================================================ BP_CoreBlast
cb = bb.load(BPS + 'Ch3/BP_CoreBlast')
CB = bb.cls_path(cb)
ev = G.get_graph_editor(B.find_event_graph(cb))
need('bFree' not in [str(v) for v in B.list_member_variable_names(cb)], 'already built')
bb.add_var(cb, ev, 'bFree', bb.T('bool'), 'false', 'Blast', editable=False)
bb.add_var(cb, ev, 'ReuseLoc', VEC, '', 'Blast', editable=False)
ev.add_custom_event_node('Evt_Restart')
ev.add_custom_event_node('Evt_Done')
B.compile_blueprint(cb)
# IsFree
ed = bb.new_function(cb, 'IsFree', outputs=(('Free', bb.T('bool')),))
en, res = bb.entry_of(ed), bb.result_of(ed)
g = GB(ed, en.get_node_pos().x + 300, en.get_node_pos().y)
g.getv('bFree', res, 'Free')
chain(en, res)
# Reuse(Loc, NewDelay)
ed = bb.new_function(cb, 'Reuse', inputs=(('Loc', VEC), ('NewDelay', bb.T('real'))))
en, res = bb.entry_of(ed), bb.result_of(ed)
g = GB(ed, en.get_node_pos().x + 300, en.get_node_pos().y)
s1 = g.set('Delay')
link(en, 'NewDelay', s1, 'Delay')
chain(en, s1)
s2 = g.set('ReuseLoc')
link(en, 'Loc', s2, 'ReuseLoc')
chain(s1, s2)
s3 = g.set('bFree')
lit(s3, 'bFree', False)
chain(s2, s3)
B.compile_blueprint(cb)
rc = g.call(CB + '.Evt_Restart')
chain(s3, rc)
chain(rc, res)
B.compile_blueprint(cb)
ev = G.get_graph_editor(B.find_event_graph(cb))


def clear_pictures(g, prev):
    for name in ('RingVis', 'EruptVis'):
        sf = g.call(PFC + 'SetFlipbook')
        g.getv(name, sf, 'self')
        chain(prev, sf)
        prev = sf
    return prev


# Evt_Restart
rs = evx(ev, 'Evt_Restart')
g = GB(ev, 0, 30000)
g._place(rs, True)
sl = g.call('/Script/Engine.Actor.K2_SetActorLocation', bSweep=False, bTeleport=True)
g.getv('ReuseLoc', sl, 'NewLocation')
chain(rs, sl)
uh = g.call('/Script/Engine.Actor.SetActorHiddenInGame', bNewHidden=False)
chain(sl, uh)
last = clear_pictures(g, uh)
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(evx(ev, 'Evt_Blast'), 'OutputDelegate', tm, 'Delegate')
g.getv('Delay', tm, 'Time')
chain(last, tm)
# end of blast: SetLifeSpan -> timer Evt_Done
ls = [n for n in ev.list_all_nodes() if t(n) == 'SetLifeSpan']
need(len(ls) == 1, 'SetLifeSpan')
ls = ls[0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ls, 'execute').list_connected_pins()]
life = bb.pin(ls, 'InLifespan').list_connected_pins()[0]
p0 = ls.get_node_pos()
ev.remove_nodes([ls])
g = GB(ev, p0.x, p0.y)
tm2 = g.call(KSL + 'K2_SetTimerDelegate')
link(evx(ev, 'Evt_Done'), 'OutputDelegate', tm2, 'Delegate')
link(life.get_owning_node(), str(life.get_pin_name()), tm2, 'Time')
for o, op in src:
    link(o, op, tm2, 'execute')
dn = evx(ev, 'Evt_Done')
g = GB(ev, 0, 32000)
g._place(dn, True)
hd = g.call('/Script/Engine.Actor.SetActorHiddenInGame', bNewHidden=True)
chain(dn, hd)
last = clear_pictures(g, hd)
sf = g.set('bFree')
lit(sf, 'bFree', True)
chain(last, sf)
bb.check_pending()
save(cb)

# ================================================================ core
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
ev = G.get_graph_editor(B.find_event_graph(core))
CBT = B.get_object_reference_type(B.generated_class(cb))
bb.add_var(core, ev, 'ZAll', B.get_array_type(CBT), '', 'Core', editable=False)
bb.add_var(core, ev, 'ZNext', bb.T('int'), 0, 'Core', editable=False)
B.compile_blueprint(core)
ev = G.get_graph_editor(B.find_event_graph(core))
sp = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass' and 'CoreBlast' in str(bb.pin(n, 'Class').get_pin_value())]
need(len(sp) == 1, 'drain spawn')
sp = sp[0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sp, 'execute').list_connected_pins()]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sp, 'then', True).list_connected_pins()]
loc_src = bb.pin([q.get_owning_node() for q in bb.pin(sp, 'SpawnTransform').list_connected_pins()][0], 'Location').list_connected_pins()[0]
dly_src = bb.pin(sp, 'Delay').list_connected_pins()[0]
bb.pin(sp, 'execute').break_pin_links()
bb.pin(sp, 'then', True).break_pin_links()
g = GB(ev, sp.get_node_pos().x, sp.get_node_pos().y + 700)
ln = g.pure(ARR + 'Array_Length')
g.getv('ZAll', ln, 'TargetArray')
gt = g.pure(KML + 'Greater_IntInt', B=0)
link(ln, 'ReturnValue', gt, 'A')
b1 = g.branch()
link(gt, 'ReturnValue', b1, 'Condition')
for o, op in src:
    link(o, op, b1, 'execute')
md = g.pure(KML + 'Percent_IntInt')
g.getv('ZNext', md, 'A')
link(ln, 'ReturnValue', md, 'B')
gi = g.pure(ARR + 'Array_Get')
g.getv('ZAll', gi, 'TargetArray')
link(md, 'ReturnValue', gi, 'Index')
cand = (gi, bb.output_pins(gi)[0])
iv = g.macro('IsValid')
link(cand[0], cand[1], iv, 'InputObject')
link(b1, 'then', iv, 'exec')
fr = g.call(CB + '.IsFree')
link(cand[0], cand[1], fr, 'self')
link(iv, 'Is Valid', fr, 'execute')
b2 = g.branch()
link(fr, 'Free', b2, 'Condition')
chain(fr, b2)
ru = g.call(CB + '.Reuse')
link(cand[0], cand[1], ru, 'self')
link(loc_src.get_owning_node(), str(loc_src.get_pin_name()), ru, 'Loc')
link(dly_src.get_owning_node(), str(dly_src.get_pin_name()), ru, 'NewDelay')
link(b2, 'then', ru, 'execute')
inc = g.set('ZNext')
ad = g.pure(KML + 'Add_IntInt', B=1)
g.getv('ZNext', ad, 'A')
link(ad, 'ReturnValue', inc, 'ZNext')
chain(ru, inc)
for o, op in nxt:
    link(inc, 'then', o, op)
# not reusable -> the old spawn, then add to ZAll
for pin_ in ((b1, 'else'), (iv, 'Is Not Valid'), (b2, 'else')):
    link(pin_[0], pin_[1], sp, 'execute')
add = g.call(ARR + 'Array_Add')
g.getv('ZAll', add, 'TargetArray')
link(sp, 'ReturnValue', add, 'NewItem')
link(sp, 'then', add, 'execute')
for o, op in nxt:
    link(add, 'then', o, op)
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'core drain errors ' + str(bb.errors(core)))
# cleanup on death
ed = bb.graph(core, 'OnBossDeathCleanup')
ret = bb.result_of(ed)
srcs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ret, 'execute').list_connected_pins()]
bb.pin(ret, 'execute').break_pin_links()
g = GB(ed, ret.get_node_pos().x, ret.get_node_pos().y + 300)
fe = g.macro('ForEachLoop')
g.getv('ZAll', fe, 'Array')
for o, op in srcs:
    link(o, op, fe, 'Exec')
iv2 = g.macro('IsValid')
link(fe, 'Array Element', iv2, 'InputObject')
link(fe, 'LoopBody', iv2, 'exec')
d = g.call('/Script/Engine.Actor.K2_DestroyActor')
link(fe, 'Array Element', d, 'self')
link(iv2, 'Is Valid', d, 'execute')
cl = g.call(ARR + 'Array_Clear')
g.getv('ZAll', cl, 'TargetArray')
link(fe, 'Completed', cl, 'execute')
chain(cl, ret)
bb.check_pending()
save(core)
u.log_warning(f'[CoreBlastPool] blast actors pooled, backup {bk}')
