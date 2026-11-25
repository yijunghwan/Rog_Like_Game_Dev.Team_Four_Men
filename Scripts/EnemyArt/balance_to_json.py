"""Normal Python: Docs/Content/Enemies/ENEMY_BALANCE.xlsx (+ linked-variable overrides) -> Saved/EnemyAnimRun/balance_apply.json
Then run Scripts/EnemyArt/apply_enemy_balance.py in UnrealEditor-Cmd (editor closed) to write the values into the BPs.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from xlsx_values import read_xlsx, rows  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'Docs/Content/Enemies/ENEMY_BALANCE.xlsx'
OUT = ROOT / 'Saved/EnemyAnimRun/balance_apply.json'
STAT_COLS = {4: 'MAX_HEALTH', 5: 'ATTACK_POWER', 6: 'MOVE_SPEED', 7: 'ATTACK_SPEED', 8: 'STAGGER_RESISTANCE',
             9: 'MAX_GROGGY', 10: 'GROGGY_RECOVERY_DELAY', 11: 'GROGGY_RECOVERY_PER_SECOND', 12: 'EVASION',
             13: 'PHYSICAL_DEFENSE', 14: 'FIRE_DEFENSE', 15: 'MAGIC_DEFENSE'}
ATK_COLS = {5: 'MinRange', 6: 'MaxRange', 7: 'Cooldown', 8: 'WindupSeconds', 9: 'RecoverySeconds', 10: 'AttackPowerCoef',
            11: 'HalfAngle'}
# variables that must follow an attack range so the attack reaches where the AI chose to use it (2026-11-14)
LINKED = {
    'Ch1/BP_Wolf': {'LeapMaxDistance': ('Leap', 'MaxRange')},
    'Ch1/BP_Boss_Wolf': {'LeapMaxDistance': ('Leap', 'MaxRange'), 'DashDistance': ('Dash', 'MaxRange'),
                         'SlamRadius': ('GroundSlam', 'MaxRange')},
    'Ch2/BP_Ork_Shaman': {'FireballMaxDistance': ('Fire', 'MaxRange')},
    # 2026-11-21 StunWave merged into ShadowHand (no StunWave attack any more): StunRadius is a plain sheet value
    'Final/BP_Boss_Arthur': {'PullRange': ('ShadowHand', 'MaxRange'),
                             'CrescentDistance': ('Crescent', 'MaxRange'), 'FeatherDistance': ('Feathers', 'MaxRange')},   # 11-24 Flurry removed
}

x = read_xlsx(SRC)
data = {'stats': {}, 'attacks': {}, 'vars': {}, 'gates': {}}
for _, v in rows(x['기본스탯']):
    if v[2]:
        data['stats'][v[2]] = {k: float(v[c - 1] or 0) for c, k in STAT_COLS.items()}
for _, v in rows(x['공격']):
    if v[1]:
        a = {k: float(v[c - 1]) for c, k in ATK_COLS.items()}
        a['DamageAttribute'] = v[11]
        data['attacks'].setdefault(v[1], {})[v[2]] = a
        if 'Boss_' in v[1]:
            gt = data['gates'].setdefault(v[1], {'SkillIds': [], 'SkillFirstDelays': [], 'SkillLocks': []})
            if v[13] == '스킬':
                gt['SkillIds'].append(v[2])
                gt['SkillFirstDelays'].append(float(v[14] or 0))
                gt['SkillLocks'].append(float(v[15] or 0))
for sheet in ('세부변수', '보스세부'):
    vcol, valcol = (4, 5) if sheet == '세부변수' else (3, 4)
    for _, v in rows(x[sheet]):
        if v[1] and v[vcol - 1]:
            data['vars'].setdefault(v[1], {})[v[vcol - 1]] = float(v[valcol - 1])
changes = []
for bp, links in LINKED.items():
    for var, (aid, field) in links.items():
        new = data['attacks'][bp][aid][field]
        old = data['vars'].get(bp, {}).get(var)
        if old != new:
            changes.append(f'{bp}.{var}: {old} -> {new} (= {aid}.{field})')
        data['vars'].setdefault(bp, {})[var] = new
# tornado must travel the shaman's Wind range: offset + speed * lifetime >= range
sh = data['vars']['Ch2/BP_Ork_Shaman']
need = (data['attacks']['Ch2/BP_Ork_Shaman']['Wind']['MaxRange'] - sh['TornadoSpawnOffset']) / max(sh['TornadoMoveSpeed'], 1)
if sh['TornadoLifetime'] < need:
    changes.append(f"Ch2/BP_Ork_Shaman.TornadoLifetime: {sh['TornadoLifetime']} -> {round(need, 2)} (Wind range)")
    sh['TornadoLifetime'] = round(need, 2)
# user-made boss patterns: sheets '패턴' (grid) and '탄막' (bullets) -> per-boss arrays (2026-11-15)
import boss_pattern_sheets as PS  # noqa: E402
skill_of = {}  # (bp, name or AttackId) -> AttackId
for _, v in rows(x['공격']):
    if v[1] and v[2]:
        skill_of[(v[1], str(v[2]))] = str(v[2])
        if v[3]:
            skill_of[(v[1], str(v[3]).strip())] = str(v[2])
data['arrays'] = {bp: {} for bp, _ in PS.BOSSES}
warn = []


def resolve(sheet, row, boss, skill):
    bp = PS.BOSS_BP.get(boss)
    if not bp:
        warn.append(f'{sheet} {row}행: 보스 "{boss}" 모름')
        return None, None
    aid = skill_of.get((bp, skill))
    if not aid:
        warn.append(f'{sheet} {row}행: {boss}에 스킬 "{skill}" 없음')
        return None, None
    return bp, aid


if '패턴' in x:
    gs = PS.parse_grid(x['패턴'])
    for bp, bn in PS.BOSSES:
        a = data['arrays'][bp]
        for k, t in (('GridCells', 'str'), ('GridSkills', 'name'), ('GridBeat', 'real'), ('GridWarn', 'real')):
            a[k] = {'t': t, 'v': []}
        data['vars'].setdefault(bp, {})['GridHalf'] = gs['arena'].get(bn, 1200)
    for p in gs['patterns']:
        if not p['skill'] or not p['boss']:
            continue
        bp, aid = resolve('패턴', p['row'], p['boss'], p['skill'])
        if not bp:
            continue
        if p['cells'] == '0' * 81:
            warn.append(f"패턴 {p['row']}행: 칸이 전부 비어 있음")
            continue
        a = data['arrays'][bp]
        a['GridCells']['v'].append(p['cells'])
        a['GridSkills']['v'].append(aid)
        a['GridBeat']['v'].append(max(0.05, p['beat']))
        a['GridWarn']['v'].append(max(0.1, p['warn']))
if '탄막' in x:
    bs = PS.parse_bullet(x['탄막'])
    ids = {}
    for bp, bn in PS.BOSSES:
        a = data['arrays'][bp]
        for k, t in (('BulletPatIds', 'int'), ('BulletPatSkills', 'name'), ('BulletPatTime', 'real'), ('BulletPatCount', 'int'),
                     ('BulletPatStart', 'real'), ('BulletPatSpread', 'real'), ('BulletPatSpeed', 'real'), ('BulletPatAim', 'bool'),
                     ('BulletPatRepeat', 'int'), ('BulletPatGap', 'real'), ('BulletPatRotate', 'real')):
            a[k] = {'t': t, 'v': []}
        data['vars'].setdefault(bp, {})['BulletPatRange'] = bs['range'].get(bn, 2000)
    for b in bs['rows']:
        if not b['skill'] or not b['boss']:
            continue
        bp, aid = resolve('탄막', b['row'], b['boss'], b['skill'])
        if not bp:
            continue
        pid = ids.setdefault((bp, aid, b['no']), len(ids) + 1)  # same number + same skill = one pattern
        a = data['arrays'][bp]
        for k, val in (('BulletPatIds', pid), ('BulletPatSkills', aid), ('BulletPatTime', max(0.0, b['time'])),
                       ('BulletPatCount', max(1, int(round(b['count'])))), ('BulletPatStart', b['start']),
                       ('BulletPatSpread', max(0.0, b['spread'])), ('BulletPatSpeed', max(50.0, b['speed'])),
                       ('BulletPatAim', b['aim']), ('BulletPatRepeat', max(1, int(round(b['repeat'])))),
                       ('BulletPatGap', max(0.02, b['gap'])), ('BulletPatRotate', b['rotate'])):
            a[k]['v'].append(val)
for bp, a in data['arrays'].items():
    used = sorted(set(a.get('GridSkills', {}).get('v', [])) | set(a.get('BulletPatSkills', {}).get('v', [])))
    if used:
        changes.append(f"{bp}: 패턴 {len(a['GridCells']['v'])}개, 탄막 줄 {len(a['BulletPatIds']['v'])}개 → {', '.join(used)}")
changes += ['경고: ' + w for w in warn]
OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
print('\n'.join(changes))
print('stats', len(data['stats']), 'attack BPs', len(data['attacks']), 'var BPs', len(data['vars']), '->', OUT)
