"""유물 재설계 v6: 남은 21종 3묶음 BP(사용자 허락 2026-11-29 공용 훅 사용).

대상: N111 여왕의 반사경, N122 카른웨난, N125 엑스칼리버의 칼집, N129 이상한 띠의 검, N131 피 흘리는 성창(액티브).
규칙·값은 재설계안 v6과 시연 HTML v16 코드(builds.js·relics_v7, vfx_v9·v10·v11·v15) 그대로. 공격 따라 하기는 시연 copyAttack.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일> [--rebuild=ID,...]
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_v6_element_batch as E  # noqa: E402
import create_relic_v6_shield_batch as S  # noqa: E402
from create_relic_v6_element_batch import (function, finish, break_hit, subscribe_all,  # noqa: E402
                                           T_HIT, T_RESULT, T_VECTOR, req)
from create_relic_v6_shield_batch import chain  # noqa: E402
from create_relic_v6_lifesteal_batch import stat_ex, stat_ex_off, active, hit_amount  # noqa: E402

HIT = '플레이어 적중'
KILL = '플레이어 처치'
DODGE = '플레이어 공격 피함'
ATTACK = '플레이어 공격 시작'
ROLL_START = '구르기 시작'
ROLL_END = '구르기 끝'


def on_attack(bp, call):
    fn, entry = function(bp, 'OnAttack', [('Direction', T_VECTOR)])
    call(fn)
    finish(fn)


def make_n111(bp):
    # 공격을 피하면 근처에 거울 분신 3초(90px 안 적 20px 끌어옴), 분신은 가까운 적을 향해 내 공격을 따라 함
    fn, entry = function(bp, 'OnDodge', [('Result', T_RESULT)])
    fn.v('StartMirror')
    finish(fn)
    on_attack(bp, lambda f: f.v('DoublesAttack', bMirror=True))
    subscribe_all(bp, [(DODGE, 'OnDodge'), (ATTACK, 'OnAttack')])


def make_n122(bp):
    # 구르기 시작 자리에 그림자(1.5초, 최대 3)가 남아 공격을 따라 함. 구르기 끝 1.5초 그림자 상태: 첫 적중에 등 뒤 단검(위력의 250%, 방어 무시)
    fn, entry = function(bp, 'OnRoll', [('Direction', T_VECTOR)])
    fn.v('AddShade')
    finish(fn)
    fn, entry = function(bp, 'OnRollEnd', [])
    fn.v('StartShadowState', Seconds=1.5)
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.v('ShadowDagger', Target=(hit, 'Target'))
    finish(fn)
    on_attack(bp, lambda f: f.v('DoublesAttack', bMirror=False))
    subscribe_all(bp, [(ROLL_START, 'OnRoll'), (ROLL_END, 'OnRollEnd'), (HIT, 'OnHit'), (ATTACK, 'OnAttack')])


def make_n125(bp):
    # 받은 피해 절반을 3초에 나눠 받음(HUD 줄무늬), 나눠 받는 피가 칼집에 쌓여 최대 체력 50%면 붉은 엑스칼리버(쌓인 피 ×3).
    # 처치하면 남은 지연 피해만큼 회복. 대가: 최대 체력 -10%
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.v('N125OnKill', Dead=(hit, 'Target'))
    finish(fn)
    subscribe_all(bp, [(KILL, 'OnKill')],
                  chain(lambda a: a.v('SetN125Active', bOn=True), lambda a: stat_ex(a, 'N125.MaxHp', 'MaxHealth', 'Multiplicative', .9)),
                  chain(lambda z: z.v('SetN125Active', bOn=False), stat_ex_off('N125.MaxHp')))


def make_n129(bp):
    # 처치마다 띠 조각이 유령 검으로 날아가 매듭(최대 10). 공격마다 검이 베며 검기(매듭 × 10% + 20%, 관통), 10이면 각성: 두 자루 760px 광선 120%
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.v('N129OnKill', Dead=(hit, 'Target'))
    finish(fn)
    on_attack(bp, lambda f: f.v('N129OnAttack'))
    subscribe_all(bp, [(KILL, 'OnKill'), (ATTACK, 'OnAttack')],
                  lambda a: a.v('SetN129Active', bOn=True), lambda z: z.v('SetN129Active', bOn=False))


def make_n131(bp):
    # 공격마다 체력 1%로 성창(최대 5, 체력 10% 이하면 안 만듦). 깊이 0 적중에 창을 모두 던져 각 40%·5초 꽂힘(꽂힌 적 적중 흡혈 10%).
    # 액티브: 가까운 적 쪽 220px로 모두 던짐(100 + 30 × 창)%, 갈라진 땅 4초(받는 피해 +30%). 대가: 최대 체력 -10%
    on_attack(bp, lambda f: f.v('N131OnAttack'))
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.v('N131OnHit', Target=(hit, 'Target'), Depth=(hit, 'Depth'), Amount=hit_amount(fn, hit))
    finish(fn)
    active(bp, lambda f: f.v('N131Throw'))
    subscribe_all(bp, [(ATTACK, 'OnAttack'), (HIT, 'OnHit')],
                  chain(lambda a: a.v('SetN131Active', bOn=True), lambda a: stat_ex(a, 'N131.MaxHp', 'MaxHealth', 'Multiplicative', .9)),
                  chain(lambda z: z.v('SetN131Active', bOn=False), stat_ex_off('N131.MaxHp')))


IDS = ['N111', 'N122', 'N125', 'N129', 'N131']
BUILDERS = {'N111': make_n111, 'N122': make_n122, 'N125': make_n125, 'N129': make_n129, 'N131': make_n131}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['OnDodge', 'OnAttack', 'OnRoll', 'OnRollEnd', 'OnHit', 'OnKill']


def main():
    E.BUILDERS.update(BUILDERS)
    S.GRAPHS[:] = GRAPHS
    for key in IDS:
        req(key in ROWS, '목록에 없음: ' + key)
        row = ROWS[key]
        bp = E.build(row)
        S.check_graphs(bp, key)
        E.swap_definition(row, bp)
        u.log('[relic v6] ' + key + ' ok')
    u.log('[relic v6] 남은 3묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
