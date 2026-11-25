"""Unreal Editor Python (editor closed): flat floor images flicker where two of them overlap at exactly the same height
(2026-11-21, user '바닥이랑 높이가 같아서인지 이미지가 깜빡거려 다른 이미지도 깜빡이는게 몇개 있는데 그거들 찾아서 조절').

Every floor telegraph (ShowBossTele of each boss) and every ground FX (BP_EnemyBase.SpawnGroundFX) was placed at one fixed
height (floor + TelegraphHeight / + 3), so overlapping ones (safe zone over the room box, many rain impacts, scatter circles...)
z-fight. BP_EnemyBase gets FlatLayer (int, runtime); each spawn adds (FlatLayer % 12) * FlatLayerStep (0.5 cm) to its Z and counts
FlatLayer up, so no two overlapping flat images share a depth. Ground FX base lift +3 -> +8 (above every telegraph layer).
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

bb.TAG[0] = '[FlatLayer]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/FlatLayerBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
BOSSES = ('Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur')
for rel in ('Base/BP_EnemyBase',) + BOSSES:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
base = bb.load(BPS + 'Base/BP_EnemyBase')
need('FlatLayer' not in [str(v) for v in B.list_member_variable_names(base)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(base))
bb.add_var(base, ev, 'FlatLayer', bb.T('int'), 0, 'FX', editable=False)
bb.add_var(base, ev, 'FlatLayerStep', bb.T('real'), 0.5, 'FX', editable=True)
B.compile_blueprint(base)


def layer_graph(bp, fn, extra_lift=0.0):
    ed = bb.graph(bp, fn)
    e = bb.entry_of(ed)
    mvs = [n for n in ed.list_all_nodes() if bb.title(n).replace(' ', '').startswith('MakeVector')
           and n.find_input_pin('Z').list_connected_pins()]
    need(len(mvs) == 1, f'{bp.get_name()}.{fn} MakeVector with Z: {len(mvs)}')
    mv = mvs[0]
    zsrc = mv.find_input_pin('Z').list_connected_pins()[0]
    mv.find_input_pin('Z').break_pin_links()
    p = mv.get_node_pos()
    g = GB(ed, p.x - 300, p.y + 300)
    pc = g.pure(KML + 'Percent_IntInt', B=12)
    g.getv('FlatLayer', pc, 'A')
    cd = g.pure(KML + 'Conv_IntToDouble')
    link(pc, 'ReturnValue', cd, 'InInt')
    mul = g.pure(KML + 'Multiply_DoubleDouble')
    link(cd, 'ReturnValue', mul, 'A')
    g.getv('FlatLayerStep', mul, 'B')
    add = g.pure(KML + 'Add_DoubleDouble')
    link(zsrc.get_owning_node(), str(zsrc.get_pin_name()), add, 'A')
    if extra_lift:
        add2 = g.pure(KML + 'Add_DoubleDouble', B=extra_lift)
        link(mul, 'ReturnValue', add2, 'A')
        link(add2, 'ReturnValue', add, 'B')
    else:
        link(mul, 'ReturnValue', add, 'B')
    link(add, 'ReturnValue', mv, 'Z')
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(e, 'then', True).list_connected_pins()]
    bb.pin(e, 'then', True).break_pin_links()
    ep = e.get_node_pos()
    g = GB(ed, ep.x + 100, ep.y - 300)
    s = g.set('FlatLayer')
    chain(e, s)
    ai = g.pure(KML + 'Add_IntInt', B=1)
    g.getv('FlatLayer', ai, 'A')
    link(ai, 'ReturnValue', s, 'FlatLayer')
    for n, pn in nxt:
        link(s, 'then', n, pn)


layer_graph(base, 'SpawnGroundFX', extra_lift=5.0)   # was floor + TelegraphHeight + 3 -> + 8 .. + 13.5
bb.check_pending()
B.compile_blueprint(base)
need(not bb.errors(base), 'base errors ' + str(bb.errors(base)))
need(A.save_loaded_asset(base, False), 'save base')
done = []
for rel in BOSSES:
    bp = bb.load(BPS + rel)
    if not G.get_graph_editor_by_name(bp, 'ShowBossTele'):
        continue
    layer_graph(bp, 'ShowBossTele')
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
    done.append(rel)
u.log_warning(f'[FlatLayer] done {done} backup {bk}')
