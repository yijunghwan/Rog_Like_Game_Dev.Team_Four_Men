"""Unreal Editor Python (headless), 2026-12-06 user '오크 로드 몸 동작 그림도 선딜 1.5초에 맞춰'.
Lord casts (sync_enemy_attack_anims.py): body fps = 100 x t_key / WindupSeconds, t_key = time of the first 20 drawn frames (release).
Bodies were timed for windup 1.0 (fps 142.55 / 142.86 -> t_key 1.4255 / 1.4286 s). The chant FX (wire_orc_chant_fx.py, floor /
hand / staff sigils + aura, 36 frames on the same cast timing) still played at the drawn speed (fps 100 = release at t_key).
Windup is now 1.5 s (wolf_bite_dash_ork_earth_windup_1206.py) -> body AND chant FX fps = 100 x t_key / 1.5 (= old body fps / 1.5),
so the release frame of the body and of every chant sigil lands at 1.5 s. Earth is out of the attacks (unchanged). *Hold loops
(played after the chant) keep their speed.
"""
import unreal as u

E = u.EditorAssetLibrary
R = '/Game/Game/Art/Characters/Enemies/Ch2/OrcLord/'
WIND = 1.5
ELS = {'Fire': 'Fire', 'Water': 'Water', 'Wind': 'Wind', 'Lightning': 'Lightning', 'Curse': 'Curse', 'Summon': 'Summon'}
out = []
for el in ELS:
    body_r = u.load_asset(f'{R}Flipbooks/FB_OrcLord_Cast{el}_R')
    assert body_r, el
    old = body_r.get_editor_property('frames_per_second')
    assert 140.0 < old < 145.0, f'{el} body fps {old} (not timed for windup 1.0)'
    t_key = old / 100.0            # rate = t_key / 1.0
    fps = 100.0 * t_key / WIND
    names = [f'Flipbooks/FB_OrcLord_Cast{el}_R', f'Flipbooks/FB_OrcLord_Cast{el}_L']
    names += [f'FX/Chant/FB_OrcLord_Chant{el}{p}' for p in ('Floor', 'FloorWorld', 'Hand', 'Staff', 'Aura')]
    names += [f'FX/Chant/FB_OrcLord_Lord{el}Aura']
    done = []
    for n in names:
        if not E.does_asset_exist(R + n):
            continue
        f = u.load_asset(R + n)
        f.set_editor_property('frames_per_second', fps)
        assert E.save_loaded_asset(f, False), n
        done.append(f"{n.split('/')[-1]} {f.get_total_duration():.2f}s")
    out.append(f'{el}: t_key {t_key:.4f} body fps {old:.2f} -> {fps:.2f} | ' + ', '.join(done))
u.log_warning('[LordCast15] DONE\n' + '\n'.join(out))
