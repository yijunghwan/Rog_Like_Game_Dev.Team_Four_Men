"""Unreal Editor Python (editor closed): Arthur flying swords showed the projectile sphere (2026-11-25, user '아서 검 날라가는게
원형 투사체가 아직 남아있어 없애'). BP_ArthurSword had no sword picture, only the inherited Visual sphere mesh.
  Art: Final/Arthur/PhaseTransition/Sword (the floating sword the review composites use for '@arthur_sword', 56 x 16, +X)
       -> import_enemy_fx_folder.py -> Final/Arthur/FX/FB_Arthur_V2_Sword_R (pivot moved to the blade centre).
  BP_ArthurSword: Visual hidden in game; new SwordVis flipbook (no collision); construction script (after what is there):
       SwordVis world rotation = (Roll -90, Yaw = atan2(Facing.Y, Facing.X)) like the beam / crescent art.
"""
import os
import runpy
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SwordVis]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/SwordVisBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurSword.uasset', bk)
os.environ['FX_SRC'] = 'Final/Arthur/PhaseTransition/Sword'
os.environ['FX_DEST'] = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX'
os.environ['FX_MAT'] = ''
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'import_enemy_fx_folder.py'), run_name='__main__')
fb = u.load_asset('/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/FB_Arthur_V2_Sword_R')
need(fb, 'sword flipbook')
for k in fb.get_editor_property('key_frames'):
    s = k.get_editor_property('sprite')
    s.set_editor_property('custom_pivot_point', u.Vector2D(28, 8))
    need(A.save_loaded_asset(s, False), 'sprite')
sw = bb.load(BPS + 'Final/BP_ArthurSword')
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
L = u.SubobjectDataBlueprintFunctionLibrary
hs = S.k2_gather_subobject_data_for_blueprint(sw)
need(not any(str(L.get_variable_name(L.get_data(h))) == 'SwordVis' for h in hs), 'already built')
root = None
for h in hs:
    o = L.get_object(L.get_data(h))
    if isinstance(o, u.StaticMeshComponent):
        o.set_editor_property('hidden_in_game', True)
    if str(L.get_variable_name(L.get_data(h))) == 'Collision':
        root = h
need(root is not None, 'collision root')
h, why = S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root, new_class=u.PaperFlipbookComponent, blueprint_context=sw))
need(not str(why), str(why))
S.rename_subobject(h, u.Text('SwordVis'))
vis = L.get_object(L.get_data(h))
vis.set_collision_profile_name('NoCollision')
vis.set_editor_property('source_flipbook', fb)
B.compile_blueprint(sw)
ed = bb.graph(sw, 'UserConstructionScript')
en = bb.entry_of(ed)
x = en
while True:   # end of the existing chain
    nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if x.find_output_pin('then').is_valid() else []
    if not nx:
        break
    x = nx[0]
g = GB(ed, x.get_node_pos().x + 320, x.get_node_pos().y)
bv = g.pure(KML + 'BreakVector')
g.getv('Facing', bv, 'InVec')
yaw = g.pure(KML + 'DegAtan2')
link(bv, 'Y', yaw, 'Y')
link(bv, 'X', yaw, 'X')
rot = g.pure(KML + 'MakeRotator', Roll=-90.0, Pitch=0.0)
link(yaw, 'ReturnValue', rot, 'Yaw')
wr = g.call('/Script/Engine.SceneComponent.K2_SetWorldRotation', bSweep=False, bTeleport=True)
g.getv('SwordVis', wr, 'self')
link(rot, 'ReturnValue', wr, 'NewRotation')
chain(x, wr)
bb.check_pending()
B.compile_blueprint(sw)
need(not bb.errors(sw), 'errors ' + str(bb.errors(sw)))
need(A.save_loaded_asset(sw, False), 'save')
u.log_warning(f'[SwordVis] sphere hidden, SwordVis added after {bb.title(x)}, backup {bk}')
