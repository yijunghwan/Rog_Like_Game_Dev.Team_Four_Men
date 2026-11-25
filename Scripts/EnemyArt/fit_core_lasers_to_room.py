"""Unreal Editor Python (editor closed): core lasers reach the end of the boss room (2026-11-21, user '레이저는 맵 끝까지').

BP_Boss_DungeonCore only:
  CastLineLasers: RandomArenaPoint + random direction -> ClipLineToRoom(Point, Dir, HomeLocation) -> SpawnLaser Origin / Length
    (wall to wall; the old origin = point - dir * LineLaserLength / 2 is replaced).
  CastLasers (rotating from the core): entry -> GetRoomCenter(HomeLocation) -> loop. Length = in a room: distance from the laser
    origin to the farthest room corner, sqrt((|core.X - C.X| + RoomHalfX)^2 + (|core.Y - C.Y| + RoomHalfY)^2), so it touches
    the walls at every angle; no room (test map): LaserLength as before.
LaserLength / LineLaserLength stay as the no-room fallback.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreLaserRoom]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/CoreLaserRoomBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))


def only(ed, word):
    ns = [n for n in ed.list_all_nodes() if word in bb.title(n).replace(' ', '')]
    need(len(ns) == 1, f'{word}: {len(ns)}')
    return ns[0]


# ---------------------------------------------------------------- CastLineLasers
ed = bb.graph(core, 'CastLineLasers')
need(not [n for n in ed.list_all_nodes() if 'ClipLineToRoom' in bb.title(n).replace(' ', '')], 'already done')
sl = only(ed, 'SpawnLaser')
rp = only(ed, 'RandomArenaPoint')
dsrc = sl.find_input_pin('LaserDir').list_connected_pins()[0]
ein = sl.find_input_pin('execute')
prevs = [(q.get_owning_node(), str(q.get_pin_name())) for q in ein.list_connected_pins()]
ein.break_pin_links()
sl.find_input_pin('LaserOrigin').break_pin_links()
sl.find_input_pin('LaserLen').break_pin_links()
p = sl.get_node_pos()
g = GB(ed, p.x - 40, p.y + 500)
cl = g.call(BOSS + '.ClipLineToRoom')
for pn, pp in prevs:
    link(pn, pp, cl, 'execute')
link(rp, 'Point', cl, 'Point')
link(dsrc.get_owning_node(), str(dsrc.get_pin_name()), cl, 'Dir')
g.getv('HomeLocation', cl, 'Fallback')
link(cl, 'then', sl, 'execute')
link(cl, 'Origin', sl, 'LaserOrigin')
link(cl, 'Length', sl, 'LaserLen')
# drop the old origin maths (pure nodes that now feed nothing)
while True:
    dead = [n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')
            and not n.find_input_pin('execute').is_valid() and not n.find_input_pin('exec').is_valid()
            and not any(q for pp in n.list_all_pins() if not n.find_input_pin(str(pp.get_pin_name())).is_valid() for q in pp.list_connected_pins())]
    if not dead:
        break
    ed.remove_nodes(dead)

# ---------------------------------------------------------------- CastLasers
ed = bb.graph(core, 'CastLasers')
sl = only(ed, 'SpawnLaser')
e = bb.entry_of(ed)
first = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(e, 'then', True).list_connected_pins()]
need(len(first) == 1, 'CastLasers first node')
bb.pin(e, 'then', True).break_pin_links()
osrc = sl.find_input_pin('LaserOrigin').list_connected_pins()[0]
sl.find_input_pin('LaserLen').break_pin_links()
g = GB(ed, 0, 900)
gc = g.call(BOSS + '.GetRoomCenter')
link(e, 'then', gc, 'execute')
g.getv('HomeLocation', gc, 'Fallback')
link(gc, 'then', first[0][0], first[0][1])
ob = g.pure(KML + 'BreakVector')
link(osrc.get_owning_node(), str(osrc.get_pin_name()), ob, 'InVec')
cb = g.pure(KML + 'BreakVector')
link(gc, 'Center', cb, 'InVec')
sq = []
for ax, half in (('X', 'RoomHalfX'), ('Y', 'RoomHalfY')):
    d = g.pure(KML + 'Subtract_DoubleDouble')
    link(ob, ax, d, 'A')
    link(cb, ax, d, 'B')
    ab = g.pure(KML + 'Abs')
    link(d, 'ReturnValue', ab, 'A')
    s = g.pure(KML + 'Add_DoubleDouble')
    link(ab, 'ReturnValue', s, 'A')
    g.getv(half, s, 'B')
    m = g.pure(KML + 'Multiply_DoubleDouble')
    link(s, 'ReturnValue', m, 'A')
    link(s, 'ReturnValue', m, 'B')
    sq.append(m)
tot = g.pure(KML + 'Add_DoubleDouble')
link(sq[0], 'ReturnValue', tot, 'A')
link(sq[1], 'ReturnValue', tot, 'B')
rt = g.pure(KML + 'Sqrt')
link(tot, 'ReturnValue', rt, 'A')
sel = g.pure(KML + 'SelectFloat')
link(rt, 'ReturnValue', sel, 'A')
g.getv('LaserLength', sel, 'B')
link(gc, 'bInRoom', sel, 'bPickA')
link(sel, 'ReturnValue', sl, 'LaserLen')
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(A.save_loaded_asset(core, False), 'save core')
u.log_warning(f'[CoreLaserRoom] done backup {bk}')
