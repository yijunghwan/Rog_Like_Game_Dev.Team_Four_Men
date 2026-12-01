"""Unreal Editor Python (editor closed), 2026-11-28 user '던전 코어는 그냥 피해를 받을 수 있게하고 … 웨이브는 1,2,3층 몬스터 적당히
섞어서 … 한 웨이브 클리어시 최대 체력의 8%'.
 1 BP_Boss_DungeonCore BeginPlay: the ForEach that set every primitive component to NoCollision is unlinked (LoopBody -> nothing),
   and the level-name Branch always takes the no-invulnerability path (Condition = true) -> the core can be hit and damaged.
 2 Waves mixed every wave (my numbers, totals 7-8 like before): WaveLowCounts (floor 1/2 normals, random floor)
   4,4,3,3,3,3,3,3,2,2 / WaveHighCounts (floor 3 normals) 3 x10 / WaveEliteCounts (random floor 1/2/3 elite) 0,1,1,1,2,2,2,2,3,3.
 3 WaveClearDamageRatio 0.1001 -> 0.08 is set in Excel (보스세부) and applied by apply_enemy_balance.py.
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

bb.TAG[0] = '[CoreDamageable]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreDamageableBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
bpe = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'BeginPlay' in t(n)]
need(len(bpe) == 1, 'BeginPlay')
# walk the BeginPlay chain
seen, todo, fe, br = set(), [bpe[0]], None, None
while todo:
    x = todo.pop()
    if x.get_path_name() in seen:
        continue
    seen.add(x.get_path_name())
    if t(x) == 'ForEachLoop' and fe is None:
        body = [q.get_owning_node() for q in bb.pin(x, 'LoopBody', True).list_connected_pins()]
        if body and t(body[0]) == 'SetCollisionEnabled':
            fe = x
    if t(x) == 'Branch' and br is None:
        c = bb.pin(x, 'Condition').list_connected_pins()
        if c and 'Contains' in t(c[0].get_owning_node()):
            br = x
    for pn in bb.output_pins(x):
        for q in bb.pin(x, pn, True).list_connected_pins():
            if str(q.get_pin_name()) in ('execute', 'exec', 'Exec'):
                todo.append(q.get_owning_node())
need(fe, 'NoCollision loop')
need(br, 'level-name branch')
bb.pin(fe, 'LoopBody', True).break_pin_links()
bb.pin(br, 'Condition').break_pin_links()
lit(br, 'Condition', True)
B.compile_blueprint(core)
need(not bb.errors(core), 'errors ' + str(bb.errors(core)))
c = u.get_default_object(B.generated_class(core))
c.set_editor_property('WaveLowCounts', [4, 4, 3, 3, 3, 3, 3, 3, 2, 2])
c.set_editor_property('WaveHighCounts', [3] * 10)
c.set_editor_property('WaveEliteCounts', [0, 1, 1, 1, 2, 2, 2, 2, 3, 3])
B.compile_blueprint(core)
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
u.log_warning(f'[CoreDamageable] collision kept, no invulnerability, mixed waves, backup {bk}')
