"""Build R/L sprite sheets + timing json for enemy animations (run with normal Python + Pillow).

Reads ArtSource frame PNGs and Current_Manifest.json, writes Saved/EnemyAnimImport/<Enemy>/.
Rows: 0 = R, 1 = L (single-direction actions such as Death: one row). Columns: frame index. Each cell is the manifest canvas (32x32).
Nothing under ArtSource or Content is modified.
"""
from pathlib import Path
import json
import sys
from PIL import Image

sys.stdout.reconfigure(encoding='utf-8')
P = Path(__file__).resolve().parents[2]
SRC = P / 'ArtSource/Characters/Enemies/Ch1'
SRC_ROOT = P / 'ArtSource/Characters/Enemies'
OUT = P / 'Saved/EnemyAnimImport'

# enemy -> action -> (source folder, file pattern with {d} and {i}, idle direction map, or 'single' = one row, no direction)
ENEMIES = {
    'GoblinWarrior': {
        'Idle': ('Directions', 'GoblinWarrior_Idle_{d}.png', None),
        'Move': ('Move', 'GoblinWarrior_Move_{d}_{i:02}.png', None),
        'Attack': ('Attack', 'GoblinWarrior_Attack_{d}_{i:02}.png', None),
        'Hit': ('Hit', 'GoblinWarrior_Hit_{d}_{i:02}.png', None),
        'Death': ('DeathFall', 'GoblinWarrior_DeathFall_{i:02}.png', 'single'),
    },
    'GoblinArcher': {
        'Idle': ('Directions', 'GoblinArcher_Idle_{d}.png', None),
        'Move': ('Move', 'GoblinArcher_Move_{d}_{i:02}.png', None),
        'Attack': ('Attack', 'GoblinArcher_Attack_{d}_{i:02}.png', None),
        'Hit': ('Hit', 'GoblinArcher_Hit_{d}_{i:02}.png', None),
        'Death': ('DeathFall', 'GoblinArcher_DeathFall_{i:02}.png', 'single'),
    },
    'BlueSlime': {
        'Idle': ('Directions', 'BlueSlime_Idle_{d}.png', {'R': 'E', 'L': 'W'}),
        'Move': ('Move', 'BlueSlime_Move_{d}_{i:02}.png', None),
        'Attack': ('Charge', 'BlueSlime_Charge_{d}_{i:02}.png', None),
        'Hit': ('Hit', 'BlueSlime_Hit_{d}_{i:02}.png', None),
        'Death': ('DeathFall', 'BlueSlime_DeathFall_{i:02}.png', 'single'),
    },
    'Wolf': {
        'Idle': ('Directions', 'Wolf_Idle_{d}.png', None),
        'Move': ('Move', 'Wolf_Move_{d}_{i:02}.png', None),
        'Attack': ('Attack', 'Wolf_Attack_{d}_{i:02}.png', None),
        'Leap': ('Leap', 'Wolf_Leap_{d}_{i:02}.png', None),
        'Hit': ('Hit', 'Wolf_Hit_{d}_{i:02}.png', None),
        'Death': ('DeathFall', 'Wolf_DeathFall_{d}_{i:02}.png', None),
    },
    # boss (2026-11-15, user '늑대 보스 이미지로'): 160x128, feet pivot (80,126); no Hit / Death art yet
    'WolfLeader': {
        'Idle': ('Directions', 'WolfLeader_Idle_{d}.png', {'R': 'E', 'L': 'W'}),
        'Move': ('Move', 'WolfLeader_Move_{d}_{i:02}.png', None),
        'Run': ('Run', 'WolfLeader_Run_{d}_{i:02}.png', None),
        'BiteCombo': ('BiteCombo', 'WolfLeader_BiteCombo_{d}_{i:02}.png', None),
        'ClawCombo': ('ClawCombo', 'WolfLeader_ClawCombo_{d}_{i:02}.png', None),
        'SlashCast': ('SlashCast', 'WolfLeader_SlashCast_{d}_{i:02}.png', None),
        'Leap': ('Leap', 'WolfLeader_Leap_{d}_{i:02}.png', None),
        'LeapP2': ('Leap/Phase2', 'WolfLeader_LeapP2_{d}_{i:02}.png', None),
        'Roar': ('Roar', 'WolfLeader_Roar_{d}_{i:02}.png', None),
        'RushAfterimage': ('RushAfterimage', 'WolfLeader_RushAfterimage_{d}_{i:02}.png', None),   # 11-19 dash body (black afterimage)
    },
}
PIVOT_DEFAULT = {'WolfLeader': [80, 126]}   # manifests without a pivot (Run, Directions)
CHAPTER = {}   # enemy -> chapter folder (default Ch1)

