"""Unreal Editor Python (editor closed): delete the projectile Blueprints of removed boss skills (2026-11-21, user '아서 유도 구슬이랑
코어의 + 분열 구슬 제거하자') - only when nothing references them any more (after clean_boss_graphs.py). Backup first."""
import shutil
import time
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
bk = P / ('Saved/RetiredProjectileBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
res = []
for rel in ('Final/BP_ArthurEnergyBall', 'Ch3/BP_CoreSplitOrb'):
    path = R + rel
    if not A.does_asset_exist(path):
        res.append(f'{rel}: already gone')
        continue
    refs = [str(r) for r in A.find_package_referencers_for_asset(path, True) if rel.split('/')[-1] not in str(r)]
    if refs:
        res.append(f'{rel}: kept, referenced by {refs}')
        continue
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    res.append(f'{rel}: deleted={A.delete_asset(path)}')
u.log_warning('[RetiredProj] ' + ' | '.join(res) + f' backup {bk}')
