"""유물 재설계 v6 구현 4단계: 원소 불·서리 세로 구현 BP를 만든다.

대상: N001 화로의 부싯돌, N002 송풍 풀무(+화로 2세트), N003 서리 묻은 핀, N004 얼음 숨결병(+서리 2세트·강화안),
N055 짧은 붉은 초, N057 눈녹은 장식핀, N071 굵은 소금 주머니, N076 솜 심지, N079 얼음 먹물병, N083 터진 기름주머니, N115 혜성 핵.
규칙·값은 재설계안 v6과 시연 HTML v16(EffectDemo_v16/src)을 그대로 옮긴다. 그림은 C++ 연출 조립 노드(UARRelicVfxSubsystem),
상태는 전투 허브(UARRelicCombatHub)가 맡고, BP는 언제·누구에게·얼마나를 정한다.

옛 BP(Runtime/BP_Relic_N###)와 옛 생성기는 그대로 둔다. 새 BP는 Runtime/BP_Relic_N###_v6에 만들고, DA의 런타임 클래스만 새 BP로 바꾼다.
N071은 옛 판에서 스탯 유물이라 DA의 기본 스탯 수정을 비운다. 설명 문구·DA·manifest 일괄 갱신은 마지막 단계에서 한다.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일> [--check]
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
HUB = '/Script/Action_RogueLike.ARRelicCombatHub.'
VFX = '/Script/Action_RogueLike.ARRelicVfxSubsystem.'
KML = '/Script/Engine.KismetMathLibrary.'
CHECK_ONLY = '--check' in sys.argv
IDS = ['N001', 'N002', 'N003', 'N004', 'N055', 'N057', 'N071', 'N076', 'N079', 'N083', 'N115']
ROWS = {r['id']: r for r in base.ROWS if r['id'] in IDS}

T_ACTOR = B.get_object_reference_type(u.Actor.static_class())
T_VECTOR = B.get_struct_type(u.load_object(None, '/Script/CoreUObject.Vector'))
T_HIT = B.get_struct_type(u.load_object(None, '/Script/Action_RogueLike.ARRelicHitInfo'))
T_RESULT = B.get_struct_type(u.load_object(None, '/Script/Action_RogueLike.ARCombatDamageResult'))
T_INT = B.get_basic_type_by_name('int')
T_REAL = B.get_basic_type_by_name('real')
T_NAME = B.get_basic_type_by_name('name')


# ---------------------------------------------------------------- 그래프 도우미

def req(ok, msg):
    base.require(ok, msg)


def pin(node, name, output=False):
    cands = [p for p in node.list_all_pins() if str(p.get_pin_name()).replace(' ', '') == name.replace(' ', '')]
    r = cands[0] if len(cands) == 1 else (node.find_output_pin(name) if output else node.find_input_pin(name))
    req(r.is_valid(), f'핀 없음: {node.get_name()}.{name} 있는 핀={[str(p.get_pin_name()) for p in node.list_all_pins()]}')
    return r


def wire(a, ao, b, bi):
    req(pin(a, ao, True).try_create_connection(pin(b, bi)), f'연결 실패: {a.get_name()}.{ao} -> {b.get_name()}.{bi}')


def val(node, name, text):
    req(pin(node, name).set_pin_value(str(text)), f'값 실패: {node.get_name()}.{name}={text}')


def fcall(graph, path):
    n = graph.add_call_function_node(path)
    req(n is not None, '함수 없음: ' + path)
    return n


def action(graph, name, ctx=None):
    n = graph.create_node_from_name(name, u.Vector2D(0, 0), ctx or [])
    req(n is not None, '노드 없음: ' + name)
    return n


def find_action(graph, pred, ctx=None, what=''):
    names = [n for n in graph.list_available_nodes(ctx or []) if pred(n)]
    req(len(names) == 1, f'노드 이름 찾기 실패({what}): {names[:8]}')
    return names[0]


class Fn:
    """한 그래프에서 실행 흐름(then)을 이어 가며 노드를 만든다."""

    def __init__(self, bp, graph, entry, out='then'):
        self.bp, self.g, self.prev = bp, graph, (entry, out)
        self._hub = self._vfx = self._owner = None

    def run(self, node, out='then', inp='execute'):
        wire(self.prev[0], self.prev[1], node, inp)
        self.prev = (node, out)
        return node

    def hub(self):
        if not self._hub:
            self._hub = action(self.g, '월드서브시스템|GetARRelicCombatHub')
        return self._hub

    def vfx(self):
        if not self._vfx:
            self._vfx = action(self.g, '월드서브시스템|GetARRelicVfxSubsystem')
        return self._vfx

    def owner(self):
        if not self._owner:
            self._owner = fcall(self.g, '/Script/Action_RogueLike.ARLoadoutItemInstance.GetItemOwner')
        return self._owner

    def h(self, fn, exec_=True, **pins):
        n = fcall(self.g, HUB + fn)
        wire(self.hub(), 'ReturnValue', n, 'self')
        self._pins(n, pins)
        if exec_:
            self.run(n)
        return n

    def v(self, fn, exec_=True, **pins):
        n = fcall(self.g, VFX + fn)
        wire(self.vfx(), 'ReturnValue', n, 'self')
        self._pins(n, pins)
        if exec_:
            self.run(n)
        return n

    def pure(self, path, **pins):
        n = fcall(self.g, path)
        self._pins(n, pins)
        return n

    def _pins(self, n, pins):
        for k, x in pins.items():
            if isinstance(x, tuple):
                wire(x[0], x[1], n, k)
            elif x is not None:
                val(n, k, x)

    def branch(self, cond):
        b = self.g.add_branch_node()
        self.run(b, 'then')
        wire(cond[0], cond[1], b, 'Condition')
        return b

    def delegate(self, node, pin_name, function):
        B.compile_blueprint(self.bp)  # 대상 함수가 클래스에 있어야 고를 수 있다
        names = self.g.list_available_nodes([pin(node, pin_name)])
        names = [n for n in names if n.startswith('EventDispatchers|')]
        req(len(names) == 1, '이벤트 만들기 노드: ' + str(names))
        d = action(self.g, names[0], [pin(node, pin_name)])
        wire(d, 'OutputDelegate', node, pin_name)
        B.set_create_delegate_function(d, function)
        req(str(B.get_create_delegate_function(d)) == function, '이벤트 함수 선택: ' + function)
        return d

    # 자주 쓰는 값
    def visual(self, actor):
        return (self.pure(VFX + 'GetVisualCenter', Actor=actor), 'ReturnValue')

    def offset(self, loc, dx, dy):
        return (self.pure(HUB + 'OffsetByPixels', Location=loc, DX=dx, DY=dy), 'ReturnValue')

    def player_loc(self):
        n = fcall(self.g, '/Script/Engine.Actor.K2_GetActorLocation')
        wire(self.owner(), 'ReturnValue', n, 'self')
        return (n, 'ReturnValue')

    def ember_max(self):
        # 시연 emberMax: 화로 2세트면 5, 아니면 3
        count = self.h('GetSetCount', exec_=False, SetId='S01')
        ge = self.pure(KML + 'GreaterEqual_IntInt', A=(count, 'ReturnValue'), B=2)
        return (self.pure(KML + 'SelectInt', A=5, B=3, bPickA=(ge, 'ReturnValue')), 'ReturnValue')

    def frost_attr(self):
        n = action(self.g, 'Class|ARRelicCombatHub|Get냉기피해속성')
        wire(self.hub(), 'ReturnValue', n, 'self')
        return (n, 'FrostAttribute')

    def is_valid(self, obj):
        return (self.pure('/Script/Engine.KismetSystemLibrary.IsValid', Object=obj), 'ReturnValue')

    def set_owner(self, set_id, stage):
        # 인스턴스 핀은 비워 두면 자기 자신(DefaultToSelf)
        n = self.h('IsSetEffectOwner', exec_=False, SetId=set_id, Stage=stage)
        return (n, 'ReturnValue')


def function(bp, name, params):
    g = G.create_and_edit_function_graph(bp, name)
    for pname, ptype in params:
        g.add_graph_input_parameter(pname, ptype)
    entry = g.list_all_nodes()[0]
    return Fn(bp, g, entry), entry


def finish(fn):
    fn.g.set_function_is_private()
    tidy(fn.g)


def tidy(graph):
    for i, n in enumerate(graph.list_all_nodes()):
        n.set_node_pos(u.IntPoint((i // 4) * 340, (i % 4) * 220))
    for n in graph.list_comment_nodes():
        graph.remove_comment_node(n)


def break_hit(fn, entry):
    b = action(fn.g, 'Utilities|Struct|BreakARRelicHitInfo')
    wire(entry, 'Hit', b, 'ARRelicHitInfo')
    return b


# ---------------------------------------------------------------- 허브 이벤트 구독(등록 때 연결, 해제 때 끊기)

SUBS = []  # (event display name, handler function)


def subscribe_all(bp, subs, on_registered=None, on_unregistered=None):
    ev = G.get_graph_editor(B.find_event_graph(bp))
    reg = ev.find_event_node('ReceiveItemRegistered') or B.add_event_override(bp, 'ReceiveItemRegistered', u.IntPoint(0, 0))
    unreg = ev.find_event_node('ReceiveItemUnregistered') or B.add_event_override(bp, 'ReceiveItemUnregistered', u.IntPoint(0, 900))
    hub = action(ev, '월드서브시스템|GetARRelicCombatHub')
    a = Fn(bp, ev, reg)
    a._hub = hub
    z = Fn(bp, ev, unreg)
    z._hub = hub
    for display, handler in subs:
        key = display.replace(' ', '')
        bind_name = find_action(ev, lambda n: n.startswith('유물|') and n.endswith('|BindEventto' + key), what='bind ' + display)
        unbind_name = find_action(ev, lambda n: n.startswith('유물|') and n.endswith('|UnbindEventfrom' + key), what='unbind ' + display)
        bind = action(ev, bind_name)
        a.run(bind)
        wire(hub, 'ReturnValue', bind, 'self')
        d = a.delegate(bind, 'Delegate', handler)
        unbind = action(ev, unbind_name)
        z.run(unbind)
        wire(hub, 'ReturnValue', unbind, 'self')
        wire(d, 'OutputDelegate', unbind, 'Delegate')
    if on_registered:
        on_registered(a)
    if on_unregistered:
        on_unregistered(z)
    tidy(ev)
    return a, z


# ---------------------------------------------------------------- 공용 조각

def s01_refresh_fn(bp):
    """화로 2세트: 흰 불·불탐 2배(시연 on('S01_2')). 세트 개수가 바뀔 때마다 같은 값을 다시 넣는다(어느 구성품이 불러도 같음)."""
    fn, entry = function(bp, 'OnSetCountChanged', [('SetId', T_NAME), ('Count', T_INT)])
    count = fn.h('GetSetCount', exec_=False, SetId='S01')
    two = fn.pure(KML + 'GreaterEqual_IntInt', A=(count, 'ReturnValue'), B=2)
    white = action(fn.g, 'Class|ARRelicVfxSubsystem|Set흰불')
    fn.run(white)
    wire(fn.vfx(), 'ReturnValue', white, 'self')
    wire(two, 'ReturnValue', white, 'bWhiteFire')
    mult = fn.pure(KML + 'SelectFloat', A=.3, B=.15, bPickA=(two, 'ReturnValue'))
    burn = action(fn.g, 'Class|ARRelicCombatHub|Set불탐배율')
    fn.run(burn)
    wire(fn.hub(), 'ReturnValue', burn, 'self')
    wire(mult, 'ReturnValue', burn, 'BurnTickMultiplier')
    finish(fn)


def s01_set_fns(bp):
    """화로 2세트(builds.js S01_2 + vfx_v12): 점화 적 적중 → 0.05초 뒤 주변 40px 60%·불씨 1 폭발 / 불타던 적 처치 → 2초 흰 불 장판(0.5초마다 30px 불씨 1)."""
    fn, entry = function(bp, 'S01_Boom', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicAreaDamageExcept', Center=(entry, 'Location'), RadiusPixels=40, Multiplier=.6, Attribute='Fire', RelicId='S01', Exclude=(entry, 'Target'), Kind='Plain')
    fn.h('AddEmberInArea', Center=(entry, 'Location'), RadiusPixels=40, Amount=1, MaxEmbers=fn.ember_max(), Exclude=(entry, 'Target'))
    fn.v('IgnitedExplosion', Location=(entry, 'Location'))
    finish(fn)
    fn, entry = function(bp, 'S01_ZoneTick', [('Location', T_VECTOR)])
    fn.h('AddEmberInArea', Center=(entry, 'Location'), RadiusPixels=30, Amount=1, MaxEmbers=fn.ember_max())
    finish(fn)
    fn, entry = function(bp, 'S01_Hit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(fn.set_owner('S01', 2))
    d0 = fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0)
    fn.branch((d0, 'ReturnValue'))
    ign = fn.h('IsIgnited', exec_=False, Target=(hit, 'Target'))
    fn.branch((ign, 'ReturnValue'))
    cd = fn.h('TryTargetCooldown', Key='S01.Boom', Target=(hit, 'Target'), Seconds=.25)
    fn.branch((cd, 'ReturnValue'))
    after = fn.v('After', Seconds=.05, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(after, 'Then', 'S01_Boom')
    finish(fn)
    fn, entry = function(bp, 'S01_Kill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(fn.set_owner('S01', 2))
    ign = fn.h('IsIgnited', exec_=False, Target=(hit, 'Target'))
    fn.branch((ign, 'ReturnValue'))
    zone = fn.v('StartZone', Location=fn.offset(fn.visual((hit, 'Target')), 0, 6), Visual='BurningGround', Seconds=2, RadiusPixels=30, TickEvery=.5)
    fn.delegate(zone, 'OnTick', 'S01_ZoneTick')
    finish(fn)


def s02_set_fns(bp):
    """서리 2세트(relics_v7 S02_2 + 강화안 v10): 깨질 때 얼음 파편 8개(50%·냉기 +2) + 얼음 가시 + 반경 2m(64px) 적 곧바로 빙결(적마다 6초)."""
    fn, entry = function(bp, 'S02_ShardHit', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.5, Attribute=fn.frost_attr(), RelicId='S02', Kind='Extra')
    fn.h('AddChill', Target=(entry, 'Target'), Amount=2, Threshold=5, FreezeSeconds=1.5)
    finish(fn)
    fn, entry = function(bp, 'S02_Shatter', [('Target', T_ACTOR), ('Location', T_VECTOR), ('Multiplier', T_REAL)])
    fn.branch(fn.set_owner('S02', 2))
    center = fn.visual((entry, 'Target'))
    burst = fn.v('IceShardBurst', Location=center, Exclude=(entry, 'Target'))
    fn.delegate(burst, 'OnHit', 'S02_ShardHit')
    fn.v('IceSpikes', Location=center, RadiusPixels=64)
    fn.h('ChainFreezeAround', Center=center, RadiusPixels=64, Exclude=(entry, 'Target'), CooldownSeconds=6, FreezeSeconds=1.5)
    finish(fn)


def end_action(fn, execute):
    actions = fcall(fn.g, '/Script/Action_RogueLike.ARBaseCharacter.GetActionComponent')
    wire(fn.owner(), 'ReturnValue', actions, 'self')
    end = fcall(fn.g, '/Script/Action_RogueLike.ARActionComponent.EndAction')
    wire(actions, 'ReturnValue', end, 'self')
    wire(execute, 'ActionHandle', end, 'Handle')
    return end


# ---------------------------------------------------------------- 유물별 그래프

def make_n001(bp):
    # 적중마다 불씨 1(깊이 0), 3이면 점화(화로 2세트면 5)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    d0 = fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0)
    b = fn.branch((d0, 'ReturnValue'))
    fn.h('AddEmber', Target=(hit, 'Target'), Amount=1, MaxEmbers=fn.ember_max(), IgniteSeconds=3)
    finish(fn)
    s01_set_fns(bp)
    s01_refresh_fn(bp)
    subscribe_all(bp, [('플레이어 적중', 'OnHit'), ('플레이어 적중', 'S01_Hit'), ('플레이어 처치', 'S01_Kill'), ('세트 개수 바뀜', 'OnSetCountChanged')])


def make_n002(bp):
    # 불타는 적이 죽으면 불덩이가 가까운 적 2명에게 날아가 바로 점화(죽는 적은 이미 대상이 아니라 제외됨)
    fn, entry = function(bp, 'FireballArrive', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('Ignite', Target=(entry, 'Target'), IgniteSeconds=3)
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    ign = fn.h('IsIgnited', exec_=False, Target=(hit, 'Target'))
    fn.branch((ign, 'ReturnValue'))
    center = fn.visual((hit, 'Target'))
    near = fn.h('GetNearestEnemies', exec_=False, From=center, Count=2, RangePixels=0)
    launch = fn.v('LaunchFireballs', From=center, Targets=(near, 'ReturnValue'))
    fn.delegate(launch, 'OnArrive', 'FireballArrive')
    finish(fn)
    s01_set_fns(bp)
    s01_refresh_fn(bp)
    subscribe_all(bp, [('플레이어 적중', 'S01_Hit'), ('플레이어 처치', 'OnKill'), ('플레이어 처치', 'S01_Kill'), ('세트 개수 바뀜', 'OnSetCountChanged')])


def make_n003(bp):
    # 적중마다 냉기 1(깊이 0), 5면 1.5초 빙결(강화안). 빙결 중 적중의 금·깨짐은 허브 기반 규칙
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    d0 = fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0)
    fn.branch((d0, 'ReturnValue'))
    fn.h('AddChill', Target=(hit, 'Target'), Amount=1, Threshold=5, FreezeSeconds=1.5)
    finish(fn)
    s02_set_fns(bp)
    subscribe_all(bp, [('플레이어 적중', 'OnHit'), ('빙결 깨짐', 'S02_Shatter')])


def make_n004(bp):
    # 액티브: 가까운 적(200px) 쪽, 없으면 조준 방향으로 부채꼴(110px, 반각 0.55): 언 적은 깨짐 150%, 아니면 30% + 냉기 3
    ev = G.get_graph_editor(B.find_event_graph(bp))
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    fn = Fn(bp, ev, execute)
    origin = fn.player_loc()
    near = fn.h('GetNearestEnemy', exec_=False, From=origin, RangePixels=200)
    has = fn.is_valid((near, 'ReturnValue'))
    to = fn.pure(KML + 'Subtract_VectorVector', A=fn.visual((near, 'ReturnValue')), B=origin)
    aim = fcall(ev, '/Script/Action_RogueLike.ARBaseCharacter.GetAimDirection')
    wire(fn.owner(), 'ReturnValue', aim, 'self')
    sel = fn.pure(KML + 'SelectVector', A=(to, 'ReturnValue'), B=(aim, 'ReturnValue'), bPickA=has)
    cone = fn.h('GetEnemiesInCone', exec_=False, Origin=origin, Direction=(sel, 'ReturnValue'), RangePixels=110, HalfAngle=.55)
    loop = ev.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    fn.run(loop, 'Completed', 'Exec')
    wire(cone, 'ReturnValue', loop, 'Array')
    body = Fn(bp, ev, loop, 'LoopBody')
    body._hub, body._vfx, body._owner = fn.hub(), fn.vfx(), fn.owner()
    frozen = body.h('IsFrozen', exec_=False, Target=(loop, 'ArrayElement'))
    br = body.branch((frozen, 'ReturnValue'))
    yes = Fn(bp, ev, br, 'then')
    yes._hub = fn.hub()
    yes.h('Shatter', Target=(loop, 'ArrayElement'), Multiplier=1.5, Attribute=fn.frost_attr(), RelicId='N004')
    no = Fn(bp, ev, br, 'else')
    no._hub = fn.hub()
    no.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=.3, Attribute=fn.frost_attr(), RelicId='N004', Kind='Extra')
    no.h('AddChill', Target=(loop, 'ArrayElement'), Amount=3, Threshold=5, FreezeSeconds=1.5)
    fn.v('IceBreathCone', Origin=origin, Direction=(sel, 'ReturnValue'))
    fn.run(end_action(fn, execute), 'then')
    tidy(ev)
    s02_set_fns(bp)
    subscribe_all(bp, [('빙결 깨짐', 'S02_Shatter')])


def make_n055(bp):
    # 켜져 있으면 적중마다 불씨 1(깊이 0). 맞으면 꺼지고 5초 뒤 다시 켜짐
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    d0 = fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0)
    off = fn.h('IsTimerKeyActive', exec_=False, Key='N055.Off')
    on = fn.pure(KML + 'Not_PreBool', A=(off, 'ReturnValue'))
    both = fn.pure(KML + 'BooleanAND', A=(d0, 'ReturnValue'), B=(on, 'ReturnValue'))
    fn.branch((both, 'ReturnValue'))
    fn.h('AddEmber', Target=(hit, 'Target'), Amount=1, MaxEmbers=fn.ember_max(), IgniteSeconds=3)
    finish(fn)
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    fn.h('StartTimerKey', Key='N055.Off', Seconds=5)
    finish(fn)
    subscribe_all(bp, [('플레이어 적중', 'OnHit'), ('플레이어 피격', 'OnHurt')])


def make_n057(bp):
    # 공격을 피한 자리(발밑 +12px)에 얼음 발자국 2초: 처음 밟은 적 냉기 +2
    fn, entry = function(bp, 'FootEnter', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('AddChill', Target=(entry, 'Target'), Amount=2, Threshold=5, FreezeSeconds=1.5)
    finish(fn)
    fn, entry = function(bp, 'OnDodge', [('Result', T_RESULT)])
    zone = fn.v('StartZone', Location=fn.offset(fn.player_loc(), 0, 12), Visual='IceFootprints', Seconds=2, RadiusPixels=18, TickEvery=0)
    fn.delegate(zone, 'OnEnter', 'FootEnter')
    finish(fn)
    subscribe_all(bp, [('플레이어 공격 피함', 'OnDodge')])


def make_n071(bp):
    # 원소 상태가 걸린 적이 죽으면 소금 결정이 160px 안 가장 가까운 적에게 상태를 옮김
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.visual((hit, 'Target')), RangePixels=160, Exclude=(hit, 'Target'))
    fn.branch(fn.is_valid((near, 'ReturnValue')))
    fn.v('LaunchSaltTransfer', From=(hit, 'Target'), To=(near, 'ReturnValue'), MaxEmbers=fn.ember_max())
    finish(fn)
    subscribe_all(bp, [('플레이어 처치', 'OnKill')])


def make_n076(bp):
    # 10초마다 다음 무기 적중이 불꽃 폭발(30px 40%·불씨 2). 준비되면 손에 든 초에 불이 켜짐
    fn, entry = function(bp, 'WickReady', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.v('SetPlayerMarker', Marker='N076', State=1)
    finish(fn)
    fn, entry = function(bp, 'WickBurst', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicAreaDamageExcept', Center=(entry, 'Location'), RadiusPixels=30, Multiplier=.4, Attribute='Fire', RelicId='N076', Kind='Extra')
    fn.h('AddEmberInArea', Center=(entry, 'Location'), RadiusPixels=30, Amount=2, MaxEmbers=fn.ember_max())
    fn.v('FireBurst', Location=(entry, 'Location'), bWhite=False)
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    cd = fn.h('IsTimerKeyActive', exec_=False, Key='N076.Cd')
    ready = fn.pure(KML + 'Not_PreBool', A=(cd, 'ReturnValue'))
    both = fn.pure(KML + 'BooleanAND', A=(hit, 'bWeapon'), B=(ready, 'ReturnValue'))
    fn.branch((both, 'ReturnValue'))
    fn.h('StartTimerKey', Key='N076.Cd', Seconds=10)
    fn.v('SetPlayerMarker', Marker='N076', State=0)
    relight = fn.v('After', Seconds=10, Location=fn.player_loc())
    fn.delegate(relight, 'Then', 'WickReady')
    burst = fn.v('After', Seconds=.04, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(burst, 'Then', 'WickBurst')
    finish(fn)

    def reg(a):
        a.v('SetPlayerMarker', Marker='N076', State=1)

    def unreg(z):
        z.v('SetPlayerMarker', Marker='N076', State=-1)
    subscribe_all(bp, [('플레이어 적중', 'OnHit')], reg, unreg)


def make_n079(bp):
    # 액티브: 240px 안 가장 가까운 적 발밑(+8px)에 잉크 웅덩이 3초(40px, 1초마다 냉기 1, 둔화 40%) + 그 적 냉기 1
    fn, entry = function(bp, 'InkTick', [('Location', T_VECTOR)])
    fn.h('AddChillInArea', Center=(entry, 'Location'), RadiusPixels=40, Amount=1, Threshold=5, FreezeSeconds=1.5)
    finish(fn)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    fn = Fn(bp, ev, execute)
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=240)
    br = fn.branch(fn.is_valid((near, 'ReturnValue')))
    zone = fn.v('StartZone', Location=fn.offset(fn.visual((near, 'ReturnValue')), 0, 8), Visual='InkPool', Seconds=3, RadiusPixels=40, TickEvery=1)
    fn.delegate(zone, 'OnTick', 'InkTick')
    fn.v('SetZoneSlow', ZoneId=(zone, 'ReturnValue'), SlowPercent=40)
    fn.h('AddChill', Target=(near, 'ReturnValue'), Amount=1, Threshold=5, FreezeSeconds=1.5)
    end = end_action(fn, execute)
    fn.run(end, 'then')
    wire(br, 'else', end, 'execute')
    tidy(ev)


def make_n083(bp):
    # 액티브: 240px 안 가장 가까운 적(없으면 조준 방향 80px) 발밑에 기름 웅덩이 6초. 위의 적 불씨 2배, 점화되면 52px 120% 폭발 + 점화
    ev = G.get_graph_editor(B.find_event_graph(bp))
    for name in ('OilZone', 'OilArea'):
        req(ev.add_member_variable(name, T_INT, '0'), '변수 ' + name)
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    fn = Fn(bp, ev, execute)
    origin = fn.player_loc()
    near = fn.h('GetNearestEnemy', exec_=False, From=origin, RangePixels=240)
    has = fn.is_valid((near, 'ReturnValue'))
    aim = fcall(ev, '/Script/Action_RogueLike.ARBaseCharacter.GetAimDirection')
    wire(fn.owner(), 'ReturnValue', aim, 'self')
    far = fn.pure(KML + 'Multiply_VectorFloat', A=(aim, 'ReturnValue'), B=80 * 3.125)
    front = fn.pure(KML + 'Add_VectorVector', A=origin, B=(far, 'ReturnValue'))
    spot = fn.pure(KML + 'SelectVector', A=fn.visual((near, 'ReturnValue')), B=(front, 'ReturnValue'), bPickA=has)
    pool = fn.v('OilPool', Location=(spot, 'ReturnValue'), Seconds=6)
    s1 = ev.add_set_member_variable_node('OilZone')
    fn.run(s1)
    wire(pool, 'ReturnValue', s1, 'OilZone')
    area = fn.h('AddEmberBoostArea', Center=fn.offset((spot, 'ReturnValue'), 0, 8), RadiusPixels=44, Seconds=6)
    s2 = ev.add_set_member_variable_node('OilArea')
    fn.run(s2)
    wire(area, 'ReturnValue', s2, 'OilArea')
    fn.run(end_action(fn, execute), 'then')
    tidy(ev)
    fn, entry = function(bp, 'OnIgnited', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    get_area = fn.g.add_get_member_variable_node('OilArea')
    inside = fn.h('IsInEmberBoostArea', exec_=False, Target=(entry, 'Target'), AreaId=(get_area, 'OilArea'))
    fn.branch((inside, 'ReturnValue'))
    c = fn.h('GetEmberBoostAreaCenter', exec_=False, AreaId=(get_area, 'OilArea'))
    get_zone = fn.g.add_get_member_variable_node('OilZone')
    fn.v('OilBoom', ZoneId=(get_zone, 'OilZone'))
    within = fn.h('GetEnemiesWithin', exec_=False, Center=(c, 'Center'), RadiusPixels=52)
    loop = fn.g.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    fn.run(loop, 'Completed', 'Exec')
    wire(within, 'ReturnValue', loop, 'Array')
    body = Fn(bp, fn.g, loop, 'LoopBody')
    body._hub = fn.hub()
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=1.2, Attribute='Fire', RelicId='N083', Kind='Extra')
    body.h('Ignite', Target=(loop, 'ArrayElement'), IgniteSeconds=3)
    fn.h('RemoveEmberBoostArea', AreaId=(get_area, 'OilArea'))
    reset = fn.g.add_set_member_variable_node('OilArea')
    fn.run(reset)
    val(reset, 'OilArea', 0)
    finish(fn)
    subscribe_all(bp, [('점화', 'OnIgnited')])


def make_n115(bp):
    # 6초마다 300px 안 가장 가까운 적(없으면 아무 적)에 혜성: 40px 180% + 원소 상태 2배, 1.6초 자국(0.5초마다 30px 10%)
    fn, entry = function(bp, 'CometImpact', [('Location', T_VECTOR)])
    within = fn.h('GetEnemiesWithin', exec_=False, Center=(entry, 'Location'), RadiusPixels=40)
    loop = fn.g.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    fn.run(loop, 'Completed', 'Exec')
    wire(within, 'ReturnValue', loop, 'Array')
    body = Fn(bp, fn.g, loop, 'LoopBody')
    body._hub = fn.hub()
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=1.8, Attribute='Fire', RelicId='N115', Kind='Plain')
    body.h('DoubleElementStates', Target=(loop, 'ArrayElement'), MaxEmbers=fn.ember_max())
    finish(fn)
    fn, entry = function(bp, 'CraterTick', [('Location', T_VECTOR)])
    fn.h('ApplyRelicAreaDamageExcept', Center=(entry, 'Location'), RadiusPixels=30, Multiplier=.1, Attribute='Fire', RelicId='N115', Kind='Plain')
    finish(fn)
    fn, entry = function(bp, 'CometTick', [])
    cd = fn.h('TryCooldown', Key='N115.Comet', Seconds=6)
    fn.branch((cd, 'ReturnValue'))
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=300)
    br = fn.branch(fn.is_valid((near, 'ReturnValue')))
    # 300px 안에 있으면 그 적, 없으면 아무 적(시연 nearest(P, 300) || alive()[0])
    for out, target_range in (('then', 300), ('else', 0)):
        f2 = Fn(bp, fn.g, br, out)
        f2._hub, f2._vfx, f2._owner = fn.hub(), fn.vfx(), fn.owner()
        pick = near if out == 'then' else f2.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=0)
        if out == 'else':
            f2.branch(f2.is_valid((pick, 'ReturnValue')))
        strike = f2.v('CometStrike', TargetLocation=f2.visual((pick, 'ReturnValue')))
        f2.delegate(strike, 'OnImpact', 'CometImpact')
        f2.delegate(strike, 'OnCraterTick', 'CraterTick')
    finish(fn)

    def reg(a):
        # 0.1초마다 확인(시연 tick의 ready('comet', 6): 처음엔 바로, 그 뒤 6초마다)
        timer = action(a.g, 'AR|Item|Timer|SetItemTimerbyEvent')
        a.run(timer)
        val(timer, 'Time', .1)
        val(timer, 'bLooping', 'true')
        a.delegate(timer, 'Event', 'CometTick')
    subscribe_all(bp, [], reg)


BUILDERS = {'N001': make_n001, 'N002': make_n002, 'N003': make_n003, 'N004': make_n004, 'N055': make_n055, 'N057': make_n057,
            'N071': make_n071, 'N076': make_n076, 'N079': make_n079, 'N083': make_n083, 'N115': make_n115}


def runtime_path(row):
    root = '/Game/Game/Objects/Items/Relics/' + row['kind'] + '/' + row['id']
    return root + '/Runtime/BP_Relic_' + row['id'] + '_v6'


REBUILD = {k for a in sys.argv if a.startswith('--rebuild=') for k in a.split('=', 1)[1].split(',')}


def build(row):
    path = runtime_path(row)
    if row['id'] in REBUILD and base.ASSETS.does_asset_exist(path):
        # 지정한 v6 BP만 지우고 다시 만든다(옛 BP는 건드리지 않음)
        req(base.ASSETS.delete_asset(path), '다시 만들기 전 지우기: ' + path)
    if base.ASSETS.does_asset_exist(path):
        bp = base.load(path, u.Blueprint)
    else:
        req(not CHECK_ONLY, '새 BP 없음: ' + path)
        bp = B.create_blueprint_asset_with_parent(path, u.ARLoadoutItemInstance)
        req(bp is not None, 'BP 생성: ' + path)
        BUILDERS[row['id']](bp)
        base.ASSETS.set_metadata_tag(bp, 'RelicCatalogueId', row['id'])
        base.ASSETS.set_metadata_tag(bp, 'RelicRework', 'v6')
    req(B.compile_blueprint(bp), '컴파일: ' + path)
    for gname in ('OnHit', 'OnKill', 'OnHurt', 'OnDodge', 'OnIgnited', 'S01_Hit', 'S01_Boom', 'S01_Kill', 'S01_ZoneTick', 'S02_Shatter', 'S02_ShardHit',
                  'FireballArrive', 'FootEnter', 'WickBurst', 'WickReady', 'InkTick', 'CometTick', 'CometImpact', 'CraterTick', 'OnSetCountChanged'):
        try:
            g = G.get_graph_editor_by_name(bp, gname)
        except Exception:
            g = None
        if g:
            req(not g.list_nodes_with_errors(), '그래프 오류: ' + path + ' ' + gname)
    req(not G.get_graph_editor(B.find_event_graph(bp)).list_nodes_with_errors(), '이벤트 그래프 오류: ' + path)
    if not CHECK_ONLY:
        base.save(bp)
    return bp


def swap_definition(row, bp):
    da = base.load(base.definition_path(row['id']), u.ARItemDefinition)
    cls = B.generated_class(bp)
    if da.get_editor_property('runtime_behavior_class') != cls:
        req(not CHECK_ONLY, 'DA 런타임 미교체: ' + row['id'])
        da.set_editor_property('runtime_behavior_class', cls)
    if row['id'] == 'N071' and len(da.get_editor_property('default_stat_modifiers')):
        req(not CHECK_ONLY, 'N071 옛 스탯 남음')
        da.set_editor_property('default_stat_modifiers', [])
    if not CHECK_ONLY:
        base.save(da)


def main():
    out = []
    for key in IDS:
        row = ROWS[key]
        bp = build(row)
        swap_definition(row, bp)
        out.append(key)
        u.log('[relic v6] ' + key + ' ok')
    u.log('[relic v6] 완료: ' + ', '.join(out))


if __name__ == '__main__':
    main()
