"""Unreal Editor Python (editor closed): dungeon core Concentric loses the flower variant (2026-11-25, user '코어 중에 에너지 볼
날리는 패턴중에 1개가 엄청 복잡하게 되어있는게 있는데 그거 아예 빼볼래?' / '꽃 모양으로 날리는거').

Evt_ConcRing (fix_core_bullets.py) picks ConcVariant = RandomIntegerInRange(0, 3) every ring:
  0 full ring  1 ring with a gap  2 double ring  3 flower (even bullets fast, odd bullets slow)  <- removed
-> random max 3 -> 2, the Branch(ConcVariant == 3) and everything only it runs (loop, speed select, fire) are deleted; the
variant-2 branch 'else' is left empty. BulletSlowSpeed stays (double ring uses it). Env FLOWER_DRY=1 -> list only.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, lit  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreFlower]'
DRY = os.environ.get('FLOWER_DRY') == '1'
P = Path(u.Paths.project_dir()).resolve()
if not DRY:
    bk = P / ('Saved/CoreFlowerBackup_' + time.strftime('%Y%m%d_%H%M%S'))
    bk.mkdir(parents=True, exist_ok=True)
    shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
nodes = ev.list_all_nodes()
cls = lambda n: n.get_class().get_name()  # noqa: E731


def outs(n):
    return [q.get_owning_node() for p in n.list_all_pins() if not n.find_input_pin(str(p.get_pin_name())).is_valid()
            for q in p.list_connected_pins()]


def impure(n):
    return n.find_input_pin('execute').is_valid() or n.find_input_pin('Exec').is_valid()


def is_conc_get(n):
    return cls(n) == 'K2Node_VariableGet' and n.find_output_pin('ConcVariant').is_valid()


# 1. random range feeding Set ConcVariant
sets = [n for n in nodes if cls(n) == 'K2Node_VariableSet' and bb.has_pin(n, 'ConcVariant')]
rnd = [q.get_owning_node() for s in sets for q in bb.pin(s, 'ConcVariant').list_connected_pins()
       if q.get_owning_node().find_input_pin('Max').is_valid() and q.get_owning_node().find_input_pin('Min').is_valid()]
need(len(rnd) == 1, 'random node %d, sets %d: %s' % (len(rnd), len(sets), [[bb.title(q.get_owning_node()) for q in
                                                                         bb.pin(s, 'ConcVariant').list_connected_pins()] for s in sets]))
need(str(rnd[0].find_input_pin('Max').get_pin_value()) == '3', 'Max is ' + str(rnd[0].find_input_pin('Max').get_pin_value()))

# 2. Branch(ConcVariant == 3)
eqs = [n for n in nodes if n.find_input_pin('A').is_valid() and n.find_input_pin('B').is_valid()
       and n.find_output_pin('ReturnValue').is_valid()
       and n.find_input_pin('B').is_valid() and str(n.find_input_pin('B').get_pin_value()) == '3'
       and any(is_conc_get(q.get_owning_node()) for q in n.find_input_pin('A').list_connected_pins())]
need(len(eqs) == 1, 'ConcVariant==3 compare ' + str(len(eqs)))
eq3 = eqs[0]
brs = [q.get_owning_node() for q in bb.pin(eq3, 'ReturnValue', True).list_connected_pins()]
need(len(brs) == 1 and cls(brs[0]) == 'K2Node_IfThenElse', 'flower branch')
br3 = brs[0]
need(not bb.pin(br3, 'else', True).list_connected_pins(), 'flower branch is not the last one')

# 3. exec flood from its 'then' up to the join (Branch with several exec inputs)
kill = {br3.get_path_name(): br3, eq3.get_path_name(): eq3}
for q in bb.pin(eq3, 'A').list_connected_pins():
    if len(outs(q.get_owning_node())) == 1:
        kill[q.get_owning_node().get_path_name()] = q.get_owning_node()
todo = [q.get_owning_node() for q in bb.pin(br3, 'then', True).list_connected_pins()]
join = None
while todo:
    x = todo.pop()
    if x.get_path_name() in kill:
        continue
    if x.find_input_pin('execute').is_valid() and len(x.find_input_pin('execute').list_connected_pins()) > 1:
        join = x
        continue
    kill[x.get_path_name()] = x
    todo += [y for y in outs(x) if impure(y)]
need(join is not None and cls(join) == 'K2Node_IfThenElse', 'join not found')
# 4. pure nodes whose every output goes into the kill set
for _ in range(20):
    add = [n for n in ev.list_all_nodes() if n.get_path_name() not in kill and not impure(n)
           and cls(n) != 'K2Node_CustomEvent' and outs(n) and all(y.get_path_name() in kill for y in outs(n))]
    if not add:
        break
    for n in add:
        kill[n.get_path_name()] = n
fires = [n for n in kill.values() if 'FireAtAngle' in bb.title(n).replace(' ', '')]
need(len(fires) == 1, 'fire nodes in flower ' + str(len(fires)))
u.log_warning('[CoreFlower] kill %d: %s' % (len(kill), ' | '.join(sorted(bb.title(n)[:40] for n in kill.values()))))
if DRY:
    raise SystemExit
lit(rnd[0], 'Max', 2)
bb.pin(br3, 'execute').break_pin_links()
ev.remove_nodes(list(kill.values()))
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save core')
u.log_warning(f'[CoreFlower] done, random max 2, backup {bk}')
