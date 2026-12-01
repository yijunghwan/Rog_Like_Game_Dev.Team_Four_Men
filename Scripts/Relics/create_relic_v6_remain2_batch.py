"""유물 재설계 v6: 남은 21종 2묶음 BP(사용자 허락 2026-11-29 공용 훅·적 은신 사용).

대상: N104 접힌 성벽 문장(액티브), N121 롱고미니아드(액티브, 던지기·회수), N123 위네브그르두헤르, N124 아서의 망토.
규칙·값은 재설계안 v6과 시연 HTML v16 코드(relics_v7, vfx_v9·v15) 그대로. 적 투사체 막기는 BP_EnemyProjectile 자식(화살·마나탄 등)이 대상.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일> [--rebuild=ID,...]
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_v6_element_batch as E  # noqa: E402
import create_relic_v6_shield_batch as S  # noqa: E402
import create_relic_v6_lifesteal_batch as L  # noqa: E402
import create_relic_v6_unlock_batch as UL  # noqa: E402
from create_relic_v6_element_batch import (Fn, function, finish, break_hit, subscribe_all, end_action, action, fcall, wire, val, tidy,  # noqa: E402
                                           T_ACTOR, T_VECTOR, T_HIT, T_RESULT, T_INT, T_REAL, T_NAME, HUB, VFX, KML, B, G, req)
from create_relic_v6_shield_batch import loop_over, ticker, chain, marker, gain  # noqa: E402
from create_relic_v6_lifesteal_batch import member, get, setv, active  # noqa: E402

HIT = '플레이어 적중'
KILL = '플레이어 처치'
DODGE = '플레이어 공격 피함'


def make_n104(bp):
    # 액티브: 400px 안 가까운 적(없으면 바라보는 쪽)으로 성벽 3초(투사체 막음) + 보호막 20% + 타격감
    def body(fn):
        e = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=400)
        fn.v('DeployWall', AimAt=(e, 'ReturnValue'), Seconds=3)
        gain(fn, 20, 'N104')
        fn.v('Punch', Stop=.04, Shake=.12, Flash=0, FlashColor='#ffffff')
    active(bp, body)


def make_n121(bp):
    # 액티브: 성창을 던져 박음(4초 빛 기둥, 100px 끌어모음) — 기둥 50px 안 적은 다음 적중에 즉시 그로기.
    # 다시 쓰면 회수: 경로 위 그로기 적 위력의 300%(나머지 60%)
    fn, entry = function(bp, 'Recalled', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    br = fn.branch((fn.h('IsGroggy', exec_=False, Target=(entry, 'Target')), 'ReturnValue'))
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=3, Attribute='Physical', RelicId='N121', Kind='Summon')
    fn.v('FxFlash', Location=(entry, 'Location'), OffsetX=0, OffsetY=-6, RX=12, RY=14, Color='#ffe27a', Duration=.2)
    o = Fn(bp, fn.g, br, 'else'); o._hub = fn.hub()
    o.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.6, Attribute='Physical', RelicId='N121', Kind='Summon')
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    lance = fn.v('GetLance', exec_=False)
    d0 = fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0)
    notg = fn.pure(KML + 'Not_PreBool', A=(fn.h('IsGroggy', exec_=False, Target=(hit, 'Target')), 'ReturnValue'))
    near = fn.h('GetEnemiesWithin', exec_=False, Center=(lance, 'Location'), RadiusPixels=50)
    inside = fn.pure('/Script/Engine.KismetArrayLibrary.Array_Contains', TargetArray=(near, 'ReturnValue'), ItemToFind=(hit, 'Target'))
    a = fn.pure(KML + 'BooleanAND', A=(lance, 'ReturnValue'), B=(d0, 'ReturnValue'))
    b2 = fn.pure(KML + 'BooleanAND', A=(notg, 'ReturnValue'), B=(inside, 'ReturnValue'))
    fn.branch((fn.pure(KML + 'BooleanAND', A=(a, 'ReturnValue'), B=(b2, 'ReturnValue')), 'ReturnValue'))
    fn.h('ForceGroggy', Target=(hit, 'Target'))
    fn.v('FxRing', Location=fn.visual((hit, 'Target')), OffsetX=0, OffsetY=-20, R0=4, R1=14, Color='#ffe27a', Duration=.3, N=10)
    finish(fn)

    def body(fn):
        lance = fn.v('GetLance', exec_=False)
        br = fn.branch((lance, 'ReturnValue'))
        rc = fn.v('RecallLance')
        fn.delegate(rc, 'OnHit', 'Recalled')
        th = Fn(bp, fn.g, br, 'else'); th._hub, th._vfx, th._owner = fn.hub(), fn.vfx(), fn.owner()
        e = th.h('GetNearestEnemy', exec_=False, From=th.player_loc(), RangePixels=260)
        ahead = UL.face_ahead(th, 90, 60)
        loc = th.pure(KML + 'SelectVector', A=th.visual((e, 'ReturnValue')), B=ahead, bPickA=th.is_valid((e, 'ReturnValue')))
        th.v('ThrowLance', To=(loc, 'ReturnValue'))
        fn._th = th
    fn, end = active(bp, body)
    wire(fn._th.prev[0], fn._th.prev[1], end, 'execute')
    subscribe_all(bp, [(HIT, 'OnHit')])


def make_n123(bp):
    # 조각 6개가 돌며 투사체를 하나씩 막아 되쏘고(근접은 피해 절반, 막은 조각 2초 쉼), 되쏜 적중마다 보호막 3%.
    # 8번 막으면 거대한 방패 3초(앞쪽 투사체 전부 되쏨·받는 피해 -50%·앞쪽 적 밀어냄), 끝나면 조각이 흩어지며 100% — 연출 실행기가 처리
    subscribe_all(bp, [], lambda a: a.v('SetN123Active', bOn=True), lambda z: z.v('SetN123Active', bOn=False))


def make_n124(bp):
    # 회피하면 2초 은신(적이 대상을 잃음, 반투명·연기, 모든 적중 확정 치명). 은신 중 치명 처치면 1초 늘어남. 대가: 은신이 풀려 있으면 받는 피해 +10%
    fn, entry = function(bp, 'OnDodge', [('Result', T_RESULT)])
    fn.h('SetPlayerStealth', Seconds=2)
    fn.v('FxShards', Location=fn.player_loc(), OffsetX=0, OffsetY=-4, N=10, Color='#4a4a5a', Speed=50, Life=.4, Size=2, Gravity=0)
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    st = fn.h('IsPlayerStealthed', exec_=False)
    fn.branch((fn.pure(KML + 'BooleanAND', A=(st, 'ReturnValue'), B=(hit, 'bCritical')), 'ReturnValue'))
    fn.h('ExtendPlayerStealth', Seconds=1)
    fn.v('FloatText', Location=fn.player_loc(), OffsetX=0, OffsetY=-30, Sprite='Text_Plus1s', Life=.5)
    finish(fn)
    fn, entry = function(bp, 'CostTick', [])
    off = fn.pure(KML + 'Not_PreBool', A=(fn.h('IsPlayerStealthed', exec_=False), 'ReturnValue'))
    fn.h('SetPlayerStat', SourceId='N124.Cost', StatType='OverallDamageTakenIncrease', Value=10, bEnable=(off, 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [(DODGE, 'OnDodge'), (KILL, 'OnKill')], ticker('CostTick'),
                  lambda z: z.h('SetPlayerStat', SourceId='N124.Cost', StatType='OverallDamageTakenIncrease', Value=0, bEnable=False))


IDS = ['N104', 'N121', 'N123', 'N124']
BUILDERS = {'N104': make_n104, 'N121': make_n121, 'N123': make_n123, 'N124': make_n124}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['Recalled', 'OnHit', 'OnDodge', 'OnKill', 'CostTick']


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
    u.log('[relic v6] 남은 2묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