# other chapters, idle + walk only for now (2026-11-15, user '다른 몬스터도 기본 상태로 이미지 일단 씌워줘', '걷기랑')
for _e, _ch, _idle_map, _piv in (('GreenSlime', 'Ch2', {'R': 'E', 'L': 'W'}, [16, 30]), ('OrcWarrior', 'Ch2', None, [24, 62]),
                                 ('OrcArcher', 'Ch2', None, [24, 62]), ('OrcShaman', 'Ch2', None, [24, 62]),
                                 ('OrcLord', 'Ch2', None, [48, 126]), ('GolemKnight', 'Ch3', None, [24, 62]),
                                 ('GolemArcher', 'Ch3', None, [32, 62]), ('GiantGolemKnight', 'Ch3', None, [40, 110]),
                                 ('PurpleSlime', 'Ch3', {'R': 'E', 'L': 'W'}, [16, 30]), ('Arthur', 'Final', None, [40, 94])):
    ENEMIES[_e] = {'Idle': ('Directions', _e + '_Idle_{d}.png', _idle_map), 'Move': ('Move', _e + '_Move_{d}_{i:02}.png', None)}
    CHAPTER[_e] = _ch
    PIVOT_DEFAULT[_e] = _piv
# attack / hit / cast / guard bodies (2026-11-18, user '새로 뽑은 이미지랑 기존 것 애니메이션·이펙트를 공격 설정 시간에 맞춰 적용')
for _e, _acts in (('GreenSlime', {'Attack': 'Charge', 'Hit': 'Hit'}), ('PurpleSlime', {'Attack': 'Charge', 'Hit': 'Hit'}),
                  ('OrcWarrior', {'Attack': 'Attack'}), ('OrcArcher', {'Attack': 'Attack'}),
                  ('GolemKnight', {'Attack': 'Attack'}), ('GolemArcher', {'Attack': 'Attack'}),
                  ('GiantGolemKnight', {'Attack': 'Attack', 'Guard': 'Guard', 'GuardHit': 'GuardHit'})):
    for _a, _folder in _acts.items():
        ENEMIES[_e][_a] = (_folder, _e + '_' + _folder + '_{d}_{i:02}.png', None)
for _el in ('Fire', 'Water', 'Wind', 'Lightning'):   # shaman: one cast per element (smoke colour)
    ENEMIES['OrcShaman']['Cast' + _el] = ('Cast/' + _el, 'OrcShaman_Cast_' + _el + '_{d}_{i:02}.png', None)
for _el in ('Fire', 'Water', 'Wind', 'Lightning', 'Earth', 'Curse', 'Summon'):   # 11-21 lord chant bodies (128x160, pivot 64,158)
    ENEMIES['OrcLord']['Cast' + _el] = ('Cast/' + _el, 'OrcLord_Cast' + _el + '_{d}_{i:02}.png', None)
# Arthur 2026-11-21 art: phase transition (one direction), phase-2 hover body, phase 1 / 2 skill bodies (release frame 12)
ARTHUR_SKILLS = ('BasicSlash', 'BlinkStrike', 'Crescent', 'Flurry', 'ShadowHand', 'SlashGrid', 'SwordRain', 'SwordSpike')
ENEMIES['Arthur']['PhaseTransition'] = ('PhaseTransition/Motion', 'Arthur_PhaseTransition_S_{i:02}.png', 'single')
ENEMIES['Arthur']['P2Hover'] = ('Phase2/Hover', 'Arthur_P2_Hover_{d}_{i:02}.png', None)
for _ph in ('P1', 'P2'):
    for _sk in ARTHUR_SKILLS:
        ENEMIES['Arthur'][_ph + _sk] = (f'Phase{_ph[1]}/Skills/{_sk}', f'Arthur_{_ph}_{_sk}_{{d}}_{{i:02}}.png', None)
