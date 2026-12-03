"""Unreal Editor Python (editor closed), 2026-11-28 user '애니메이션이 가끔 행동이랑 안 맞는 곳이 많이 보이거든 그거 타이밍 다 맞게
고쳐', '연속 공격할 때 특히'. Measured in PIE (test_boss_soak_pie.py ANIM_AUDIT=1, Saved/BossSoak/anim1): attack body flipbooks whose
key / hit frames did not land on the real hits, or that ended long before / after the action.
Each flipbook (R and L) is rebuilt from its own frames as pieces (first frame, last frame, start s, end s): the frames of a piece
keep their drawn ms ratios and are stretched to span the piece, so frame <first> starts exactly at <start>. Hit frames start LEAD s
before the measured hit (the bite / slam pose is on screen when the damage happens). Repeated pieces reuse the same frames
(3 slams / 3 leaps from art with 2 slams / 1 leap). Frames are 10 ms steps at 100 fps. Game timings are not changed.
The original key sprites are kept in Saved/AnimRetime/<flipbook>.json so re-runs start from the drawn order.
Arthur (Saved/BossSoak/anim2): the basic slash hits after the blink (P1 0.56 s, P2 ~0.47 s) but the drawn slash came at the
windup end -> slash frame moved to the hit. Phase 2 skill bodies end in 0.3-0.6 s and then froze for 1-3.5 s while Arthur stays
locked: TAIL appends two P2Hover wing cycles so the wings keep moving until the next animation takes over.
NOTE: sync_enemy_attack_anims.py sets frames_per_second for these flipbooks - do not re-run it for them afterwards.
"""
import json
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
E = u.EditorAssetLibrary
ART = P / 'ArtSource/Characters/Enemies'
FBR = '/Game/Game/Art/Characters/Enemies/'
KEEP = P / 'Saved/AnimRetime'
KEEP.mkdir(parents=True, exist_ok=True)
LEAD = 0.04

# measured (Saved/BossSoak/anim1, matching the BP values): wolf leader bite hits windup 0.56 + lunge -> 0.70, every 0.35 s
# (ComboHits 3, 5 in the art); slams 0.784 / 1.517 / 2.25 (SlamHits 3, SlamInterval 0.72); leaps land 0.933 + k x 1.735
# (LeapRepeatsP2 3, takeoff at 0.48 = LeapRepeatWarn); roar pulse 0.9, roar ends 1.45; wolf leap takeoff 0.6, landing 0.993, end 1.45.
BITE = [0.70 + 0.35 * k for k in range(5)]
SLAM = [0.784, 1.517, 2.25]
CYC, TAKE, LAND = 1.735, 0.48, 0.933


def bite():
    s = [h - LEAD for h in BITE]
    return [(0, 6, 0, s[0]), (7, 11, s[0], s[1]), (12, 16, s[1], s[2]), (17, 21, s[2], s[3]), (22, 26, s[3], s[4]), (27, 29, s[4], s[4] + 0.5)]


def slam():
    s = [h - LEAD for h in SLAM]
    return [(0, 14, 0, s[0]), (15, 31, s[0], s[1]), (32, 32, s[1], s[1] + 0.08), (16, 31, s[1] + 0.08, s[2]), (32, 47, s[2], s[2] + 1.2)]


def leap3():
    out = []
    for k in range(3):
        o = k * CYC
        out += [(0, 5, o, o + TAKE), (6, 25, o + TAKE, o + LAND - LEAD)]
        out.append((26, 43, o + LAND - LEAD, o + CYC if k < 2 else o + LAND - LEAD + 0.9))
    return out


SPECS = [
    ('Ch1/WolfLeader', 'BiteCombo', 'Ch1/WolfLeader/BiteCombo', bite()),
    ('Ch1/WolfLeader', 'ClawCombo', 'Ch1/WolfLeader/ClawCombo', slam()),
    ('Ch1/WolfLeader', 'LeapP2', 'Ch1/WolfLeader/Leap/Phase2', leap3()),
    ('Ch1/WolfLeader', 'Roar', 'Ch1/WolfLeader/Roar', [(0, 5, 0, 0.9), (6, 23, 0.9, 1.45)]),
    ('Ch1/Wolf', 'Leap', 'Ch1/Wolf/Leap', [(0, 4, 0, 0.6), (5, 13, 0.6, 0.993 - LEAD), (14, 23, 0.993 - LEAD, 1.45)]),
]
# mob gallery (Saved/BossSoak/mobs2): orc warrior 3 hits 1.56 / 1.98 / 2.41 (one drawn slash -> raise 12-21 + slash 22-27 repeated),
# golem archer 10 bolts 1.437 + k x 0.1025 (drawn hits 16, 19 .. 43), golem knights / shaman casts end earlier than the drawing.
ORC = [1.56 - LEAD, 1.98 - LEAD, 2.41 - LEAD]
SPECS += [
    ('Ch2/OrcWarrior', 'Attack', 'Ch2/OrcWarrior/Attack',
     [(0, 21, 0, ORC[0]), (22, 27, ORC[0], ORC[0] + 0.18), (12, 21, ORC[0] + 0.18, ORC[1]), (22, 27, ORC[1], ORC[1] + 0.18),
      (12, 21, ORC[1] + 0.18, ORC[2]), (22, 39, ORC[2], 2.67)]),
    ('Ch3/GolemArcher', 'Attack', 'Ch3/GolemArcher/Attack',
     [(0, 15, 0, 1.417)] + [(16 + 3 * k, 18 + 3 * k, 1.417 + 0.1025 * k, 1.417 + 0.1025 * (k + 1)) for k in range(9)] + [(43, 63, 1.417 + 0.1025 * 9, 4.50)]),
    ('Ch3/GolemKnight', 'Attack', 'Ch3/GolemKnight/Attack', [(0, 21, 0, 1.41), (22, 39, 1.41, 1.99)]),
    ('Ch3/GiantGolemKnight', 'Attack', 'Ch3/GiantGolemKnight/Attack', [(0, 23, 0, 1.18), (24, 43, 1.18, 1.74)]),
    ('Ch2/OrcShaman', 'CastFire', 'Ch2/OrcShaman/Cast/Fire', [(0, 16, 0, 0.68), (17, 35, 0.68, 1.14)]),
    ('Ch2/OrcShaman', 'CastWater', 'Ch2/OrcShaman/Cast/Water', [(0, 16, 0, 0.93), (17, 35, 0.93, 2.20)]),
    ('Ch2/OrcShaman', 'CastWind', 'Ch2/OrcShaman/Cast/Wind', [(0, 16, 0, 0.93), (17, 35, 0.93, 1.60)]),
    ('Ch2/OrcShaman', 'CastLightning', 'Ch2/OrcShaman/Cast/Lightning', [(0, 16, 0, 0.83), (17, 35, 0.83, 1.40)]),
]
# Arthur: drawn ms x the current playback factor (P1 0.62 s / 0.935 s, P2 0.356 s / 0.935 s), slash frame 6 at the hit
A1, A2 = 0.62 / 0.935, 0.356 / 0.935
SK = Path('Final/Arthur/Phase{}/Skills/{}')
ARTHUR_SLASH = {'1': (0.56, A1), '2': (0.47, A2)}
for ph, (hit, f) in ARTHUR_SLASH.items():
    SPECS.append(('Final/Arthur', f'P{ph}BasicSlash', str(SK).format(ph, 'BasicSlash'), ('slash', hit, f)))
