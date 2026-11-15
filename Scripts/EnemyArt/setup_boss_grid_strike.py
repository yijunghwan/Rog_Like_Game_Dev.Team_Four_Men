"""Unreal Editor Python (editor closed): user-made 9x9 grid patterns for boss skills (2026-11-15, user '저거를 내가 만들 수
있게', chose the Excel sheet and 'skill names written in the sheet').

BP_BossBase (new function + vars, backup) and the OnAttackRelease of the 4 bosses (one Branch inserted, backup).
Data (per boss CDO, written from ENEMY_BALANCE.xlsx sheet '패턴' by apply_enemy_balance.py):
  GridCells (String[]: 81 digits, row by row, 0 = nothing, 1 = first beat, 2 = second ...)
  GridSkills (Name[]: AttackId that uses the pattern), GridBeat (Real[]: seconds between beats), GridWarn (Real[]: warning
  before the first beat), GridHalf (Real: half side of the square arena, cm, default 1200).
GridStrike(Attack) -> bUsed: patterns whose skill = Attack.AttackId; none -> false (the skill acts as before).
  Otherwise a random one: arena center = boss location at the first grid strike (GridCenter); cell = 2 * GridHalf / 9;
  every cell with digit d > 0: box telegraph (BP_BossTelegraph, one cell, Duration = delay) + BP_CoreBlast at the cell center
  (Radius = cell * 0.62, damage = the skill's Attack), delay = Warn + (d - 1) * Beat. Returns true.
Boss OnAttackRelease: after ClearWindupTelegraph -> GridStrike(Attack) -> true: done / false: the old routing.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, BPS, TRACK, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[GridStrike]'
P = Path(u.Paths.project_dir()).resolve()
BOSSES = ('Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur')
bk = P / ('Saved/GridStrikeBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Base/BP_BossBase',) + BOSSES:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
STR = '/Script/Engine.KismetStringLibrary.'
VEC = bb.types()
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
ATTACK_T = bb.pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
TELE = B.generated_class(bb.load(BPS + 'Base/BP_BossTelegraph'))
BLAST = B.generated_class(bb.load(BPS + 'Ch3/BP_CoreBlast'))

boss = bb.load(BPS + 'Base/BP_BossBase')
BOSS = bb.cls_path(boss)
need(not G.get_graph_editor_by_name(boss, 'GridStrike'), 'already built')
ev = G.get_graph_editor(B.find_event_graph(boss))
for n, t, d, e_ in (('GridCells', B.get_array_type(bb.T('string')), '', True), ('GridSkills', B.get_array_type(bb.T('name')), '', True),
                    ('GridBeat', B.get_array_type(bb.T('real')), '', True), ('GridWarn', B.get_array_type(bb.T('real')), '', True),
                    ('GridHalf', bb.T('real'), 1200, True), ('GridCenter', VEC, '', False), ('bGridCenterSet', bb.T('bool'), 'false', False),
                    ('GridPickList', B.get_array_type(bb.T('int')), '', False), ('GridPick', bb.T('int'), 0, False)):
    bb.add_var(boss, ev, n, t, d, 'Boss', editable=e_)
bb.new_function(boss, 'GridStrike', (('Attack', ATTACK_T),), (('bUsed', bb.T('bool')),))
B.compile_blueprint(boss)

ed = bb.graph(boss, 'GridStrike')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)


def op(name, a, b):
    n = g.pure(KML + name)
    lits = []
    for pn, v in (('A', a), ('B', b)):
        if isinstance(v, tuple):
            link(v[0], v[1], n, pn)
        elif isinstance(v, str):
            g.getv(v, n, pn)
        else:
            lits.append((pn, v))
    for pn, v in lits:
        bb.lit_later(n, pn, v)
    return (n, 'ReturnValue')


def todbl(src):
    c = g.pure(KML + 'Conv_IntToDouble')
    link(src[0], src[1], c, 'InInt')
    return (c, 'ReturnValue')


# candidates
clr = g.call(ARR + 'Array_Clear')
chain(e, clr)
g.getv('GridPickList', clr, 'TargetArray')
fe = g.macro('ForEachLoop')
chain(clr, fe, 'then', 'Exec')
g.getv('GridSkills', fe, 'Array')
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(e, 'Attack', brk, bb.input_pins(brk)[0])
aid = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
eq = g.pure(KML + 'EqualEqual_NameName')
link(fe, 'Array Element', eq, 'A')
link(brk, aid, eq, 'B')
b1 = g.branch()
link(fe, 'LoopBody', b1, 'execute')
link(eq, 'ReturnValue', b1, 'Condition')
ad = g.call(ARR + 'Array_Add')
link(b1, 'then', ad, 'execute')
g.getv('GridPickList', ad, 'TargetArray')
link(fe, 'Array Index', ad, 'NewItem')
# none -> false
ln = g.pure(ARR + 'Array_Length')
g.getv('GridPickList', ln, 'TargetArray')
has = op('Greater_IntInt', (ln, 'ReturnValue'), 0)
b2 = g.branch()
link(fe, 'Completed', b2, 'execute')
link(has[0], has[1], b2, 'Condition')
r0 = bb.result_of(ed)
link(b2, 'else', r0, 'execute')
lit(r0, 'bUsed', False)
# pick + center
rnd = g.pure(ARR + 'Array_Random')
g.getv('GridPickList', rnd, 'TargetArray')
sp = g.set('GridPick')
link(b2, 'then', sp, 'execute')
link(rnd, 'OutItem', sp, 'GridPick')
cb = g.branch()
chain(sp, cb)
g.getv('bGridCenterSet', cb, 'Condition')
sc = g.set('GridCenter')
link(cb, 'else', sc, 'execute')
fl = g.pure(BASE + '.GetFloorLocation', Offset=2.0)
link(fl, 'Location', sc, 'GridCenter')
sf = g.set('bGridCenterSet')
lit(sf, 'bGridCenterSet', True)
chain(sc, sf)
j = g.branch()
lit(j, 'Condition', True)
link(cb, 'then', j, 'execute')
link(sf, 'then', j, 'execute')
# cells
cell = op('SafeDivide', op('Multiply_DoubleDouble', 'GridHalf', 2.0), 9.0)
gs = g.pure(ARR + 'Array_Get')
g.getv('GridCells', gs, 'TargetArray')
g.getv('GridPick', gs, 'Index')
gb_ = g.pure(ARR + 'Array_Get')
g.getv('GridBeat', gb_, 'TargetArray')
g.getv('GridPick', gb_, 'Index')
gw = g.pure(ARR + 'Array_Get')
g.getv('GridWarn', gw, 'TargetArray')
g.getv('GridPick', gw, 'Index')
lp = g.macro('ForLoop')
chain(j, lp)
lit(lp, 'FirstIndex', 0)
lit(lp, 'LastIndex', 80)
ch = g.pure(STR + 'GetSubstring', Length=1)
link(gs, bb.output_pins(gs)[0], ch, 'SourceString')
link(lp, 'Index', ch, 'StartIndex')
dig = g.pure(STR + 'Conv_StringToInt')
link(ch, 'ReturnValue', dig, 'InString')
pos_d = op('Greater_IntInt', (dig, 'ReturnValue'), 0)
b3 = g.branch()
link(lp, 'LoopBody', b3, 'execute')
link(pos_d[0], pos_d[1], b3, 'Condition')
cx = op('Percent_IntInt', (lp, 'Index'), 9)
cy = op('Divide_IntInt', (lp, 'Index'), 9)
ox = op('Subtract_DoubleDouble', op('Multiply_DoubleDouble', op('Add_DoubleDouble', todbl(cx), 0.5), cell), 'GridHalf')
oy = op('Subtract_DoubleDouble', op('Multiply_DoubleDouble', op('Add_DoubleDouble', todbl(cy), 0.5), cell), 'GridHalf')
cbv = g.pure(KML + 'BreakVector')
g.getv('GridCenter', cbv, 'InVec')
center = g.pure(KML + 'MakeVector')
link(*op('Add_DoubleDouble', (cbv, 'X'), ox), center, 'X')
link(*op('Add_DoubleDouble', (cbv, 'Y'), oy), center, 'Y')
link(cbv, 'Z', center, 'Z')
delay = op('Add_DoubleDouble', (gw, bb.output_pins(gw)[0]),
           op('Multiply_DoubleDouble', todbl(op('Subtract_IntInt', (dig, 'ReturnValue'), 1)), (gb_, bb.output_pins(gb_)[0])))
# box telegraph from the cell's left edge, one cell long and wide
half_cell = op('Multiply_DoubleDouble', cell, 0.5)
tl = g.pure(KML + 'MakeVector')
link(*op('Subtract_DoubleDouble', op('Add_DoubleDouble', (cbv, 'X'), ox), half_cell), tl, 'X')
link(*op('Add_DoubleDouble', (cbv, 'Y'), oy), tl, 'Y')
link(cbv, 'Z', tl, 'Z')
st = g.spawn(TELE)
link(b3, 'then', st, 'execute')
mt = g.pure(KML + 'MakeTransform')
link(tl, 'ReturnValue', mt, 'Location')
link(mt, 'ReturnValue', st, 'SpawnTransform')
lit(st, 'CollisionHandlingOverride', 'AlwaysSpawn')
lit(st, 'Shape', 2)
lit(st, 'HalfAngle', 0.0)
lit(st, 'Facing', '1,0,0')
lit(st, 'Hold', 0.0)
lit(st, 'TeleColor', bb.TELE_COLORS['red'])
side = op('Multiply_DoubleDouble', cell, 0.96)
link(side[0], side[1], st, 'Length')
link(side[0], side[1], st, 'Width')
link(delay[0], delay[1], st, 'Duration')
t1 = g.call(TRACK)
chain(st, t1)
link(g.self_(), 'self', t1, 'Source')
link(st, 'ReturnValue', t1, 'Effect')
sb = g.spawn(BLAST)
chain(t1, sb)
mt2 = g.pure(KML + 'MakeTransform')
link(center, 'ReturnValue', mt2, 'Location')
link(mt2, 'ReturnValue', sb, 'SpawnTransform')
lit(sb, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', sb, 'Core')
link(e, 'Attack', sb, 'BlastAttack')
rad = op('Multiply_DoubleDouble', cell, 0.62)
link(rad[0], rad[1], sb, 'Radius')
link(delay[0], delay[1], sb, 'Delay')
t2 = g.call(TRACK)
chain(sb, t2)
link(g.self_(), 'self', t2, 'Source')
link(sb, 'ReturnValue', t2, 'Effect')
r1 = ed.add_return_node()
link(lp, 'Completed', r1, 'execute')
lit(r1, 'bUsed', True)
bb.check_pending()
B.compile_blueprint(boss)
need(not bb.errors(boss), 'BossBase errors: ' + str(bb.errors(boss)))
need(u.EditorAssetLibrary.save_loaded_asset(boss, False), 'save BossBase')
log('BossBase GridStrike')

# ---------------------------------------------------------------- boss OnAttackRelease hook
for rel in BOSSES:
    bp = bb.load(BPS + rel)
    red = bb.graph(bp, 'OnAttackRelease')
    if [n for n in red.list_all_nodes() if 'GridStrike' in bb.title(n).replace(' ', '')]:
        continue
    entry = bb.entry_of(red)
    clear = [n for n in red.list_all_nodes() if 'ClearWindupTelegraph' in bb.title(n).replace(' ', '')]
    head = clear[0] if clear else entry
    nxt = list(bb.pin(head, 'then', True).list_connected_pins())
    p = head.get_node_pos()
    g = GB(red, p.x + 40, p.y - 900)
    gc = g.call(BOSS + '.GridStrike')
    bb.pin(head, 'then', True).break_pin_links()
    link(head, 'then', gc, 'execute')
    link(entry, 'Attack', gc, 'Attack')
    br = g.branch()
    chain(gc, br)
    link(gc, 'bUsed', br, 'Condition')
    for q in nxt:
        link(br, 'else', q.get_owning_node(), str(q.get_pin_name()))
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors: ' + str(bb.errors(bp)))
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
    log(rel + ' hooked')
log('done')
