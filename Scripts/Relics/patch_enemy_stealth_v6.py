"""유물 재설계 v6(N124 아서의 망토 은신): 적 기반 BP_EnemyBase의 RefreshTarget 맨 앞에 "플레이어가 은신 중이면 대상 없음" 확인을 덧붙인다.
사용자 허락(2026-11-29, 이번 한 번 친구 코드 수정). 기존 노드는 지우지 않고, 은신이 아니면 원래 흐름 그대로.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>. 이미 들어가 있으면 다시 넣지 않는다."""
import unreal as u

B = u.BlueprintEditorLibrary
G = u.BlueprintGraphEditor
PATH = '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase'


def req(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def pin(node, name):
    for p in B.list_all_pins(node):
        if str(p.get_pin_name()).replace(' ', '') == name:
            return p
    raise RuntimeError('핀 없음 %s.%s' % (B.get_node_title(node), name))


bp = u.load_asset(PATH)
g = G.get_graph_editor_by_name(bp, 'RefreshTarget')
titles = [str(B.get_node_title(n)) for n in g.list_all_nodes()]
if any('IsPlayerStealthed' in t or '은신 중' in t for t in titles):
    u.log('[stealth] 이미 들어가 있음')
else:
    entry = [n for n in g.list_all_nodes() if str(B.get_node_title(n)) == 'RefreshTarget'][0]
    then = pin(entry, 'then')
    old = then.list_connected_pins()
    req(len(old) == 1, '원래 첫 노드 연결: %d' % len(old))
    first = old[0]
    then.break_pin_links()
    hub = g.create_node_from_name('월드서브시스템|GetARRelicCombatHub', u.Vector2D(0, 0), [])
    req(hub is not None, '허브 노드')
    st = g.add_call_function_node('/Script/Action_RogueLike.ARRelicCombatHub.IsPlayerStealthed')
    req(st is not None, '은신 중 노드')
    req(pin(hub, 'ReturnValue').try_create_connection(pin(st, 'self')), '허브 → 은신 중')
    br = g.add_branch_node()
    req(then.try_create_connection(pin(br, 'execute')), '시작 → 분기')
    req(pin(st, 'ReturnValue').try_create_connection(pin(br, 'Condition')), '은신 중 → 조건')
    # 은신이면: 대상 비우고 bValid = 거짓으로 반환
    clear = g.add_set_member_variable_node('TargetActor')
    req(pin(br, 'then').try_create_connection(pin(clear, 'execute')), '분기 참 → 대상 비움')
    ret = g.add_return_node()
    req(ret is not None, '반환 노드')
    req(pin(clear, 'then').try_create_connection(pin(ret, 'execute')), '대상 비움 → 반환')
    pin(ret, 'bValid').set_pin_value('false')
    # 아니면 원래 흐름
    req(pin(br, 'else').try_create_connection(first), '분기 거짓 → 원래 첫 노드')
    for i, n in enumerate([hub, st, br, clear, ret]):
        n.set_node_pos(u.IntPoint(-200 + i * 220, -320))
    req(B.compile_blueprint(bp), '컴파일')
    req(not g.list_nodes_with_errors(), '그래프 오류')
    u.EditorAssetLibrary.save_asset(PATH, only_if_is_dirty=False)
    u.log('[stealth] 넣음: ' + PATH)