# 2026-11-25 boss groggy art (enter once -> loop while stunned); Arthur per phase
for _e in ('WolfLeader', 'OrcLord'):
    for _a in ('GroggyEnter', 'GroggyLoop'):
        ENEMIES[_e][_a] = (_a, f'{_e}_{_a}_{{d}}_{{i:02}}.png', None)
for _ph in ('1', '2'):
    for _a in ('GroggyEnter', 'GroggyLoop'):
        ENEMIES['Arthur'][f'P{_ph}{_a}'] = (f'Phase{_ph}/{_a}', f'Arthur_{_a}_{{d}}_{{i:02}}.png', None)
ENEMIES['DungeonCore'] = {'Idle': ('Idle', 'DungeonCore_Idle_{i:02}.png', 'single')}   # floats, no walk; one direction
CHAPTER['DungeonCore'] = 'Ch3'
PIVOT_DEFAULT['DungeonCore'] = [80, 222]

# playback speed baked into the flipbook (fps x speed). Death: 1.5x -> about 0.67 s (slime 0.76 s)
SPEED = {'Death': 1.5}
SPEED_OVERRIDE = {('Wolf', 'Death'): 1.0}   # wolf DeathFall is already drawn at 700 ms


def frame_list(manifest_dir, count_default):
    path = manifest_dir / 'Current_Manifest.json'
    if not path.exists():
        return [1000] * count_default, [16, 30]
    m = json.loads(path.read_text(encoding='utf-8'))
    pivot = m.get('pivot', [16, 30])
    n = m.get('frames_per_direction', m.get('frames', count_default))
    ms = m.get('frame_ms', 1000)
    if isinstance(ms, list):
        assert len(ms) == n, f'{path}: frame_ms {len(ms)} != {n}'
        return ms, pivot
    return [ms] * n, pivot


report = {}
for enemy, actions in ENEMIES.items():
    out_dir = OUT / enemy
    out_dir.mkdir(parents=True, exist_ok=True)
    report[enemy] = {}
    for action, (folder, pattern, dirmap) in actions.items():
        src_dir = SRC_ROOT / CHAPTER.get(enemy, 'Ch1') / enemy / folder
        if action == 'Idle' and dirmap != 'single':
            ms, pivot = [1000], frame_list(src_dir, 1)[1]
        else:
            ms, pivot = frame_list(src_dir, 1)
        if enemy in PIVOT_DEFAULT and not json.loads((src_dir / 'Current_Manifest.json').read_text(encoding='utf-8')
                                                     if (src_dir / 'Current_Manifest.json').exists() else '{}').get('pivot'):
            pivot = PIVOT_DEFAULT[enemy]
        n = len(ms)
        single = dirmap == 'single'
        rows = [''] if single else ['R', 'L']
        cells = {}
        for row, d in enumerate(rows):
            for i in range(n):
                name = pattern.format(i=i) if single else pattern.format(d=(dirmap or {}).get(d, d), i=i)
                im = Image.open(src_dir / name).convert('RGBA')
                cells[row, i] = im
        w, h = cells[0, 0].size
        assert all(im.size == (w, h) for im in cells.values()), f'{enemy} {action}: size mismatch'
        sheet = Image.new('RGBA', (w * n, h * len(rows)), (0, 0, 0, 0))
        for (row, i), im in cells.items():
            sheet.paste(im, (i * w, row * h))
        sheet_path = out_dir / f'T_{enemy}_{action}.png'
        sheet.save(sheet_path)
        odd = [v for v in ms if v % 10]
        if odd:   # 2026-11-21 Arthur art has e.g. 88 ms: the importer rounds to the 10 ms flipbook grid
            print(f'  note {enemy} {action}: {len(odd)} frame(s) not on 10 ms ({odd[:3]}), rounded at import')
        report[enemy][action] = {'sheet': sheet_path.name, 'cell': [w, h], 'frames': n,
                                 'frame_ms': ms, 'pivot': pivot, 'rows': rows,
                                 'loop': action in ('Idle', 'Move', 'Run'),
                                 'speed': SPEED_OVERRIDE.get((enemy, action), SPEED.get(action, 1.0)),
                                 'chapter': CHAPTER.get(enemy, 'Ch1')}
        print(f'{enemy:14} {action:7} {n:2} frames  {sum(ms):5} ms  x{SPEED_OVERRIDE.get((enemy, action), SPEED.get(action, 1.0))}  -> {sheet_path.name}')

