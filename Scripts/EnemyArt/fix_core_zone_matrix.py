"""Unreal Editor Python (editor closed): dungeon core ZoneBlast circles come from a fixed point table (2026-11-25, user '코어의 폭발
스킬 같은게 가끔 패턴에서 벗어난 부분에 소환이 되는거 같은데 좌표를 런타임에 계산하지 말고 행렬로 고정해서 오류 없도록 해봐').

Before (fit_boss_room_arena.py): ZoneLineEx worked out every circle at run time - dots per line = ceil(length / 200), spread over the
whole line - so rows (12 dots), columns (21 dots) and corner-to-corner diagonals (24 dots) all used different spacings and the
circles of crossing lines / diagonals did not sit on the same points (looked off the pattern).

Now one lattice (offsets from the room centre, made here in Python) is used by every line:
  X (room short side, RoomHalfX): the ZoneGrid line positions + subdivisions (~ZoneDotSpacing) -> 13 points for ZoneGrid 7
  Y (room long side, RoomHalfY):  same -> 21 points; every row / column line lies exactly on lattice points
  row (Orient 0) = all X points at the row's Y line, column (1) = all Y points at the column's X line,
  diagonal '\\' (2) / '/' (3) = for every Y point the nearest X point (passes the centre).
BP_Boss_DungeonCore variables (filled here, not in Excel): ZonePts (Vector offsets), ZoneLineStart / ZoneLineCount
(index = Orient * ZoneGrid + Line). ZoneLineEx: ZoneDotsNow = ZoneLineCount[key], ZoneBaseNow = ZoneLineStart[key],
circle i = ZoneCenter + ZonePts[ZoneBaseNow + i]; telegraph, delay order and BP_CoreBlast spawn unchanged.
Only the room centre (GetRoomCenter, unchanged) is found at run time. Re-run after changing ZoneGrid / RoomHalfX / RoomHalfY.
Arthur's ZoneLineEx is not touched.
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

bb.TAG[0] = '[CoreZoneMatrix]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreZoneMatrixBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
VEC = bb.types()
REAL, INT = bb.T('real'), bb.T('int')
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
BLAST = B.generated_class(bb.load(BPS + 'Ch3/BP_CoreBlast'))
cdo = u.get_default_object(B.generated_class(core))
G_ = int(cdo.get_editor_property('ZoneGrid'))
HX = float(cdo.get_editor_property('RoomHalfX'))
HY = float(cdo.get_editor_property('RoomHalfY'))
SP = float(cdo.get_editor_property('ZoneDotSpacing'))


# ---------------------------------------------------------------- lattice (Python)
def axis(half):
    cell = 2 * half / G_
    sub = max(1, round(cell / SP))
    lines = [-half + (r + 0.5) * cell for r in range(G_)]
    pts = set()
    for c in lines:
        for k in range(-(sub // 2), sub - sub // 2):
            p = round(c + k * cell / sub, 3)
            if abs(p) < half - 1:
                pts.add(p)
    pts = sorted(pts)
    idx = [min(range(len(pts)), key=lambda i: abs(pts[i] - c)) for c in lines]
    need(all(abs(pts[i] - c) < 0.01 for i, c in zip(idx, lines)), 'line not on lattice')
    return pts, idx


xs, xl = axis(HX)
ys, yl = axis(HY)
need(len(xs) % 2 == 1 and len(ys) % 2 == 1, 'odd lattice for the centre')
lines = {0: [[(x, ys[yl[r]]) for x in xs] for r in range(G_)],          # row: X varies, Y = row line
         1: [[(xs[xl[r]], y) for y in ys] for r in range(G_)]}          # column: Y varies, X = column line
dg = [(xs[round(n * (len(xs) - 1) / (len(ys) - 1))], ys[n]) for n in range(len(ys))]
lines[2] = [dg] * G_
lines[3] = [[(x, -y) for x, y in dg]] * G_
pts, start, count, first = [], [], [], {}
for o in range(4):
    for r in range(G_):
        key = id(lines[o][r])
        if key not in first:
            first[key] = len(pts)
            pts += [u.Vector(x, y, 0.0) for x, y in lines[o][r]]
        start.append(first[key])
        count.append(len(lines[o][r]))

# ---------------------------------------------------------------- variables
ev = G.get_graph_editor(B.find_event_graph(core))
names = [str(v) for v in B.list_member_variable_names(core)]
need('ZonePts' not in names, 'already built')
bb.add_var(core, ev, 'ZonePts', B.get_array_type(VEC), '', 'Core', editable=False)
bb.add_var(core, ev, 'ZoneLineStart', B.get_array_type(INT), '', 'Core', editable=False)
bb.add_var(core, ev, 'ZoneLineCount', B.get_array_type(INT), '', 'Core', editable=False)
bb.add_var(core, ev, 'ZoneBaseNow', INT, 0, 'Core', editable=False)
B.compile_blueprint(core)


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

    def todbl(self, src):
        c = self.g.pure(KML + 'Conv_IntToDouble')
        link(src[0], src[1], c, 'InInt')
        return (c, 'ReturnValue')

    def aget(self, arr, idx):
        n = self.g.pure(ARR + 'Array_Get')
        self.g.getv(arr, n, 'TargetArray')
        link(idx[0], idx[1], n, 'Index')
        return (n, bb.output_pins(n)[0])


# ---------------------------------------------------------------- ZoneLineEx
ed = bb.graph(core, 'ZoneLineEx')
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
g = GB(ed, 0, 0)
o = Ops(g)
e = g._place(bb.entry_of(ed), True)
line = o.op('Clamp', Value=(e, 'Line'), Min=0, Max=o.op('Subtract_IntInt', 'ZoneGrid', 1))
key = o.op('Add_IntInt', o.op('Multiply_IntInt', (e, 'Orient'), 'ZoneGrid'), line)
sd = g.set('ZoneDotsNow')
chain(e, sd)
cnt = o.aget('ZoneLineCount', key)
link(cnt[0], cnt[1], sd, 'ZoneDotsNow')
sb = g.set('ZoneBaseNow')
chain(sd, sb)
st_ = o.aget('ZoneLineStart', key)
link(st_[0], st_[1], sb, 'ZoneBaseNow')
lp = bb.counted_loop(g, 'ZoneDotsNow', sb)
k = (lp, 'Index')
off = o.aget('ZonePts', o.op('Add_IntInt', 'ZoneBaseNow', k))
pos = g.pure(KML + 'Add_VectorVector')
g.getv('ZoneCenter', pos, 'A')
link(off[0], off[1], pos, 'B')
rv = o.op('Subtract_IntInt', o.op('Subtract_IntInt', 'ZoneDotsNow', 1), k)
order = g.pure(KML + 'SelectInt')
link(rv[0], rv[1], order, 'A')
link(lp, 'Index', order, 'B')
link(e, 'bReverse', order, 'bPickA')
dl = o.op('Add_DoubleDouble', (e, 'Delay0'), o.op('Multiply_DoubleDouble', o.todbl((order, 'ReturnValue')), (e, 'Step')))
te = bb.show_tele(g, lp, 'LoopBody', CORE, 0, location=(pos, 'ReturnValue'), radius='ZoneRadius', duration=dl, color='orange')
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
B.compile_blueprint(core)
cdo = u.get_default_object(B.generated_class(core))
cdo.set_editor_property('ZonePts', pts)
cdo.set_editor_property('ZoneLineStart', start)
cdo.set_editor_property('ZoneLineCount', count)
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save core')
u.log_warning(f'[CoreZoneMatrix] grid {G_}, X {len(xs)} pts {xs[1]-xs[0]:.1f} cm, Y {len(ys)} pts {ys[1]-ys[0]:.1f} cm, '
              f'diag {len(dg)}, table {len(pts)} pts / {len(start)} lines, backup {bk}')
