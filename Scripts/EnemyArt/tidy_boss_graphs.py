"""Unreal Editor Python (editor closed): tidy node layout of the boss BPs (2026-11-15, user '노드 정리도 좀 해주고').
Positions only - no links or values change. Backup first. Targets: BP_BossBase + the 4 bosses (every graph).
Layout per graph: every root (event / custom event / function entry / exec node with no exec input) starts a block;
exec nodes are placed left -> right in flow order, every extra exec branch opens a new lane below; pure (data) nodes go
under / left of the first exec node that uses them; blocks are stacked top -> bottom.
"""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
P = Path(u.Paths.project_dir()).resolve()
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
TARGETS = ['Base/BP_BossBase', 'Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur']
bk = P / ('Saved/TidyBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
XS, LANE, PURE_X, PURE_Y = 400, 230, 300, 95
ROOT_CLASSES = ('K2Node_Event', 'K2Node_CustomEvent', 'K2Node_FunctionEntry', 'K2Node_ComponentBoundEvent')


def is_exec(pin):
    try:
        return str(pin.get_pin_type().get_editor_property('pin_category')) == 'exec'
    except Exception:
        return str(pin.get_pin_name()) in ('execute', 'then', 'else', 'exec', 'LoopBody', 'Completed', 'Is Valid',
                                           'Is Not Valid', 'CastFailed', 'Then 0', 'Then 1')


def pins(n):
    ins, outs = [], []
    for p in n.list_all_pins():
        (ins if n.find_input_pin(str(p.get_pin_name())).is_valid() else outs).append(p)
    return ins, outs


def tidy_graph(ed):
    nodes = list(ed.list_all_nodes())
    if not nodes:
        return 0
    info = {}
    for n in nodes:
        ins, outs = pins(n)
        exec_in = [p for p in ins if is_exec(p)]
        exec_out = [p for p in outs if is_exec(p)]
        info[n.get_name()] = (n, ins, outs, exec_in, exec_out)
    is_exec_node = {k: bool(v[3] or v[4]) for k, v in info.items()}
    roots = [v[0] for k, v in info.items() if v[0].get_class().get_name() in ROOT_CLASSES
             or (is_exec_node[k] and v[3] and not any(p.list_connected_pins() for p in v[3]))]
    roots.sort(key=lambda n: (n.get_node_pos().y, n.get_node_pos().x))
    placed = {}
    base_y = 0
    for root in roots:
        if root.get_name() in placed:
            continue
        lanes = [0]

        def place(n, col, lane):
            name = n.get_name()
            if name in placed:
                return
            placed[name] = (col, lane)
            outs = info[name][4]
            first = True
            for p in outs:
                for q in p.list_connected_pins():
                    c = q.get_owning_node()
                    if c.get_name() in placed or c.get_name() not in info:
                        continue
                    if first:
                        place(c, col + 1, lane)
                        first = False
                    else:
                        lanes[0] += 1
                        place(c, col + 1, lanes[0])

        place(root, 0, 0)
        block = [k for k, v in placed.items() if len(v) == 2]
        # pure nodes per exec node
        pure_rows = {}
        for k in block:
            n = info[k][0]
            stack = [(p, 1) for p in info[k][1] if not is_exec(p)]
            order = []
            while stack:
                p, depth = stack.pop(0)
                for q in p.list_connected_pins():
                    c = q.get_owning_node()
                    cn = c.get_name()
                    if cn in placed or cn not in info or is_exec_node[cn]:
                        continue
                    placed[cn] = ('pure', k, depth, len(order))
                    order.append(cn)
                    stack.extend((pp, depth + 1) for pp in info[cn][1])
            pure_rows[k] = len(order)
        lane_h = {}
        for k in block:
            col, lane = placed[k]
            lane_h[lane] = max(lane_h.get(lane, 0), pure_rows.get(k, 0))
        lane_y, y = {}, base_y
        for lane in sorted(lane_h):
            lane_y[lane] = y
            y += LANE + PURE_Y * min(lane_h[lane], 12)
        for k in block:
            col, lane = placed[k]
            info[k][0].set_node_pos(u.IntPoint(int(col * XS), int(lane_y[lane])))
        for cn, v in list(placed.items()):
            if len(v) == 4 and v[1] in block:
                _, owner, depth, idx = v
                ox, oy = placed[owner][0] * XS, lane_y[placed[owner][1]]
                info[cn][0].set_node_pos(u.IntPoint(int(ox - PURE_X * depth + 60), int(oy + 150 + PURE_Y * (idx % 12))))
                placed[cn] = ('done',)
        base_y = y + 300
    # leftovers (unconnected pure nodes etc.) in a row at the bottom
    left = [v[0] for k, v in info.items() if k not in placed]
    for i, n in enumerate(left):
        n.set_node_pos(u.IntPoint(int((i % 10) * 320), int(base_y + (i // 10) * 120)))
    return len(nodes)


summary = []
for rel in TARGETS:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = u.load_asset(R + rel + '.' + rel.split('/')[-1])
    total = 0
    for gr in B.list_graphs(bp):
        try:
            total += tidy_graph(G.get_graph_editor(gr))
        except Exception as ex:
            summary.append(f'{rel}/{gr.get_name()} skipped: {ex}')
    B.compile_blueprint(bp)
    errs = []
    for gr in B.list_graphs(bp):
        errs += [str(n.get_editor_property('ErrorMsg')) for n in G.get_graph_editor(gr).list_nodes_with_errors()]
    assert not errs, rel + ' errors ' + str(errs)
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
    summary.append(f'{rel}: {total} nodes')
u.log_warning('[Tidy] ' + ' | '.join(summary) + ' | backup ' + str(bk))
