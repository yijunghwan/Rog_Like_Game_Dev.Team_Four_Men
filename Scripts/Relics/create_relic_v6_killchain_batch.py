"""유물 재설계 v6 구현 11단계: 처치 연쇄·사냥 축 BP를 만든다.

대상: N020 올가미 고리, N021 뼈 호루라기, N022 추적 렌즈, N023 포획 쇠뇌(액티브) + 사냥 2·4세트(S08), N049 안쪽 주머니, N099 붙잡는 현,
N105 삼면 별나침반(액티브), N106 향기 덫상자(액티브), N113 사슬 관, N132 트루흐 트루이스의 면도칼.
규칙·값은 재설계안 v6과 시연 HTML v16 코드(relics_v7 사냥·처치 연쇄, vfx_v11·v12·v13·v16) 그대로. 사냥감은 허브 기반(4단계 전부터 있음).
대기: 사냥 3세트(사냥감 모든 적중 치명 — 대상별 확정 치명 C6), N049 처치 동전 → HUD 아이콘·방 클리어 골드 → HUD 골드 구슬(C7, 골드 자체는 줌).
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
from create_relic_v6_lifesteal_batch import member, get, setv, active  # noqa: E402

CC = '/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl'
FORLOOP = '/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop'
ARRAY_LEN = '/Script/Engine.KismetArrayLibrary.Array_Length'
HIT = '플레이어 적중'
KILL = '플레이어 처치'
HURT = '플레이어 피격'


def depth0(fn, hit):
    return (fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0), 'ReturnValue')


def prey_cap(fn):
    c = fn.h('GetSetCount', exec_=False, SetId='S08')
    four = fn.pure(KML + 'GreaterEqual_IntInt', A=(c, 'ReturnValue'), B=4)
    return (fn.pure(KML + 'SelectInt', A=2, B=1, bPickA=(four, 'ReturnValue')), 'ReturnValue')


def cc(body, target, kind, seconds):
    n = fcall(body.g, CC)
    body.run(n)
    wire(target[0], target[1], n, 'Target'); val(n, 'CCType', kind); val(n, 'Duration', seconds); val(n, 'bAffectedByTenacity', 'false')
    return n


def first_living_prey(fn):
    preys = fn.h('GetPreys', exec_=False)
    return (fn.pure('/Script/Engine.KismetArrayLibrary.Array_Get', TargetArray=(preys, 'ReturnValue'), Index=0), 'Item')


# ---------------------------------------------------------------- 사냥 세트(S08)

def s08_set_fns(bp):
    """사냥 2세트(relics_v7 S08_2): 사냥감 처치 → 스태미나 가득 + 0.05초 뒤 다음 사냥감(없으면 260px 안 가까운 적)까지 돌진(무적, 잔상).
    사냥 4세트(S08_4): 사냥감 2명, 하나를 처치하면 다른 하나가 그 자리로 끌려옴(줄)."""
    fn, entry = function(bp, 'S08_Dash', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    dashing = fn.v('IsDashing', exec_=False)
    no = fn.pure(KML + 'Not_PreBool', A=(dashing, 'ReturnValue'))
    fn.branch((no, 'ReturnValue'))
    req(fn.g.add_local_variable('O', T_ACTOR, ''), '지역 변수 O')
    prey = first_living_prey(fn)
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=260)
    br = fn.branch(fn.is_valid(prey))
    s1 = fn.g.add_set_local_variable_node('O'); fn.run(s1); wire(prey[0], prey[1], s1, 'O')
    s2 = fn.g.add_set_local_variable_node('O'); wire(br, 'else', s2, 'execute'); wire(near, 'ReturnValue', s2, 'O')
    o = fn.g.add_get_local_variable_node('O')
    b2 = fn.branch(fn.is_valid((o, 'O')))
    wire(s2, 'then', b2, 'execute')
    to = fn.v('GetApproachPoint', exec_=False, Target=(o, 'O'), RX=16, RY=10)
    fn.v('DashPlayerTo', To=(to, 'ReturnValue'), Duration=.3, InvulnerableSeconds=.4, AfterColor='#c8a878', AfterInterval=.04)
    finish(fn)
    fn, entry = function(bp, 'S08_Kill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    was = fn.h('WasPrey', exec_=False, Target=(hit, 'Target'))
    fn.branch((was, 'ReturnValue'))
    br = fn.branch(fn.set_owner('S08', 2))
    fn.h('FillPlayerStamina', RelicId='S08')
    fn.v('PulseHud', Bar='Stamina', Seconds=.3)
    after = fn.v('After', Seconds=.05, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(after, 'Then', 'S08_Dash')
    # 4세트: 남은 사냥감이 그 자리로
    rest = Fn(bp, fn.g, after, 'then'); rest._hub, rest._vfx, rest._owner = fn.hub(), fn.vfx(), fn.owner()
    b4 = rest.branch(fn.set_owner('S08', 4))
    wire(br, 'else', b4, 'execute')
    other = first_living_prey(rest)
    rest.branch(rest.is_valid(other))
    rest.v('FxLine', From=rest.visual(other), To=rest.visual((hit, 'Target')), FromOffsetY=-6, ToOffsetY=-6, Color='#c8a878', Duration=.35, Step=3, Size=2)
    rest.h('PullEnemy', Target=other, Toward=rest.visual((hit, 'Target')), DistancePixels=10000)
    finish(fn)


S08_SUBS = [(KILL, 'S08_Kill')]


def make_n020(bp):
    # 처음 때린 적이 사냥감(올가미, 사냥 4세트면 2명). 사냥감을 깊이 0으로 맞힐 때마다 2초 이동 +15%
    s08_set_fns(bp)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    n = fn.pure(ARRAY_LEN, TargetArray=(fn.h('GetPreys', exec_=False), 'ReturnValue'))
    room = fn.pure(KML + 'Less_IntInt', A=(n, 'ReturnValue'), B=prey_cap(fn))
    isp = fn.h('IsPrey', exec_=False, Target=(hit, 'Target'))
    notp = fn.pure(KML + 'Not_PreBool', A=(isp, 'ReturnValue'))
    both = fn.pure(KML + 'BooleanAND', A=(room, 'ReturnValue'), B=(notp, 'ReturnValue'))
    br = fn.branch((both, 'ReturnValue'))
    mk = fn.h('MarkPrey', Target=(hit, 'Target'), Cap=prey_cap(fn))
    rest = Fn(bp, fn.g, mk, 'then'); rest._hub, rest._vfx, rest._owner = fn.hub(), fn.vfx(), fn.owner()
    isp2 = rest.h('IsPrey', exec_=False, Target=(hit, 'Target'))
    ok = rest.pure(KML + 'BooleanAND', A=(isp2, 'ReturnValue'), B=depth0(rest, hit))
    b2 = rest.branch((ok, 'ReturnValue'))
    wire(br, 'else', b2, 'execute')
    rest.h('ApplyPlayerStatTimed', SourceId='N020', StatType='MoveSpeed', Operation='AdditivePercent', Value=15, Seconds=2)
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')] + S08_SUBS)


def make_n021(bp):
    # 사냥감 처치 → 2초 공격 속도 +25% + 고리, 올가미가 320px 안 가장 가까운 적에게 날아가 새 사냥감
    s08_set_fns(bp)
    fn, entry = function(bp, 'Snared', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('MarkPrey', Target=(entry, 'Target'), Cap=prey_cap(fn))
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    was = fn.h('WasPrey', exec_=False, Target=(hit, 'Target'))
    fn.branch((was, 'ReturnValue'))
    fn.h('ApplyPlayerStatTimed', SourceId='N021', StatType='AttackSpeed', Operation='AdditivePercent', Value=25, Seconds=2)
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=-4, R0=4, R1=20, Color='#e8e2cf', Duration=.25, N=10)
    o = fn.h('GetNearestEnemy', exec_=False, From=fn.visual((hit, 'Target')), RangePixels=320, Exclude=(hit, 'Target'))
    fn.branch(fn.is_valid((o, 'ReturnValue')))
    sn = fn.v('SnareFly', From=fn.visual((hit, 'Target')), To=(o, 'ReturnValue'))
    fn.delegate(sn, 'OnArrive', 'Snared')
    finish(fn)
    subscribe_all(bp, [(KILL, 'OnKill')] + S08_SUBS)


def make_n022(bp):
    # 사냥감에게 주는 피해 +30%(사냥감이 받는 피해 +30%) + 사냥감 옆 렌즈 반짝임
    s08_set_fns(bp)
    fn, entry = function(bp, 'LensTick', [])
    preys = fn.h('GetPreys', exec_=False)
    loop, body = loop_over(fn, (preys, 'ReturnValue'))
    body.h('ApplyEnemyStatTimed', Target=(loop, 'ArrayElement'), SourceId='N022', StatType='OverallDamageTakenIncrease', Operation='Flat', Value=30, Seconds=.2)
    finish(fn)
    subscribe_all(bp, S08_SUBS, chain(marker('N022', 1), ticker('LensTick')), marker('N022', 0))


def make_n023(bp):
    # 액티브: 사냥감(없으면 260px 안 가까운 적)에게 포획 쇠뇌 — 사냥감이면 위력의 200%(깊이 0) + 2초 속박(바닥 사슬), 아니면 사냥감이 됨
    s08_set_fns(bp)
    member(bp, 'Was', T_INT, '0')
    fn, entry = function(bp, 'BoltHit', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    w = fn.pure(KML + 'Greater_IntInt', A=get(fn, 'Was'), B=0)
    br = fn.branch((w, 'ReturnValue'))
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=2, Attribute='Physical', RelicId='N023', Kind='Summon')
    cc(fn, (entry, 'Target'), 'Root', 2.0)
    other = Fn(bp, fn.g, br, 'else'); other._hub = fn.hub()
    other.h('MarkPrey', Target=(entry, 'Target'), Cap=prey_cap(other))
    finish(fn)

    def body(fn):
        prey = first_living_prey(fn)
        near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=260)
        sel_valid = fn.is_valid(prey)
        br = fn.branch(sel_valid)
        isp = fn.h('IsPrey', exec_=False, Target=prey)
        conv = fn.pure(KML + 'SelectInt', A=1, B=0, bPickA=(isp, 'ReturnValue'))
        setv(fn, 'Was', (conv, 'ReturnValue'))
        cb = fn.v('CaptureBolt', Target=prey, bWasPrey=(isp, 'ReturnValue'))
        fn.delegate(cb, 'OnArrive', 'BoltHit')
        # 사냥감이 없으면 가까운 적(사냥감 아님)
        alt = Fn(bp, fn.g, br, 'else'); alt._hub, alt._vfx, alt._owner = fn.hub(), fn.vfx(), fn.owner()
        alt.branch(alt.is_valid((near, 'ReturnValue')))
        setv(alt, 'Was', 0)
        cb2 = alt.v('CaptureBolt', Target=(near, 'ReturnValue'), bWasPrey=False)
        alt.delegate(cb2, 'OnArrive', 'BoltHit')
        fn._alt = alt
    fn, end = active(bp, body)
    wire(fn._alt.prev[0], fn._alt.prev[1], end, 'execute')
    subscribe_all(bp, S08_SUBS)


def make_n049(bp):
    # 처치마다 동전(최대 5, 허리 둘레를 돎). 맞으면 동전이 튀어 무작위 적을 때리고(개당 위력의 30%), 남은 동전은 방 클리어 때 골드(개당 5)
    member(bp, 'Coin', T_INT, '0')

    def show(fn):
        f = fn.pure(KML + 'Conv_IntToDouble', InInt=get(fn, 'Coin'))
        fn.v('SetPlayerMarkerValue', Marker='N049', Value=(f, 'ReturnValue'))
        fn.v('SetHudCounter', Count=get(fn, 'Coin'), bOn=(fn.pure(KML + 'Greater_IntInt', A=get(fn, 'Coin'), B=0), 'ReturnValue'))
    fn, entry = function(bp, 'CoinHit', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.branch(fn.is_valid((entry, 'Target')))
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.3, Attribute='Physical', RelicId='N049', Kind='Extra')
    fn.v('FxShards', Location=fn.visual((entry, 'Target')), OffsetX=0, OffsetY=-6, N=4, Color='#f2c04a', Speed=40, Life=.2, Size=2, Gravity=0)
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    lt = fn.pure(KML + 'Less_IntInt', A=get(fn, 'Coin'), B=5)
    fn.branch((lt, 'ReturnValue'))
    setv(fn, 'Coin', (fn.pure(KML + 'Add_IntInt', A=get(fn, 'Coin'), B=1), 'ReturnValue'))
    show(fn)
    fn.v('LaunchOrbToHudIcon', From=fn.visual((break_hit(fn, entry), 'Target')), FromOffsetY=-8, Color='#f2c04a', Size=2, Duration=.45, Height=18)
    finish(fn)
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    has = fn.pure(KML + 'Greater_IntInt', A=get(fn, 'Coin'), B=0)
    fn.branch((has, 'ReturnValue'))
    req(fn.g.add_local_variable('N', T_INT, '0'), '지역 변수 N')
    sn = fn.g.add_set_local_variable_node('N'); fn.run(sn); wire(*get(fn, 'Coin'), sn, 'N')
    setv(fn, 'Coin', 0)
    show(fn)
    loop = fn.g.add_macro_node(FORLOOP)
    fn.run(loop, 'Completed', 'execute')
    val(loop, 'FirstIndex', 0)
    last = fn.pure(KML + 'Subtract_IntInt', A=(fn.g.add_get_local_variable_node('N'), 'N'), B=1)
    wire(last, 'ReturnValue', loop, 'LastIndex')
    body = Fn(bp, fn.g, loop, 'LoopBody'); body._hub, body._vfx, body._owner = fn.hub(), fn.vfx(), fn.owner()
    o = body.h('GetRandomEnemy', exec_=False)
    body.branch(body.is_valid((o, 'ReturnValue')))
    idx = body.pure(KML + 'Conv_IntToDouble', InInt=(loop, 'Index'))
    dur = body.pure(KML + 'Add_DoubleDouble', B=(body.pure(KML + 'Multiply_DoubleDouble', A=(idx, 'ReturnValue'), B=.04), 'ReturnValue'), A=.3)
    orb = body.v('LaunchOrb', From=body.player_loc(), FromOffsetY=-8, To=(o, 'ReturnValue'), Color='#f2c04a', Size=2, Duration=(dur, 'ReturnValue'), Height=20)
    body.delegate(orb, 'OnArrive', 'CoinHit')
    finish(fn)
    fn, entry = function(bp, 'OnClear', [])
    has = fn.pure(KML + 'Greater_IntInt', A=get(fn, 'Coin'), B=0)
    fn.branch((has, 'ReturnValue'))
    fn.h('GrantGold', Amount=(fn.pure(KML + 'Multiply_IntInt', A=get(fn, 'Coin'), B=5), 'ReturnValue'))
    setv(fn, 'Coin', 0)
    show(fn)
    finish(fn)
    subscribe_all(bp, [(KILL, 'OnKill'), (HURT, 'OnHurt'), ('방 클리어', 'OnClear')], lambda a: a.v('SetPlayerMarkerValue', Marker='N049', Value=0),
                  chain(lambda z: z.v('SetPlayerMarkerValue', Marker='N049', Value=0), lambda z: z.v('RemoveHudCounter')))


def make_n099(bp):
    # 새 적을 깊이 0으로 때리면 현으로 1초 묶고 140px 안 가까운 적과 연결(5초, 점선). 연결된 적이 죽으면 다른 적이 그 자리로 끌려옴
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(depth0(fn, hit))
    first = fn.h('TryTargetCooldown', Key='N099.Strung', Target=(hit, 'Target'), Seconds=100000)
    fn.branch((first, 'ReturnValue'))
    cc(fn, (hit, 'Target'), 'Root', 1.0)
    o = fn.h('GetNearestEnemy', exec_=False, From=fn.visual((hit, 'Target')), RangePixels=140, Exclude=(hit, 'Target'))
    fn.branch(fn.is_valid((o, 'ReturnValue')))
    fn.v('AddEnemyLink', Key='N099', A=(hit, 'Target'), B=(o, 'ReturnValue'), Seconds=5, bDraw=True)
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    parts = fn.v('PopLinkedPartners', Key='N099', Dead=(hit, 'Target'))
    loop, body = loop_over(fn, (parts, 'ReturnValue'))
    body.v('FxLine', From=body.visual((loop, 'ArrayElement')), To=body.visual((hit, 'Target')), FromOffsetY=-6, ToOffsetY=-6, Color='#f2e6b8', Duration=.3, Step=3, Size=1)
    body.h('PullEnemy', Target=(loop, 'ArrayElement'), Toward=body.visual((hit, 'Target')), DistancePixels=10000)
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit'), (KILL, 'OnKill')])


def make_n105(bp):
    # 액티브: 320px 안 가까운 적 3명에게 별 표식. 표식 적이 죽으면 남은 표식 적에게 별똥별(위력의 80%), 모두 죽으면 쿨다운 초기화
    member(bp, 'Skill', T_NAME, '')
    fn, entry = function(bp, 'StarHit', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.8, Attribute='Magic', RelicId='N105', Kind='Extra')
    fn.v('FxRing', Location=fn.visual((entry, 'Target')), OffsetX=0, OffsetY=-6, R0=4, R1=16, Color='#ffe9b0', Duration=.25, N=10)
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    pop = fn.v('PopLinkedPartners', Key='N105', Dead=(hit, 'Target'))
    fn.branch((pop, 'bFound'))
    n = fn.pure(ARRAY_LEN, TargetArray=(pop, 'ReturnValue'))
    some = fn.pure(KML + 'Greater_IntInt', A=(n, 'ReturnValue'), B=0)
    br = fn.branch((some, 'ReturnValue'))
    fn.v('AddEnemyGroup', Key='N105', Targets=(pop, 'ReturnValue'), Seconds=100000)
    loop, body = loop_over(fn, (pop, 'ReturnValue'))
    sf = body.v('StarFall', Target=(loop, 'ArrayElement'))
    body.delegate(sf, 'OnArrive', 'StarHit')
    none = Fn(bp, fn.g, br, 'else'); none._hub, none._vfx, none._owner = fn.hub(), fn.vfx(), fn.owner()
    cd = fcall(fn.g, '/Script/Action_RogueLike.ARLoadoutItemInstance.SetItemSkillCooldown')
    none.run(cd); wire(*get(none, 'Skill'), cd, 'SkillId'); val(cd, 'CooldownSeconds', 0)
    none.v('FloatText', Location=none.player_loc(), OffsetX=0, OffsetY=-34, Sprite='Text_CdResetGold', Life=.8)
    finish(fn)

    def body(fn):
        setv(fn, 'Skill', (fn.prev[0], 'SkillId'))  # 실행 이벤트의 스킬 이름(쿨다운 초기화용)
        stars = fn.h('GetNearestEnemies', exec_=False, From=fn.player_loc(), Count=3, RangePixels=320)
        fn.v('AddEnemyGroup', Key='N105', Targets=(stars, 'ReturnValue'), Seconds=100000)
        loop, b = loop_over(fn, (stars, 'ReturnValue'))
        b.h('MarkTarget', Key='N105.Star', Target=(loop, 'ArrayElement'), Seconds=100000)
        b.v('FxFlash', Location=b.visual((loop, 'ArrayElement')), OffsetX=0, OffsetY=-6, RX=8, RY=8, Color='#ffe9b0', Duration=.2)
    active(bp, body)
    subscribe_all(bp, [(KILL, 'OnKill')], marker('N105', 1), marker('N105', 0))


def make_n106(bp):
    # 액티브: 240px 안 가까운 적 발밑(없으면 앞쪽 80·60px)에 덫상자 → 1초간 110px 안 적을 끌어모은 뒤 터짐(46px, 위력의 70% + 1초 속박)
    fn, entry = function(bp, 'Burst', [('Location', T_VECTOR)])
    within = fn.h('GetEnemiesWithin', exec_=False, Center=(entry, 'Location'), RadiusPixels=46)
    hit = fn.h('ApplyRelicDamageList', Targets=(within, 'ReturnValue'), Multiplier=.7, Attribute='Physical', RelicId='N106', Kind='Summon', StunSeconds=0)
    loop, body = loop_over(fn, (hit, 'ReturnValue'))
    cc(body, (loop, 'ArrayElement'), 'Root', 1.0)
    finish(fn)

    def body(fn):
        e = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=240)
        face = fn.h('GetPlayerFacing', exec_=False)
        bf = fn.pure(KML + 'BreakVector', InVec=(face, 'ReturnValue'))
        dx = fn.pure(KML + 'Multiply_DoubleDouble', A=(bf, 'Y'), B=80)
        dy = fn.pure(KML + 'Multiply_DoubleDouble', A=(bf, 'X'), B=-60)
        ahead = fn.pure(HUB + 'OffsetByPixels', Location=fn.player_loc(), DX=(dx, 'ReturnValue'), DY=(dy, 'ReturnValue'))
        at = fn.offset(fn.visual((e, 'ReturnValue')), 0, 6)
        loc = fn.pure(KML + 'SelectVector', A=at, B=(ahead, 'ReturnValue'), bPickA=fn.is_valid((e, 'ReturnValue')))
        tb = fn.v('TrapBox', Location=(loc, 'ReturnValue'))
        fn.delegate(tb, 'OnBurst', 'Burst')
    active(bp, body)


def make_n113(bp):
    # 깊이 0 적중한 적과 100px 안 주변 2명을 사슬로 묶어 30px 끌어모음(4초에 한 번, 4초). 묶인 적 하나가 죽으면 나머지가 1초 기절 + 위력의 100%
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(depth0(fn, hit))
    cd = fn.h('TryCooldown', Key='N113', Seconds=4)
    fn.branch((cd, 'ReturnValue'))
    near = fn.h('GetNearestEnemies', exec_=False, From=fn.visual((hit, 'Target')), Count=3, RangePixels=100)
    # 가까운 3명에는 맞은 적 자신이 들어가므로 묶음에 함께 넣고, 끌어당김은 자신 제외(PullEnemy가 거리 0이면 움직이지 않음)
    n = fn.pure(ARRAY_LEN, TargetArray=(near, 'ReturnValue'))
    some = fn.pure(KML + 'GreaterEqual_IntInt', A=(n, 'ReturnValue'), B=2)
    fn.branch((some, 'ReturnValue'))
    fn.v('AddEnemyGroup', Key='N113', Targets=(near, 'ReturnValue'), Seconds=4)
    loop, body = loop_over(fn, (near, 'ReturnValue'))
    body.h('PullEnemy', Target=(loop, 'ArrayElement'), Toward=body.visual((hit, 'Target')), DistancePixels=30)
    fn.v('FxRing', Location=fn.visual((hit, 'Target')), OffsetX=0, OffsetY=-4, R0=4, R1=22, Color='#c8c8d8', Duration=.3, N=12)
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    pop = fn.v('PopLinkedPartners', Key='N113', Dead=(hit, 'Target'))
    fn.branch((pop, 'bFound'))
    loop, body = loop_over(fn, (pop, 'ReturnValue'))
    cc(body, (loop, 'ArrayElement'), 'Stun', 1.0)
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=1, Attribute='Physical', RelicId='N113', Kind='Extra')
    body.v('FxShards', Location=body.visual((loop, 'ArrayElement')), OffsetX=0, OffsetY=-6, N=8, Color='#c8c8d8', Speed=60, Life=.3, Size=2, Gravity=0)
    fn.v('Punch', Stop=.05, Shake=.15, Flash=0, FlashColor='#ffffff')
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit'), (KILL, 'OnKill')])


def make_n132(bp):
    # 처치하면 260px 안 가장 가까운 적에게 자동 돌진해 벰(돌진 중 무적), 연쇄 상한 없음·연쇄마다 위력 +20%. 끝나면 칼날 파동(밀쳐냄 40px, 무적 0.5초)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.v('RazorFrom', Dead=(hit, 'Target'))
    finish(fn)
    subscribe_all(bp, [(KILL, 'OnKill')])


IDS = ['N020', 'N021', 'N022', 'N023', 'N049', 'N099', 'N105', 'N106', 'N113', 'N132']
BUILDERS = {'N020': make_n020, 'N021': make_n021, 'N022': make_n022, 'N023': make_n023, 'N049': make_n049, 'N099': make_n099,
            'N105': make_n105, 'N106': make_n106, 'N113': make_n113, 'N132': make_n132}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['S08_Dash', 'S08_Kill', 'OnHit', 'Snared', 'OnKill', 'LensTick', 'BoltHit', 'CoinHit', 'OnHurt', 'OnClear', 'StarHit', 'Burst']


def main():
    E.BUILDERS.update(BUILDERS)
    S.GRAPHS[:] = GRAPHS
    only = [a.split('=', 1)[1].split(',') for a in sys.argv if a.startswith('--only=')]
    for key in (only[0] if only else IDS):
        req(key in ROWS, '목록에 없음: ' + key)
        row = ROWS[key]
        bp = E.build(row)
        S.check_graphs(bp, key)
        E.swap_definition(row, bp)
        u.log('[relic v6] ' + key + ' ok')
    u.log('[relic v6] 처치 연쇄 묶음 완료')


if __name__ == '__main__':
    main()
