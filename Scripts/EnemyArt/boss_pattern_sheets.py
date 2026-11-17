"""Layout + reader of the ENEMY_BALANCE.xlsx sheets '패턴' (9x9 grid strikes) and '탄막' (bullet volleys) (2026-11-15).
Used by build_enemy_balance_xlsx.py (write / keep what the user already made) and balance_to_json.py (read).

'패턴': L1:M5 = boss / arena half size table. Row 6 = header. Blocks from row 7, every 10 rows: column A '#n' on the first
grid row, grid B..J x 9 rows (blank / 0 = nothing, 1..9 = beat), on the first grid row L 이름, M 보스, N 스킬, O 박자 간격,
P 전조, Q 메모.
'탄막': row 1 header, rows from 2: A 번호, B 이름, C 보스, D 스킬, E 시작 시간, F 발 수, G 시작 각도, H 퍼짐, I 속도,
J 조준(O/X), K 반복 횟수, L 반복 간격, M 반복마다 회전, N 메모. P1:Q5 = boss / bullet max distance table.
"""
BOSSES = [('Ch1/BP_Boss_Wolf', '늑대인간'), ('Ch2/BP_Boss_OrkLord', '오크 로드'), ('Ch3/BP_Boss_DungeonCore', '던전 코어'),
          ('Final/BP_Boss_Arthur', '아서')]
BOSS_BP = {n: bp for bp, n in BOSSES}
GRID_FIRST, GRID_STEP = 7, 10
GRID_HEAD = 6
GRID_FIELDS = {12: 'name', 13: 'boss', 14: 'skill', 15: 'beat', 16: 'warn', 17: 'memo'}
BUL_COLS = ['번호', '이름', '보스', '스킬', '시작 시간(초)', '발 수', '시작 각도(°)', '퍼짐(°)', '속도', '조준 (O/X)',
            '반복 횟수', '반복 간격(초)', '반복마다 회전(°)', '메모']
BUL_KEYS = ['no', 'name', 'boss', 'skill', 'time', 'count', 'start', 'spread', 'speed', 'aim', 'repeat', 'gap', 'rotate', 'memo']


def _num(v, d=0.0):
    if v is None or v == '':
        return d
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def _txt(v):
    if v is None:
        return ''
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def parse_grid(cells):
    arena = {}
    for r in range(2, 6):
        n = _txt(cells.get((r, 12)))
        if n:
            arena[n] = _num(cells.get((r, 13)), 1200)
    pats = []
    last = max((r for r, _ in cells), default=0)
    for h in range(GRID_FIRST, last + 1):
        a = _txt(cells.get((h, 1)))
        if not a.startswith('#'):
            continue
        digits = ''
        for r in range(h, h + 9):
            for c in range(2, 11):
                d = int(min(9, max(0, round(_num(cells.get((r, c)))))))
                digits += str(d)
        p = {k: _txt(cells.get((h, c))) for c, k in GRID_FIELDS.items()}
        p['beat'] = _num(cells.get((h, 15)), 0.5)
        p['warn'] = _num(cells.get((h, 16)), 1.0)
        p['cells'] = digits
        p['row'] = h
        pats.append(p)
    return {'arena': arena, 'patterns': pats}


def parse_bullet(cells):
    rng = {}
    for r in range(2, 6):
        n = _txt(cells.get((r, 16)))
        if n:
            rng[n] = _num(cells.get((r, 17)), 2000)
    out = []
    last = max((r for r, _ in cells), default=0)
    for r in range(2, last + 1):
        v = {k: cells.get((r, c)) for c, k in enumerate(BUL_KEYS, 1)}
        if v['no'] in (None, '') and not _txt(v['name']):
            continue
        row = {'row': r, 'no': int(_num(v['no'])), 'name': _txt(v['name']), 'boss': _txt(v['boss']), 'skill': _txt(v['skill']),
               'memo': _txt(v['memo']), 'aim': _txt(v['aim']).upper() in ('O', 'Y', 'TRUE', '1', 'ㅇ')}
        for k, d in (('time', 0), ('count', 8), ('start', 0), ('spread', 360), ('speed', 700), ('repeat', 1), ('gap', 0.2),
                     ('rotate', 0)):
            row[k] = _num(v[k], d)
        out.append(row)
    return {'range': rng, 'rows': out}
