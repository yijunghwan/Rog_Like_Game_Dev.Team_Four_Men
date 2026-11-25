"""Unreal Editor Python (editor closed): write Saved/EnemyAnimRun/balance_apply.json (made by balance_to_json.py from
ENEMY_BALANCE.xlsx) into the enemy BPs: StatsComponent BaseStats, Attacks fields, tunable variables.
Bosses' Attacks are re-sorted by cooldown (FindUsableAttack picks the first usable entry). Backup first.
"""
import json
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
data = json.loads((P / 'Saved/EnemyAnimRun/balance_apply.json').read_text(encoding='utf-8'))
bk = P / ('Saved/BalanceBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
L = lambda s: u.log('[Balance] ' + s)
STAT = {'MAX_HEALTH': u.ARStatType.MAX_HEALTH, 'ATTACK_POWER': u.ARStatType.ATTACK_POWER, 'MOVE_SPEED': u.ARStatType.MOVE_SPEED,
        'ATTACK_SPEED': u.ARStatType.ATTACK_SPEED, 'STAGGER_RESISTANCE': u.ARStatType.STAGGER_RESISTANCE,
        'MAX_GROGGY': u.ARStatType.MAX_GROGGY, 'GROGGY_RECOVERY_DELAY': u.ARStatType.GROGGY_RECOVERY_DELAY,
        'GROGGY_RECOVERY_PER_SECOND': u.ARStatType.GROGGY_RECOVERY_PER_SECOND, 'EVASION': u.ARStatType.EVASION,
        'PHYSICAL_DEFENSE': u.ARStatType.PHYSICAL_DEFENSE, 'FIRE_DEFENSE': u.ARStatType.FIRE_DEFENSE,
        'MAGIC_DEFENSE': u.ARStatType.MAGIC_DEFENSE}
SKIP_ZERO = {'ATTACK_POWER', 'STAGGER_RESISTANCE', 'MAX_GROGGY', 'GROGGY_RECOVERY_DELAY', 'GROGGY_RECOVERY_PER_SECOND', 'EVASION',
             'PHYSICAL_DEFENSE', 'FIRE_DEFENSE', 'MAGIC_DEFENSE'}
ATTR = {'Physical': u.ARDamageAttribute.PHYSICAL, 'Magic': u.ARDamageAttribute.MAGIC}
bps = sorted(set(data['stats']) | set(data['attacks']) | set(data['vars']) | set(data.get('gates', {}))
             | set(data.get('arrays', {})))
problems = []
for rel in bps:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = u.load_asset(R + rel + '.' + rel.split('/')[-1])
    cdo = u.get_default_object(B.generated_class(bp))
    if rel in data['stats']:
        sc = cdo.get_editor_property('stats_component')
        base = dict(sc.get_editor_property('BaseStats'))
        for k, v in data['stats'][rel].items():
            if k in SKIP_ZERO and v == 0 and STAT[k] not in base:
                continue
            base[STAT[k]] = float(v)
        sc.set_editor_property('BaseStats', base)
    if rel in data['attacks']:
        attacks = list(cdo.get_editor_property('Attacks'))
        rows = data['attacks'][rel]
        for a in attacks:
            aid = str(a.get_editor_property('AttackId'))
            if aid not in rows:
                problems.append(f'{rel}: {aid} not in sheet')
                continue
            for f, v in rows[aid].items():
                a.set_editor_property(f, ATTR[v] if f == 'DamageAttribute' else float(v))
        if 'Boss' in rel:
            attacks.sort(key=lambda a: -float(a.get_editor_property('Cooldown')))
        cdo.set_editor_property('Attacks', attacks)
    for var, arr in data.get('gates', {}).get(rel, {}).items():
        cdo.set_editor_property(var, [u.Name(x) for x in arr] if var == 'SkillIds' else [float(x) for x in arr])
    for var, spec in data.get('arrays', {}).get(rel, {}).items():  # user patterns (sheets 패턴 / 탄막)
        conv = {'name': u.Name, 'str': str, 'real': float, 'int': lambda x: int(round(x)), 'bool': bool}[spec['t']]
        try:
            cdo.set_editor_property(var, [conv(x) for x in spec['v']])
        except Exception as e:
            problems.append(f'{rel}.{var}: {e}')
    for var, v in data['vars'].get(rel, {}).items():
        try:
            cur = cdo.get_editor_property(var)
        except Exception as e:
            problems.append(f'{rel}.{var}: {e}')
            continue
        cdo.set_editor_property(var, int(round(v)) if isinstance(cur, int) and not isinstance(cur, bool) else float(v))
    B.compile_blueprint(bp)
    if not u.EditorAssetLibrary.save_loaded_asset(bp, False):
        problems.append(f'{rel}: save failed')
    L(f'{rel} applied')
L('problems: ' + str(problems))
L('backup ' + str(bk))
