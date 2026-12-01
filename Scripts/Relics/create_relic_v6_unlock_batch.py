"""유물 재설계 v6: 공용 기능 대신 유물 쪽 장치(공격 시작·스킬 사용·자원 소모 감지, 다른 스킬 쿨다운, 체력 쓰기, 적 통과)로 풀린 BP를 만든다.

대상: N019 지진의 인장, N024 구리 찻잔, N025 매듭 물주머니, N026 순환 물레 + 순환 2·3·4세트(S09), N027 쌍둥이 저수정, N040 맹약의 반지,
N042 붉은 흉터 인장, N044 마른 먹 덩이, N046 바람길 덧신, N082 구리 박차(액티브), N084 속삭이는 뿔피리(액티브), N116 큰 순환서.
규칙·값은 재설계안 v6과 시연 HTML v16 코드 그대로. 공격 시작 = 무기 기본 공격 스킬 실행(쿨다운이 새로 시작됨).
아직 대기: N019 그로기 +30·공성 4세트(C11·C13), 순환 4세트 3초 마나 스킬 비용 0(C10).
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
from create_relic_v6_lifesteal_batch import member, get, setv, stat_ex, stat_ex_off, active, hp, max_hp  # noqa: E402

HIT = '플레이어 적중'
ATTACK = '플레이어 공격 시작'
SKILL = '스킬 사용'
ROLL_END = '구르기 끝'
INSTANCE_ID = '/Script/Action_RogueLike.ARLoadoutItemInstance.GetInstanceId'
NO_GUID = '/Script/CoreUObject.Guid'


def face_ahead(fn, dx, dy):
    # 시연 P + face × (dx, dy): 화면 x = 월드 Y, 화면 y = -월드 X
    face = fn.h('GetPlayerFacing', exec_=False)
    bf = fn.pure(KML + 'BreakVector', InVec=(face, 'ReturnValue'))
    ox = fn.pure(KML + 'Multiply_DoubleDouble', A=(bf, 'Y'), B=dx)
    oy = fn.pure(KML + 'Multiply_DoubleDouble', A=(bf, 'X'), B=-dy)
    return (fn.pure(HUB + 'OffsetByPixels', Location=fn.player_loc(), DX=(ox, 'ReturnValue'), DY=(oy, 'ReturnValue')), 'ReturnValue')


def frac(fn, getter):
    return (fn.h(getter, exec_=False), 'ReturnValue')


def ge(fn, a, b):
    return (fn.pure(KML + 'GreaterEqual_DoubleDouble', A=a, B=b), 'ReturnValue')


def le(fn, a, b):
    return (fn.pure(KML + 'LessEqual_DoubleDouble', A=a, B=b), 'ReturnValue')


def count_ge(fn, sid, n):
    c = fn.h('GetSetCount', exec_=False, SetId=sid)
    return (fn.pure(KML + 'GreaterEqual_IntInt', A=(c, 'ReturnValue'), B=n), 'ReturnValue')


def reduce_all(fn, seconds, exclude_self=False):
    n = fn.h('ReduceSkillCooldowns', Seconds=seconds)
    if exclude_self:
        wire(fcall(fn.g, INSTANCE_ID), 'ReturnValue', n, 'ExcludeItemInstance')
    return n


def make_n019(bp):
    # 4번째 공격마다 앞쪽(22·14px) 충격파: 반경 40px 위력의 75% + 바닥 균열 + 흙 빛살 + 타격감. 그로기 +30(C11)·공성 4세트 망치(C13) 대기
    member(bp, 'AtkN', T_INT, '0')
    fn, entry = function(bp, 'Hammer', [('Location', T_VECTOR)])
    within = fn.h('GetEnemiesWithin', exec_=False, Center=(entry, 'Location'), RadiusPixels=46)
    hit = fn.h('ApplyRelicDamageList', Targets=(within, 'ReturnValue'), Multiplier=1.2, Attribute='Physical', RelicId='N019', Kind='Extra', StunSeconds=0)
    loop, body = loop_over(fn, (hit, 'ReturnValue'))
    body.h('ForceGroggy', Target=(loop, 'ArrayElement'))
    finish(fn)
    fn, entry = function(bp, 'OnAttack', [('Direction', T_VECTOR)])
    setv(fn, 'AtkN', (fn.pure(KML + 'Add_IntInt', A=get(fn, 'AtkN'), B=1), 'ReturnValue'))
    m = fn.pure(KML + 'Percent_IntInt', A=get(fn, 'AtkN'), B=4)
    z = fn.pure(KML + 'EqualEqual_IntInt', A=(m, 'ReturnValue'), B=0)
    fn.branch((z, 'ReturnValue'))
    at = face_ahead(fn, 22, 14)
    req(fn.g.add_local_variable('At', T_VECTOR, ''), '지역 변수 At')
    sa = fn.g.add_set_local_variable_node('At'); fn.run(sa); wire(at[0], at[1], sa, 'At')
    at = (fn.g.add_get_local_variable_node('At'), 'At')
    b4 = fn.branch(count_ge(fn, 'S07', 4))
    hm = fn.v('HammerDrop', Location=at)
    fn.delegate(hm, 'OnImpact', 'Hammer')
    fn.prev = (b4, 'else')
    within = fn.h('GetEnemiesWithin', exec_=False, Center=at, RadiusPixels=40)
    hit = fn.h('ApplyRelicDamageList', Targets=(within, 'ReturnValue'), Multiplier=.75, Attribute='Physical', RelicId='N019', Kind='Extra', StunSeconds=0)
    loop, body = loop_over(fn, (hit, 'ReturnValue'))
    body.h('ApplyGroggy', Target=(loop, 'ArrayElement'), Amount=30)
    fn.v('GroundCrack', Location=fn.offset(at, 0, -6), Seconds=2)
    fn.v('Rays', Location=at, OffsetX=0, OffsetY=6, N=8, Length=30, Palette='earth', Duration=.3, Flat=.4)
    fn.v('FxRing', Location=at, OffsetX=0, OffsetY=4, R0=6, R1=40, Color='#c8b898', Duration=.35, N=16, Flat=.45)
    fn.v('Punch', Stop=.04, Shake=.12, Flash=0, FlashColor='#ffffff')
    finish(fn)
    subscribe_all(bp, [(ATTACK, 'OnAttack')])


def flow_fns(bp, me, kind_event, line, give_bar, give_amount, flag):
    """구리 찻잔·매듭 물주머니(relics_v7 N024·N025): 쓴 양이 물줄기로 차고(순환 2세트면 필요량 15, 아니면 30), 가득 차면 다른 바로 흘러가 회복.
    흘러간 쪽 표시(FlowA·FlowB)는 순환 물레(N026)가 둘 다 켜지면 돌림"""
    member(bp, 'Fill')
    fn, entry = function(bp, 'Arrive', [('Location', T_VECTOR)])
    if give_bar == 'Stamina':
        fn.h('RestorePlayerStamina', Amount=give_amount, RelicId=me)
    else:
        n = fcall(fn.g, '/Script/Action_RogueLike.ARResourceBlueprintLibrary.RestoreMana')
        fn.run(n); wire(fn.owner(), 'ReturnValue', n, 'Target'); val(n, 'Amount', give_amount)
        info = action(fn.g, 'Utilities|Struct|MakeARSourceInfo')
        val(info, 'Category', 'Relic'); val(info, 'SourceId', me)
        wire(info, 'ARSourceInfo', n, 'Source')
    finish(fn)
    fn, entry = function(bp, 'OnSpent', [('Amount', T_REAL)])
    need = fn.pure(KML + 'SelectFloat', A=15, B=30, bPickA=count_ge(fn, 'S09', 2))
    add = fn.pure(KML + 'Add_DoubleDouble', A=get(fn, 'Fill'), B=(entry, 'Amount'))
    setv(fn, 'Fill', (add, 'ReturnValue'))
    r = fn.pure(KML + 'Divide_DoubleDouble', A=get(fn, 'Fill'), B=(need, 'ReturnValue'))
    fn.v('SetHudFlowLine', Index=line, Fraction=(r, 'ReturnValue'))
    full = ge(fn, get(fn, 'Fill'), (need, 'ReturnValue'))
    fn.branch(full)
    setv(fn, 'Fill', 0)
    fn.v('SetHudFlowLine', Index=line, Fraction=0)
    fb = fn.v('FlowBar', From='Mana' if give_bar == 'Stamina' else 'Stamina', To=give_bar)
    fn.delegate(fb, 'OnArrive', 'Arrive')
    fn.h('AddRelicCounter', Key=flag, Delta=1, Max=1)
    finish(fn)
    subscribe_all(bp, [(kind_event, 'OnSpent')], lambda a: a.v('SetHudFlowLine', Index=line, Fraction=0),
                  lambda z: z.v('SetHudFlowLine', Index=line, Fraction=-1))


def make_n024(bp):
    # 마나를 쓰면 HUD 마나 바 밑 물줄기가 차고, 가득 차면 스태미나 바로 흘러가 스태미나 30
    flow_fns(bp, 'N024', '마나 씀', 0, 'Stamina', 30, 'S09.FlowA')


def make_n025(bp):
    # 스태미나를 쓰면 물줄기가 차고, 가득 차면 마나 바로 흘러가 마나 20
    flow_fns(bp, 'N025', '스태미나 씀', 1, 'Mana', 20, 'S09.FlowB')


def make_n026(bp):
    # 두 쪽이 한 번씩 흘러가면 물레가 돌며 3초간 쿨다운이 3배로 흐름. 순환 3세트: 그때 액티브 쿨다운 초기화. 4세트: 주변 물 파동(150%)(+ 마나 스킬 비용 0은 C10 대기)
    fn, entry = function(bp, 'WheelTick', [])
    a = fn.h('GetRelicCounter', exec_=False, Key='S09.FlowA')
    b = fn.h('GetRelicCounter', exec_=False, Key='S09.FlowB')
    both = fn.pure(KML + 'BooleanAND', A=(fn.pure(KML + 'Greater_IntInt', A=(a, 'ReturnValue'), B=0), 'ReturnValue'),
                   B=(fn.pure(KML + 'Greater_IntInt', A=(b, 'ReturnValue'), B=0), 'ReturnValue'))
    fn.branch((both, 'ReturnValue'))
    fn.h('AddRelicCounter', Key='S09.FlowA', Delta=-1, Max=1)
    fn.h('AddRelicCounter', Key='S09.FlowB', Delta=-1, Max=1)
    fn.h('SetCooldownFlowRate', Rate=3, Seconds=3)
    fn.v('SetPlayerMarkerTimed', Marker='N026', Seconds=3)
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=-4, R0=6, R1=26, Color='#9cd8ff', Duration=.4, N=16, Flat=.9)
    br3 = fn.branch(count_ge(fn, 'S09', 3))
    reduce_all(fn, 100000)
    fn.v('FloatText', Location=fn.player_loc(), OffsetX=0, OffsetY=-34, Sprite='Text_CdReset', Life=.8)
    rest = Fn(bp, fn.g, fn.prev[0], fn.prev[1]); rest._hub, rest._vfx, rest._owner = fn.hub(), fn.vfx(), fn.owner()
    b4 = rest.branch(count_ge(rest, 'S09', 4))
    wire(br3, 'else', b4, 'execute')
    rest.h('ApplyRelicAreaDamage', Center=rest.player_loc(), RadiusPixels=70, Multiplier=1.5, Attribute='Magic', RelicId='S09', Kind='Extra')
    rest.h('SetManaCostMultiplier', SourceId='S09', Multiplier=0, Seconds=3)
    rest.v('FxRing', Location=rest.player_loc(), OffsetX=0, OffsetY=4, R0=8, R1=70, Color='#6fb0f0', Duration=.45, N=24, Flat=.5)
    rest.v('Punch', Stop=.05, Shake=.15, Flash=0, FlashColor='#ffffff')
    finish(fn)
    subscribe_all(bp, [], chain(marker('N026', 1), ticker('WheelTick')), marker('N026', 0))


def make_n027(bp):
    # 마나·스태미나 모두 80% 이상이면 공격마다 물방울 탄(위력의 30%). 대가: 둘 중 하나라도 30% 이하면 받는 피해 +15%
    fn, entry = function(bp, 'OnAttack', [('Direction', T_VECTOR)])
    both = fn.pure(KML + 'BooleanAND', A=ge(fn, frac(fn, 'GetPlayerManaFraction'), .8), B=ge(fn, frac(fn, 'GetPlayerStaminaFraction'), .8))
    fn.branch((both, 'ReturnValue'))
    fn.v('FireWaterDrop', OffsetX=0, OffsetY=-8, Multiplier=.3, RelicId='N027')
    finish(fn)
    fn, entry = function(bp, 'CostTick', [])
    low = fn.pure(KML + 'BooleanOR', A=le(fn, frac(fn, 'GetPlayerManaFraction'), .3), B=le(fn, frac(fn, 'GetPlayerStaminaFraction'), .3))
    fn.h('SetPlayerStat', SourceId='N027.Cost', StatType='OverallDamageTakenIncrease', Value=15, bEnable=(low, 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [(ATTACK, 'OnAttack')], ticker('CostTick'),
                  lambda z: z.h('SetPlayerStat', SourceId='N027.Cost', StatType='OverallDamageTakenIncrease', Value=0, bEnable=False))


def make_n040(bp):
    # 체력 20% 넘게 남았으면 공격마다 체력 1%를 써서(혈맹 3세트의 쓴 피) 피해 +25%, 다음 무기 적중에 핏방울이 날아감
    member(bp, 'Drop', T_INT, '0')
    fn, entry = function(bp, 'OnAttack', [('Direction', T_VECTOR)])
    fn.branch((fn.pure(KML + 'Greater_DoubleDouble', A=hp(fn), B=.2), 'ReturnValue'))
    spent = fn.h('SpendPlayerHealth', Amount=(fn.pure(KML + 'Multiply_DoubleDouble', A=max_hp(fn), B=.01), 'ReturnValue'), MinRemain=1)
    fn.h('AddBloodSpent', Amount=(spent, 'ReturnValue'))
    setv(fn, 'Drop', 1)
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    d = fn.pure(KML + 'Greater_IntInt', A=get(fn, 'Drop'), B=0)
    both = fn.pure(KML + 'BooleanAND', A=(d, 'ReturnValue'), B=(hit, 'bWeapon'))
    fn.branch((both, 'ReturnValue'))
    setv(fn, 'Drop', 0)
    fn.v('LaunchOrb', From=fn.player_loc(), FromOffsetY=-8, To=(hit, 'Target'), Color='#e0302a', Size=2, Duration=.16, Height=6)
    finish(fn)
    fn, entry = function(bp, 'PowerTick', [])
    stat_ex(fn, 'N040', 'OverallDamageAmplification', 'Flat', 25, (fn.pure(KML + 'Greater_DoubleDouble', A=hp(fn), B=.2), 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [(ATTACK, 'OnAttack'), (HIT, 'OnHit')], ticker('PowerTick'), stat_ex_off('N040'))


def make_n042(bp):
    # 체력 40% 이하면 공격마다 핏빛 초승달(관통, 위력의 120%, 깊이 0)
    fn, entry = function(bp, 'OnAttack', [('Direction', T_VECTOR)])
    fn.branch(le(fn, hp(fn), .4))
    fn.v('FireCrescent', Multiplier=1.2, RelicId='N042')
    finish(fn)
    subscribe_all(bp, [(ATTACK, 'OnAttack')])


def make_n044(bp):
    # 액티브를 쓴 뒤 3초간 깊이 0 적중마다 먹 방울이 HUD로 날아가 다른 스킬 쿨다운 -0.3초
    fn, entry = function(bp, 'OnSkill', [('SkillId', T_NAME), ('ActiveRelicSlot', T_INT)])
    fn.branch((fn.pure(KML + 'Greater_IntInt', A=(entry, 'ActiveRelicSlot'), B=0), 'ReturnValue'))
    fn.h('StartTimerKey', Key='N044.Ink', Seconds=3)
    finish(fn)
    fn, entry = function(bp, 'InkArrive', [('Location', T_VECTOR)])
    reduce_all(fn, .3)
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    on = fn.h('IsTimerKeyActive', exec_=False, Key='N044.Ink')
    d0 = fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0)
    fn.branch((fn.pure(KML + 'BooleanAND', A=(on, 'ReturnValue'), B=(d0, 'ReturnValue')), 'ReturnValue'))
    ink = fn.v('InkToHud', From=fn.visual((hit, 'Target')), FromOffsetY=-8)
    fn.delegate(ink, 'OnArrive', 'InkArrive')
    finish(fn)
    subscribe_all(bp, [(SKILL, 'OnSkill'), (HIT, 'OnHit')])


def make_n046(bp):
    # 구르기 뒤 1.5초 이동 +30%, 그동안 적을 통과(발밑 바람 두 줄)
    fn, entry = function(bp, 'OnRollEnd', [])
    fn.h('ApplyPlayerStatTimed', SourceId='N046', StatType='MoveSpeed', Operation='AdditivePercent', Value=30, Seconds=1.5)
    fn.h('SetPlayerPassEnemies', Seconds=1.5)
    fn.v('SetPlayerMarkerTimed', Marker='N046', Seconds=1.5)
    finish(fn)
    subscribe_all(bp, [(ROLL_END, 'OnRollEnd')])


def make_n082(bp):
    # 액티브: 3초간 이동 +25%, 기절·속박 면역, 적을 통과, 닿은 적(18px, 적마다 0.6초)에 박차 불꽃 위력의 30%(깊이 0)
    fn, entry = function(bp, 'SpurTick', [])
    on = fn.h('IsTimerKeyActive', exec_=False, Key='N082')
    fn.branch((on, 'ReturnValue'))
    within = fn.h('GetEnemiesWithin', exec_=False, Center=fn.player_loc(), RadiusPixels=18)
    loop, body = loop_over(fn, (within, 'ReturnValue'))
    cd = body.h('TryTargetCooldown', Key='N082.Spur', Target=(loop, 'ArrayElement'), Seconds=.6)
    body.branch((cd, 'ReturnValue'))
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=.3, Attribute='Fire', RelicId='N082', Kind='Summon')
    body.v('FxShards', Location=body.visual((loop, 'ArrayElement')), OffsetX=0, OffsetY=-4, N=6, Color='#ffcf5a', Speed=50, Life=.25, Size=2, Gravity=0)
    finish(fn)

    def body_fn(fn):
        fn.h('StartTimerKey', Key='N082', Seconds=3)
        fn.h('ApplyPlayerStatTimed', SourceId='N082', StatType='MoveSpeed', Operation='AdditivePercent', Value=25, Seconds=3)
        fn.h('ApplyPlayerCCImmunity', Seconds=3, RelicId='N082')
        fn.h('SetPlayerPassEnemies', Seconds=3)
        fn.v('SetPlayerMarkerTimed', Marker='N082', Seconds=3)
    active(bp, body_fn)
    subscribe_all(bp, [], ticker('SpurTick'))


def make_n084(bp):
    # 액티브: 70px 안 적 50px 밀쳐내기 + 위력의 65%(깊이 0) + 마나 10 구슬 + 다른 스킬 쿨다운 -2초 + 고리·타격감
    def body_fn(fn):
        within = fn.h('GetEnemiesWithin', exec_=False, Center=fn.player_loc(), RadiusPixels=70)
        hit = fn.h('ApplyRelicDamageList', Targets=(within, 'ReturnValue'), Multiplier=.65, Attribute='Physical', RelicId='N084', Kind='Summon', StunSeconds=0)
        loop, b = loop_over(fn, (hit, 'ReturnValue'))
        b.h('KnockEnemy', Target=(loop, 'ArrayElement'), From=b.player_loc(), DistancePixels=50)
        fn.h('GainFromHud', From=fn.player_loc(), FromOffsetY=-6, Bar='Mana', Amount=10, Color='#6fb0f0', RelicId='N084')
        reduce_all(fn, 2, exclude_self=True)
        fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=-4, R0=6, R1=70, Color='#e8e2cf', Duration=.35, N=24, Flat=.6)
        fn.v('Punch', Stop=.04, Shake=.12, Flash=0, FlashColor='#ffffff')
    active(bp, body_fn)


def make_n116(bp):
    # 스태미나 30을 쓸 때마다 책장이 넘어가 다른 스킬 쿨다운 -2초 + 마나 20 구슬(옆의 책)
    member(bp, 'Page')
    fn, entry = function(bp, 'OnSpent', [('Amount', T_REAL)])
    setv(fn, 'Page', (fn.pure(KML + 'Add_DoubleDouble', A=get(fn, 'Page'), B=(entry, 'Amount')), 'ReturnValue'))
    fn.branch(ge(fn, get(fn, 'Page'), 30))
    setv(fn, 'Page', (fn.pure(KML + 'Subtract_DoubleDouble', A=get(fn, 'Page'), B=30), 'ReturnValue'))
    reduce_all(fn, 2)
    fn.h('GainFromHud', From=fn.player_loc(), FromOffsetY=-10, Bar='Mana', Amount=20, Color='#6fb0f0', RelicId='N116')
    fn.v('SpriteRise', Location=fn.player_loc(), OffsetX=-14, OffsetY=-6, Sprite='TurningPage', Duration=.5, RisePixels=6, bFlipBlink=True)
    fn.v('SetPlayerMarkerTimed', Marker='N116P', Seconds=.35)
    finish(fn)
    subscribe_all(bp, [('스태미나 씀', 'OnSpent')], marker('N116', 1), marker('N116', 0))


IDS = ['N019', 'N024', 'N025', 'N026', 'N027', 'N040', 'N042', 'N044', 'N046', 'N082', 'N084', 'N116']
BUILDERS = {'N019': make_n019, 'N024': make_n024, 'N025': make_n025, 'N026': make_n026, 'N027': make_n027, 'N040': make_n040, 'N042': make_n042,
            'N044': make_n044, 'N046': make_n046, 'N082': make_n082, 'N084': make_n084, 'N116': make_n116}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['Hammer', 'OnAttack', 'Arrive', 'OnSpent', 'WheelTick', 'CostTick', 'OnHit', 'PowerTick', 'OnSkill', 'InkArrive', 'OnRollEnd', 'SpurTick']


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
    u.log('[relic v6] 풀린 묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
