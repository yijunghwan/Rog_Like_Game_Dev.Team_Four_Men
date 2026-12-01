"""Plain Python, 2026-11-28 animation audit (test_boss_soak_pie.py ANIM_AUDIT=1 -> report.json 'anim').
Key frame per attack body flipbook = sync_enemy_attack_anims.py SYNC table (+ Arthur P2 release frames from the manifests).
 * release: first owned spawn of a release-type actor (projectile / hitbox / blast / sword / beam / ...) after the body anim starts;
   key time = flipbook length x (manifest ms before the key / all ms) / play rate. |release - key| > 0.08 s -> mismatch.
 * telegraph: bosses - a telegraph / warning picture spawned before the release?
 * cut: a one-shot anim replaced before its end (not by Hit / Death); hold: a one-shot anim frozen on its last frame > 0.3 s.
Usage: python analyze_anim_audit.py <stamp>
"""
import ast
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

P = Path(__file__).resolve().parents[2]
ART = P / 'ArtSource/Characters/Enemies'
stamp = sys.argv[1] if len(sys.argv) > 1 else 'anim1'
R = json.loads((P / f'Saved/BossSoak/{stamp}/report.json').read_text(encoding='utf-8'))
A = R['anim']

# ---- key frames: parse the SYNC literal + Arthur / lord additions from sync_enemy_attack_anims.py
src = (P / 'Scripts/EnemyArt/sync_enemy_attack_anims.py').read_text(encoding='utf-8')
sync = ast.literal_eval(src[src.index('SYNC = [') + 7: src.index(']\n# Arthur') + 1])
ARTHUR = ast.literal_eval(src[src.index('ARTHUR_ART = ') + 13: src.index("}   # 11-24 beam") + 1])


def ms_of(folder):
    j = json.loads((ART / folder / 'Current_Manifest.json').read_text(encoding='utf-8'))
    ms = j['frame_ms']
    ms = ms if isinstance(ms, list) else [ms] * int(j.get('frames_per_direction', j.get('frames', 1)))
    return ms, j


KEY = {}   # flipbook name stem (without _R/_L) -> (key fraction, key index, frames)
for bp, aid, art_dir, action, mf, key in sync:
    ms, _ = ms_of(mf)
    KEY[f'FB_{art_dir.split("/")[-1]}_{action}'] = (sum(ms[:key]) / sum(ms), key, len(ms))
for ph in ('1', '2'):
    for aid, sk in ARTHUR.items():
        ms, j = ms_of(f'Final/Arthur/Phase{ph}/Skills/{sk}')
        k = int(j.get('release_frame', 12))
        KEY[f'FB_Arthur_P{ph}{sk}'] = (sum(ms[:k]) / sum(ms), k, len(ms))
for el in ('Fire', 'Water', 'Wind', 'Lightning', 'Earth', 'Curse', 'Summon'):
    ms, _ = ms_of(f'Ch2/OrcLord/Cast/{el}')
    KEY[f'FB_OrcLord_Cast{el}'] = (sum(ms[:20]) / sum(ms), 20, len(ms))

REL = ('Projectile', 'Hitbox', 'Blast', 'Sword', 'Beam', 'Tornado', 'Lob', 'Wave', 'Bullet', 'Spike', 'Slash', 'Zone', 'Orb', 'Fire')
TELE = ('Telegraph',)
BOSS = ('Boss', )


def stem(fb):
    for s in ('_R', '_L'):
        if fb.endswith(s):
            return fb[:-2]
    return fb


rel = defaultdict(list)       # (cls, aid, fb stem) -> [(release - key, key_t, release_t, len, rate)]
tele = defaultdict(lambda: [0, 0])
nospawn = defaultdict(int)
for s in A['seg']:
    k = KEY.get(stem(s['fb']))
    sp = [x for x in s['sp'] if any(r in x[1] for r in REL) and 'Telegraph' not in x[1]]
    if 'Boss' in s['cls'] and k:
        t = tele[(s['cls'], s['aid'])]
        t[0] += 1
        first_rel = sp[0][0] if sp else 9e9
        if any((x[1].find('Telegraph') >= 0 or 'Warn' in x[2] or 'Tele' in x[2] or 'Charge' in x[2]) and x[0] <= first_rel + 0.02
               for x in s['sp']):
            t[1] += 1
    if not k:
        continue
    if not sp:
        nospawn[(s['cls'], s['aid'], stem(s['fb']))] += 1
        continue
    key_t = s['len'] * k[0] / max(s['rate'], 0.01)
    rows = A.get('fbinfo', {}).get(s['fb'])
    if rows:
        hit = [r_[1] for r_ in rows if r_[0].endswith(f'_{k[1]:02}')]
        if hit:
            key_t = hit[0] / max(s['rate'], 0.01)
    rel[(s['cls'], s['aid'], stem(s['fb']))].append((sp[0][0] - key_t, key_t, sp[0][0], s['len'], s['rate'], sp[0][1]))

