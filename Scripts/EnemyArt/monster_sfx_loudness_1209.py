"""2026-12-09 user "몬스터들 사운드도 다른 사운드랑 밸런스 맞춰줘", then "다른 효과음이랑 비슷하게 밸런스 다시 잡아주고": target now -24.2 = other effects as actually played (x cue / relic table volume, sfx_cue_volume_probe_1209.py), plan.json regenerated. Measured (sfx_loudness_export_1209.py + gated RMS of 100 ms
blocks, -10 dB relative gate): non-enemy SFX (player, Excalibur/Merlin, relics, shared) median -21.7 dBFS; enemy SFX median
-19.2 (voice clips -17.0, skills -21.3), spread -31..-10. Each enemy SoundWave Volume = 10^(gain/20), gain = -21.7 - loudness,
capped so the peak stays <= -1 dBFS, range -12..+8 dB (Saved/SfxLoud/plan.json). SC_Monster stays 1.0, other sounds untouched."""
import json, shutil, time
from pathlib import Path
import unreal as u
P = Path(u.Paths.project_dir()).resolve()
plan = json.loads((P / 'Saved/SfxLoud/plan.json').read_text(encoding='utf-8'))
bk = P / ('Saved/MonsterSfxLoudBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
n = 0
for pkg, v in plan.items():
    f = P / ('Content' + pkg[len('/Game'):] + '.uasset')
    shutil.copy2(f, bk / f.name)
    sw = u.load_asset(pkg)
    sw.set_editor_property('volume', float(v))
    assert u.EditorAssetLibrary.save_loaded_asset(sw, False), pkg
    n += 1
u.log_warning(f'[MonsterSfxLoud] DONE {n} SoundWaves backup {bk}')
