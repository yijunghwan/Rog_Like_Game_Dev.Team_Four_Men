"""Plain Python: flags enemy textures whose source PNG is newer than the .uasset (see find_stale_enemy_art.py)."""
import json
from collections import Counter
from pathlib import Path

P = Path(__file__).resolve().parents[2]
m = json.loads((P / 'Saved/EnemyArtAudit/tex_sources.json').read_text(encoding='utf-8'))
stale, missing = {}, []
for pkg, src in m.items():
    ua = P / ('Content' + pkg[len('/Game'):] + '.uasset')
    s = Path(src) if src else None
    if not s or not s.is_file():
        missing.append(pkg)
        continue
    if s.stat().st_mtime > ua.stat().st_mtime + 2:
        stale[pkg] = src
(P / 'Saved/EnemyArtAudit/stale.json').write_text(json.dumps({'stale': stale, 'missing': missing}, ensure_ascii=False, indent=1), encoding='utf-8')
print('stale', len(stale), 'missing', len(missing))
for k, v in Counter(str(Path(s).parent) for s in stale.values()).most_common():
    print(f'{v:4} {k}')
