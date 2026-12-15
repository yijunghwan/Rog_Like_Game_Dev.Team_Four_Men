"""2026-12-15 read-only: dump boss base stats, Attacks rows and damage-like CDO variables to Saved/BossStatsDump_1215.json."""
import json, re
from pathlib import Path
import unreal as u
B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
ROOT = 'Content/Game/Objects/Characters/Enemies/Blueprints/'
BOSSES = ['Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur',
          'Final/BP_ArthurRainSword', 'Ch3/BP_CoreLaser', 'Ch2/BP_OrkTotem']
out = {}
for rel in BOSSES:
    f = P / (ROOT + rel + '.uasset')
    if not f.exists():
        continue
    name = rel.split('/')[-1]
    bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/' + rel + '.' + name)
    cdo = u.get_default_object(B.generated_class(bp))
    d = {}
    try:
        sc = cdo.get_editor_property('stats_component')
        d['stats'] = {str(k).split('.')[-1].split(':')[0]: float(v) for k, v in dict(sc.get_editor_property('BaseStats')).items()}
    except Exception as e:
        d['stats_err'] = str(e)[:100]
    try:
        rows = []
        for a in cdo.get_editor_property('Attacks'):
            r = {}
            for k in ('AttackId', 'AttackPowerCoef', 'Cooldown', 'WindupSeconds', 'RecoverySeconds', 'MinRange', 'MaxRange', 'Range'):
                try:
                    v = a.get_editor_property(k); r[k] = str(v) if not isinstance(v, (int, float)) else v
                except Exception:
                    pass
            rows.append(r)
        d['attacks'] = rows
    except Exception as e:
        d['attacks_err'] = str(e)[:100]
    raw = f.read_bytes()
    names = sorted(set(m.decode() for m in re.findall(rb'[A-Za-z][A-Za-z0-9_]{2,40}', raw)
                       if re.search(rb'Coef|Damage|Dmg|Burn|Bleed|Percent|Count|Hits', m)))
    vars_ = {}
    for n in names:
        try:
            v = cdo.get_editor_property(n)
        except Exception:
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        vars_[n] = v
    d['vars'] = vars_
    out[rel] = d
(P / 'Saved/BossStatsDump_1215.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
u.log_warning('[BossDump] DONE ' + str(len(out)))
