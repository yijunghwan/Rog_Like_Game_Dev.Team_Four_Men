"""2026-12-09 user '몬스터 사운드 효과음 연결된 곳에 같이 연결해줘'. The options 'effects' volume (ARMenuOptions, friend code)
overrides only the default sound class SC_Master (bApplyToChildren false), so monster sounds in SC_Monster (child of SC_Master)
ignored the slider. Every SoundWave whose class is SC_Monster -> SC_Master, same as the other effects (they use the default
class). Per-wave volumes (12-09 balance) kept; SC_Monster asset kept, unused. No C++ change."""
import shutil, time
from pathlib import Path
import unreal as u
P = Path(u.Paths.project_dir()).resolve()
mon = u.load_asset('/Game/Game/Audio/Enemies/SC_Monster')
master = u.load_asset('/Game/Game/Audio/SC_Master')
bk = P / ('Saved/MonsterSfxClassBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
ar = u.AssetRegistryHelpers.get_asset_registry()
n = 0
for ad in ar.get_assets_by_path('/Game/Game', recursive=True):
    if str(ad.asset_class_path.asset_name) not in ('SoundWave', 'SoundCue'):
        continue
    s = ad.get_asset()
    if s.get_editor_property('sound_class_object') != mon:
        continue
    pkg = str(ad.package_name)
    f = P / ('Content' + pkg[len('/Game'):] + '.uasset')
    shutil.copy2(f, bk / f.name)
    s.set_editor_property('sound_class_object', master)
    assert u.EditorAssetLibrary.save_loaded_asset(s, False), pkg
    n += 1
u.log_warning(f'[MonsterSfxClass] DONE {n} sounds SC_Monster -> SC_Master backup {bk}')
