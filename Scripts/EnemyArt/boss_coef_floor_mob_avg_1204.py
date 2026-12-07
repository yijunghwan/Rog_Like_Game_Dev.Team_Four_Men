"""Unreal Editor Python (headless), 2026-12-04 user '보스들이 자기 층 몬스터들 수준으로 데미지가 올라와야지' + answer
'층 몹 평균에 맞춤' (offered: wolf x1.15, ork lord x2.1, core x4.8, Arthur separately - no floor-4 mobs).
Floor mob average AttackPowerCoef: F1 (0.1, 0.1, 0.1, 0.15, 0.125) = 0.115 vs wolf 0.1; F2 (0.2, 0.2, 0.15, 0.2, 0.3, 0.2)
= 0.208 vs ork lord 0.1; F3 (0.3, 0.2, 0.25, 0.4) = 0.2875 vs core 0.06.
Every Attacks AttackPowerCoef x factor + hit coefficient variables (ork lord CurseDamageCoef, TornadoDamageCoef; core LaserCoef).
Status tick coefficients (BleedCoef, FireBurnCoef = 0.02, user '틱 데미지는 0.02로 통일') unchanged. Arthur unchanged.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BossCoef]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/BossCoefBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
F = {'Ch1/BP_Boss_Wolf': (1.15, []), 'Ch2/BP_Boss_OrkLord': (2.1, ['CurseDamageCoef', 'TornadoDamageCoef']),
     'Ch3/BP_Boss_DungeonCore': (4.8, ['LaserCoef'])}
done = []
for rel, (k, vars_) in F.items():
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = bb.load(BPS + rel)
    c = u.get_default_object(B.generated_class(bp))
    atk = list(c.get_editor_property('Attacks'))
    for a in atk:
        o = a.get_editor_property('AttackPowerCoef')
        n = round(o * k, 4)
        a.set_editor_property('AttackPowerCoef', n)
        done.append(f'{rel} {a.get_editor_property("AttackId")} {o} -> {n}')
    c.set_editor_property('Attacks', atk)
    for v in vars_:
        o = c.get_editor_property(v)
        c.set_editor_property(v, round(o * k, 4))
        done.append(f'{rel} {v} {o} -> {round(o * k, 4)}')
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors')
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
done.append('backup ' + str(bk))
u.log_warning('[BossCoef] DONE\n' + '\n'.join(done))
