"""유물 재설계 v6 구현 14단계: 기술 축 중 지금 만들 수 있는 BP를 만든다.

대상: N051 푸른 셈구슬, N069 푸른 회복솜, N074 빈 구리 주전자, N075 쪼개진 버드나무핀, N091 차오른 저수병.
규칙·값은 재설계안 v6과 시연 HTML v16 코드(relics_v7, vfx_v12) 그대로. 마나 구슬은 HUD 마나 바로 날아가 도착하면 회복(engine.js gainFrom).
대기: N026 순환 물레·N084·N116·N044(다른 스킬 쿨다운 줄이기·흐름 배속 — 새 C14), N064·N072·순환 4세트(마나 비용 0·절반 C10),
N027 쌍둥이 저수정(C1), N107 마나 도가니(마나 스킬 피해 +40% — 새 C15), N024·N025(순환 세트, 쿨다운 흐름 N026과 함께 C14 뒤에).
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
from create_relic_v6_lifesteal_batch import member, get, setv  # noqa: E402

HIT = '플레이어 적중'
HURT = '플레이어 피격'


def mana_full(fn):
    m = fn.h('GetPlayerManaFraction', exec_=False)
    return (fn.pure(KML + 'GreaterEqual_DoubleDouble', A=(m, 'ReturnValue'), B=.995), 'ReturnValue')


def make_n051(bp):
    # 깊이 0 적중 3타마다 적에게서 구슬이 튀어 HUD 마나 바로(마나 6)
    member(bp, 'Bead', T_INT, '0')
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    d0 = fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0)
    fn.branch((d0, 'ReturnValue'))
    setv(fn, 'Bead', (fn.pure(KML + 'Add_IntInt', A=get(fn, 'Bead'), B=1), 'ReturnValue'))
    m = fn.pure(KML + 'Percent_IntInt', A=get(fn, 'Bead'), B=3)
    z = fn.pure(KML + 'EqualEqual_IntInt', A=(m, 'ReturnValue'), B=0)
    fn.branch((z, 'ReturnValue'))
    fn.h('GainFromHud', From=fn.visual((hit, 'Target')), FromOffsetY=-8, Bar='Mana', Amount=6, Color='#6fb0f0', RelicId='N051')
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')])


def make_n069(bp):
    # 체력을 회복할 때마다(흡혈 포함) 마나 5 구슬이 HUD 마나 바로
    fn, entry = function(bp, 'OnHealed', [('Amount', T_REAL)])
    fn.h('GainFromHud', From=fn.player_loc(), FromOffsetY=-8, Bar='Mana', Amount=5, Color='#6fb0f0', RelicId='N069')
    finish(fn)
    subscribe_all(bp, [('플레이어 회복', 'OnHealed')])


def make_n074(bp):
    # 마나가 가득 차면 주전자가 끓어(3초 간격) 다음 무기 적중이 0.04초 뒤 증기 폭발(반경 34px 위력의 80%)
    member(bp, 'Kettle', T_INT, '0')
    fn, entry = function(bp, 'Boom', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicAreaDamage', Center=(entry, 'Location'), RadiusPixels=34, Multiplier=.8, Attribute='Magic', RelicId='N074', Kind='Extra')
    fn.v('KettleSteam', Location=(entry, 'Location'))
    finish(fn)
    fn, entry = function(bp, 'KettleTick', [])
    cd = fn.h('IsTimerKeyActive', exec_=False, Key='N074.Cd')
    no = fn.pure(KML + 'Not_PreBool', A=(cd, 'ReturnValue'))
    both = fn.pure(KML + 'BooleanAND', A=mana_full(fn), B=(no, 'ReturnValue'))
    fn.branch((both, 'ReturnValue'))
    setv(fn, 'Kettle', 1)
    fn.v('SetPlayerMarkerValue', Marker='N074', Value=1)
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    k = fn.pure(KML + 'Greater_IntInt', A=get(fn, 'Kettle'), B=0)
    both = fn.pure(KML + 'BooleanAND', A=(k, 'ReturnValue'), B=(hit, 'bWeapon'))
    fn.branch((both, 'ReturnValue'))
    setv(fn, 'Kettle', 0)
    fn.v('SetPlayerMarkerValue', Marker='N074', Value=0)
    fn.h('StartTimerKey', Key='N074.Cd', Seconds=3)
    after = fn.v('After', Seconds=.04, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(after, 'Then', 'Boom')
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')], chain(lambda a: a.v('SetPlayerMarkerValue', Marker='N074', Value=0), ticker('KettleTick')),
                  lambda z: z.v('SetPlayerMarkerValue', Marker='N074', Value=-1))


def make_n075(bp):
    # 맞을 때마다(6초에 한 번) 마나 8 구슬이 HUD 마나 바로
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    cd = fn.h('TryCooldown', Key='N075', Seconds=6)
    fn.branch((cd, 'ReturnValue'))
    fn.h('GainFromHud', From=fn.player_loc(), FromOffsetY=-6, Bar='Mana', Amount=8, Color='#6fb0f0', RelicId='N075')
    finish(fn)
    subscribe_all(bp, [(HURT, 'OnHurt')])


def make_n091(bp):
    # 마나가 가득 찬 동안 0.6초마다 물방울 탄 자동 발사(260px 안 적, 위력의 40%, 깊이 0) + 머리 옆 저수병
    fn, entry = function(bp, 'DropTick', [])
    fn.branch(mana_full(fn))
    cd = fn.h('TryCooldown', Key='N091', Seconds=.6)
    fn.branch((cd, 'ReturnValue'))
    fn.v('FireWaterDrop', OffsetX=8, OffsetY=-18, Multiplier=.4, RelicId='N091')
    finish(fn)
    subscribe_all(bp, [], chain(marker('N091', 1), ticker('DropTick')), marker('N091', 0))


IDS = ['N051', 'N069', 'N074', 'N075', 'N091']
BUILDERS = {'N051': make_n051, 'N069': make_n069, 'N074': make_n074, 'N075': make_n075, 'N091': make_n091}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['OnHit', 'OnHealed', 'Boom', 'KettleTick', 'OnHurt', 'DropTick']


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
    u.log('[relic v6] 기술 묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
