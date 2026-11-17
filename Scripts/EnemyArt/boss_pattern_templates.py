"""Starter templates for the ENEMY_BALANCE.xlsx '패턴' (9x9 grid) and '탄막' (bullet volley) sheets (2026-11-15).
Grid: list of (name, 81-digit string row by row; 0 = nothing, 1 = first beat, 2 = second beat ...). A cell explodes once, at its
digit's beat. Patterns that follow the player in Docs/Plans/BOSS_SQUARE_PATTERNS_KO.md (L18, C7, C19) are replaced by fixed
shapes because a sheet grid cannot move. Random ones (L20, C9, C20) use a fixed seed.
Bullets: rows (pattern no, name, time, count, start deg, spread deg, speed, aim, repeat, gap, rotate per repeat).
"""
import random

N = 9


def ring(x):
    return min(x, N - 1 - x)


def grid(f):
    return ''.join(str(max(0, min(9, int(f(r, c))))) for r in range(N) for c in range(N))


def m(r, c):
    return min(ring(r), ring(c))


def _spiral():
    order, top, left, bot, right = [], 0, 0, N - 1, N - 1
    while top <= bot and left <= right:
        order += [(top, c) for c in range(left, right + 1)]
        order += [(r, right) for r in range(top + 1, bot + 1)]
        if top < bot:
            order += [(bot, c) for c in range(right - 1, left - 1, -1)]
        if left < right:
            order += [(r, left) for r in range(bot - 1, top, -1)]
        top, left, bot, right = top + 1, left + 1, bot - 1, right - 1
    return {p: i for i, p in enumerate(order)}


SPIRAL = _spiral()
_rng = random.Random(20)
_lines = _rng.sample([('r', i) for i in range(N)] + [('c', i) for i in range(N)], 8)
L20A, L20B = _lines[:4], _lines[4:]


def on(lines, r, c):
    return any((k == 'r' and i == r) or (k == 'c' and i == c) for k, i in lines)


_rng2 = random.Random(9)
MINES = {(r, c): _rng2.choice((0, 0, 0, 0, 1, 2, 3)) for r in range(N) for c in range(N)}
S_PATH = ({(1, c) for c in range(1, 8)} | {(r, 7) for r in range(1, 5)} | {(4, c) for c in range(1, 8)}
          | {(r, 1) for r in range(4, 8)} | {(7, c) for c in range(1, 8)})

