"""2026-12-07 user '소리 벨런스 맞추고' (after the new Arthur P2 BGM). Boss BGMs exported to WAV (Saved/BgmLoud) and measured
(gated RMS of 400 ms blocks, -70 abs / -10 relative gate): Arthur -18.31, Arthur_P2 -8.77, Arthur_P2_Lumen -10.81, DungeonCore -15.65,
OrkLord -14.30, OrkLord_P2 -15.31, WolfLeader -16.62 dBFS. SoundWave Volume = 10^((-16 - L)/20) -> all at about -16 dBFS."""
import unreal as u
L = {'BGM_Arthur': -18.31, 'BGM_Arthur_P2': -8.77, 'BGM_Arthur_P2_Lumen': -10.81, 'BGM_DungeonCore': -15.65,
     'BGM_OrkLord': -14.30, 'BGM_OrkLord_P2': -15.31, 'BGM_WolfLeader': -16.62}
TARGET = -16.0
done = []
for nm, l in L.items():
    sw = u.load_asset('/Game/Game/Audio/Bosses/' + nm)
    v = round(10 ** ((TARGET - l) / 20.0), 3)
    old = sw.get_editor_property('volume'); sw.set_editor_property('volume', v)
    assert u.EditorAssetLibrary.save_loaded_asset(sw, False), nm
    done.append(f'{nm} {old} -> {v}')
u.log_warning('[BgmLoud] DONE ' + ' | '.join(done))
