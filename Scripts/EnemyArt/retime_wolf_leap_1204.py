"""Unreal Editor Python (headless), 2026-12-04 user '늑대 보스 도약이 이동느낌이 이상해졌고', '도약 선딜 0.7로', '애니메이션도 타이밍 맞추고'.
PIE l1204_leap (LEAP_TRACE): both phases use FB_WolfLeader_LeapP2 (3 leaps). Real: takeoff = Leap windup (1.0 after
boss_windup_min1_1204.py), flight 0.45 s, landing -> next takeoff 1.30 s (LeapRepeatGap 0.8 + LeapRepeatWarn 0.48 + frame steps),
attack end ~0.77 s after the last landing. The picture (retime_enemy_anims_1128.py) still jumped at 0.48 -> the wolf showed the
takeoff / flight frames while it was still standing for 0.5 s.
New timing with Leap windup 0.7 (set_wolf_dash_pause_1204.py): takeoff k = 0.7 + 1.75 k, landing k = takeoff k + 0.45.
Pieces as in retime_enemy_anims_1128.py leap3 (crouch 0-5 / flight 6-25 / landing+recover 26-43), crouch of leap 2 and 3 = the
0.48 s warn before its takeoff, landing frame LEAD 0.04 s before the real landing. Drawn order from Saved/AnimRetime/*.json.
"""
import json
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
E = u.EditorAssetLibrary
ART = P / 'ArtSource/Characters/Enemies'
FBR = '/Game/Game/Art/Characters/Enemies/Ch1/WolfLeader/Flipbooks/'
KEEP = P / 'Saved/AnimRetime'
LEAD, WIND, FLIGHT, GAP, WARN = 0.04, 0.7, 0.45, 1.30, 0.48
take = [WIND + k * (FLIGHT + GAP) for k in range(3)]
land = [t + FLIGHT for t in take]
pieces = []
for k in range(3):
    s = 0.0 if k == 0 else take[k] - WARN
    pieces += [(0, 5, s, take[k]), (6, 25, take[k], land[k] - LEAD)]
    pieces.append((26, 43, land[k] - LEAD, take[k + 1] - WARN if k < 2 else land[k] - LEAD + 0.9))
j = json.loads((ART / 'Ch1/WolfLeader/Leap/Phase2/Current_Manifest.json').read_text(encoding='utf-8'))
ms = j['frame_ms'] if isinstance(j['frame_ms'], list) else [j['frame_ms']] * int(j['frames_per_direction'])
out = [f'take {[round(x, 3) for x in take]} land {[round(x, 3) for x in land]}']
for d in 'RL':
    name = f'FB_WolfLeader_LeapP2_{d}'
    fb = u.load_asset(FBR + name)
    assert fb, name
    paths = json.loads((KEEP / f'{name}.json').read_text(encoding='utf-8'))
    assert len(paths) == len(ms), f'{name}: {len(paths)} vs {len(ms)}'
    sprites = [u.load_asset(p) for p in paths]
    keys = []
    for a, b, t0, t1 in pieces:
        tot = sum(ms[a:b + 1])
        acc = 0
        for i in range(a, b + 1):
            s0 = round((t0 + (t1 - t0) * acc / tot) * 100)
            acc += ms[i]
            s1 = round((t0 + (t1 - t0) * acc / tot) * 100)
            if s1 <= s0:
                continue
            k = u.PaperFlipbookKeyFrame()
            k.set_editor_property('sprite', sprites[i])
            k.set_editor_property('frame_run', s1 - s0)
            keys.append(k)
    fb.set_editor_property('key_frames', keys)
    fb.set_editor_property('frames_per_second', 100.0)
    assert E.save_loaded_asset(fb, False)
    # frame start times of the key pictures (crouch 0, flight 6, landing 26) for the log
    t, marks = 0, []
    for kf in keys:
        nm = kf.get_editor_property('sprite').get_name()
        if nm.endswith(('_00', '_06', '_26')):
            marks.append(f'{nm[-2:]}@{t / 100:.2f}')
        t += kf.get_editor_property('frame_run')
    out.append(f'{name} {len(keys)} keys {fb.get_total_duration():.2f}s ' + ' '.join(marks))
u.log_warning('[WolfLeapRetime] ' + ' | '.join(out))
