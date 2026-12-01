"""Unreal Editor Python (editor closed), 2026-11-26 user '아서 회전배기가 아서가 이동할 때 같이 이동하게'.
BP_Boss_Arthur Evt_WhirlHit: every SpawnGroundFX (whirl active picture each hit + the whirl end picture) -> AttachToActor(FX,
Arthur, keep world) so the spin picture moves with Arthur's lunge / whirl movement instead of staying where it was spawned.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WhirlFollow]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WhirlFollowBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
nodes = ev.list_all_nodes()


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


hit = [n for n in nodes if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_WhirlHit']
need(len(hit) == 1, 'Evt_WhirlHit')
# SpawnGroundFX nodes reachable from Evt_WhirlHit
seen, todo, fx = set(), [hit[0]], []
while todo:
    n = todo.pop()
    if n.get_path_name() in seen:
        continue
    seen.add(n.get_path_name())
    if t(n) == 'SpawnGroundFX':
        fx.append(n)
    for pn in bb.output_pins(n):
        for q in bb.pin(n, pn, True).list_connected_pins():
            if str(q.get_pin_name()) in ('execute', 'exec'):
                o = q.get_owning_node()
                if not (o.get_class().get_name() == 'K2Node_CustomEvent'):
                    todo.append(o)
need(len(fx) == 2, f'whirl SpawnGroundFX count {len(fx)}')
need(not any('Attach' in t(q.get_owning_node()) for n in fx for q in bb.pin(n, 'then', True).list_connected_pins()), 'already built')
for n in fx:
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'then', True).list_connected_pins()]
    bb.pin(n, 'then', True).break_pin_links()
    g = GB(ev, n.get_node_pos().x + 60, n.get_node_pos().y + 420)
    at = g.call('/Script/Engine.Actor.K2_AttachToActor', LocationRule='KeepWorld', RotationRule='KeepWorld', ScaleRule='KeepWorld',
                bWeldSimulatedBodies=False)
    link(n, 'FX', at, 'self')
    link(g.self_(), 'self', at, 'ParentActor')
    link(n, 'then', at, 'execute')
    for o, pn in nxt:
        link(at, 'then', o, pn)
bb.check_pending()
B.compile_blueprint(ar)
need(not bb.errors(ar), 'errors ' + str(bb.errors(ar)))
need(u.EditorAssetLibrary.save_loaded_asset(ar, False), 'save')
u.log_warning(f'[WhirlFollow] {len(fx)} whirl pictures attached to Arthur, backup {bk}')
