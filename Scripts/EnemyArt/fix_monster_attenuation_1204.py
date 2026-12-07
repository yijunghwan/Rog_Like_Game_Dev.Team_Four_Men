"""Unreal Editor Python (editor closed), 2026-12-04 user '전투 사운드 안들어간다니까' / '소리 소환 위치가 이상한건 아닌가'.
PIE (LISTEN_CHECK): the listener is the top-down camera, 24.9 m above the player; an enemy 3.8 m from the player is 25.2 m from
the listener. SA_Monster (12-03) = full inside 6 m, linear to 0 at 26 m -> every monster sound played at ~4 % volume.
SA_Monster inner radius 600 -> 3100 cm (camera height 2490 + the old 6 m), falloff 2000 kept (0 at 51 m): monsters within ~20 m
horizontally are full volume, farther ones fade. Applies to every monster sound (voice clips + skill sounds)."""
import unreal as u

sa = u.load_asset('/Game/Game/Audio/Enemies/SA_Monster')
st = sa.get_editor_property('attenuation')
old = st.get_editor_property('attenuation_shape_extents')
st.set_editor_property('attenuation_shape_extents', u.Vector(3100, 0, 0))
st.set_editor_property('falloff_distance', 2000.0)
sa.set_editor_property('attenuation', st)
assert u.EditorAssetLibrary.save_loaded_asset(sa, False)
u.log_warning(f'[Atten] extents {old.x} -> 3100, falloff 2000')