GRID = [
    ('L1 위아래→가운데', lambda r, c: ring(r) + 1 if ring(r) < 4 else 0),
    ('L2 한쪽 쓸기', lambda r, c: c // 2 + 1 if c < 8 else 0),
    ('L3 모서리 쓸기', lambda r, c: max(r, c) // 2 + 1 if max(r, c) < 8 else 0),
    ('L4 격자 두 박자', lambda r, c: 1 if r % 3 == 0 or c % 3 == 0 else (2 if r % 3 == 1 or c % 3 == 1 else 0)),
    ('L5 십자 안전', lambda r, c: 0 if r == 4 or c == 4 else 1),
    ('L6 반쪽 교대', lambda r, c: 1 if r < 4 else (0 if r == 4 or c == 4 else (2 if c > 4 else 3))),
    ('L7 세로 지그재그', lambda r, c: 1 if c % 2 == 0 else 2),
    ('L8 가로 교대 (가운데 줄 안전)', lambda r, c: 0 if r == 4 else (1 if r % 2 == 0 else 2)),
    ('L9 엇갈린 빗줄기', lambda r, c: 1 if r in (1, 2) else (2 if c in (5, 6) else (3 if r in (6, 7) else 0))),
    ('L10 양쪽 쓸기', lambda r, c: ring(c) + 1 if ring(c) < 4 else 0),
    ('L11 안→바깥 십자', lambda r, c: min(abs(r - 4), abs(c - 4)) + 1 if min(abs(r - 4), abs(c - 4)) < 4 else 0),
    ('L12 틀+십자', lambda r, c: 1 if m(r, c) == 0 else (2 if r == 4 or c == 4 else (3 if r in (2, 6) or c in (2, 6) else 0))),
    ('L13 3분할', lambda r, c: 1 if r < 3 else (2 if r > 5 else 3)),
    ('L14 창살', lambda r, c: 1 if c % 2 == 0 else (2 if r % 2 == 1 else 0)),
    ('L15 ㄱ자 회전', lambda r, c: 1 if r < 2 or c > 6 else (2 if r > 6 or c < 2 else (3 if 3 <= r <= 5 and 3 <= c <= 5 else 0))),
    ('L16 좁은 통로', lambda r, c: 1 if c in (0, 1, 4, 7, 8) else (2 if c in (2, 6) else 0)),
    ('L17 파도', lambda r, c: r + 1),
    ('L18 대각 계단', lambda r, c: min(9, (r + c) // 2 + 1)),
    ('L19 쓸고 돌아오기', lambda r, c: c // 2 + 1 if c < 6 else (8 - r) // 3 + 4),
    ('L20 비대칭 격자', lambda r, c: 1 if on(L20A, r, c) else (2 if on(L20B, r, c) else 0)),
    ('C1 체크무늬', lambda r, c: 1 if (r + c) % 2 == 0 else 2),
    ('C2 사분면 교대', lambda r, c: 0 if r == 4 or c == 4 else (1 if (r < 4) == (c < 4) else 2)),
    ('C3 바깥→안 고리', lambda r, c: m(r, c) + 1 if m(r, c) < 4 else 0),
    ('C4 안→바깥 고리', lambda r, c: 4 - m(r, c) + 1 if m(r, c) > 0 else 0),
    ('C5 소용돌이', lambda r, c: SPIRAL[(r, c)] * 9 // 81 + 1),
    ('C6 X 대각선', lambda r, c: abs(r - 4) + 1 if r == c or r + c == 8 else 0),
    ('C7 3×3 덩어리 교대', lambda r, c: 0 if (r // 3, c // 3) == (1, 1) else ((r // 3 + c // 3) % 2) + 1),
    ('C8 미로 통로', lambda r, c: 0 if (r, c) in S_PATH else 1),
    ('C9 흩뿌림', lambda r, c: {0: 1, 2: 2}.get((r * 2 + c) % 5, 0)),
    ('C10 도넛 교대', lambda r, c: 1 if m(r, c) == 0 or m(r, c) >= 3 else 2),
    ('C11 칸 쓸기 (위→아래)', lambda r, c: r // 2 + 1 if r < 8 else 0),
    ('C12 큰 체크', lambda r, c: ((r // 3 + c // 3) % 2) + 1),
    ('C13 바람개비', lambda r, c: (max(abs(r - 4), abs(c - 4)) + 1) if (r == 4 and c >= 4) or (c == 4 and r <= 4)
     or (r == c and r >= 4) or (r + c == 8 and r >= 4) else 0),
    ('C14 외곽 순회', lambda r, c: (1 if r == 0 else 2 if c == 8 else 3 if r == 8 else 4) if m(r, c) == 0 else 0),
    ('C15 중앙 폭발', lambda r, c: 1 if m(r, c) >= 3 else (2 if r == 4 or c == 4 else (3 if m(r, c) == 0 and ring(r) == ring(c) else 0))),
    ('C16 X+테두리', lambda r, c: 1 if r == c or r + c == 8 else (2 if m(r, c) == 0 else 0)),
    ('C17 구멍 난 벽', lambda r, c: 0 if r == (c * 4) % 9 else c + 1),
    ('C18 섬 줄이기', lambda r, c: 1 if m(r, c) < 3 else (2 if (r, c) != (4, 4) else 0)),
    ('C19 십자 두 번', lambda r, c: 1 if r == 4 or c == 4 else (2 if r in (2, 6) or c in (2, 6) else 0)),
    ('C20 지뢰밭', lambda r, c: MINES[(r, c)]),
]
GRID = [(n, grid(f)) for n, f in GRID]

# (no, name, time, count, start, spread, speed, aim, repeat, gap, rotate)
BULLET = [
    (1, '원형 한 번', 0.0, 16, 0, 360, 700, False, 1, 0.0, 0),
    (2, '조준 부채꼴 3연발', 0.0, 7, 0, 60, 900, True, 3, 0.35, 0),
    (3, '나선 (6갈래 회전)', 0.0, 6, 0, 360, 650, False, 20, 0.1, 12),
    (4, '꽃잎 (빠른 원 + 느린 원)', 0.0, 12, 0, 360, 900, False, 1, 0.0, 0),
    (4, '꽃잎 (빠른 원 + 느린 원)', 0.0, 12, 15, 360, 500, False, 1, 0.0, 0),
    (5, '엇갈린 원 4번', 0.0, 14, 0, 360, 650, False, 4, 0.5, 12.86),
    (6, '십자 회전', 0.0, 4, 0, 360, 800, False, 16, 0.15, 11.25),
    (7, '샷건 (조준 넓은 부채꼴)', 0.0, 9, 0, 90, 1000, True, 1, 0.0, 0),
    (8, '좌우 쓸기 (조준 기준)', 0.0, 3, -60, 20, 850, True, 12, 0.08, 10),
    (9, '이중 나선 (반대 방향)', 0.0, 3, 0, 360, 650, False, 18, 0.12, 15),
    (9, '이중 나선 (반대 방향)', 0.0, 3, 60, 360, 650, False, 18, 0.12, -15),
    (10, '조준 일직선 연사', 0.0, 1, 0, 0, 1100, True, 8, 0.12, 0),
]
