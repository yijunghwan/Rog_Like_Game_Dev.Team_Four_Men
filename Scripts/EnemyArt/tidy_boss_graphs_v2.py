"""Unreal Editor Python (editor closed): re-lay the graphs Claude built, following the user's own hand layout
(2026-11-17, user '너가 만든 노드들 배치를 내가 직접 배치한 노드들 참고해서 위치를 조정해줘, 읽기 너무 어려워').

Measured from the user's graphs (BP_EnemyBase FireAtAngle / SpawnMeleeHitbox / DamageCircleAt ..., BP_Goblin, BP_Slime_Base):
  exec nodes on one row (dy ~0), step 240-340 and wider only when data nodes sit in between;
  data (pure) nodes left-below their consumer (median dx -240, dy +128), tucked between the exec nodes;
  the other branch output a little below the main row; no comments / reroutes.
Layout here: per root (event / function entry / orphan exec) a block; main lane left -> right, extra exec outputs open lanes
below; each exec node's data tree goes in columns to its left, below the lane row; node sizes estimated from the title and
pins so nothing overlaps; everything snapped to 16. Positions only (links / values unchanged). Backup first.
"""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
P = Path(u.Paths.project_dir()).resolve()
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
SKIP_BOSSBASE = {'SummonAround', 'RegisterSummon', 'KillSummons', 'OnPhase2Start', 'UserConstructionScript'}
TARGETS = {  # rel -> graph names (None = every graph)
    'Base/BP_BossBase': None, 'Ch1/BP_Boss_Wolf': None, 'Ch2/BP_Boss_OrkLord': None, 'Ch3/BP_Boss_DungeonCore': None,
    'Final/BP_Boss_Arthur': None, 'Base/BP_BossBulletWave': None, 'Base/BP_BossTelegraph': None, 'Ch3/BP_CoreBlast': None,
    'Ch3/BP_CoreLaser': None, 'Ch3/BP_CoreSplitOrb': None, 'Ch2/BP_OrkTotem': None, 'Final/BP_ArthurEnergyBall': None,
    'Final/BP_ArthurSword': None, 'Ch2/BP_Ork_Shaman': {'FireWaterFan'},
    'Final/BP_ArthurRainSword': None, 'Final/BP_ArthurCrescent': None,   # 2026-11-21 (missing files are skipped)
}
ROOTS = ('K2Node_Event', 'K2Node_CustomEvent', 'K2Node_FunctionEntry', 'K2Node_ComponentBoundEvent')
GAP_X, GAP_Y, COL_GAP, SNAP = 64, 24, 40, 16
bk = P / ('Saved/TidyV2Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)


def snap(v):
    return int(round(v / SNAP) * SNAP)


def title(n):
    try:
        return str(n.get_node_title()).split('\n')[0]
    except Exception:
        return n.get_name()


def is_exec_pin(p):
    try:
        return str(p.get_pin_type().get_editor_property('pin_category')) == 'exec'
    except Exception:
        return str(p.get_pin_name()) in ('execute', 'then', 'else', 'exec', 'Exec', 'LoopBody', 'Completed', 'Is Valid', 'Is Not Valid', 'CastFailed')


def text_w(s):
    return sum(7 if ord(ch) < 128 else 13 for ch in s)


def info(n):
    ins, outs = [], []
    for p in n.list_all_pins():
        (ins if n.find_input_pin(str(p.get_pin_name())).is_valid() else outs).append(p)
    ein = [p for p in ins if is_exec_pin(p)]
    eout = [p for p in outs if is_exec_pin(p)]
    pin_w = max([text_w(str(p.get_pin_name())) for p in ins] or [0]) + max([text_w(str(p.get_pin_name())) for p in outs] or [0])
    w = max(150, min(480, max(text_w(title(n)) + 56, pin_w + 90)))
    h = 48 + 24 * max(len(ins), len(outs), 1)
    return {'n': n, 'ins': ins, 'outs': outs, 'ein': ein, 'eout': eout, 'exec': bool(ein or eout) or n.get_class().get_name() in ROOTS,
            'w': w, 'h': min(h, 700)}


def layout(ed):
    nodes = list(ed.list_all_nodes())
    if not nodes:
        return 0
    I = {n.get_name(): info(n) for n in nodes}
    roots = [d['n'] for d in I.values() if d['n'].get_class().get_name() in ROOTS
             or (d['exec'] and d['ein'] and not any(p.list_connected_pins() for p in d['ein']))]
    roots.sort(key=lambda n: (n.get_node_pos().y, n.get_node_pos().x))
    placed = set()
    block_y = 0
    for root in roots:
        if root.get_name() in placed:
            continue
        # exec lanes in flow order
        lanes, lane_of = [[]], {}

        def walk(n, lane):
            k = n.get_name()
            if k in lane_of or k not in I:
                return
            lane_of[k] = lane
            lanes[lane].append(n)
            first = True
            for p in I[k]['eout']:
                for q in p.list_connected_pins():
                    c = q.get_owning_node()
                    if c.get_name() in lane_of or c.get_name() in placed or c.get_name() not in I:
                        continue
                    if first:
                        walk(c, lane)
                        first = False
                    else:
                        lanes.append([])
                        walk(c, len(lanes) - 1)

        walk(root, 0)
        # data trees per exec node
        owned = set()

        def tree(n):
            cols = []   # depth -> [nodes]
            stack = [(p, 0) for p in I[n.get_name()]['ins'] if not is_exec_pin(p)]
            while stack:
                p, d = stack.pop(0)
                for q in p.list_connected_pins():
                    c = q.get_owning_node()
                    k = c.get_name()
                    if k not in I or I[k]['exec'] or k in owned or k in placed or k in lane_of:
                        continue
                    owned.add(k)
                    while len(cols) <= d:
                        cols.append([])
                    cols[d].append(c)
                    stack.extend((pp, d + 1) for pp in I[k]['ins'])
            return cols

        trees = {}
        for lane in lanes:
            for n in lane:
                trees[n.get_name()] = tree(n)
        y = block_y
        max_bottom = block_y
        for lane in lanes:
            if not lane:
                continue
            row_h = max(I[n.get_name()]['h'] for n in lane)
            data_top = y + row_h + GAP_Y
            x, prev_x, prev_w, bottom = 0, None, 0, y + row_h
            first_x = None
            for n in lane:
                k = n.get_name()
                cols = trees[k]
                tree_w = sum(max(I[c.get_name()]['w'] for c in col) + COL_GAP for col in cols)
                if prev_x is None:
                    x = tree_w
                else:
                    x = max(prev_x + prev_w + GAP_X, prev_x + tree_w + 48, prev_x + 240)
                if first_x is None:
                    first_x = x
                n.set_node_pos(u.IntPoint(snap(x), snap(y)))
                right = x - 32
                for col in cols:
                    cw = max(I[c.get_name()]['w'] for c in col)
                    cx = right - cw
                    cy = data_top
                    for c in col:
                        c.set_node_pos(u.IntPoint(snap(cx), snap(cy)))
                        cy += I[c.get_name()]['h'] + GAP_Y
                    bottom = max(bottom, cy)
                    right = cx - COL_GAP
                prev_x, prev_w = x, I[k]['w']
                placed.add(k)
            placed.update(owned)
            max_bottom = max(max_bottom, bottom)
            y = bottom + 48
        block_y = snap(max_bottom + 160)
    # leftovers
    left = [I[k]['n'] for k in I if k not in placed]
    x = 0
    for i, n in enumerate(left):
        n.set_node_pos(u.IntPoint(snap((i % 8) * 320), snap(block_y + (i // 8) * 160)))
    return len(nodes)


summary, problems = [], []
for rel, only in TARGETS.items():
    f = P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset'
    if not f.exists():
        continue
    shutil.copy2(f, bk)
    bp = u.load_asset(R + rel + '.' + rel.split('/')[-1])
    total = 0
    for gr in B.list_graphs(bp):
        name = gr.get_name()
        if only is not None and name not in only:
            continue
        if rel == 'Base/BP_BossBase' and name in SKIP_BOSSBASE:
            continue
        try:
            total += layout(G.get_graph_editor(gr))
        except Exception as ex:
            problems.append(f'{rel}/{name}: {ex}')
    B.compile_blueprint(bp)
    errs = sum(len(G.get_graph_editor(gr).list_nodes_with_errors()) for gr in B.list_graphs(bp))
    if errs:
        problems.append(f'{rel}: {errs} error nodes')
    if not u.EditorAssetLibrary.save_loaded_asset(bp, False):
        problems.append('save ' + rel)
    summary.append(f'{rel} {total}')
u.log_warning('[TidyV2] ' + ' | '.join(summary) + ' || problems ' + str(problems) + ' || backup ' + str(bk))
