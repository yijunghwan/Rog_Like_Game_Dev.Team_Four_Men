"""Plain Python: body animation sheets (Saved/EnemyAnimImport, built from ArtSource) whose ArtSource frames are newer than the
imported texture T_<Enemy>_<Action>.uasset. Uses the builder's ENEMIES / CHAPTER table (parsed without running Pillow code)."""
import ast
import json
import time
from pathlib import Path

P = Path(__file__).resolve().parents[2]
src = (P / 'Scripts/EnemyArt/build_enemy_anim_sheets.py').read_text(encoding='utf-8')
head = src[:src.index('def frame_list')]
ns = {'Path': Path, 'P': P, '__file__': str(P / 'Scripts/EnemyArt/build_enemy_anim_sheets.py')}
head = '\n'.join(x for x in head.splitlines() if not x.startswith(('from PIL', 'import PIL')))
exec(head, ns)
m = json.loads((P / 'Saved/EnemyArtAudit/tex_sources.json').read_text(encoding='utf-8'))
by_name = {k.split('/')[-1]: k for k in m}
out = []
for enemy, actions in ns['ENEMIES'].items():
    for action, (folder, pattern, dirmap) in actions.items():
        d = ns['SRC_ROOT'] / ns['CHAPTER'].get(enemy, 'Ch1') / enemy / folder
        pk = by_name.get(f'T_{enemy}_{action}')
        if not pk or not d.is_dir():
            out.append(f'?? {enemy} {action} pkg={bool(pk)} dir={d.is_dir()}')
            continue
        ua = P / ('Content' + pk[5:] + '.uasset')
        newest = max((f.stat().st_mtime for f in d.glob('*.png')), default=0)
        mf = d / 'Current_Manifest.json'
        newest = max(newest, mf.stat().st_mtime if mf.exists() else 0)
        if newest > ua.stat().st_mtime + 2:
            out.append(f'NEW {enemy} {action} src {time.strftime("%m-%d %H:%M", time.localtime(newest))} '
                       f'imported {time.strftime("%m-%d %H:%M", time.localtime(ua.stat().st_mtime))}')
print('\n'.join(out) or 'all body anims up to date')
