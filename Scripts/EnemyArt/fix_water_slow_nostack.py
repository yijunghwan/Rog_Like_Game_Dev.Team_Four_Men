"""Unreal Editor Python (editor closed), 2026-11-26 user '물 스킬이 중첩이 되는건가? 한번에 팍 맞으니까 아예 못 움직일 정도'.
BP_WaterBounceBall (shaman / lord water orbs) applied a new MoveSpeed -30 % modifier per orb hit -> several orbs stacked to a
near stop. The slow spec now carries Source (Other, 'EnemyWaterSlow') and the overlap first calls
RemoveStatModifiersBySource(target, Other, EnemyWaterSlow) -> one water slow at a time, each hit only refreshes it.
(Orc lord WaterAngleStep 15 -> 45 = 8 orbs all around is an Excel change, '개수 유지하고 전 방향'.)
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

bb.TAG[0] = '[WaterNoStack]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WaterNoStackBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_WaterBounceBall.uasset', bk)
ball = bb.load(BPS + 'Ch2/BP_WaterBounceBall')
ev = G.get_graph_editor(B.find_event_graph(ball))
ap = [n for n in ev.list_all_nodes() if bb.title(n).splitlines()[0].replace(' ', '') == 'ApplyStatModifier']
need(len(ap) == 1, 'ApplyStatModifier')
ap = ap[0]
need(not [n for n in ev.list_all_nodes() if 'RemoveStatModifiersBySource' in bb.title(n).replace(' ', '')], 'already built')
spec = bb.pin(ap, 'Spec').list_connected_pins()[0].get_owning_node()
tgt = bb.pin(ap, 'Target').list_connected_pins()[0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ap, 'execute').list_connected_pins()]
p = ap.get_node_pos()
mk = ev.create_node_from_name('Utilities|Struct|MakeARSourceInfo', u.Vector2D(p.x - 500, p.y + 700), [])
need(mk, 'MakeARSourceInfo')
lit(mk, 'Category', 'Other')
lit(mk, 'SourceId', 'EnemyWaterSlow')
link(mk, bb.output_pins(mk)[0], spec, 'Source')
bb.pin(ap, 'execute').break_pin_links()
g = GB(ev, p.x - 40, p.y + 300)
rm = g.call('/Script/Action_RogueLike.ARStatsBlueprintLibrary.RemoveStatModifiersBySource', Category='Other', SourceId='EnemyWaterSlow')
link(tgt.get_owning_node(), str(tgt.get_pin_name()), rm, 'Target')
for o, op in src:
    link(o, op, rm, 'execute')
chain(rm, ap)
bb.check_pending()
B.compile_blueprint(ball)
need(not bb.errors(ball), 'errors ' + str(bb.errors(ball)))
need(u.EditorAssetLibrary.save_loaded_asset(ball, False), 'save')
for rel in ('Ch2/BP_ShamanWaterOrb', 'Ch2/BP_LordWaterOrb'):
    bp = bb.load(BPS + rel)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel)
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
u.log_warning(f'[WaterNoStack] one water slow at a time, backup {bk}')