print(f"== {stamp}: frames {A['n_frames']} segments {len(A['seg'])}\n")
print('== 발동 순간 vs 그림 타격 프레임 (차이 = 실제 발동 - 그림 키, +면 그림이 먼저 / -면 발동이 먼저)')
for k, v in sorted(rel.items()):
    d = [x[0] for x in v]
    md = st.median(d)
    flag = '!!' if abs(md) > 0.08 else 'ok'
    print(f'{flag} {k[0]:24} {k[1]:12} {k[2]:34} n{len(v):3} diff med {md:+.2f}s (min {min(d):+.2f} max {max(d):+.2f})'
          f' key {st.median(x[1] for x in v):.2f}s rel {st.median(x[2] for x in v):.2f}s len {v[0][3]:.2f} rate {v[0][4]} first {v[0][5]}')
print('\n== 연타: 그림의 타격 프레임들(반복 포함) vs 실제 판정 시각 (판정 - 그림, 초)')
HITS = {}
for bp_, aid_, art_dir_, action_, mf_, key_ in sync:
    j_ = json.loads((ART / mf_ / 'Current_Manifest.json').read_text(encoding='utf-8'))
    if j_.get('hit_frames'):
        HITS[f'FB_{art_dir_.split("/")[-1]}_{action_}'] = j_['hit_frames']
combo = defaultdict(list)
for s in A['seg']:
    hf = HITS.get(stem(s['fb']))
    rows = A.get('fbinfo', {}).get(s['fb'])
    if not hf or not rows:
        continue
    art_t = [r_[1] for r_ in rows if any(r_[0].endswith(f'_{h:02}') for h in hf)]
    art_t = [x for i, x in enumerate(art_t) if i == 0 or x - art_t[i - 1] > 0.02]
    real = [x[0] for x in s['sp'] if 'Hitbox' in x[1] or 'SlamImpact' in x[2] or 'LeapContact' in x[2] or 'ShotFlash' in x[2] or 'CrossbowFlash' in x[2]]
    real = [x for i, x in enumerate(real) if i == 0 or x - real[i - 1] > 0.05]
    n = min(len(art_t), len(real))
    combo[(s['cls'], stem(s['fb']))].append([round(real[i] - art_t[i], 2) for i in range(n)])
for k, v in sorted(combo.items()):
    print(f"   {k[0]:22} {k[1]:30} {v[:4]}")
print('\n== 발동 액터 없음(판정이 몸에서 직접 / 기록 범위 밖)')
for k, n in sorted(nospawn.items()):
    print(f'   {k} x{n}')
print('\n== 보스 전조: 발동 전에 전조가 나온 비율')
for k, (n, ok) in sorted(tele.items()):
    print(f"{'ok' if ok == n else '!!'} {k[0]:24} {k[1]:14} {ok}/{n}")
print('\n== 끊김: 한 번 재생 애니가 끝나기 전에 다른 애니로 바뀜 (Hit/Death 제외 표시)')
cut = defaultdict(list)
for c in A['cut']:
    cut[(c[0], stem(c[1]), stem(c[2]), c[5])].append(c[3] / max(c[4], 1e-3))
for k, v in sorted(cut.items(), key=lambda kv: -len(kv[1])):
    tag = '  ' if any(s in k[2] for s in ('Hit', 'Death', 'Groggy')) else '!!'
    print(f'{tag} {k[0]:24} {k[1]:34} -> {k[2]:30} [{k[3]}] x{len(v)} at {st.median(v) * 100:.0f}% of the anim')
print('\n== 멈춤: 한 번 재생 애니가 마지막 프레임에 0.3초 넘게 멈춤')
hold = defaultdict(list)
for h in A['hold']:
    hold[(h[0], stem(h[1]), h[4])].append(h[2])
for k, v in sorted(hold.items(), key=lambda kv: -st.median(kv[1])):
    print(f'!! {k[0]:24} {k[1]:34} [{k[2]}] x{len(v)} hold med {st.median(v):.2f}s max {max(v):.2f}s')
print('\n== 재시작: 같은 애니가 중간에 처음으로 돌아감')
rs = defaultdict(int)
for r in A['restart']:
    rs[(r[0], stem(r[1]))] += 1
for k, n in sorted(rs.items(), key=lambda kv: -kv[1]):
    print(f'!! {k} x{n}')
