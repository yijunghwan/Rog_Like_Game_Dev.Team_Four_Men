"""Unreal Editor Python (editor closed): orc lord totem / lightning (2026-11-21, user '토템도 지정위치가 아니라 랜덤 위치에 1개
소환', '번개는 1개는 반드시 시전 시작했을 때 플레이어 위치로 소환되게').

BP_Boss_OrkLord only:
  CastTotem: the Branch(bPhase2) -> 'all empty slots' loop is gone (bPhase2 is always true on the bosses since 11-15, so every cast
    filled all 3 slots; the phase-1 path picked a random slot that could already be taken -> nothing spawned).
    Now: TotemFree = slots (kinds) whose totem is not alive -> if any: SpawnTotemSlot(random one of them) = exactly 1 totem.
    The summon rune and the rest of the chain stay.
  SpawnTotemSlot: position = random point in the room (GetRoomCenter(Home) +- (RoomHalf - ArenaEdgeMargin)), Z from Home.
    TotemSpread (added a moment earlier) removed again.
  PrepLightning (every wave, the first strike and the repeats): point 0 = the player's position at that moment (TargetActor XY,
    HomeFloorZ) when there is a target; the other points keep the room spread. Telegraph and strike use the same point.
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

bb.TAG[0] = '[LordTotemLightning]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/LordTotemLightningBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Boss_OrkLord.uasset', bk)
lord = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
LORD = bb.cls_path(lord)
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
ev = G.get_graph_editor(B.find_event_graph(lord))
bb.add_var(lord, ev, 'TotemFree', B.get_array_type(bb.T('int')), '', 'OrkLord', editable=False)
B.compile_blueprint(lord)


def drop_dead_pure(ed):
    """remove pure nodes whose outputs go nowhere (repeat)."""
    total = 0
    while True:
        dead = [n for n in ed.list_all_nodes()
                if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult', 'K2Node_Event', 'K2Node_CustomEvent',
                                                    'EdGraphNode_Comment')
                and not n.find_input_pin('execute').is_valid() and not n.find_input_pin('exec').is_valid()
                and not any(q for p in n.list_all_pins() if not n.find_input_pin(str(p.get_pin_name())).is_valid()
                            for q in p.list_connected_pins())]
        if not dead:
            return total
        total += len(dead)
        ed.remove_nodes(dead)


# ---------------------------------------------------------------- CastTotem
ed = bb.graph(lord, 'CastTotem')
spawns = [n for n in ed.list_all_nodes() if 'SpawnTotemSlot' in bb.title(n).replace(' ', '')]
need(len(spawns) == 2, 'two SpawnTotemSlot calls: ' + str(len(spawns)))
br = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_IfThenElse']
need(len(br) == 1, 'phase branch')
br = br[0]
s_one = [s for s in spawns if any(q.get_owning_node() == br for q in s.find_input_pin('execute').list_connected_pins())]
need(len(s_one) == 1, 'single-slot call')
s_one = s_one[0]
s_all = [s for s in spawns if s != s_one][0]
loop = [q.get_owning_node() for q in s_all.find_input_pin('execute').list_connected_pins()][0]
prevs = [(q.get_owning_node(), str(q.get_pin_name())) for q in br.find_input_pin('execute').list_connected_pins()]
for n in (br, loop, s_all):
    for p in n.list_all_pins():
        p.break_pin_links()
s_one.find_input_pin('execute').break_pin_links()
s_one.find_input_pin('Slot').break_pin_links()
ed.remove_nodes([br, loop, s_all])
p0 = s_one.get_node_pos()
g = GB(ed, p0.x - 1400, p0.y + 300)
clr = g.call(ARR + 'Array_Clear')
for pn, pp in prevs:
    link(pn, pp, clr, 'execute')
g.getv('TotemFree', clr, 'TargetArray')
lp = g.macro('ForLoop')
chain(clr, lp)
lit(lp, 'FirstIndex', 0)
lit(lp, 'LastIndex', 2)
gt = g.pure(ARR + 'Array_Get')
g.getv('TotemSlots', gt, 'TargetArray')
link(lp, 'Index', gt, 'Index')
iv = g.pure(KSL + 'IsValid')
link(gt, bb.output_pins(gt)[0], iv, 'Object')
nt = g.pure(KML + 'Not_PreBool')
link(iv, 'ReturnValue', nt, 'A')
fb = g.branch()
link(lp, 'LoopBody', fb, 'execute')
link(nt, 'ReturnValue', fb, 'Condition')
ad = g.call(ARR + 'Array_Add')
link(fb, 'then', ad, 'execute')
g.getv('TotemFree', ad, 'TargetArray')
link(lp, 'Index', ad, 'NewItem')
ln = g.pure(ARR + 'Array_Length')
g.getv('TotemFree', ln, 'TargetArray')
gz = g.pure(KML + 'Greater_IntInt', B=0)
link(ln, 'ReturnValue', gz, 'A')
any_ = g.branch()
link(lp, 'Completed', any_, 'execute')
link(gz, 'ReturnValue', any_, 'Condition')
link(any_, 'then', s_one, 'execute')
rnd = g.pure(ARR + 'Array_Random')
g.getv('TotemFree', rnd, 'TargetArray')
link(rnd, 'OutItem', s_one, 'Slot')
drop_dead_pure(ed)

# ---------------------------------------------------------------- SpawnTotemSlot: random spot in the room
ed = bb.graph(lord, 'SpawnTotemSlot')
sp = [n for n in ed.list_all_nodes() if 'SpawnActor' in bb.title(n).replace(' ', '')][0]
mt = sp.find_input_pin('SpawnTransform').list_connected_pins()[0].get_owning_node()
gc = [n for n in ed.list_all_nodes() if 'GetRoomCenter' in bb.title(n).replace(' ', '')]
need(len(gc) == 1, 'GetRoomCenter in SpawnTotemSlot')
gc = gc[0]
mt.find_input_pin('Location').break_pin_links()
p0 = mt.get_node_pos()
g = GB(ed, p0.x, p0.y + 500)
cb = g.pure(KML + 'BreakVector')
link(gc, 'Center', cb, 'InVec')
hb = g.pure(KML + 'BreakVector')
g.getv('HomeLocation', hb, 'InVec')
mv = g.pure(KML + 'MakeVector')
for ax, half in (('X', 'RoomHalfX'), ('Y', 'RoomHalfY')):
    h = g.pure(KML + 'Subtract_DoubleDouble')
    g.getv(half, h, 'A')
    g.getv('ArenaEdgeMargin', h, 'B')
    neg = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
    link(h, 'ReturnValue', neg, 'A')
    r = g.pure(KML + 'RandomFloatInRange')
    link(neg, 'ReturnValue', r, 'Min')
    link(h, 'ReturnValue', r, 'Max')
    s = g.pure(KML + 'Add_DoubleDouble')
    link(cb, ax, s, 'A')
    link(r, 'ReturnValue', s, 'B')
    link(s, 'ReturnValue', mv, ax)
link(hb, 'Z', mv, 'Z')
link(mv, 'ReturnValue', mt, 'Location')
dropped = drop_dead_pure(ed)
bb.check_pending()

# ---------------------------------------------------------------- PrepLightning: point 0 = player
ed = bb.graph(lord, 'PrepLightning')
rp = [n for n in ed.list_all_nodes() if 'EvenArenaPoint' in bb.title(n).replace(' ', '')]
need(len(rp) == 1, 'EvenArenaPoint in PrepLightning')
rp = rp[0]
users = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(rp, 'Point', True).list_connected_pins()]
need(len(users) >= 2, 'point users ' + str([bb.title(x[0]) for x in users]))
idx_src = rp.find_input_pin('Index').list_connected_pins()[0]
bb.pin(rp, 'Point', True).break_pin_links()
p0 = rp.get_node_pos()
g = GB(ed, p0.x + 200, p0.y + 500)
tv = g.pure(KSL + 'IsValid')
g.getv('TargetActor', tv, 'Object')
i0 = g.pure(KML + 'EqualEqual_IntInt', B=0)
link(idx_src.get_owning_node(), str(idx_src.get_pin_name()), i0, 'A')
both = g.pure(KML + 'BooleanAND')
link(i0, 'ReturnValue', both, 'A')
link(tv, 'ReturnValue', both, 'B')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
tb = g.pure(KML + 'BreakVector')
link(tl, 'ReturnValue', tb, 'InVec')
pv = g.pure(KML + 'MakeVector')
link(tb, 'X', pv, 'X')
link(tb, 'Y', pv, 'Y')
g.getv('HomeFloorZ', pv, 'Z')
sel = g.pure(KML + 'SelectVector')
link(pv, 'ReturnValue', sel, 'A')
link(rp, 'Point', sel, 'B')
link(both, 'ReturnValue', sel, 'bPickA')
for n, pn in users:
    link(sel, 'ReturnValue', n, pn)
bb.check_pending()

B.compile_blueprint(lord)
try:
    G.get_graph_editor(B.find_event_graph(lord)).remove_member_variable('TotemSpread')
except Exception as ex:
    bb.log('TotemSpread: ' + str(ex))
B.compile_blueprint(lord)
need(not bb.errors(lord), 'lord errors ' + str(bb.errors(lord)))
need(A.save_loaded_asset(lord, False), 'save lord')
u.log_warning(f'[LordTotemLightning] done lightning_users={len(users)} old_totem_nodes_dropped={dropped} backup {bk}')
