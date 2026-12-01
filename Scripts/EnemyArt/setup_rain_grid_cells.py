"""Unreal Editor Python (editor closed), 2026-11-27 user '검의 비를 완전 랜덤 위치로 말고 맵을 다 쪼개 놓고 거기에 검이 안 꽂혀있는
곳에 소환 … 완전 같은 간격이면 이상하니까 조금씩 좌표 변동', '구간으로 쪼개라는거야'.
BP_Boss_Arthur CastSwordRain already split the room into RainGridCols x RainGridRows cells (shuffled) but placed a bundle anywhere
in 10..90 % of a cell and reused cells that still held a sword. Now:
 - RainCellSwords (array of rain swords, one slot per cell, resized to cols x rows) remembers the sword standing in each cell.
 - After the shuffle: RainFree = cells whose slot is not a valid (alive, unbroken) sword; the zone loop runs
   min(RainZoneCount, free cells) times over RainFree; nothing falls when every cell holds a sword.
 - Position inside a cell: 0.35..0.65 of the cell (centre +-15 %), so the field looks even but not machine-regular.
 - After a sword spawns: RainCellSwords[cell] = that sword.
Also: boss GroggyEnterTime = length of each boss's GroggyEnter flipbook (wolf leader showed its enter picture for 0.1 s only).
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

bb.TAG[0] = '[RainGrid]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/RainGridBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_Boss_Arthur', 'Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
need('RainCellSwords' not in [str(v) for v in B.list_member_variable_names(ar)], 'already built')
rs_cls = B.generated_class(bb.load(BPS + 'Final/BP_ArthurRainSword'))
bb.add_var(ar, ev, 'RainCellSwords', B.get_array_type(B.get_object_reference_type(rs_cls)), '', 'Boss', editable=False)
bb.add_var(ar, ev, 'RainFree', B.get_array_type(bb.T('int')), '', 'Boss', editable=False)
B.compile_blueprint(ar)
ed = bb.graph(ar, 'CastSwordRain')
nodes = ed.list_all_nodes()
by = {n.get_name(): n for n in nodes}
shuf = [n for n in nodes if t(n) == 'Shuffle']
need(len(shuf) == 1, 'Shuffle')
shuf = shuf[0]
zl = [q.get_owning_node() for q in bb.pin(shuf, 'then', True).list_connected_pins()]
need(len(zl) == 1 and 'ForLoop' in t(zl[0]), 'zone loop')
zl = zl[0]
bb.pin(shuf, 'then', True).break_pin_links()
g = GB(ed, shuf.get_node_pos().x, shuf.get_node_pos().y + 700)
# resize slots to cols x rows
cr = g.pure(KML + 'Multiply_IntInt')
g.getv('RainGridCols', cr, 'A')
g.getv('RainGridRows', cr, 'B')
rz = g.call(ARR + 'Array_Resize')
g.getv('RainCellSwords', rz, 'TargetArray')
link(cr, 'ReturnValue', rz, 'Size')
chain(shuf, rz)
cl = g.call(ARR + 'Array_Clear')
g.getv('RainFree', cl, 'TargetArray')
chain(rz, cl)
fe = g.macro('ForEachLoop')
g.getv('RainCells', fe, 'Array')
chain(cl, fe, 'then', 'Exec')
slot = g.pure(ARR + 'Array_Get')
g.getv('RainCellSwords', slot, 'TargetArray')
link(fe, 'Array Element', slot, 'Index')
ok = g.pure(KSL + 'IsValid')
link(slot, bb.output_pins(slot)[0], ok, 'Object')
br = g.branch()
link(ok, 'ReturnValue', br, 'Condition')
link(fe, 'LoopBody', br, 'execute')
ad = g.call(ARR + 'Array_Add')
g.getv('RainFree', ad, 'TargetArray')
link(fe, 'Array Element', ad, 'NewItem')
link(br, 'else', ad, 'execute')
link(fe, 'Completed', zl, 'execute')
# zone loop last index = min(RainZoneCount, len(RainFree)) - 1
sub = bb.pin(zl, 'LastIndex').list_connected_pins()[0].get_owning_node()
zc = bb.pin(sub, 'A').list_connected_pins()
need(zc and 'RainZoneCount' in bb.title(zc[0].get_owning_node()), 'zone count source')
bb.pin(sub, 'A').break_pin_links()
mn = g.pure(KML + 'Min')
link(zc[0].get_owning_node(), str(zc[0].get_pin_name()), mn, 'A')
lf = g.pure(ARR + 'Array_Length')
g.getv('RainFree', lf, 'TargetArray')
link(lf, 'ReturnValue', mn, 'B')
link(mn, 'ReturnValue', sub, 'A')
# cell lookups read RainFree instead of RainCells (the Get + its Length inside the zone loop)
mod = [n for n in nodes if t(n) == '%(Integer)' and any('ForLoop' in t(q.get_owning_node()) for q in bb.pin(n, 'A').list_connected_pins())]
need(len(mod) == 1, 'cell index modulo')
mod = mod[0]
cell_get = [q.get_owning_node() for q in bb.pin(mod, 'ReturnValue', True).list_connected_pins() if t(q.get_owning_node()) == 'Get']
need(len(cell_get) == 1, 'cell get')
cell_get = cell_get[0]
for n_, pn in ((cell_get, 'TargetArray'), ([q.get_owning_node() for q in bb.pin(mod, 'B').list_connected_pins()][0], 'TargetArray')):
    old = bb.pin(n_, pn).list_connected_pins()[0].get_owning_node()
    need('RainCells' in bb.title(old), 'was RainCells')
    bb.pin(n_, pn).break_pin_links()
    g.getv('RainFree', n_, pn)
cell_out = bb.output_pins(cell_get)[0]
# position inside a cell: 0.35..0.65
for n in nodes:
    if t(n) == 'RandomFloatInRange' and abs(float(str(bb.pin(n, 'Min').get_pin_value()) or 0) - 0.1) < 1e-4 \
            and abs(float(str(bb.pin(n, 'Max').get_pin_value()) or 0) - 0.9) < 1e-4:
        lit(n, 'Min', 0.35)
        lit(n, 'Max', 0.65)
        done.append('cell jitter 0.35..0.65')
# remember the sword per cell: after IgnoreActorWhenMoving
ig = [n for n in nodes if t(n) == 'IgnoreActorWhenMoving']
need(len(ig) == 1, 'IgnoreActorWhenMoving')
ig = ig[0]
sp = [n for n in nodes if n.get_class().get_name() == 'K2Node_SpawnActorFromClass']
need(len(sp) == 1, 'spawn')
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ig, 'then', True).list_connected_pins()]
bb.pin(ig, 'then', True).break_pin_links()
g = GB(ed, ig.get_node_pos().x + 60, ig.get_node_pos().y + 400)
st = g.call(ARR + 'Array_Set', bSizeToFit=True)
g.getv('RainCellSwords', st, 'TargetArray')
link(cell_get, cell_out, st, 'Index')
link(sp[0], 'ReturnValue', st, 'Item')
link(ig, 'then', st, 'execute')
for o, op in nxt:
    link(st, 'then', o, op)
bb.check_pending()
B.compile_blueprint(ar)
need(not bb.errors(ar), 'errors ' + str(bb.errors(ar)))
need(A.save_loaded_asset(ar, False), 'save arthur')
done.append('free-cell rain')

# groggy enter time = enter flipbook length
for rel in ('Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Final/BP_Boss_Arthur'):
    bp = u.load_asset(BPS + rel)
    c = u.get_default_object(B.generated_class(bp))
    fb = c.get_editor_property('GroggyEnterR')
    if not fb:
        continue
    old = c.get_editor_property('GroggyEnterTime')
    c.set_editor_property('GroggyEnterTime', round(fb.get_total_duration(), 2))
    B.compile_blueprint(bp)
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
    done.append(f'{rel} GroggyEnterTime {old} -> {round(fb.get_total_duration(), 2)}')
u.log_warning('[RainGrid] ' + ' | '.join(done) + f' backup {bk}')
