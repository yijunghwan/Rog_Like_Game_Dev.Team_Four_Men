"""Unreal Editor Python (headless), 2026-12-06 follow-up of orklord_earth_back_1206.py.
The Earth cast art was reimported with the current manifest (ArtSource/.../OrcLord/Cast/Earth/Current_Manifest.json: 36 frames,
first 20 = 600 ms -> release at 0.6 s at fps 100), but its fps was still the old 142.86 (made for an older 1.4286 s key), so at
windup 1.0 the release frame showed at 0.42 s. Body + chant FX (same 133-unit timing): fps = 100 x 0.6 / windup 2.0 = 30
-> release frame at 2.0 s."""
import unreal as u
E = u.EditorAssetLibrary
R = '/Game/Game/Art/Characters/Enemies/Ch2/OrcLord/'
out = []
for n in ('Flipbooks/FB_OrcLord_CastEarth_R', 'Flipbooks/FB_OrcLord_CastEarth_L', 'FX/Chant/FB_OrcLord_ChantEarthFloor',
          'FX/Chant/FB_OrcLord_ChantEarthFloorWorld', 'FX/Chant/FB_OrcLord_ChantEarthHand', 'FX/Chant/FB_OrcLord_ChantEarthStaff',
          'FX/Chant/FB_OrcLord_LordEarthAura'):
    f = u.load_asset(R + n)
    assert f and f.get_num_frames() == 133, n
    f.set_editor_property('frames_per_second', 30.0)
    assert E.save_loaded_asset(f, False), n
    out.append(f"{n.split('/')[-1]} fps 30 dur {f.get_total_duration():.2f}s release {60 / 30.0:.2f}s")
u.log_warning('[OrkEarthFps] DONE\n' + '\n'.join(out))
