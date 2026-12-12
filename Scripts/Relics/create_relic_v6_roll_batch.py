"""유물 재설계 v6 구현 10단계: 구르기 축 BP를 만든다.

대상: N005 행군용 양철 그릇, N006 보온 수통 + 야전 식기 2세트(S03), N047 구름 실 고리, N050 녹색 들돌, N060 휘어진 풍향계,
N068 땀받이 천, N081 느린 숨씨앗(액티브), N092 묵직한 돌주머니, N097 불꽃 실타래, N098 안개 매듭, N126 루네드의 반지.
규칙·값은 재설계안 v6과 시연 HTML v16 코드(builds.js 무한 구르기, relics_v7, vfx_v11·v12·v14) 그대로.
'무료 구르기'는 구르기 스태미나 비용 × 0, '거리 2배'는 구르기 거리 × 2·속도 × 2/1.4(시연 r.d *= 1.4).
대기: N046 바람길 덧신·N082 구리 박차(적 통과 C3), N111 여왕의 반사경·N122 카른웨난(공격 따라 하기 C2),
N092 그로기 +40(고정 그로기 피해 C11), N006 온기 HUD 숫자(C7).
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
from create_relic_v6_shield_batch import loop_over, ticker, chain, marker  # noqa: E402
from create_relic_v6_lifesteal_batch import member, get, setv, stat_ex, stat_ex_off, active  # noqa: E402

KILL = '플레이어 처치'
HURT = '플레이어 피격'
DODGE = '플레이어 공격 피함'
ROLL_START = '구르기 시작'
ROLL_END = '구르기 끝'
ARRAY_LEN = '/Script/Engine.KismetArrayLibrary.Array_Length'


def stamina_full(fn):
    f = fn.h('GetPlayerStaminaFraction', exec_=False)
    return (fn.pure(KML + 'GreaterEqual_DoubleDouble', A=(f, 'ReturnValue'), B=.995), 'ReturnValue')


def count_ge(fn, set_id, n):
    c = fn.h('GetSetCount', exec_=False, SetId=set_id)
    return (fn.pure(KML + 'GreaterEqual_IntInt', A=(c, 'ReturnValue'), B=n), 'ReturnValue')


# ---------------------------------------------------------------- 야전 식기 2세트(S03)

def s03_set_fns(bp):
    """야전 식기 2세트(builds.js S03_2): 스태미나가 가득 찬 동안 구르기 무료(HUD 스태미나 바 초록 테두리), 그때 구르면 발밑 초록 고리.
    식량 확률 60%·식량 시 수통 1칸은 N005·N006이 처리"""
    # 2026-12-12 수정: N005·N006 둘 다 이 틱을 돌린다. 예전에는 주인이 아닌 쪽도 꺼짐(false)을 써서 두 타이머가 번갈아
    # 초록 테두리와 구르기 무료 스탯을 매 프레임 켰다 껐다 했다(HUD 무한 깜빡임 + 스탯 변화마다 상점·상자 화면이 다시 만들어져 클릭 불가).
    # 이제 세트 효과 주인만 쓴다. 세트가 깨질 때 끄기는 유물 해제(S03_OFF)가 맡는다.
    fn, entry = function(bp, 'S03_Tick', [])
    fn.branch(fn.set_owner('S03', 2))
    full = stamina_full(fn)
    stat_ex(fn, 'S03.Free', 'RollStaminaCost', 'Multiplicative', 0, full)
    fn.v('SetHudStaminaOutline', bOn=full)
    finish(fn)
    fn, entry = function(bp, 'S03_Roll', [('Direction', T_VECTOR)])
    fn.branch(fn.set_owner('S03', 2))
    fn.branch(stamina_full(fn))
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=12, R0=4, R1=16, Color='#9be07a', Duration=.25, N=10, Flat=.4)
    finish(fn)


S03_SUBS = [(ROLL_START, 'S03_Roll')]
S03_OFF = chain(stat_ex_off('S03.Free'), lambda z: z.v('SetHudStaminaOutline', bOn=False))


def make_n005(bp):
    # 처치 시 35%(야전 식기 2세트 60%) 전투 식량(1.5m 안이면 끌려옴, 10초). 주우면 스태미나 가득 + 다음 구르기 거리 2배(+ 수통 1칸)
    s03_set_fns(bp)
    member(bp, 'LongRoll', T_INT, '0')
    fn, entry = function(bp, 'Take', [('Location', T_VECTOR)])
    fn.h('FillPlayerStamina', RelicId='N005')
    fn.v('PulseHud', Bar='Stamina', Seconds=.4)
    setv(fn, 'LongRoll', 1)
    stat_ex(fn, 'N005.Dist', 'RollDistance', 'Multiplicative', 2)
    stat_ex(fn, 'N005.Speed', 'RollSpeed', 'Multiplicative', 2 / 1.4)
    fn.v('FxRing', Location=(entry, 'Location'), OffsetX=0, OffsetY=0, R0=3, R1=14, Color='#9be07a', Duration=.3, N=10)
    fn.branch(count_ge(fn, 'S03', 2))
    fn.h('AddRelicCounter', Key='N006.Warm', Delta=1, Max=3)
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    w = fn.pure(KML + 'SelectFloat', A=.6, B=.35, bPickA=count_ge(fn, 'S03', 2))
    roll = fn.pure(KML + 'RandomBoolWithWeight', Weight=(w, 'ReturnValue'))
    fn.branch((roll, 'ReturnValue'))
    pk = fn.v('SpawnPickup', Location=fn.visual((hit, 'Target')), OffsetY=6, Sprite='Ration', MagnetPixels=48, LifeSeconds=10)
    fn.delegate(pk, 'OnTake', 'Take')
    finish(fn)
    fn, entry = function(bp, 'OnRoll', [('Direction', T_VECTOR)])
    lr = fn.pure(KML + 'Greater_IntInt', A=get(fn, 'LongRoll'), B=0)
    fn.branch((lr, 'ReturnValue'))
    setv(fn, 'LongRoll', 2)  # 이번 구르기가 긴 구르기: 끝나면 원래대로
    fn.v('FxRise', Location=fn.player_loc(), OffsetX=0, OffsetY=10, N=8, Color='#9be07a', Life=.4, Spread=10)
    finish(fn)
    fn, entry = function(bp, 'OnRollEnd', [])
    two = fn.pure(KML + 'EqualEqual_IntInt', A=get(fn, 'LongRoll'), B=2)
    fn.branch((two, 'ReturnValue'))
    setv(fn, 'LongRoll', 0)
    stat_ex(fn, 'N005.Dist', 'RollDistance', 'Multiplicative', 1, False)
    stat_ex(fn, 'N005.Speed', 'RollSpeed', 'Multiplicative', 1, False)
    finish(fn)
    subscribe_all(bp, [(KILL, 'OnKill'), (ROLL_START, 'OnRoll'), (ROLL_END, 'OnRollEnd')] + S03_SUBS, ticker('S03_Tick'),
                  chain(stat_ex_off('N005.Dist'), stat_ex_off('N005.Speed'), S03_OFF))


def make_n006(bp):
    # 전투 중 10초마다 온기 1(최대 3, 처음 1, HUD 숫자 C7). 맞을 때 1을 써서 김이 터지며 피해 50% 감소 + 40px 안 적 30px 밀쳐냄
    s03_set_fns(bp)
    member(bp, 'LastWarm', T_INT, '0')
    fn, entry = function(bp, 'WarmTick', [])
    on = fn.h('IsTimerKeyActive', exec_=False, Key='N006.Warm')
    enemies = fn.h('GetLivingEnemies', exec_=False)
    n = fn.pure(ARRAY_LEN, TargetArray=(enemies, 'ReturnValue'))
    fight = fn.pure(KML + 'Greater_IntInt', A=(n, 'ReturnValue'), B=0)
    no = fn.pure(KML + 'Not_PreBool', A=(on, 'ReturnValue'))
    both = fn.pure(KML + 'BooleanAND', A=(no, 'ReturnValue'), B=(fight, 'ReturnValue'))
    fn.branch((both, 'ReturnValue'))
    fn.h('StartTimerKey', Key='N006.Warm', Seconds=10)
    first = fn.h('TryCooldown', Key='N006.First', Seconds=100000)  # 처음 켜질 때는 세지 않음(시연 canT 0부터)
    br = fn.branch((first, 'ReturnValue'))
    rest = Fn(bp, fn.g, br, 'else'); rest._hub = fn.hub()
    rest.h('AddRelicCounter', Key='N006.Warm', Delta=1, Max=3)
    finish(fn)
    fn, entry = function(bp, 'GuardTick', [])
    c = fn.h('GetRelicCounter', exec_=False, Key='N006.Warm')
    has = fn.pure(KML + 'Greater_IntInt', A=(c, 'ReturnValue'), B=0)
    fn.h('SetPlayerStat', SourceId='N006', StatType='OverallDamageReduction', Value=50, bEnable=(has, 'ReturnValue'))
    up = fn.pure(KML + 'Greater_IntInt', A=(c, 'ReturnValue'), B=get(fn, 'LastWarm'))
    blink = fn.pure(KML + 'SelectFloat', A=.4, B=0, bPickA=(up, 'ReturnValue'))
    fn.v('SetHudCounter', Count=(c, 'ReturnValue'), bOn=(has, 'ReturnValue'), Blink=(blink, 'ReturnValue'))
    setv(fn, 'LastWarm', (c, 'ReturnValue'))
    finish(fn)
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    c = fn.h('GetRelicCounter', exec_=False, Key='N006.Warm')
    has = fn.pure(KML + 'Greater_IntInt', A=(c, 'ReturnValue'), B=0)
    fn.branch((has, 'ReturnValue'))
    fn.h('AddRelicCounter', Key='N006.Warm', Delta=-1, Max=3)
    fn.v('SteamBurst')
    within = fn.h('GetEnemiesWithin', exec_=False, Center=fn.player_loc(), RadiusPixels=40)
    loop, body = loop_over(fn, (within, 'ReturnValue'))
    body.h('KnockEnemy', Target=(loop, 'ArrayElement'), From=body.player_loc(), DistancePixels=30)
    finish(fn)

    def reg(a):
        a.h('AddRelicCounter', Key='N006.Warm', Delta=1, Max=3)  # 시연 init can = 1
        ticker('WarmTick')(a)
        ticker('GuardTick')(a)
        ticker('S03_Tick')(a)
    subscribe_all(bp, [(HURT, 'OnHurt')] + S03_SUBS, reg,
                  chain(lambda z: z.h('SetPlayerStat', SourceId='N006', StatType='OverallDamageReduction', Value=0, bEnable=False), S03_OFF, lambda z: z.v('RemoveHudCounter')))


def make_n047(bp):
    # 구르기 거리 +40%, 지나간 자리에 구름 실(1.2초, 선 가까이 적 이동 -50%)
    fn, entry = function(bp, 'OnRoll', [('Direction', T_VECTOR)])
    start = fn.h('GetRollStartLocation', exec_=False)
    dist = fn.h('GetPlayerRollDistancePixels', exec_=False)
    # 끝 = 시작 + 방향 × 거리(월드: 1px = 3.125)
    d = fn.pure(KML + 'Multiply_VectorFloat', A=(entry, 'Direction'), B=(fn.pure(KML + 'Multiply_DoubleDouble', A=(dist, 'ReturnValue'), B=3.125), 'ReturnValue'))
    to = fn.pure(KML + 'Add_VectorVector', A=(start, 'ReturnValue'), B=(d, 'ReturnValue'))
    fn.v('CloudThread', From=(start, 'ReturnValue'), To=(to, 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [(ROLL_START, 'OnRoll')], lambda a: stat_ex(a, 'N047', 'RollDistance', 'AdditivePercent', 40), stat_ex_off('N047'))


def make_n050(bp):
    # 적 2m 안에서 구르면 구르기 스태미나 환불(2초 간격, 0.05초 뒤 HUD 스태미나가 밝아짐) + 들돌이 굴러감
    member(bp, 'Cost')
    fn, entry = function(bp, 'Refund', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('RestorePlayerStamina', Amount=get(fn, 'Cost'), RelicId='N050')
    fn.v('PulseHud', Bar='Stamina', Seconds=.3)
    finish(fn)
    fn, entry = function(bp, 'OnRoll', [('Direction', T_VECTOR)])
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=64)
    fn.branch(fn.is_valid((near, 'ReturnValue')))
    cd = fn.h('TryCooldown', Key='N050', Seconds=2)
    fn.branch((cd, 'ReturnValue'))
    setv(fn, 'Cost', (fn.h('GetPlayerRollCost', exec_=False), 'ReturnValue'))
    after = fn.v('After', Seconds=.05, Location=fn.player_loc())
    fn.delegate(after, 'Then', 'Refund')
    fn.v('GreenStoneRoll', Location=(fn.h('GetRollStartLocation', exec_=False), 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [(ROLL_START, 'OnRoll')])


def make_n060(bp):
    # 회피 +15%. 회피하면(구르는 중이 아니면) 공격자에게서 바람에 1m 밀려나며(바람 점선) 다음 구르기 무료
    fn, entry = function(bp, 'OnDodge', [('Result', T_RESULT)])
    stat_ex(fn, 'N060.Free', 'RollStaminaCost', 'Multiplicative', 0)
    rolling = fn.h('IsPlayerRolling', exec_=False)
    no = fn.pure(KML + 'Not_PreBool', A=(rolling, 'ReturnValue'))
    fn.branch((no, 'ReturnValue'))
    # 공격자(없으면 가장 가까운 적, 시연 src.from || nearest(P))를 지역 변수 Src에
    req(fn.g.add_local_variable('Src', T_ACTOR, ''), '지역 변수 Src')
    req(fn.g.add_local_variable('From', T_VECTOR, ''), '지역 변수 From')
    att = fn.h('GetDamageAttacker', exec_=False, Result=(entry, 'Result'))
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=100000)
    br = fn.branch(fn.is_valid((att, 'ReturnValue')))
    s1 = fn.g.add_set_local_variable_node('Src'); fn.run(s1); wire(att, 'ReturnValue', s1, 'Src')
    s2 = fn.g.add_set_local_variable_node('Src'); wire(br, 'else', s2, 'execute'); wire(near, 'ReturnValue', s2, 'Src')
    src = fn.g.add_get_local_variable_node('Src')
    b2 = fn.branch(fn.is_valid((src, 'Src')))
    wire(s2, 'then', b2, 'execute')
    sx = fn.player_loc()
    sf = fn.g.add_set_local_variable_node('From'); fn.run(sf); wire(sx[0], sx[1], sf, 'From')
    act_loc = fcall(fn.g, '/Script/Engine.Actor.K2_GetActorLocation')
    wire(src, 'Src', act_loc, 'self')
    to = fn.h('PushPlayerAway', From=(act_loc, 'ReturnValue'), DistancePixels=32)
    fn.v('WindPush', From=(fn.g.add_get_local_variable_node('From'), 'From'), To=(to, 'ReturnValue'))
    finish(fn)
    fn, entry = function(bp, 'OnRoll', [('Direction', T_VECTOR)])
    stat_ex(fn, 'N060.Free', 'RollStaminaCost', 'Multiplicative', 1, False)
    finish(fn)
    subscribe_all(bp, [(DODGE, 'OnDodge'), (ROLL_START, 'OnRoll')], lambda a: stat_ex(a, 'N060.Evade', 'Evasion', 'Flat', 15),
                  chain(stat_ex_off('N060.Evade'), stat_ex_off('N060.Free')))


def make_n068(bp):
    # 스태미나 25% 이하에서 스태미나 회복 +60%(땀방울)
    fn, entry = function(bp, 'SweatTick', [])
    f = fn.h('GetPlayerStaminaFraction', exec_=False)
    low = fn.pure(KML + 'LessEqual_DoubleDouble', A=(f, 'ReturnValue'), B=.25)
    stat_ex(fn, 'N068', 'StaminaRecoveryPerSecond', 'AdditivePercent', 60, (low, 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [], chain(marker('N068', 1), ticker('SweatTick')), chain(stat_ex_off('N068'), marker('N068', 0)))


def make_n081(bp):
    # 액티브: 스태미나 가득(HUD 밝아짐) + 3초간 구르기 무료. 대가: 끝나면 2초간 스태미나 회복 정지(HUD 스태미나 회색)
    fn, entry = function(bp, 'Resume', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.v('SetHudStaminaGrey', bOn=False)
    finish(fn)
    fn, entry = function(bp, 'Stop', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyPlayerStatTimed', SourceId='N081.Stop', StatType='StaminaRecoveryPerSecond', Operation='Multiplicative', Value=0, Seconds=2)
    fn.v('SetHudStaminaGrey', bOn=True)
    after = fn.v('After', Seconds=2, Location=fn.player_loc())
    fn.delegate(after, 'Then', 'Resume')
    finish(fn)
    def body(fn):
        fn.h('FillPlayerStamina', RelicId='N081')
        fn.v('PulseHud', Bar='Stamina', Seconds=.4)
        fn.h('ApplyPlayerStatTimed', SourceId='N081.Free', StatType='RollStaminaCost', Operation='Multiplicative', Value=0, Seconds=3)
        after = fn.v('After', Seconds=3, Location=fn.player_loc())
        fn.delegate(after, 'Then', 'Stop')
    active(bp, body)


def make_n092(bp):
    # 구르기 끝에 돌이 떨어짐(반경 34px 위력의 60%, 그로기 +40은 C11 대기). 대가: 구르기 스태미나 +5
    fn, entry = function(bp, 'Impact', [('Location', T_VECTOR)])
    within = fn.h('GetEnemiesWithin', exec_=False, Center=(entry, 'Location'), RadiusPixels=34)
    hit = fn.h('ApplyRelicDamageList', Targets=(within, 'ReturnValue'), Multiplier=.6, Attribute='Physical', RelicId='N092', Kind='Plain', StunSeconds=0)
    loop, body = loop_over(fn, (hit, 'ReturnValue'))
    body.h('ApplyGroggy', Target=(loop, 'ArrayElement'), Amount=40)
    finish(fn)
    fn, entry = function(bp, 'OnRollEnd', [])
    rock = fn.v('RockDrop', Location=fn.player_loc())
    fn.delegate(rock, 'OnImpact', 'Impact')
    finish(fn)
    subscribe_all(bp, [(ROLL_END, 'OnRollEnd')], lambda a: stat_ex(a, 'N092', 'RollStaminaCost', 'Flat', 5), stat_ex_off('N092'))


def make_n097(bp):
    # 구르기·달린 경로에 불꽃 실(2초). 0.4초마다 실 위의 적 위력의 20%(그로기 없음) + 발밑 불티
    fn, entry = function(bp, 'BurnTick', [])
    cd = fn.h('TryCooldown', Key='N097', Seconds=.4)
    fn.branch((cd, 'ReturnValue'))
    on = fn.v('GetEnemiesOnFireThread')
    fn.h('ApplyRelicDamageList', Targets=(on, 'ReturnValue'), Multiplier=.2, Attribute='Fire', RelicId='N097', Kind='Tick', StunSeconds=0)
    finish(fn)
    subscribe_all(bp, [], chain(lambda a: a.v('SetFireThread', bOn=True), ticker('BurnTick')), lambda z: z.v('SetFireThread', bOn=False))


def make_n098(bp):
    # 회피 자리에 안개 3초(적 이동 -30%), 안에서 회피 +20%p
    fn, entry = function(bp, 'OnDodge', [('Result', T_RESULT)])
    fn.v('FogKnot', Location=fn.player_loc())
    finish(fn)
    fn, entry = function(bp, 'FogTick', [])
    inside = fn.v('IsPlayerInsideZone', exec_=False, Visual='Fog')
    stat_ex(fn, 'N098', 'Evasion', 'Flat', 20, (inside, 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [(DODGE, 'OnDodge')], ticker('FogTick'), stat_ex_off('N098'))


def make_n126(bp):
    # 회피할 때마다 잔상이 남아 0.4초 뒤 폭발(반경 36px 위력의 150%, 깊이 0). 44px 안 적 3명 이상이면(3초마다) 포위 밖으로 순간이동
    fn, entry = function(bp, 'Burst', [('Location', T_VECTOR)])
    fn.h('ApplyRelicAreaDamage', Center=(entry, 'Location'), RadiusPixels=36, Multiplier=1.5, Attribute='Magic', RelicId='N126', Kind='Summon')
    finish(fn)
    fn, entry = function(bp, 'OnDodge', [('Result', T_RESULT)])
    b = fn.v('AfterimageBurst', Location=fn.player_loc())
    fn.delegate(b, 'OnBurst', 'Burst')
    finish(fn)
    fn, entry = function(bp, 'RingTick', [])
    within = fn.h('GetEnemiesWithin', exec_=False, Center=fn.player_loc(), RadiusPixels=44)
    n = fn.pure(ARRAY_LEN, TargetArray=(within, 'ReturnValue'))
    three = fn.pure(KML + 'GreaterEqual_IntInt', A=(n, 'ReturnValue'), B=3)
    fn.branch((three, 'ReturnValue'))
    cd = fn.h('TryCooldown', Key='N126.Lun', Seconds=3)
    fn.branch((cd, 'ReturnValue'))
    req(fn.g.add_local_variable('From', T_VECTOR, ''), '지역 변수 From')
    sx = fn.player_loc()
    sf = fn.g.add_set_local_variable_node('From'); fn.run(sf); wire(sx[0], sx[1], sf, 'From')
    tp = fn.h('TeleportAwayFromEnemies')
    fn.branch((tp, 'ReturnValue'))
    fn.v('TeleportFx', From=(fn.g.add_get_local_variable_node('From'), 'From'), To=(tp, 'NewLocation'))
    finish(fn)
    subscribe_all(bp, [(DODGE, 'OnDodge')], ticker('RingTick'))


IDS = ['N005', 'N006', 'N047', 'N050', 'N060', 'N068', 'N081', 'N092', 'N097', 'N098', 'N126']
BUILDERS = {'N005': make_n005, 'N006': make_n006, 'N047': make_n047, 'N050': make_n050, 'N060': make_n060, 'N068': make_n068,
            'N081': make_n081, 'N092': make_n092, 'N097': make_n097, 'N098': make_n098, 'N126': make_n126}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['S03_Tick', 'S03_Roll', 'Take', 'OnKill', 'OnRoll', 'OnRollEnd', 'WarmTick', 'GuardTick', 'OnHurt', 'Refund', 'OnDodge', 'SweatTick',
          'Stop', 'Resume', 'Impact', 'BurnTick', 'FogTick', 'Burst', 'RingTick']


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
    u.log('[relic v6] 구르기 묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
