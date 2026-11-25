"""Unreal Editor Python (editor closed): orc lord area skills spread over the whole boss room (2026-11-21, user '오크의 번개
토네이도 장판 토템같은거도 맵 크기에 맞게 퍼지게 해줘').

BP_Boss_OrkLord only (uses BP_BossBase GetRoomCenter / RoomHalfX / RoomHalfY from fit_boss_room_arena.py):
  EvenArenaPoint(Index, Count, Offset) rebuilt - used by PrepLightning / PrepWind (tornadoes) / PrepCurse:
    same sunflower spread (r = sqrt(m^2 + (1 - m^2) * (Index + 0.5) / Count), m = ArenaMinRadius / ArenaRadius,
    angle = Index * 137.508 + Offset, + random jitter up to ScatterJitter) but the unit disc is stretched to the room ellipse
    (RoomHalfX - ArenaEdgeMargin, RoomHalfY - ArenaEdgeMargin) around GetRoomCenter(HomeLocation). Z = HomeFloorZ.
  SpawnTotemSlot: slot k at angle k * 120 + 90 on the ellipse TotemSpread x (RoomHalf - ArenaEdgeMargin) around the room centre
    (was a 500 cm ring around the lord's first position). TotemRingRadius / ArenaRadius (as a distance) no longer used.
  New vars (Excel): ArenaEdgeMargin 300 (biggest zone = curse r300 stays inside), TotemSpread 0.7.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[LordSpread]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/LordSpreadBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Boss_OrkLord.uasset', bk)
lord = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
LORD = bb.cls_path(lord)
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
ev = G.get_graph_editor(B.find_event_graph(lord))
bb.add_var(lord, ev, 'ArenaEdgeMargin', bb.T('real'), 300, 'OrkLord', editable=True)
bb.add_var(lord, ev, 'TotemSpread', bb.T('real'), 0.7, 'OrkLord', editable=True)
B.compile_blueprint(lord)


class Ops:
    def __init__(self, g):
        self.g = g

    def __call__(self, name, *args, **named):
        n = self.g.pure(KML + name)
        pins = list(named.items()) or list(zip(('A', 'B'), args))
        later = []
        for pn, v in pins:
            if isinstance(v, tuple):
                link(v[0], v[1], n, pn)
            elif isinstance(v, str):
                self.g.getv(v, n, pn)
            else:
                later.append((pn, v))
        for pn, v in later:
            bb.lit_later(n, pn, v)
        return (n, 'ReturnValue')

    def dbl(self, src):
        c = self.g.pure(KML + 'Conv_IntToDouble')
        link(src[0], src[1], c, 'InInt')
        return (c, 'ReturnValue')

    def brk(self, src):
        b = self.g.pure(KML + 'BreakVector')
        link(src[0], src[1], b, 'InVec')
        return b


def ellipse(o, angle, scale):
    """(x, y) offsets: scale * cos/sin(angle) * (RoomHalf - ArenaEdgeMargin)."""
    hx = o('Subtract_DoubleDouble', 'RoomHalfX', 'ArenaEdgeMargin')
    hy = o('Subtract_DoubleDouble', 'RoomHalfY', 'ArenaEdgeMargin')
    x = o('Multiply_DoubleDouble', o('Multiply_DoubleDouble', scale, o('DegCos', angle)), hx)
    y = o('Multiply_DoubleDouble', o('Multiply_DoubleDouble', scale, o('DegSin', angle)), hy)
    return x, y


# ---------------------------------------------------------------- EvenArenaPoint
ed = bb.graph(lord, 'EvenArenaPoint')
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
g = GB(ed, 0, 0)
o = Ops(g)
e = g._place(bb.entry_of(ed), True)
rp = g.call(LORD + '.RandomArenaPoint')
chain(e, rp)
gc = g.call(BOSS + '.GetRoomCenter')
chain(rp, gc)
g.getv('HomeLocation', gc, 'Fallback')
ret = g._place(bb.result_of(ed), True)
chain(gc, ret)
mn = o('SafeDivide', 'ArenaMinRadius', 'ArenaRadius')
frac = o('SafeDivide', o('Add_DoubleDouble', o.dbl((e, 'Index')), 0.5), o.dbl((e, 'Count')))
mn2 = o('Multiply_DoubleDouble', mn, mn)
rn = o('Sqrt', o('Add_DoubleDouble', mn2, o('Multiply_DoubleDouble', o('Subtract_DoubleDouble', 1.0, mn2), frac)))
ang = o('Add_DoubleDouble', o('Multiply_DoubleDouble', o.dbl((e, 'Index')), 137.508), (e, 'Offset'))
ox, oy = ellipse(o, ang, rn)
jr = o('RandomFloatInRange', Min=0.0, Max='ScatterJitter')
ja = o('RandomFloatInRange', Min=0.0, Max=360.0)
jx = o('Multiply_DoubleDouble', jr, o('DegCos', ja))
jy = o('Multiply_DoubleDouble', jr, o('DegSin', ja))
cb = o.brk((gc, 'Center'))
px = o('Add_DoubleDouble', o('Add_DoubleDouble', (cb, 'X'), ox), jx)
py = o('Add_DoubleDouble', o('Add_DoubleDouble', (cb, 'Y'), oy), jy)
mv = g.pure(KML + 'MakeVector')
link(px[0], px[1], mv, 'X')
link(py[0], py[1], mv, 'Y')
g.getv('HomeFloorZ', mv, 'Z')
link(mv, 'ReturnValue', ret, 'Point')
bb.check_pending()

# ---------------------------------------------------------------- SpawnTotemSlot
ed = bb.graph(lord, 'SpawnTotemSlot')
e = bb.entry_of(ed)
sp = [n for n in ed.list_all_nodes() if 'SpawnActor' in bb.title(n).replace(' ', '')]
need(len(sp) == 1, 'totem spawn')
sp = sp[0]
mt = sp.find_input_pin('SpawnTransform').list_connected_pins()[0].get_owning_node()
old_loc = mt.find_input_pin('Location').list_connected_pins()[0].get_owning_node()   # Home + ring offset
ein = sp.find_input_pin('execute')
prevs = [(q.get_owning_node(), str(q.get_pin_name())) for q in ein.list_connected_pins()]
need(prevs and 'RandomArenaPoint' in bb.title(prevs[0][0]).replace(' ', ''), 'totem spawn exec ' + str([bb.title(p[0]) for p in prevs]))
ein.break_pin_links()
mt.find_input_pin('Location').break_pin_links()
p0 = sp.get_node_pos()
g = GB(ed, p0.x, p0.y + 600)
o = Ops(g)
gc = g.call(BOSS + '.GetRoomCenter')
for pn, pp in prevs:
    link(pn, pp, gc, 'execute')
g.getv('HomeLocation', gc, 'Fallback')
link(gc, 'then', sp, 'execute')
ang = o('Add_DoubleDouble', o('Multiply_DoubleDouble', o.dbl((e, 'Slot')), 120.0), 90.0)
ox, oy = ellipse(o, ang, 'TotemSpread')
cb = o.brk((gc, 'Center'))
hb = g.pure(KML + 'BreakVector')
g.getv('HomeLocation', hb, 'InVec')
mv = g.pure(KML + 'MakeVector')
link(*o('Add_DoubleDouble', (cb, 'X'), ox), mv, 'X')
link(*o('Add_DoubleDouble', (cb, 'Y'), oy), mv, 'Y')
link(hb, 'Z', mv, 'Z')
link(mv, 'ReturnValue', mt, 'Location')
# the old ring maths is now unused
dead = [n for n in [old_loc] if not bb.pin(n, 'ReturnValue', True).list_connected_pins()]
seen, todo = {}, list(dead)
while todo:
    x = todo.pop()
    if x.get_path_name() in seen:
        continue
    if x.find_output_pin('then').is_valid() or x.find_input_pin('execute').is_valid() or x.get_class().get_name() == 'K2Node_FunctionEntry':
        continue
    outs = [q for p in x.list_all_pins() if not x.find_input_pin(str(p.get_pin_name())).is_valid() for q in p.list_connected_pins()]
    if any(q.get_owning_node().get_path_name() not in seen and q.get_owning_node() not in dead for q in outs) and x not in dead:
        continue
    seen[x.get_path_name()] = x
    for p in x.list_all_pins():
        if x.find_input_pin(str(p.get_pin_name())).is_valid():
            todo += [q.get_owning_node() for q in p.list_connected_pins()]
ed.remove_nodes(list(seen.values()))
bb.check_pending()
B.compile_blueprint(lord)
need(not bb.errors(lord), 'lord errors ' + str(bb.errors(lord)))
need(A.save_loaded_asset(lord, False), 'save lord')
u.log_warning(f'[LordSpread] done removed_old_ring_nodes={len(seen)} backup {bk}')
