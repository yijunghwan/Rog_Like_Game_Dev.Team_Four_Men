"""유물 재설계 v6: 공용 훅(사용자 허락 2026-11-29)으로 풀린 1묶음 BP를 만든다.

대상: N016 철제 쐐기, N017 돌 추, N018 공성종(+공성 3세트 연쇄), N034 낡은 악보통, N053 납작한 납탄, N054 깨진 석판, N064 숨 고르는 방울,
N065 붉은 눈 바늘, N072 잠잠한 분필, N094 모래 없는 시계종, N100 푸른 봉인패, N107 마나 도가니(액티브).
공성 2세트(그로기 적 받는 피해 1.5배·그로기 시간 2배)와 사냥 3세트(사냥감 확정 치명)는 허브가 세트 수로 자동.
규칙·값은 재설계안 v6과 시연 HTML v16 코드(relics_v7, vfx_v12·v14) 그대로. 그로기 게이지는 보스에만 있다(게임 설계).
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
from create_relic_v6_lifesteal_batch import member, get, setv, active, max_hp  # noqa: E402

HIT = '플레이어 적중'
GAME_TIME = '/Script/Engine.KismetSystemLibrary.GetGameTimeInSeconds'


def depth0(fn, hit):
    return (fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0), 'ReturnValue')


def make_n016(bp):
    # 같은 적을 연속으로 때릴수록 금이 커지며 그로기 +25%씩(최대 +125%) — 허브 쐐기 규칙
    subscribe_all(bp, [], chain(lambda a: a.h('SetWedgeRule', bOn=True), marker('N016', 1)),
                  chain(lambda z: z.h('SetWedgeRule', bOn=False), marker('N016', 0)))


def make_n017(bp):
    # 그로기 적을 깊이 0으로 때리면 0.06초 뒤 위력의 40% 추가 + 돌먼지
    fn, entry = function(bp, 'Thud', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.branch(fn.is_valid((entry, 'Target')))
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.4, Attribute='Physical', RelicId='N017', Kind='Extra')
    fn.v('FxShards', Location=fn.visual((entry, 'Target')), OffsetX=0, OffsetY=8, N=8, Color='#a89878', Speed=50, Life=.35, Size=2, Gravity=60)
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    g = fn.h('IsGroggy', exec_=False, Target=(hit, 'Target'))
    fn.branch((fn.pure(KML + 'BooleanAND', A=depth0(fn, hit), B=(g, 'ReturnValue')), 'ReturnValue'))
    after = fn.v('After', Seconds=.06, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(after, 'Then', 'Thud')
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')])


def make_n018(bp):
    # 적이 그로기에 빠지면 종이 울려(고리 70px) 주변 적(그로기 아닌) 그로기 +30. 공성 3세트: 종소리로 그로기에 빠진 적도 종을 울림
    fn, entry = function(bp, 'OnGroggy', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    by = fn.h('IsTargetMarked', exec_=False, Key='N018.ByBell', Target=(entry, 'Target'))
    c = fn.h('GetSetCount', exec_=False, SetId='S07')
    chain_ok = fn.pure(KML + 'GreaterEqual_IntInt', A=(c, 'ReturnValue'), B=3)
    skip = fn.pure(KML + 'BooleanAND', A=(by, 'ReturnValue'), B=(fn.pure(KML + 'Not_PreBool', A=(chain_ok, 'ReturnValue')), 'ReturnValue'))
    fn.branch((fn.pure(KML + 'Not_PreBool', A=(skip, 'ReturnValue')), 'ReturnValue'))
    fn.v('SiegeBell', Target=(entry, 'Target'))
    near = fn.h('GetEnemiesWithin', exec_=False, Center=fn.visual((entry, 'Target')), RadiusPixels=70, Exclude=None)
    loop, body = loop_over(fn, (near, 'ReturnValue'))
    me = body.pure('/Script/Engine.KismetMathLibrary.EqualEqual_ObjectObject', A=(loop, 'ArrayElement'), B=(entry, 'Target'))
    gg = body.h('IsGroggy', exec_=False, Target=(loop, 'ArrayElement'))
    either = body.pure(KML + 'BooleanOR', A=(me, 'ReturnValue'), B=(gg, 'ReturnValue'))
    body.branch((body.pure(KML + 'Not_PreBool', A=(either, 'ReturnValue')), 'ReturnValue'))
    body.h('ApplyRelicFlatDamage', Target=(loop, 'ArrayElement'), Amount=1, Attribute='Physical', RelicId='N018', Kind='Plain')
    ok = body.h('ApplyGroggy', Target=(loop, 'ArrayElement'), Amount=30)
    now_g = body.h('IsGroggy', exec_=False, Target=(loop, 'ArrayElement'))
    body.branch((now_g, 'ReturnValue'))
    body.h('MarkTarget', Key='N018.ByBell', Target=(loop, 'ArrayElement'), Seconds=1)
    finish(fn)
    subscribe_all(bp, [('적 그로기', 'OnGroggy')])


def make_n034(bp):
    # 음표 4 이상이면 다음 마나 스킬 비용 0, 그 스킬이 음표를 모두 씀(화음 수정이면 음파)
    fn, entry = function(bp, 'ScoreTick', [])
    n = fn.h('GetNoteCount', exec_=False)
    fn.h('SetNextManaSkillFree', SourceId='N034', bOn=(fn.pure(KML + 'GreaterEqual_IntInt', A=(n, 'ReturnValue'), B=4), 'ReturnValue'))
    finish(fn)
    fn, entry = function(bp, 'OnFree', [('Amount', T_REAL)])
    n = fn.h('GetNoteCount', exec_=False)
    fn.branch((fn.pure(KML + 'GreaterEqual_IntInt', A=(n, 'ReturnValue'), B=4), 'ReturnValue'))
    fn.h('UseNotes')
    finish(fn)
    subscribe_all(bp, [('무료 마나 스킬', 'OnFree')], ticker('ScoreTick'), lambda z: z.h('SetNextManaSkillFree', SourceId='N034', bOn=False))


def make_n053(bp):
    # 1.5초 쉬었다 치면 위력 +60%, 그로기 2배(허브 선제 일격 규칙) — 그 한 방에 고리·납 조각·타격감
    fn, entry = function(bp, 'OnLead', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.v('FxRing', Location=(entry, 'Location'), OffsetX=0, OffsetY=8, R0=4, R1=22, Color='#8a8a96', Duration=.3, N=12, Flat=.4)
    fn.v('FxShards', Location=(entry, 'Location'), OffsetX=0, OffsetY=6, N=8, Color='#6a6a76', Speed=50, Life=.3, Size=2, Gravity=80)
    fn.v('Punch', Stop=.05, Shake=.1, Flash=0, FlashColor='#ffffff')
    finish(fn)
    subscribe_all(bp, [('선제 적중', 'OnLead')], chain(lambda a: a.h('SetLeadHitRule', bOn=True), marker('N053', 1)),
                  chain(lambda z: z.h('SetLeadHitRule', bOn=False), marker('N053', 0)))


def make_n054(bp):
    # 체력이 가득 찬 적의 첫 적중은 확정 치명(그 적의 첫 치명에 돌 조각)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch((hit, 'bCritical'))
    first = fn.h('TryTargetCooldown', Key='N054.Fx', Target=(hit, 'Target'), Seconds=100000)
    fn.branch((first, 'ReturnValue'))
    fn.v('FxShards', Location=fn.visual((hit, 'Target')), OffsetX=0, OffsetY=-10, N=8, Color='#b8b0a0', Speed=70, Life=.3, Size=2, Gravity=0)
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')], lambda a: a.h('SetForceCritFullHealth', SourceId='N054', bOn=True),
                  lambda z: z.h('SetForceCritFullHealth', SourceId='N054', bOn=False))


def make_n064(bp):
    # 4초 무피격이고 지난 무료 뒤 4초가 지났으면 방울이 울리고 다음 마나 스킬 비용 0
    member(bp, 'BreathAt', T_REAL, '-99')
    member(bp, 'BellOn', T_INT, '0')
    fn, entry = function(bp, 'BellTick', [])
    quiet = fn.pure(KML + 'GreaterEqual_DoubleDouble', A=(fn.h('GetSecondsSincePlayerHurt', exec_=False), 'ReturnValue'), B=4)
    since = fn.pure(KML + 'Subtract_DoubleDouble', A=(fn.pure(GAME_TIME), 'ReturnValue'), B=get(fn, 'BreathAt'))
    rested = fn.pure(KML + 'GreaterEqual_DoubleDouble', A=(since, 'ReturnValue'), B=4)
    ready = fn.pure(KML + 'BooleanAND', A=(quiet, 'ReturnValue'), B=(rested, 'ReturnValue'))
    fn.h('SetNextManaSkillFree', SourceId='N064', bOn=(ready, 'ReturnValue'))
    was = fn.pure(KML + 'Greater_IntInt', A=get(fn, 'BellOn'), B=0)
    rise = fn.pure(KML + 'BooleanAND', A=(ready, 'ReturnValue'), B=(fn.pure(KML + 'Not_PreBool', A=(was, 'ReturnValue')), 'ReturnValue'))
    br = fn.branch((rise, 'ReturnValue'))
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=12, OffsetY=-12, R0=2, R1=10, Color='#e8e2cf', Duration=.3, N=8)
    rest = Fn(bp, fn.g, fn.prev[0], fn.prev[1]); rest._hub, rest._vfx, rest._owner = fn.hub(), fn.vfx(), fn.owner()
    v = rest.pure(KML + 'SelectInt', A=1, B=0, bPickA=(ready, 'ReturnValue'))
    s = rest.g.add_set_member_variable_node('BellOn'); rest.run(s); wire(v, 'ReturnValue', s, 'BellOn')
    wire(br, 'else', s, 'execute')
    f = rest.pure(KML + 'Conv_IntToDouble', InInt=get(rest, 'BellOn'))
    rest.v('SetPlayerMarkerValue', Marker='N064', Value=(f, 'ReturnValue'))
    finish(fn)
    fn, entry = function(bp, 'OnFree', [('Amount', T_REAL)])
    fn.branch((fn.pure(KML + 'Greater_IntInt', A=get(fn, 'BellOn'), B=0), 'ReturnValue'))
    setv(fn, 'BreathAt', (fn.pure(GAME_TIME), 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [('무료 마나 스킬', 'OnFree')], ticker('BellTick'),
                  chain(lambda z: z.h('SetNextManaSkillFree', SourceId='N064', bOn=False), lambda z: z.v('SetPlayerMarkerValue', Marker='N064', Value=0)))


def make_n065(bp):
    # 치명이 급소 표식(4초, 바늘)을 남기고, 표식 적의 적중은 확정 치명(표식이 이어짐)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch((hit, 'bCritical'))
    fn.h('MarkTarget', Key='N065.Weak', Target=(hit, 'Target'), Seconds=4)
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')], chain(lambda a: a.h('SetForceCritMark', MarkKey='N065.Weak', bOn=True), marker('N065', 1)),
                  chain(lambda z: z.h('SetForceCritMark', MarkKey='N065.Weak', bOn=False), marker('N065', 0)))


def make_n072(bp):
    # 마나가 바닥나면(1초 간격) 분필 선이 그려지며 3초간 마나 스킬 비용 절반
    fn, entry = function(bp, 'ChalkTick', [])
    low = fn.pure(KML + 'Less_DoubleDouble', A=(fn.h('GetPlayerManaFraction', exec_=False), 'ReturnValue'), B=.01)
    on = fn.h('IsTimerKeyActive', exec_=False, Key='N072')
    fn.branch((fn.pure(KML + 'BooleanAND', A=(low, 'ReturnValue'), B=(fn.pure(KML + 'Not_PreBool', A=(on, 'ReturnValue')), 'ReturnValue')), 'ReturnValue'))
    cd = fn.h('TryCooldown', Key='N072.Cd', Seconds=1)
    fn.branch((cd, 'ReturnValue'))
    fn.h('StartTimerKey', Key='N072', Seconds=3)
    fn.h('SetManaCostMultiplier', SourceId='N072', Multiplier=.5, Seconds=3)
    fn.v('SetPlayerMarkerTimed', Marker='N072', Seconds=3)
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=12, R0=4, R1=20, Color='#e8e8f0', Duration=.3, N=12, Flat=.4)
    finish(fn)
    subscribe_all(bp, [], ticker('ChalkTick'))


def make_n094(bp):
    # 5초 무피격이면 '정적': 다음 피격 무효 + 무효로 한 피해만큼 보호막
    fn, entry = function(bp, 'OnNull', [('Amount', T_REAL)])
    pct = fn.pure(KML + 'Divide_DoubleDouble', A=(fn.pure(KML + 'Multiply_DoubleDouble', A=(entry, 'Amount'), B=100), 'ReturnValue'), B=max_hp(fn))
    gain(fn, (pct, 'ReturnValue'), 'N094')
    fn.v('FloatText', Location=fn.player_loc(), OffsetX=0, OffsetY=-30, Sprite='Text_Still', Life=.6)
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=-4, R0=18, R1=6, Color='#e8e2cf', Duration=.35, N=14)
    finish(fn)
    subscribe_all(bp, [('피격 무효', 'OnNull')], lambda a: a.h('SetQuietNullify', bOn=True, QuietSeconds=5),
                  lambda z: z.h('SetQuietNullify', bOn=False, QuietSeconds=5))


def make_n100(bp):
    # 방마다 3번 기절·속박을 대신 깨지며 무효('면역', HUD 숫자). 깨질 때 보호막 10% + 봉인패 조각
    fn, entry = function(bp, 'Refill', [])
    fn.h('SetCCBlockCharges', Charges=3)
    fn.v('SetHudCounter', Count=3, bOn=True)
    finish(fn)
    fn, entry = function(bp, 'OnBlock', [('Amount', T_REAL)])
    gain(fn, 10, 'N100')
    fn.v('SpriteRise', Location=fn.player_loc(), OffsetX=-12, OffsetY=-10, Sprite='SealTablet', Duration=.4, RisePixels=6, bFlipBlink=False)
    fn.v('FxShards', Location=fn.player_loc(), OffsetX=-12, OffsetY=-10, N=8, Color='#6f9cf0', Speed=60, Life=.35, Size=2, Gravity=0)
    fn.v('FloatText', Location=fn.player_loc(), OffsetX=0, OffsetY=-30, Sprite='Text_Immune', Life=.6)
    left = fn.h('GetCCBlockCharges', exec_=False)
    fn.v('SetHudCounter', Count=(left, 'ReturnValue'), bOn=(fn.pure(KML + 'Greater_IntInt', A=(left, 'ReturnValue'), B=0), 'ReturnValue'))
    finish(fn)

    def reg(a):
        a.h('SetCCBlockCharges', Charges=3)
        a.v('SetHudCounter', Count=3, bOn=True)
    subscribe_all(bp, [('방 입장', 'Refill'), ('CC 막음', 'OnBlock')], reg,
                  chain(lambda z: z.h('SetCCBlockCharges', Charges=0), lambda z: z.v('RemoveHudCounter')))


def make_n107(bp):
    # 액티브: 스태미나 25 → 마나 35(HUD 구슬) + 5초간 마나 스킬 피해 +40%(옆의 도가니)
    def body(fn):
        cons = fcall(fn.g, '/Script/Action_RogueLike.ARResourceBlueprintLibrary.TryConsumeStamina')
        fn.run(cons); wire(fn.owner(), 'ReturnValue', cons, 'Target'); val(cons, 'Amount', 25)
        info = action(fn.g, 'Utilities|Struct|MakeARSourceInfo')
        val(info, 'Category', 'Relic'); val(info, 'SourceId', 'N107'); wire(info, 'ARSourceInfo', cons, 'Source')
        br = fn.branch((cons, 'ReturnValue'))
        fn.h('GainFromHud', From=fn.player_loc(), FromOffsetY=-6, Bar='Mana', Amount=35, Color='#6fb0f0', RelicId='N107')
        fn.h('SetManaSkillDamageMultiplier', Multiplier=1.4, Seconds=5)
        fn.v('SetPlayerMarkerTimed', Marker='N107', Seconds=5)
        fn.v('FxRise', Location=fn.player_loc(), OffsetX=-10, OffsetY=0, N=8, Color='#9cd8ff', Life=.5, Spread=4)
        fn._else = (br, 'else')
    fn, end = active(bp, body)
    wire(fn._else[0], fn._else[1], end, 'execute')


IDS = ['N016', 'N017', 'N018', 'N034', 'N053', 'N054', 'N064', 'N065', 'N072', 'N094', 'N100', 'N107']
BUILDERS = {'N016': make_n016, 'N017': make_n017, 'N018': make_n018, 'N034': make_n034, 'N053': make_n053, 'N054': make_n054,
            'N064': make_n064, 'N065': make_n065, 'N072': make_n072, 'N094': make_n094, 'N100': make_n100, 'N107': make_n107}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['Thud', 'OnHit', 'OnGroggy', 'ScoreTick', 'OnFree', 'OnLead', 'BellTick', 'ChalkTick', 'OnNull', 'Refill', 'OnBlock']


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
    u.log('[relic v6] 남은 1묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