# ---------------------------------------------------------------- attack FX (separate flipbooks, <Enemy>/FX)
# pivot = the body sprite pivot expressed in FX pixels, so an FX placed at the body sprite transform lands exactly
# where the art review composite put it. Per-frame pivots when the FX follows the head (WolfBite).
def mirror(pivots, width):
    return [[width - 1 - x, y] for x, y in pivots]


def body_pivot_from_composite(positions, body_at, body_pivot):
    return [[body_at[0] + body_pivot[0] - x, body_at[1] + body_pivot[1] - y] for x, y in positions]


bite_pos = [(77, 10), (78, 16), (78, 22), (78, 28), (78, 32), (78, 32), (78, 32), (78, 28)]
bite_R = body_pivot_from_composite(bite_pos, (16, 12), (32, 46))
claw_R = body_pivot_from_composite([(52, 29)] * 5, (16, 12), (32, 46))
FX = {
    'GoblinWarrior': {
        'GoblinSlash': ('Effects/GoblinSlash', 'GoblinSlash_{d}_{i:02}.png', [[5, 24]] * 8, [[42, 24]] * 8),
        'GoblinBladeTrail': ('Effects/GoblinBladeTrail', 'GoblinBladeTrail_{d}_{i:02}.png', [[16, 30]] * 8, [[15, 30]] * 8),
    },
    'Wolf': {
        'WolfBite': ('Effects/WolfBite', 'WolfBite_{d}_{i:02}.png', bite_R, mirror(bite_R, 32)),
        'WolfClaw': ('Effects/WolfClaw', 'WolfClaw_{d}_{i:02}.png', claw_R, mirror(claw_R, 64)),
        'WolfLand': ('Effects/WolfLand', 'WolfLand_{i:02}.png', [[32, 16]] * 5, None),
    },
}
for enemy, items in FX.items():
    out_dir = OUT / enemy
    for name, (folder, pattern, piv_r, piv_l) in items.items():
        src_dir = SRC / enemy / folder
        m = json.loads((src_dir / f'{name}_Manifest.json').read_text(encoding='utf-8'))
        ms = m['frame_ms']
        n = len(ms)
        single = piv_l is None
        rows = [''] if single else ['R', 'L']
        cells = {}
        for row, d in enumerate(rows):
            for i in range(n):
                fname = pattern.format(i=i) if single else pattern.format(d='EW'[row], i=i)
                cells[row, i] = Image.open(src_dir / fname).convert('RGBA')
        w, h = cells[0, 0].size
        sheet = Image.new('RGBA', (w * n, h * len(rows)), (0, 0, 0, 0))
        for (row, i), im in cells.items():
            sheet.paste(im, (i * w, row * h))
        sheet.save(out_dir / f'T_{name}.png')
        assert all(v % 10 == 0 for v in ms)
        report[enemy][name] = {'kind': 'fx', 'sheet': f'T_{name}.png', 'cell': [w, h], 'frames': n, 'frame_ms': ms,
                               'rows': rows, 'pivots': [piv_r] if single else [piv_r, piv_l], 'pivot': piv_r[0],
                               'loop': False, 'speed': 1.0}
        print(f'{enemy:14} FX {name:16} {n:2} frames {sum(ms):5} ms  pivots R {piv_r[0]}..')

(OUT / 'EnemyAnimImport.json').write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding='utf-8')
print('written', OUT / 'EnemyAnimImport.json')
