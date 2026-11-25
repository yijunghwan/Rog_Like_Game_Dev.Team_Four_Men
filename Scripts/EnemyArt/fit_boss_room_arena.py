"""Unreal Editor Python (editor closed): boss skills fitted to the boss room (2026-11-19, user '보스맵 크기에 맞게 코어의 폭발이나
아서의 난도질 같은거를 맵에 맞게 수정'; answers: room = 43x25 m boss room (inside 41x23 m), lines '방 전체로 늘리기' (same line
count, spacing per axis), slash '방 안에서 잘라내기' (random direction, wall to wall)).

Screen right = world +Y, screen down = -X -> inside half sizes RoomHalfX 1150 (23 m), RoomHalfY 2050 (41 m).

BP_BossBase (shared by the 4 bosses, new members only):
  vars RoomHalfX / RoomHalfY (category Boss).
  GetRoomCenter(Fallback) -> Center, bInRoom: GetActorEncounter(Self) valid -> its owner (room actor, origin = room centre)
     location XY + Fallback Z; no map system (test maps) -> Fallback.
  ClipLineToRoom(Point, Dir, Fallback) -> Origin, Length: room rectangle around GetRoomCenter(Fallback); Point clamped inside
     (50 cm margin); the line through it along Dir cut at the two walls.
Core + Arthur ZoneLineEx rebuilt (same inputs): line offset / dot offset per axis (X uses RoomHalfX, Y uses RoomHalfY);
  dots per line = max(2, ceil(line length / ZoneDotSpacing 200)) for rows, columns and diagonals (ZoneDotsNow).
  ZoneHalf / ZoneDots stay as unused variables.
Centres: Core CastZoneBlast ZoneCenter = GetRoomCenter(actor location); Arthur CastSwordRain ZoneCenter = GetRoomCenter(Home).
Arthur Evt_SlashLine: RandomArenaPoint -> ClipLineToRoom(Point, random dir, HomeLocation) -> laser Origin / Location / Length
  (SlashLength no longer used).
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

bb.TAG[0] = '[RoomArena]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/BossRoomArenaBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Base/BP_BossBase', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur', 'Final/BP_Boss_ArthurP2'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
VEC = bb.types()
REAL, INT, BOOL = bb.T('real'), bb.T('int'), bb.T('bool')
MAPLIB = '/Script/Action_RogueLike.ARMapBlueprintLibrary.'
ACT = '/Script/Engine.Actor.'
BLAST = B.generated_class(bb.load(BPS + 'Ch3/BP_CoreBlast'))


class Ops:
    def __init__(self, g):
        self.g = g

    def op(self, name, *args, **named):
        n = self.g.pure(KML + name)
        pins = list(named.items()) or list(zip(('A', 'B', 'C'), args))
        lits = []
        for pn, v in pins:
            if isinstance(v, tuple):
                link(v[0], v[1], n, pn)
            elif isinstance(v, str):
                self.g.getv(v, n, pn)
            else:
                lits.append((pn, v))
        for pn, v in lits:
            bb.lit_later(n, pn, v)
        return (n, 'ReturnValue')

    def brk(self, src):
        b = self.g.pure(KML + 'BreakVector')
        link(src[0], src[1], b, 'InVec')
        return {k: (b, k) for k in 'XYZ'}

    def make(self, x, y, z):
        m = self.g.pure(KML + 'MakeVector')
        for pn, v in (('X', x), ('Y', y), ('Z', z)):
            link(v[0], v[1], m, pn)
        return (m, 'ReturnValue')

    def todbl(self, src):
        c = self.g.pure(KML + 'Conv_IntToDouble')
        link(src[0], src[1], c, 'InInt')
        return (c, 'ReturnValue')


# ================================================================= BP_BossBase
boss = bb.load(BPS + 'Base/BP_BossBase')
BOSS = bb.cls_path(boss)
need(not G.get_graph_editor_by_name(boss, 'GetRoomCenter'), 'GetRoomCenter already built')
ev = G.get_graph_editor(B.find_event_graph(boss))
bb.add_var(boss, ev, 'RoomHalfX', REAL, 1150, 'Boss', editable=True)
bb.add_var(boss, ev, 'RoomHalfY', REAL, 2050, 'Boss', editable=True)
bb.new_function(boss, 'GetRoomCenter', (('Fallback', VEC),), (('Center', VEC), ('bInRoom', BOOL)))
bb.new_function(boss, 'ClipLineToRoom', (('Point', VEC), ('Dir', VEC), ('Fallback', VEC)), (('Origin', VEC), ('Length', REAL)))
B.compile_blueprint(boss)

# GetRoomCenter
ed = bb.graph(boss, 'GetRoomCenter')
g = GB(ed, 0, 0)
o = Ops(g)
e = g._place(bb.entry_of(ed), True)
enc = g.pure(MAPLIB + 'GetActorEncounter')
link(g.self_(), 'self', enc, 'Actor')
iv = g.pure(KSL + 'IsValid')
link(enc, 'ReturnValue', iv, 'Object')
br = g.branch()
chain(e, br)
link(iv, 'ReturnValue', br, 'Condition')
own = g.pure('/Script/Engine.ActorComponent.GetOwner')
link(enc, 'ReturnValue', own, 'self')
loc = g.pure(ACT + 'K2_GetActorLocation')
link(own, 'ReturnValue', loc, 'self')
lb, fb = o.brk((loc, 'ReturnValue')), o.brk((e, 'Fallback'))
r1 = g._place(bb.result_of(ed), True)
link(br, 'then', r1, 'execute')
link(*o.make(lb['X'], lb['Y'], fb['Z']), r1, 'Center')
lit(r1, 'bInRoom', True)
r2 = g._place(ed.add_return_node(), True)
link(br, 'else', r2, 'execute')
link(e, 'Fallback', r2, 'Center')
lit(r2, 'bInRoom', False)
bb.check_pending()
B.compile_blueprint(boss)

# ClipLineToRoom
ed = bb.graph(boss, 'ClipLineToRoom')
g = GB(ed, 0, 0)
o = Ops(g)
e = g._place(bb.entry_of(ed), True)
gc = g.call(BOSS + '.GetRoomCenter')
chain(e, gc)
link(e, 'Fallback', gc, 'Fallback')
cb, pb, db = o.brk((gc, 'Center')), o.brk((e, 'Point')), o.brk((e, 'Dir'))
ts = {}
pc = {}
for ax, half in (('X', 'RoomHalfX'), ('Y', 'RoomHalfY')):
    lo = o.op('Subtract_DoubleDouble', cb[ax], half)
    hi = o.op('Add_DoubleDouble', cb[ax], half)
    p = o.op('FClamp', Value=pb[ax], Min=o.op('Add_DoubleDouble', lo, 50.0), Max=o.op('Subtract_DoubleDouble', hi, 50.0))
    pc[ax] = p
    t1 = o.op('SafeDivide', o.op('Subtract_DoubleDouble', lo, p), db[ax])
    t2 = o.op('SafeDivide', o.op('Subtract_DoubleDouble', hi, p), db[ax])
    ok = o.op('Greater_DoubleDouble', o.op('Abs', db[ax]), 0.001)
    mn = o.op('SelectFloat', A=o.op('FMin', t1, t2), B=-1000000.0, bPickA=ok)
    mx = o.op('SelectFloat', A=o.op('FMax', t1, t2), B=1000000.0, bPickA=ok)
    ts[ax] = (mn, mx)
tmin = o.op('FMax', ts['X'][0], ts['Y'][0])
tmax = o.op('FMin', ts['X'][1], ts['Y'][1])
ox = o.op('Add_DoubleDouble', pc['X'], o.op('Multiply_DoubleDouble', tmin, db['X']))
oy = o.op('Add_DoubleDouble', pc['Y'], o.op('Multiply_DoubleDouble', tmin, db['Y']))
r = g._place(bb.result_of(ed), True)
chain(gc, r)
link(*o.make(ox, oy, pb['Z']), r, 'Origin')
link(*o.op('FMax', o.op('Subtract_DoubleDouble', tmax, tmin), 0.0), r, 'Length')
bb.check_pending()
B.compile_blueprint(boss)
need(not bb.errors(boss), 'BossBase errors ' + str(bb.errors(boss)))
need(A.save_loaded_asset(boss, False), 'save BossBase')


# ================================================================= ZoneLineEx (core + Arthur)
def rebuild_zone_line_ex(bp, cat):
    OWN = bb.cls_path(bp)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    bb.add_var(bp, ev, 'ZoneDotSpacing', REAL, 200, cat, editable=True)
    bb.add_var(bp, ev, 'ZoneDotsNow', INT, 0, cat, editable=False)
    B.compile_blueprint(bp)
    ed = bb.graph(bp, 'ZoneLineEx')
    ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
    g = GB(ed, 0, 0)
    o = Ops(g)
    e = g._place(bb.entry_of(ed), True)
    len_x = o.op('Multiply_DoubleDouble', 'RoomHalfX', 2.0)
    len_y = o.op('Multiply_DoubleDouble', 'RoomHalfY', 2.0)
    diag = o.op('Sqrt', o.op('Add_DoubleDouble', o.op('Multiply_DoubleDouble', len_x, len_x), o.op('Multiply_DoubleDouble', len_y, len_y)))
    is_ = {}
    for k in (0, 1, 3):
        n_ = g.pure(KML + 'EqualEqual_IntInt', B=k)
        link(e, 'Orient', n_, 'A')
        is_[k] = (n_, 'ReturnValue')
    along = o.op('SelectFloat', A=len_y, B=o.op('SelectFloat', A=len_x, B=diag, bPickA=is_[0]), bPickA=is_[1])
    dots = o.op('Max', o.op('FCeil', o.op('SafeDivide', along, 'ZoneDotSpacing')), 2)
    sd = g.set('ZoneDotsNow')
    chain(e, sd)
    link(dots[0], dots[1], sd, 'ZoneDotsNow')
    lp = bb.counted_loop(g, 'ZoneDotsNow', sd)

    def offset(idx, length, count, half):
        cell = o.op('SafeDivide', length, o.todbl(count) if isinstance(count, tuple) else o.todbl(o.getint(count)))
        return o.op('Subtract_DoubleDouble', o.op('Multiply_DoubleDouble', o.op('Add_DoubleDouble', o.todbl(idx), 0.5), cell), half)

    def getint(var):
        n = g.get(var)
        return (n, var)
    o.getint = getint
    line = (e, 'Line')
    k = (lp, 'Index')
    a_x = offset(line, len_x, 'ZoneGrid', 'RoomHalfX')
    a_y = offset(line, len_y, 'ZoneGrid', 'RoomHalfY')
    t_x = offset(k, len_x, 'ZoneDotsNow', 'RoomHalfX')
    t_y = offset(k, len_y, 'ZoneDotsNow', 'RoomHalfY')
    x = o.op('SelectFloat', A=a_x, B=t_x, bPickA=is_[1])
    y0 = o.op('SelectFloat', A=a_y, B=t_y, bPickA=is_[0])
    y = o.op('SelectFloat', A=o.op('Multiply_DoubleDouble', t_y, -1.0), B=y0, bPickA=is_[3])
    mv = g.pure(KML + 'MakeVector', Z=0.0)
    link(x[0], x[1], mv, 'X')
    link(y[0], y[1], mv, 'Y')
    pos = g.pure(KML + 'Add_VectorVector')
    g.getv('ZoneCenter', pos, 'A')
    link(mv, 'ReturnValue', pos, 'B')
    rv = o.op('Subtract_IntInt', o.op('Subtract_IntInt', 'ZoneDotsNow', 1), k)
    order = g.pure(KML + 'SelectInt')
    link(rv[0], rv[1], order, 'A')
    link(lp, 'Index', order, 'B')
    link(e, 'bReverse', order, 'bPickA')
    dl = o.op('Add_DoubleDouble', (e, 'Delay0'), o.op('Multiply_DoubleDouble', o.todbl((order, 'ReturnValue')), (e, 'Step')))
    te = bb.show_tele(g, lp, 'LoopBody', OWN, 0, location=(pos, 'ReturnValue'), radius='ZoneRadius', duration=dl, color='orange')
    sp = g.spawn(BLAST)
    chain(te, sp)
    mt = g.pure(KML + 'MakeTransform')
    link(pos, 'ReturnValue', mt, 'Location')
    link(mt, 'ReturnValue', sp, 'SpawnTransform')
    lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
    link(g.self_(), 'self', sp, 'Core')
    g.getv('ZoneAttack', sp, 'BlastAttack')
    g.getv('ZoneRadius', sp, 'Radius')
    link(dl[0], dl[1], sp, 'Delay')
    tr = g.call(bb.TRACK)
    chain(sp, tr)
    link(g.self_(), 'self', tr, 'Source')
    link(sp, 'ReturnValue', tr, 'Effect')
    bb.check_pending()


def center_via_room(bp, fn_graph, ev_graph=False):
    """Set ZoneCenter <- X  becomes  prev -> GetRoomCenter(Fallback = X) -> Set ZoneCenter <- Center."""
    ed = G.get_graph_editor(B.find_event_graph(bp)) if ev_graph else bb.graph(bp, fn_graph)
    sets = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_VariableSet' and bb.title(n).endswith('ZoneCenter')]
    need(len(sets) == 1, f'{fn_graph} Set ZoneCenter: {len(sets)}')
    s = sets[0]
    vin = bb.pin(s, 'ZoneCenter')
    src = vin.list_connected_pins()
    need(len(src) == 1, 'ZoneCenter source')
    src_node, src_pin = src[0].get_owning_node(), str(src[0].get_pin_name())
    ein = bb.pin(s, 'execute')
    prevs = [(p.get_owning_node(), str(p.get_pin_name())) for p in ein.list_connected_pins()]
    need(prevs, 'Set ZoneCenter exec')
    ein.break_pin_links()
    vin.break_pin_links()
    p = s.get_node_pos()
    g = GB(ed, p.x, p.y + 260)
    gc = g.call(BOSS + '.GetRoomCenter')
    for pn, pp in prevs:
        link(pn, pp, gc, 'execute')
    link(src_node, src_pin, gc, 'Fallback')
    link(gc, 'then', s, 'execute')
    link(gc, 'Center', s, 'ZoneCenter')


# ================================================================= core
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
rebuild_zone_line_ex(core, 'Core')
center_via_room(core, 'CastZoneBlast')
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(A.save_loaded_asset(core, False), 'save core')

# ================================================================= Arthur
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
rebuild_zone_line_ex(art, 'Arthur')
center_via_room(art, 'CastSwordRain')
ev = G.get_graph_editor(B.find_event_graph(art))
sl = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_VariableGet' and bb.title(n).endswith('SlashLength')]
spawn = None
for n in sl:
    for q in bb.pin(n, 'SlashLength', True).list_connected_pins():
        if str(q.get_pin_name()) == 'Length' and 'SpawnActor' in bb.title(q.get_owning_node()).replace(' ', ''):
            spawn = q.get_owning_node()
need(spawn, 'slash laser spawn')
dir_src = bb.pin(spawn, 'StartDirection').list_connected_pins()[0]
org_src = bb.pin(spawn, 'Origin').list_connected_pins()[0].get_owning_node()      # Add_VectorVector (point + back)
pt_src = bb.pin(org_src, 'A').list_connected_pins()[0]                             # RandomArenaPoint.Point
mt = bb.pin(spawn, 'SpawnTransform').list_connected_pins()[0].get_owning_node()    # MakeTransform
ein = bb.pin(spawn, 'execute')
prevs = [(p.get_owning_node(), str(p.get_pin_name())) for p in ein.list_connected_pins()]
need(prevs and 'RandomArenaPoint' in bb.title(pt_src.get_owning_node()).replace(' ', ''), 'slash chain ' + bb.title(pt_src.get_owning_node()))
ein.break_pin_links()
for pn in ('Origin', 'Length'):
    bb.pin(spawn, pn).break_pin_links()
bb.pin(mt, 'Location').break_pin_links()
p = spawn.get_node_pos()
g = GB(ev, p.x - 40, p.y + 420)
cl = g.call(BOSS + '.ClipLineToRoom')
for pn, pp in prevs:
    link(pn, pp, cl, 'execute')
link(pt_src.get_owning_node(), str(pt_src.get_pin_name()), cl, 'Point')
link(dir_src.get_owning_node(), str(dir_src.get_pin_name()), cl, 'Dir')
g.getv('HomeLocation', cl, 'Fallback')
link(cl, 'then', spawn, 'execute')
link(cl, 'Origin', spawn, 'Origin')
link(cl, 'Origin', mt, 'Location')
link(cl, 'Length', spawn, 'Length')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')
p2 = bb.load(BPS + 'Final/BP_Boss_ArthurP2')
B.compile_blueprint(p2)
need(not bb.errors(p2), 'P2 errors ' + str(bb.errors(p2)))
need(A.save_loaded_asset(p2, False), 'save P2')

# every enemy BP still compiles
errs = {}
for path in A.list_assets(BPS, recursive=True, include_folder=False):
    b = u.load_asset(path)
    if isinstance(b, u.Blueprint):
        B.compile_blueprint(b)
        if bb.errors(b):
            errs[path] = bb.errors(b)
c = u.get_default_object(B.generated_class(core))
u.log_warning(f'[RoomArena] done half=({c.get_editor_property("RoomHalfX")},{c.get_editor_property("RoomHalfY")}) '
              f'spacing={c.get_editor_property("ZoneDotSpacing")} errors={errs} backup {bk}')
