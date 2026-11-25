"""Unreal Editor Python (editor closed): Arthur flying swords (SwordVolley / feathers) still showed the round projectile block
(2026-11-25, user '맵 전체에 검을 소환해서 플레이어쪽으로 날리는 기술에 지금 원으로 된 블록이 소환되는데 이거 제거'). The inherited
Visual sphere's 'hidden in game' set on the template (fix_arthur_sword_visual.py) did not reach the spawned swords.
BP_ArthurSword construction script end: GetComponentsByClass(StaticMeshComponent) -> ForEach -> SetHiddenInGame(true) +
SetVisibility(false). The sword picture (SwordVis flipbook) is unaffected.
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

bb.TAG[0] = '[SwordSphere]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SwordSphereBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurSword.uasset', bk)
sw = bb.load(BPS + 'Final/BP_ArthurSword')
ed = bb.graph(sw, 'UserConstructionScript')
need(not [n for n in ed.list_all_nodes() if 'SetHiddenInGame' in bb.title(n).replace(' ', '')], 'already built')
x = bb.entry_of(ed)
while True:
    nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if x.find_output_pin('then').is_valid() else []
    if not nx:
        break
    x = nx[0]
g = GB(ed, x.get_node_pos().x + 320, x.get_node_pos().y)
gc = g.pure('/Script/Engine.Actor.K2_GetComponentsByClass', ComponentClass=u.StaticMeshComponent.static_class())
link(g.self_(), 'self', gc, 'self')
fe = g.macro('ForEachLoop')
chain(x, fe, 'then', 'Exec')
link(gc, 'ReturnValue', fe, 'Array')
hg = g.call('/Script/Engine.SceneComponent.SetHiddenInGame', NewHidden=True, bPropagateToChildren=False)
link(fe, 'LoopBody', hg, 'execute')
link(fe, 'Array Element', hg, 'self')
sv = g.call('/Script/Engine.SceneComponent.SetVisibility', bNewVisibility=False, bPropagateToChildren=False)
chain(hg, sv)
link(fe, 'Array Element', sv, 'self')
bb.check_pending()
B.compile_blueprint(sw)
need(not bb.errors(sw), 'errors ' + str(bb.errors(sw)))
need(u.EditorAssetLibrary.save_loaded_asset(sw, False), 'save')
u.log_warning(f'[SwordSphere] meshes hidden in the construction script after {bb.title(x)}, backup {bk}')