P2_TAIL = ['BasicSlash', 'BlinkStrike', 'Crescent', 'ShadowHand', 'SlashGrid', 'SwordRain', 'SwordSpike']
TAIL = {f'P2{s}': 'FB_Arthur_P2Hover' for s in P2_TAIL}
for s in P2_TAIL:
    if s != 'BasicSlash':
        SPECS.append(('Final/Arthur', f'P2{s}', str(SK).format('2', s), ('keep', None, A2)))


def manifest_ms(folder):
    j = json.loads((ART / folder / 'Current_Manifest.json').read_text(encoding='utf-8'))
    ms = j['frame_ms']
    return ms if isinstance(ms, list) else [ms] * int(j['frames_per_direction'])


out = []
for art_dir, action, mf, pieces in SPECS:
    ms = manifest_ms(mf)
    if isinstance(pieces, tuple):   # Arthur: ('slash', hit, factor) / ('keep', None, factor)
        kind, hit, f = pieces
        n = len(ms)
        if kind == 'slash':
            pieces = [(0, 5, 0, hit - LEAD), (6, n - 1, hit - LEAD, hit - LEAD + sum(ms[6:]) / 1000 * f)]
        else:
            pieces = [(0, n - 1, 0, sum(ms) / 1000 * f)]
    for d in 'RL':
        name = f'FB_{art_dir.split("/")[-1]}_{action}_{d}'
        fb = u.load_asset(f'{FBR}{art_dir}/Flipbooks/{name}')
        assert fb, name
        keep = KEEP / f'{name}.json'
        if keep.exists():
            paths = json.loads(keep.read_text(encoding='utf-8'))
        else:
            paths = [k.get_editor_property('sprite').get_path_name() for k in fb.get_editor_property('key_frames')]
            keep.write_text(json.dumps(paths, indent=0), encoding='utf-8')
        assert len(paths) == len(ms), f'{name}: {len(paths)} sprites vs {len(ms)} ms'
        sprites = [u.load_asset(p) for p in paths]
        keys, cut = [], []
        for a, b, t0, t1 in pieces:
            tot = sum(ms[a:b + 1])
            acc = 0
            for i in range(a, b + 1):
                s0 = round((t0 + (t1 - t0) * acc / tot) * 100)
                acc += ms[i]
                s1 = round((t0 + (t1 - t0) * acc / tot) * 100)
                cut.append((i, s0, s1))
        for i, s0, s1 in cut:
            if s1 <= s0:   # too short for the 10 ms grid: merged into the previous frame
                continue
            k = u.PaperFlipbookKeyFrame()
            k.set_editor_property('sprite', sprites[i])
            k.set_editor_property('frame_run', s1 - s0)
            keys.append(k)
        tail = TAIL.get(action)
        if tail:   # two wing cycles of the hover loop after the skill body
            hv = u.load_asset(f'{FBR}{art_dir}/Flipbooks/{tail}_{d}')
            assert hv, tail
            hfps = hv.get_editor_property('frames_per_second')
            for _ in range(2):
                for hk in hv.get_editor_property('key_frames'):
                    k = u.PaperFlipbookKeyFrame()
                    k.set_editor_property('sprite', hk.get_editor_property('sprite'))
                    k.set_editor_property('frame_run', max(1, round(hk.get_editor_property('frame_run') / hfps * 100)))
                    keys.append(k)
        fb.set_editor_property('key_frames', keys)
        fb.set_editor_property('frames_per_second', 100.0)
        assert E.save_loaded_asset(fb, False)
    out.append(f'{name[:-2]} {len(keys)} keys {fb.get_total_duration():.2f}s')
u.log_warning('[Retime1128] ' + ' | '.join(out))
