"""유물 재설계 v6 구현 8단계: 연타 축 BP를 만든다.

대상: N033 납작한 차임, N035 치유의 손종, N036 화음 수정, N037 휴대 오르간(액티브) + 성가 2·3·5세트(S11), N043 거친 숫돌, N066 처음의 팔찌,
N101 접이식 연발 쇠뇌(액티브), N108 붉은 진자(액티브), N117 마지막 군기, N130 발린의 검.
규칙·값은 재설계안 v6과 시연 HTML v16 코드(builds.js 연타, relics_v7 B_NOTES·S11_5, vfx_v9·v12·v14·v16) 그대로.
대기: N034 낡은 악보통(다음 마나 스킬 비용 0·마나 스킬 사용 알림 — 공통 C10), N101 연발 중 공격마다 화살(공격 시작 알림 C1).
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일> [--rebuild=ID,...]
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_v6_element_batch as E  # noqa: E402
import create_relic_v6_shield_batch as S  # noqa: E402
import create_relic_v6_lifesteal_batch as L  # noqa: E402
from create_relic_v6_element_batch import (Fn, function, finish, break_hit, subscribe_all, end_action, action, fcall, wire, val, tidy,  # noqa: E402
                                           T_ACTOR, T_VECTOR, T_HIT, T_RESULT, T_INT, T_REAL, T_NAME, HUB, VFX, KML, B, G, req)
from create_relic_v6_shield_batch import loop_over, ticker, chain, marker, gain  # noqa: E402
from create_relic_v6_lifesteal_batch import member, get, setv, stat_ex, stat_ex_off, active  # noqa: E402

HIT = '플레이어 적중'
KILL = '플레이어 처치'
HURT = '플레이어 피격'


def depth0(fn, hit):
    return (fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0), 'ReturnValue')


# ---------------------------------------------------------------- 성가 세트(S11)

def s11_set_fns(bp):
    """성가 2·3세트는 허브 음표 쌓기가 처리(자동 음파·상한 6·유지 4초). 성가 5세트(relics_v7 S11_5): 합창 중 깊이 0 적중마다
    0.05초 뒤 그 자리 고리·음표 터짐·반경 30px 위력의 30%."""
    fn, entry = function(bp, 'S11_ChorusBurst', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.v('FxRing', Location=(entry, 'Location'), OffsetX=0, OffsetY=-6, R0=4, R1=30, Color='#f2e6b8', Duration=.3, N=12, Flat=.8)
    fn.v('NoteBurst', Location=(entry, 'Location'))
    fn.h('ApplyRelicAreaDamage', Center=(entry, 'Location'), RadiusPixels=30, Multiplier=.3, Attribute='Magic', RelicId='S11', Kind='Extra')
    finish(fn)
    fn, entry = function(bp, 'S11_Hit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(fn.set_owner('S11', 5))
    ch = fn.h('IsChorusActive', exec_=False)
    both = fn.pure(KML + 'BooleanAND', A=(ch, 'ReturnValue'), B=depth0(fn, hit))
    fn.branch((both, 'ReturnValue'))
    after = fn.v('After', Seconds=.05, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(after, 'Then', 'S11_ChorusBurst')
    finish(fn)


S11_SUBS = [(HIT, 'S11_Hit')]


def make_n033(bp):
    # 깊이 0 적중마다 음표 1(최대 4, 성가 3세트 6)이 내 주위를 돈다. 2초 적중이 없으면 흩어짐(허브 기반)
    s11_set_fns(bp)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(depth0(fn, hit))
    fn.h('AddSongNotes', Amount=1)
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')] + S11_SUBS)


def make_n035(bp):
    # 음표 4 이상일 때 처치하면 체력 3%
    s11_set_fns(bp)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    n = fn.h('GetNoteCount', exec_=False)
    ge = fn.pure(KML + 'GreaterEqual_IntInt', A=(n, 'ReturnValue'), B=4)
    fn.branch((ge, 'ReturnValue'))
    fn.h('HealPlayerPercent', Percent=3, RelicId='N035')
    finish(fn)
    subscribe_all(bp, [(KILL, 'OnKill')] + S11_SUBS)


def make_n036(bp):
    # 음표를 다 쓰는 순간 음표들이 퍼지며 음파(음표당 위력의 40%)
    s11_set_fns(bp)
    subscribe_all(bp, S11_SUBS, lambda a: a.h('SetNoteWaveOnUse', bOn=True), lambda z: z.h('SetNoteWaveOnUse', bOn=False))


def make_n037(bp):
    # 액티브: 5초 연주(옆에 오르간) — 매초 주변 60px 위력의 60% + 음표 +2 + 고리
    s11_set_fns(bp)
    fn, entry = function(bp, 'OrganTick', [])
    on = fn.h('IsTimerKeyActive', exec_=False, Key='N037.Organ')
    fn.branch((on, 'ReturnValue'))
    cd = fn.h('TryCooldown', Key='N037.Pulse', Seconds=1)
    fn.branch((cd, 'ReturnValue'))
    fn.h('ApplyRelicAreaDamage', Center=fn.player_loc(), RadiusPixels=60, Multiplier=.6, Attribute='Magic', RelicId='N037', Kind='Extra')
    fn.h('AddSongNotes', Amount=2)
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=0, R0=6, R1=60, Color='#f2e6b8', Duration=.35, N=20, Flat=.55)
    finish(fn)

    def body(fn):
        fn.h('StartTimerKey', Key='N037.Organ', Seconds=5)
        fn.v('SetPlayerMarkerTimed', Marker='N037', Seconds=5)
    active(bp, body)
    subscribe_all(bp, S11_SUBS, ticker('OrganTick'))


def make_n043(bp):
    # 3번째 깊이 0 적중마다 0.08초 뒤 같은 적에게 숫돌 불꽃 추가 타격(위력의 50%)
    member(bp, 'Whet', T_INT, '0')
    fn, entry = function(bp, 'Spark', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.branch(fn.is_valid((entry, 'Target')))
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.5, Attribute='Physical', RelicId='N043', Kind='Extra')
    fn.v('WhetSpark', Target=(entry, 'Target'))
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(depth0(fn, hit))
    inc = fn.pure(KML + 'Add_IntInt', A=get(fn, 'Whet'), B=1)
    setv(fn, 'Whet', (inc, 'ReturnValue'))
    m = fn.pure(KML + 'Percent_IntInt', A=get(fn, 'Whet'), B=3)
    z = fn.pure(KML + 'EqualEqual_IntInt', A=(m, 'ReturnValue'), B=0)
    fn.branch((z, 'ReturnValue'))
    after = fn.v('After', Seconds=.08, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(after, 'Then', 'Spark')
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')])


def make_n066(bp):
    # 처음 때리는 적마다 2초간 공격 속도 +15%(겹치지 않고 시간만 갱신) + 금빛 고리·손목 빛살
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    first = fn.h('TryTargetCooldown', Key='N066.Seen', Target=(hit, 'Target'), Seconds=100000)
    fn.branch((first, 'ReturnValue'))
    fn.h('ApplyPlayerStatTimed', SourceId='N066', StatType='AttackSpeed', Operation='AdditivePercent', Value=15, Seconds=2)
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=10, R0=4, R1=14, Color='#e8b55e', Duration=.25, N=10, Flat=.4)
    fn.v('BraceRays')
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')])


def make_n101(bp):
    # 액티브: 가장 가까운 적 쪽으로 관통 볼트 3발(±0.18, 위력의 100%) + 5초 쇠뇌를 듦. 그동안 공격마다 볼트 1발(50%)은 C1 대기
    def body(fn):
        near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=100000)
        for off in (-.18, 0, .18):
            fn.v('FireCrossbowBolt', AngleOffset=off, AimAt=(near, 'ReturnValue'), Multiplier=1, bPierce=True, RelicId='N101')
        fn.v('HoldCrossbow', Seconds=5)
        fn.h('StartTimerKey', Key='N101.Repeat', Seconds=5)
        fn.v('Punch', Stop=.03, Shake=0, Flash=0, FlashColor='#ffffff')
    active(bp, body)
    fn, entry = function(bp, 'OnAttack', [('Direction', T_VECTOR)])
    on = fn.h('IsTimerKeyActive', exec_=False, Key='N101.Repeat')
    fn.branch((on, 'ReturnValue'))
    r = fn.pure(KML + 'RandomFloatInRange', Min=-.05, Max=.05)
    fn.v('FireCrossbowBolt', AngleOffset=(r, 'ReturnValue'), Multiplier=.5, bPierce=False, RelicId='N101')
    finish(fn)
    subscribe_all(bp, [('플레이어 공격 시작', 'OnAttack')])


def make_n108(bp):
    # 액티브: 5초 공격 속도 +50%(진자가 빠르게), 끝나면 2초간 -30%(흐리고 느리게)
    fn, entry = function(bp, 'Slow', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyPlayerStatTimed', SourceId='N108', StatType='AttackSpeed', Operation='AdditivePercent', Value=-30, Seconds=2)
    finish(fn)

    def body(fn):
        fn.h('ApplyPlayerStatTimed', SourceId='N108', StatType='AttackSpeed', Operation='AdditivePercent', Value=50, Seconds=5)
        fn.v('SetPlayerMarkerTimed', Marker='N108', Seconds=5)
        fn.v('SetPlayerMarkerTimed', Marker='N108S', Seconds=7)
        after = fn.v('After', Seconds=5, Location=fn.player_loc())
        fn.delegate(after, 'Then', 'Slow')
    active(bp, body)


def make_n117(bp):
    # 처치할 때마다 발밑에 군기(6초, 최대 6). 군기 2m 안에서 공격 속도 +20%(군기마다, 최대 4개), 4개면 보호막 20%(3초마다)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    n = fn.v('PlantBanner')
    four = fn.pure(KML + 'GreaterEqual_IntInt', A=(n, 'ReturnValue'), B=4)
    fn.branch((four, 'ReturnValue'))
    cd = fn.h('TryCooldown', Key='N117.Shield', Seconds=3)
    fn.branch((cd, 'ReturnValue'))
    gain(fn, 20, 'N117')
    finish(fn)
    fn, entry = function(bp, 'BannerTick', [])
    near = fn.v('CountBannersNear', exec_=False)
    cnt = fn.pure(KML + 'Min', A=(near, 'ReturnValue'), B=4)
    pct = fn.pure(KML + 'Multiply_IntInt', A=(cnt, 'ReturnValue'), B=20)
    on = fn.pure(KML + 'Greater_IntInt', A=(pct, 'ReturnValue'), B=0)
    stat_ex(fn, 'N117', 'AttackSpeed', 'AdditivePercent', (pct, 'ReturnValue'), (on, 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [(KILL, 'OnKill')], ticker('BannerTick'), chain(stat_ex_off('N117'), lambda z: z.v('ClearBanners')))


def make_n130(bp):
    # 모든 깊이 0 적중이 한 번 더: 0.15초 뒤 같은 적에게 붉은 칼날(위력의 60%, 적중 효과 다시). 대가: 받는 피해 +20%(맞으면 붉은 점 고리)
    fn, entry = function(bp, 'Again', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.branch(fn.is_valid((entry, 'Target')))
    fn.v('RedBladeSlash', Target=(entry, 'Target'))
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.6, Attribute='Physical', RelicId='N130', Kind='Extra')
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(depth0(fn, hit))
    after = fn.v('After', Seconds=.15, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(after, 'Then', 'Again')
    finish(fn)
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    fn.v('BalinHurtRing')
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit'), (HURT, 'OnHurt')],
                  lambda a: a.h('SetPlayerStat', SourceId='N130.Cost', StatType='OverallDamageTakenIncrease', Value=20, bEnable=True),
                  lambda z: z.h('SetPlayerStat', SourceId='N130.Cost', StatType='OverallDamageTakenIncrease', Value=0, bEnable=False))


IDS = ['N033', 'N035', 'N036', 'N037', 'N043', 'N066', 'N101', 'N108', 'N117', 'N130']
BUILDERS = {'N033': make_n033, 'N035': make_n035, 'N036': make_n036, 'N037': make_n037, 'N043': make_n043, 'N066': make_n066,
            'N101': make_n101, 'N108': make_n108, 'N117': make_n117, 'N130': make_n130}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['OnAttack', 'S11_ChorusBurst', 'S11_Hit', 'OnHit', 'OnKill', 'OrganTick', 'Spark', 'Slow', 'BannerTick', 'Again', 'OnHurt']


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
    u.log('[relic v6] 연타 묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
