"""Offline relic reference. --snapshot reads Unreal assets; normal mode only writes HTML.

Read 유물_작업검증.md before execution. No asset save/import/compile or ArtSource upload.
--check verifies generated content, source hashes, coverage and document structure.
"""
import ast
import hashlib
import json
import re
import sys
from collections import Counter
from html import escape, unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DEST = ROOT / 'Docs/Guides/아이템제작/구현유물_132종_상세설명.html'
SNAPSHOT = HERE / 'relic_guide_snapshot.json'
DATE = '2026-11-04'


def read(name):
    return json.loads((HERE / name).read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def asset_file(path):
    return ROOT / ('Content/' + path.split('.')[0].removeprefix('/Game/') + '.uasset')


def set_display_description(row):
    """Approved UI-only suffix; effect text remains the gameplay manifest text."""
    if not str(row.get('set','')).startswith('S'):
        return row['effect']
    sets = read('relic_set_manifest.json')
    sid = row['set']
    definition = next(s for s in sets['set_definitions'] if s[0] == sid)
    lines = [f'<강조>{definition[1]} 세트 · <세트개수 태그="Set.{sid}"/>/{definition[2]}</>']
    lines += [f'<세트 태그="Set.{sid}" 필요="{s[1]}">{s[1]}개 효과: {s[2]}</>'
              for s in sets['stages'] if s[0] == sid]
    return row['effect'] + '\n\n' + '\n'.join(lines)


def named_set_display_description(row):
    """Keep the authored ability name above the base effect and set details."""
    display = set_display_description(row)
    if not row.get('ability_name'):
        return display
    return '<강조>' + row['ability_name'] + '</>\n' + display


def snapshot():
    import unreal
    rows = read('relic_manifest.json')['relics']
    vfx = read('relic_vfx_manifest.json')['assets']
    out = {'date': DATE, 'definitions': {}, 'bindings': [], 'used_visuals': [], 'hashes': {}, 'visual_design': {}}
    indirect_visuals = set()
    protected = {str(p.relative_to(ROOT)): sha(p) for folder in ['Content', 'Source', 'Config']
                 for p in (ROOT / folder).rglob('*') if p.is_file()}
    for row in rows:
        item = unreal.load_asset(row['definition_asset'])
        assert item is not None, row['id']
        get = item.get_editor_property
        assert get('item_id') == row['item_id'], row['id']
        assert str(get('short_description')) == row['short_description'], row['id']
        allowed_descriptions = (row['effect'], set_display_description(row),
                                row.get('detailed_description'), named_set_display_description(row))
        assert str(get('detailed_description')) in allowed_descriptions, row['id']
        entry = {'runtime_class': get('runtime_behavior_class').get_path_name(), 'skills': []}
        for skill in get('skill_definitions'):
            cost = skill.get_editor_property('resource_cost')
            entry['skills'].append({
                'id': str(skill.get_editor_property('skill_id')),
                'display_name': str(skill.get_editor_property('skill_display_name')),
                'cooldown': skill.get_editor_property('base_cooldown'),
                'mana': cost.get_editor_property('mana'), 'stamina': cost.get_editor_property('stamina'),
                'cooldown_group': str(skill.get_editor_property('cooldown_time_group')),
                'cooldown_reduction': skill.get_editor_property('bApplyCooldownReduction'),
                'attack_speed_scaling': skill.get_editor_property('bScaleWithAttackSpeed'),
                'action_request': skill.get_editor_property('action_request').export_text(),
            })
        assert len(entry['skills']) == (row['kind'] == 'Active'), row['id']
        out['definitions'][row['id']] = entry
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.search_all_assets(synchronous_search=True)
    for data in registry.get_assets_by_path('/Game/Game/Objects/Items/Relics', recursive=True):
        if str(data.asset_class_path.asset_name) != 'Blueprint':
            continue
        bp = data.get_asset()
        if unreal.EditorAssetLibrary.get_metadata_tag(bp, 'RelicVisualEmitter') != '1':
            continue
        for graph in unreal.BlueprintEditorLibrary.list_graphs(bp):
            editor = unreal.BlueprintGraphEditor.get_graph_editor(graph)
            for node in editor.list_all_nodes():
                pins = {str(p.get_pin_name()): p for p in node.list_all_pins()}
                if not {'Flipbook', 'Key', 'Id', 'Target', 'Rotation', 'then', 'execute'} <= pins.keys():
                    continue
                name = pins['Id'].get_pin_value()
                if not any(a['name'] == name for a in vfx):
                    continue
                uid = pins['Key'].get_pin_value().split(':')[0]
                # SharedShield is keyed globally, while its creation belongs to this BP's relic/set.
                if uid == 'SharedShield':
                    uid = next((r['id'] for r in rows if bp.get_name() == 'BP_Relic_' + r['id']), '')
                    if not uid:
                        match = re.search(r'BP_Relic_(N\d{3})_Set', bp.get_name())
                        sid = next((r['set'] for r in rows if match and r['id'] == match[1]), 'SharedShield')
                        uid = {'S05': 'S05-2', 'S09': 'S09-4', 'S12': 'S12-5'}.get(sid, sid)
                out['bindings'].append({'id': uid, 'visual': name, 'asset': str(data.package_name),
                                        'graph': graph.get_name()})
                if 'Break' in pins:
                    indirect_visuals.update(a['name'] for a in vfx if a['flipbook'] == pins['Break'].get_pin_value())
    # Copy descriptions only. Raw images, frames and source-pack files remain in ArtSource.
    design_path = ROOT / 'ArtSource/Items/Relics/VFX/manifest.json'
    if design_path.exists():
        for asset in json.loads(design_path.read_text(encoding='utf-8-sig'))['assets']:
            prompt = asset.get('original_prompt', '')
            palette = re.search(r'Palette:\s*(.*?)\.', prompt)
            motif = re.search(r'(?:Relic-specific visual motif|Visual motif):\s*(.*?)\.', prompt)
            out['visual_design'][asset['name']] = {
                'storyboard': asset.get('storyboard', ''),
                'palette': palette[1] if palette else '', 'motif': motif[1] if motif else '',
            }
    relevant = [HERE / f for f in ['relic_manifest.json', 'relic_set_manifest.json', 'relic_vfx_manifest.json']]
    relevant += [asset_file(r['definition_asset']) for r in rows]
    relevant += [asset_file(b['asset']) for b in out['bindings']]
    relevant += [asset_file(a['flipbook']) for a in vfx]
    for path in sorted(set(relevant)):
        out['hashes'][path.relative_to(ROOT).as_posix()] = sha(path)
    assert len(out['bindings']) == 258, len(out['bindings'])
    out['used_visuals'] = sorted({b['visual'] for b in out['bindings']} | indirect_visuals)
    assert len(out['used_visuals']) == 115, out['used_visuals']
    after = {str(p.relative_to(ROOT)): sha(p) for folder in ['Content', 'Source', 'Config']
             for p in (ROOT / folder).rglob('*') if p.is_file()}
    assert protected == after, 'Read-only snapshot changed protected files'
    SNAPSHOT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'PASS snapshot: {len(rows)} DA, 27 skills, 258 bindings, protected {len(protected)} files unchanged')


# Approved exceptions that cannot be recovered from a short UI sentence.
NOTES = {
    'N001': ['한 번 맞힌 뒤 공격을 멈춰도 1·2·3초에 피해가 각각 발생한다. 같은 출처 DOT는 갱신 방식이다.'],
    'N002': ['처치한 적 위치의 주변 적을 공격한다. N001 DOT 처치를 일반 직접 처치로 세지 않는다. S01 폭발과 독립이다.'],
    'N003': ['같은 유물 둔화는 중첩하지 않고 시간을 갱신한다. S02의 15%와 함께 적용되면 처음 2초는 25%, 다음 1초는 15%다.'],
    'N004': ['전방 원뿔의 전체 각도는 60도다. 450cm 안이라도 원뿔 바깥·벽 뒤 적은 제외한다.', '속박은 이동을 막는 상태다. 기절처럼 모든 행동을 막는 효과로 해석하지 않는다.'],
    'N006': ['체력을 주기적으로 재생하지 않는다. 마나·스태미나의 실제 회복량은 최대치에 의해 제한된다.'],
    'N008': ['처음 맞은 적을 중심으로 250cm 안의 최근접 다른 적 1명을 고른다. 개별 효과와 S04 2개 효과는 독립이다.'],
    'N009': ['길이 650cm·폭 60cm의 즉시 광선 판정이다. 이동하는 탄환이 아니다.', 'S04 3개 완성 시 추가 타격 가능한 대상에게 80%P 마법 피해 1회가 더해진다. 고정 추가 그로기는 없다.'],
    'N010': ['획득 시 받는 보호막이다. 시간 만료 없이 피해로 소모될 때까지 남으며 주기적으로 다시 생기지 않는다.'],
    'N011': ['전체 보호막이 피해로 0이 된 사건을 확인한다. 만료·수동 제거를 파괴로 취급하지 않는다.'],
    'N012': ['같은 유물의 기존 보호막을 교체한다. 다른 유물의 보호막을 함께 제거하지 않는다.'],
    'N015': ['조준 최대 거리는 450cm다. 범위 밖 조준은 최대 거리로 제한하고 첫 벽 충돌점이 있으면 그곳에 생성한다.', '사용 1~4초에 총 4회 피해를 준다. 장판은 최초 위치에 고정되고 소유자는 이동·공격할 수 있다.', '안개 안에서만 15% 둔화한다. 나가거나 장판 종료 시 이 출처의 둔화는 즉시 해제된다.', 'S06 3개 여부는 사용 시 고정한다. 완성 사용 시 70%P DOT·대상별 첫 접촉 1회 속박 1초로 강화한다.'],
    'N016': ['경직력 스탯 +3이다. 기본 경직 피해를 3으로 설정하는 효과가 아니다. S07 감지를 위해 런타임 BP도 있다.'],
    'N019': ['소유자 전체의 일반 직접 적중 횟수를 센다. 여러 적을 번갈아 맞혀도 누적된다. 6초 간격 중에는 쌓지 않는다.'],
    'N020': ['거리 안의 살아 있는 적은 벽 너머라도 조건에 포함한다. 이동 입력·실제 이동 거리로 조건을 판단하지 않는다.'],
    'N021': ['대상별 보너스를 발동한 기록을 남긴다. 같은 대상의 두 번째 적중부터 보너스를 반복하지 않는다.'],
    'N022': ['정지 조건은 삭제되었다. 움직이면서도 직접 무피격 3초를 달성하면 적용된다. DOT를 직접 피격으로 세지 않는다.'],
    'N023': ['포획 화살은 관통하지 않는다. 첫 적 또는 벽에서 끝난다. 속박 표시는 탄 소멸 뒤에도 상태가 끝날 때까지 유지된다.'],
    'N026': ['실제 소비 사건을 사용한다. 단순히 현재 자원이 낮아졌다는 이유로 발동하지 않는다. 마나↔스태미나 양방향은 하나의 간격을 공유한다.'],
    'N027': ['현재 마나·스태미나 비율을 함께 확인한다. 최대 자원 수치 자체를 늘리는 효과가 아니다.'],
    'N030': ['처치 위치를 중심으로 350cm의 최근접 다른 적을 선택해 그 위치에서 유령탄을 발사한다.'],
    'N031': ['여기서 회피는 피해 판정의 확률 회피다. Space 구르기 사용만으로 회복이 발생하지 않는다.'],
    'N032': ['가까운 서로 다른 적을 우선 선택한다. 추적 대상이 사라지면 해당 탄도 사라진다.'],
    'N034': ['최대 마나 +15는 DA 기본 스탯 보정이다. S11 감지를 위한 런타임 BP가 함께 있다.'],
    'N036': ['마나를 한 번에 실제로 10 이상 소비해야 준비된다. 6초 동안 강화는 1개만 보관한다.', '준비 중 조건을 다시 만족하면 6초를 갱신한다. 추가 피해 발동 후 5초 간격 중에는 새 강화가 준비되지 않는다.'],
    'N037': ['사용 즉시 총 15%를 회복하지 않는다. 1·2·3·4·5초에 3%H 회복과 60%P 파동을 각각 처리한다.', '이동·다른 공격이 가능하며 파동은 그때그때 소유자의 현재 위치를 중심으로 한다. 회복력 배율은 적용하지 않는다.'],
    'N041': ['획득 당시 이미 체력 35% 이하이면 최초 발동한다. 이후 35% 위로 회복했다가 다시 내려가야 재발동하며 20초 간격도 필요하다.', '간격 종료까지 저체력으로 기다리는 것만으로 반복 발동하지 않는다. 치명적 피해를 취소하거나 부활시키지 않는다.'],
    'N045': ['최대 체력 보정과 현재 체력 회복은 별개다. 획득 즉시 15 회복한다고 시험하지 않는다.'],
    'N047': ['구르기 스태미나 비용 스탯을 3 줄인다. 모든 액티브의 스태미나 비용을 줄이는 효과가 아니다.'],
    'N048': ['확률에 4%p를 더한다. 기존 10%라면 다른 제한 적용 전 14%가 된다.'],
    'N054': ['적중 직전의 체력이 가득 찼는지 판정한다. 처음 조건을 못 만족한 적도 나중에 전부 회복하면 보너스를 받을 수 있다. 실제 발동한 대상만 1회 기록한다.'],
    'N063': ['주변 적을 남겨 두고 기다려 회복하는 재생형 기획은 삭제되었다. 저체력에서 일반 직접 처치해야 회복한다.'],
    'N064': ['600cm 거리 조건은 벽 너머의 적도 포함한다. 직접 무피격 4초와 주기 조건을 모두 만족해야 한다.'],
    'N066': ['N054처럼 발동한 대상만 1회 기록한다. 초기 적중에 조건이 안 맞았어도 전부 회복한 뒤 조건을 충족할 수 있다.'],
    'N071': ['공용 DOT 감소 스탯을 사용한다. 공허 피해의 방어·감소 우회 특성은 유지된다. 플레이어용 짧은 설명에는 지속 피해 감소만 표기한다.'],
    'N072': ['정지 조건은 삭제되었다. 현재 마나 50% 이하 + 주변 적 조건이 필요하다. 회복 후 50%를 넘으면 다음 주기부터 발동하지 않는다.'],
    'N076': ['주기마다 다음 일반 직접 적중용 강화 1개를 준비한다. 10초 이내 적중하지 않으면 사라진다.'],
    'N077': ['돌 3개를 조준 방향 기준 -20도·0도·+20도로 동시에 던진다. 각 돌은 첫 적 또는 벽에서 끝난다.'],
    'N078': ['소유자 보호막과 주변 적 속박을 각각 처리한다. 보호막 유지 화면은 공용 테두리 정책을 따른다.'],
    'N079': ['10% 둔화는 동일 출처 중첩 없이 갱신하고 다른 유물 둔화와 합산한다. 잉크탄은 첫 적 또는 벽에서 끝난다.'],
    'N082': ['면역은 새로 들어오는 기절·속박을 막는다. 이미 걸린 CC를 해제하는 정화 스킬이 아니다.'],
    'N083': ['고정 장판은 사용 1~3초에 총 3회 피해를 준다. 사용 뒤 이동·다른 공격이 가능하다. 최대 거리 450cm·첫 벽 충돌점 배치 규칙을 따른다.'],
    'N086': ['맞은 적을 중심으로 250cm 안의 최근접 다른 적 1명을 선택한다.', '처치 공격에서도 연쇄한다. 사망 콜백이 적을 이동·즉시 삭제해도 HitContext에 저장된 타격 당시 위치를 사용한다. 대상 탐색·벽 판정·번개 연결광 시작점 모두 같은 위치이며 좌표 (0,0,0)도 허용한다.'],
    'N087': ['치명타를 낸 공격 대상 방향의 -15도·+15도로 파편탄 2개를 동시에 발사한다. 각 파편은 최대 450cm·첫 적/벽에서 종료한다.'],
    'N089': ['회복 기준은 이번 직접 피해로 실제 잃은 체력이다. 총 결손 체력의 20%를 회복하는 효과가 아니다. 보호막 흡수량은 제외한다.'],
    'N090': ['만료로 끝난 보호막에는 발동하지 않는다. 전체 보호막이 피해로 깨져야 스태미나 회복·이속 버프를 얻는다.'],
    'N093': ['적별 카운터가 독립적이다. 5초 제한은 마지막 적중부터 갱신되며 5초 이상 비면 다시 시작한다.', '6초 전체 발동 간격 중 모든 대상의 적중을 누적하지 않는다. 간격 종료 뒤 새로 3회가 필요하다.'],
    'N094': ['600cm 거리 조건은 벽 너머 적도 포함한다. 보호막을 얻었다는 이유만으로 무피격 경과를 초기화하지 않는다.'],
    'N096': ['강화는 1개다. 준비 중 다시 직접 체력 피해를 받으면 6초를 갱신하고 가장 최근 피해 속성으로 바꾼다.', '발동 후 6초 간격 중에는 새로운 강화가 준비되지 않는다. 보호막에 전부 흡수되어 체력 피해가 0이면 충전 조건을 만족하지 않는다.'],
    'N098': ['현재 승인 수치는 15%다. 같은 유물의 둔화는 시간 갱신, 다른 유물과는 합산한다.'],
    'N100': ['2초 동안 새 기절·속박을 막는다. 기존 CC 해제 또는 모든 종류의 경직 면역으로 해석하지 않는다.'],
    'N101': ['조준 방향 -15도·0도·+15도의 관통 화살 3개다. 각 화살은 동일 적에게 1회만 피해를 주고 지형 벽에서는 끝난다.'],
    'N102': ['첫 적중 뒤 직전 적중 위치 250cm의 최근접 미방문 적으로 이어진다. 이미 맞은 적에게 되돌아가지 않는다.', '처치한 공격의 위치를 이 스킬 내부에서 보존해 다음 연쇄에 사용한다. N086의 사후 공통 이벤트 위치 스냅샷 사용과 구분한다.'],
    'N103': ['첫 직접 물리 피해 60%P와 뒤의 물리 DOT 40%P × 5회가 별개다. 연출이 녹색이어도 피해 판정은 물리다.'],
    'N104': ['경직 면역 3초와 보호막 8초의 수명이 다르다. 기절·속박 면역은 제공하지 않는다.'],
    'N105': ['500cm 안의 가까운 적 최대 3명을 선택한다. 대상이 없으면 스킬 사전 조건을 통과하지 않는다. 각 탄은 자기 대상을 추적한다.'],
    'N106': ['사용 즉시 고정 위치의 반경 200cm에 1회 피해·속박을 준다. 적을 기다렸다 나중에 발동하는 지속 덫이 아니다.', '최대 거리 450cm·범위 밖 조준 제한·첫 벽 충돌점 배치 규칙을 따른다.'],
    'N107': ['스태미나 25는 공통 스킬 승인 때 1회 소비한다. 런타임이 별도로 다시 차감하지 않는다. 실제 마나 회복은 최대치로 제한된다.'],
    'N108': ['공속 스탯 +30%와 회피 확률 +10%p를 5초 동안 적용한다. 액티브 유물 쿨다운은 공속 비례를 사용하지 않는다.'],
    'N109': ['즉시 회복 + 새 기절·속박 면역이다. 이미 걸린 상태를 즉시 해제하지 않는다.'],
    'N111': ['공격자에게 반격할 수 있을 때만 보호막도 받는다. 공격자가 죽었거나 벽에 막혀 반격이 불가능하면 보호막을 단독 지급하지 않는다.'],
    'N113': ['맞힌 적 중심 300cm에서 최근접 다른 적 최대 2명을 고른다. 기획상 원래 적을 처치한 공격에도 연쇄한다. 즉시 삭제되는 적의 위치 관련 검수는 제한 항목을 참고한다.'],
    'N114': ['획득 당시 이미 체력 30% 이하이면 최초 발동한다. 이후 30% 위로 회복한 뒤 재진입과 30초 간격을 모두 만족해야 한다. 부활 효과가 아니다.'],
    'N115': ['선택 당시 적 위치에 표식을 남기고 0.6초 뒤 그 위치에서 폭발한다. 표시 이후 적이 움직이면 폭발 중심까지 같이 이동한다고 가정하지 않는다.'],
    'N116': ['발동 간격 중 최대 1회분을 저장한다. 간격 종료 후 조건을 만족하면 자동 발동한다. 여러 번을 동시에 방출하지 않는다.'],
    'N117': ['처치마다 공속 스택 5%를 최대 4개까지 쌓고 6초를 갱신한다. 최대 공속 보너스는 20%다.', '이번 스택 유지 구간에서 처음 4개에 도달할 때만 보호막을 준다. 4중첩 상태로 계속 처치한다고 보호막을 매번 새로 주지 않는다.'],
    'N118': ['실제 체력 회복량을 센다. 과회복으로 버려진 양은 누적하지 않는다. 간격 중 최대 1회분만 보관한다.', '자신 중심 220cm 안에 벽에 막히지 않은 공격 가능 적이 있어야 자동 방출한다. 적이 없으면 1회분을 보관한다.'],
    'N119': ['사용 1~5초에 총 5회 파동, 첫 파동만 0.8초 기절이다. 폭풍 중심은 이동하는 소유자를 따른다.', '행동이 실제로 취소되면 연출·후속 파동이 끝난다. 현재 기본 구르기 취소는 false이므로 Space가 취소 키라고 안내하지 않는다.'],
    'N120': ['이 공격의 실제 결과로 처치한 경우에만 두 자원을 회복한다. 공허 피해도 지형 벽에는 막힌다.'],
    'N121': ['최대 900cm까지 관통하는 이동 성창이다. 적마다 1회 직접 물리 피해, 살아 있는 적에게 1초 속박을 준다. 고정 추가 그로기는 없다.'],
    'N122': ['물리 추가 피해의 방어력 우회다. 모든 저항·피해 감소를 무시하는 공허 피해로 바꾸지 않는다.'],
    'N123': ['반격 가능한 경우에만 보호막과 반격을 함께 처리한다. 상대가 삭제되거나 벽 때문에 반격 불가능하면 보호막도 지급하지 않는다.'],
    'N124': ['확률 회피 성공이 조건이다. 구르기 입력만으로 직접 피해 버프와 스태미나 회복을 받지 않는다.'],
    'N125': ['한 번 보호막이 발동하면 새 직접 피격 전까지 다시 준비되지 않는다. 새 피격 후 8초 무피격과 16초 간격이 필요하다.', '독립 20% 받는 피해 감소는 별도로 유지된다. 공허의 우회 특성은 공통 피해 규칙을 따른다.'],
    'N126': ['600cm 안에 반격 가능한 적이 있을 때만 회복한다. 반격할 적이 없거나 전부 벽에 가려지면 회복만 따로 지급하지 않는다.'],
    'N127': ['최대 조준 600cm·반경 300cm의 고정 장판이다. 사용 1~4초에 4회 파동, 첫 파동만 속박 1.5초다.', '사용 뒤 이동·다른 공격이 가능하다. 최대 거리 제한·첫 벽 충돌점 생성 규칙을 따른다.'],
    'N128': ['처음 보호막은 획득 즉시, 이후 20초 주기로 지급한다. 보호막 유지 12초와 폭발 간격 12초는 별개다.', '폭발은 출처 하나의 보호막 소멸이 아니라 전체 보호막이 피해로 0이 되었을 때 발동한다.'],
    'N129': ['소유자 전체 직접 적중을 센다. 서로 다른 적을 번갈아 맞혀도 3회가 되면 세 번째 적 위치에서 파동을 낸다.', '5초 간격 중 적중은 누적하지 않고 종료 뒤 새 3회가 필요하다.'],
    'N130': ['대상별 마지막 적중부터 5초를 갱신한다. 전체 5초 발동 간격 중 미누적, 종료 뒤 새 3회가 필요하다.', '추가 타격은 아이템 귀속 짧은 예약으로 원래 적중 처리 이후 해결한다. 그 전에 해제·대상 사망이 있으면 추가 타격하지 않는다.'],
    'N131': ['관통 성창의 직접 피해와 물리 DOT가 별개다. 회복은 사용 시 즉시 15%H이며 적중마다 반복 회복하지 않는다.', '이미 삭제된 대상에게 부착 연출을 생성하지 않도록 유효성을 검사한다. 살아 있는 대상의 DOT 연출은 4초 후 끝난다.'],
    'N132': ['주변 다른 적 존재 조건에는 벽 너머 적도 포함한다. 실제 파동 피해는 벽 뒤 적을 제외한다.', '일반 직접 처치 위치의 파동이며 파동 자체가 다시 처치 파동을 무한 발생시키지 않는다.'],
}


CSS = '''
.relic-index{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:5px 14px;margin:18px 0}.relic-index a{font-size:.86rem;text-decoration:none}
.filters{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0}.filters select{background:var(--bg);color:var(--text);border:1px solid var(--line);padding:8px;border-radius:5px;font:inherit}
.filters label{display:flex;gap:6px;align-items:center}.badge{border:1px solid var(--line);border-radius:4px;font-size:.8rem;padding:2px 7px;white-space:nowrap}.T4{color:#ffd991}.T3{color:#d6b5ff}.T2{color:#97dcff}.T1{color:#d0dacb}
.relic>summary{flex-wrap:wrap}.short{color:var(--good);padding:12px;border-left:3px solid var(--good);background:var(--panel2)}.section-title{margin-top:30px}
details.asset-paths{border-top:1px solid var(--line);padding-top:10px;margin-top:16px}.asset-paths code{display:block;margin:5px 0;font-size:.83rem}.visual-card{border:1px solid var(--line);padding:12px 16px;margin:10px 0;border-radius:6px}
.test-steps{border-left:3px solid var(--accent);padding-left:18px}.empty-result{padding:18px;border:1px solid var(--line)}
@media(max-width:600px){.relic>summary{gap:6px}.relic-index{grid-template-columns:repeat(2,minmax(0,1fr))}.filters label{width:100%}.filters select{flex:1}.scroll table{min-width:560px}}
@media print{.relic-index,.filters,.local-toc,.empty-result{display:none!important}.relic,.visual-card{break-inside:auto}.node-body{padding:10px}details>summary{background:#f2f4f6}}
'''

JS = '''
(() => {
 'use strict';
 const cards=[...document.querySelectorAll('details.relic')];
 const query=document.getElementById('node-search');
 const tier=document.getElementById('tier-filter'),kind=document.getElementById('kind-filter'),set=document.getElementById('set-filter');
 const result=document.getElementById('search-result');
 const norm=s=>s.normalize('NFKC').toLocaleLowerCase().replace(/\\s+/g,' ').trim();
 let beforeSearch=null;
 function filter(){
  const q=norm(query.value),tokens=q.split(' ').filter(Boolean);
  const idMatch=/^n?(\\d{1,3})$/i.exec(q),wanted=idMatch?'N'+idMatch[1].padStart(3,'0'):null;
  const active=q||tier.value||kind.value||set.value;
  if(active&&!beforeSearch)beforeSearch=cards.map(c=>[c,c.open]);
  let count=0;
  cards.forEach(c=>{
   const match=(!tier.value||c.dataset.tier===tier.value)&&(!kind.value||c.dataset.kind===kind.value)&&(!set.value||c.dataset.set===set.value)&&(wanted?c.id===wanted:tokens.every(t=>c.dataset.search.includes(t)));
   c.hidden=!match;
   document.querySelector('.relic-index a[href="#'+c.id+'"]').hidden=!match;
   if(match){count++;if(q)c.open=true;}
  });
  if(!active&&beforeSearch){beforeSearch.forEach(([c,open])=>c.open=open);beforeSearch=null;}
  result.textContent=`유물 ${count} / ${cards.length}종 표시. 세트와 공통 설명은 아래에서 별도로 펼칠 수 있습니다.`;
  document.getElementById('no-results').hidden=count!==0;
 }
 [query,tier,kind,set].forEach(el=>el.addEventListener(el===query?'input':'change',filter));
 document.getElementById('clear-search').addEventListener('click',()=>{query.value=tier.value=kind.value=set.value='';filter();query.focus();});
 const all=()=>[...document.querySelectorAll('main details')];
 document.getElementById('expand-all').addEventListener('click',()=>all().filter(el=>!el.hidden).forEach(el=>el.open=true));
 document.getElementById('collapse-all').addEventListener('click',()=>all().forEach(el=>el.open=false));
 function hash(){
  let el;try{el=document.getElementById(decodeURIComponent(location.hash.slice(1)));}catch(_){return;}
  if(!el)return;
  query.value=tier.value=kind.value=set.value='';filter();
  for(let p=el;p;p=p.parentElement){p.hidden=false;if(p.tagName==='DETAILS')p.open=true;}
  requestAnimationFrame(()=>el.scrollIntoView({block:'start'}));
 }
 window.addEventListener('hashchange',hash);
 let printed;
 window.addEventListener('beforeprint',()=>{printed=all().map(el=>[el,el.open,el.hidden]);all().forEach(el=>{el.open=true;el.hidden=false;});});
 window.addEventListener('afterprint',()=>printed?.forEach(([el,open,hidden])=>{el.open=open;el.hidden=hidden;}));
 filter();if(location.hash)hash();
})();
'''


def esc(value):
    return escape(str(value), quote=True)


def para(text):
    return '<p>' + esc(text) + '</p>'


def bullets(items, ordered=False):
    tag = 'ol' if ordered else 'ul'
    return f'<{tag}>' + ''.join('<li>' + esc(t) + '</li>' for t in items) + f'</{tag}>'


def fold(uid, title, content, cls='chapter', opened=False):
    return f'<details id="{esc(uid)}" class="{cls}"' + (' open' if opened else '') + f'><summary>{title}</summary><div class="node-body">{content}</div></details>\n'


def link(href, label):
    return f'<a href="{esc(href)}">{esc(label)}</a>'


def table(headers, rows):
    return '<div class="scroll"><table><thead><tr>' + ''.join('<th scope="col">' + esc(h) + '</th>' for h in headers) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join('<td>' + str(c) + '</td>' for c in row) + '</tr>' for row in rows) + '</tbody></table></div>'


def manual_steps(row):
    effect = row['effect']
    steps = [f"새 PIE에서 BP_Pickup_{row['id']}을 배치·획득한다."]
    if row['kind'] == 'Active':
        steps.append('실제 액티브 슬롯 장착을 확인하고 비용을 충분히 준비한 뒤 슬롯 입력을 한 번 사용한다.')
    elif 'stat' in row and not row.get('set_runtime_actor'):
        steps.append('획득 전후 해당 최종 스탯을 비교한다. 공격·피격 연출이 반드시 나와야 하는 유물은 아니다.')
    elif '확률 회피' in effect:
        steps.append('일반 적의 공격을 받고 실제 확률 회피 성공 결과로 확인한다. 구르기만 누르는 시험과 구분한다.')
    elif '보호막' in effect and '깨지면' in effect:
        steps.append('일반 피해로 전체 보호막을 0으로 만든다. 일부 소모와 시간 만료를 별도로 비교한다.')
    elif '직접 체력 피해' in effect or '피해를 받은' in effect:
        steps.append('보호막 흡수만 일어나지 않도록 준비하고 일반 직접 공격으로 실제 HP 피해를 받는다.')
    elif '처치' in effect:
        steps.append('명시된 체력·자원 조건을 맞추고 일반 직접 공격으로 적을 처치한다. DOT 처치와 비교한다.')
    elif '직접 적중' in effect or '치명타 적중' in effect:
        steps.append('죽지 않을 일반 적을 준비하고 일반 직접 공격을 맞힌다. 치명타 조건이면 실제 치명타 결과로 확인한다.')
    elif '소비' in effect:
        steps.append('비용이 있는 스킬·구르기 등으로 실제 자원을 소비한다. 회복이나 최대치 변경과 구분한다.')
    else:
        steps.append('설명에 적힌 체력·자원 비율 또는 주변 적 조건을 만들고 명시된 시간 동안 관찰한다.')
    if '체력이' in effect or '체력의' in effect and '이하' in effect:
        steps.append('체력 조건의 위·아래를 나누어 시험한다. 저체력 진입형은 회복 후 재진입도 비교한다.')
    steps.append('HP·자원·상태·최종 스탯으로 실제 효과를 확인하고, 아래 연결 연출의 위치·종료도 함께 본다.')
    if '간격' in effect or row['kind'] == 'Active':
        steps.append('발동 직후 재입력/재적중과 간격 종료 후 시도를 비교한다. 간격 중 반복 발동하지 않아야 한다.')
    return steps


def generate():
    sys.path.insert(0, str(ROOT / 'Scripts'))
    from organize_development_guides import navigation
    rows = read('relic_manifest.json')['relics']
    sets = read('relic_set_manifest.json')
    vfx = {a['name']: a for a in read('relic_vfx_manifest.json')['assets']}
    snap = read('relic_guide_snapshot.json')
    set_names = {d[0]: d[1] for d in sets['set_definitions']}
    projectile_source = ast.parse((HERE / 'create_relic_projectile_batch.py').read_text(encoding='utf-8-sig'))
    shots = next(ast.literal_eval(n.value) for n in projectile_source.body if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == 'SHOTS' for t in n.targets))

    def visuals(uid):
        bindings = [b for b in snap['bindings'] if b['id'] == uid or b['id'] == uid.split('-')[0] and b['visual'] == 'FX_Shared_shieldLoop']
        content = ''
        for name in sorted({b['visual'] for b in bindings}):
            asset = vfx[name]
            design = snap['visual_design'].get(name, {})
            use = next((u['when'] for u in asset['uses'] if u['id'] == uid), '')
            if name == 'FX_Shared_shieldLoop':
                use = '보호막 성공 생성 후 전체 보호막이 남아 있는 동안 공용 테두리 1개를 유지한다.'
            elif asset['kind'] in ['적중 섬광', '연쇄 연결광', '연쇄 광선'] and uid not in ['N001', 'N013', 'N055', 'N056', 'N097', 'S06-2']:
                use = use.replace('실제 추가 피해가 적용된', '추가 피해 요청이 접수된')
                use += ' 대기열 추가 공격은 요청 접수 시점에 재생하며 최종 피해 성공 알림과 구분한다.'
            elif name == 'FX_Shared_stagger' and uid in ['N007', 'N017', 'N018', 'N058', 'N092', 'S07-2']:
                use = '그로기 증폭 발동 시 소유자 몸통에 공용 충격 섬광을 한 번 재생한다. 버프 지속 내내 표시하는 루프가 아니다.'
            elif not use:
                use = '아래 저장된 그래프의 효과 처리 위치에서 재생한다. 공용 연출의 수명은 공통 연출 정책을 따른다.'
            places = sorted({b['asset'].rsplit('/', 1)[-1] + ' → ' + b['graph'] for b in bindings if b['visual'] == name})
            content += '<div class="visual-card"><h4>' + esc(asset['kind']) + ' · <code>' + esc(name) + '</code></h4>'
            content += para(use)
            content += para(f"{asset['width']}×{asset['height']}px / {asset['frames']}프레임 / 한 사이클 {asset['duration']:g}초 / 제작 재생 방식: {'반복' if asset['looping'] else '1회'} / 기준점: {asset['anchor']}")
            if design.get('storyboard'):
                content += para('프레임 구성: ' + design['storyboard'])
            if design.get('palette') or design.get('motif'):
                content += para('제작 명세의 색·형태(영문): ' + design.get('palette', '') + ' / ' + design.get('motif', ''))
            content += '<p class="muted">현재 연결: ' + esc(' · '.join(places)) + '</p>'
            content += '<details class="asset-paths"><summary>Flipbook 경로</summary><code>' + esc(asset['flipbook']) + '</code></details></div>'
        if not content:
            content = para('이 항목에는 전용 EmitRelicVisual 호출이 없다. 스탯/조건의 변화와 다른 단계의 연출을 구분해서 확인한다.')
        if any(b['visual'] == 'FX_Shared_shieldLoop' for b in bindings):
            content += para('전체 보호막이 피해로 0이 되면 FX_Shared_shieldBreak를 1회 재생한다. 시간 만료·수동 제거는 조용히 종료한다. 유물별 고유 유지/파괴 이미지를 추가로 겹치지 않는다.')
        return content

    common = '''<p>기준은 이 로컬 프로젝트의 <strong>0.2.0 유물 콘텐츠 + 팀 0.3.2 공통 시스템</strong>이다. 문서 갱신일은 2026-10-16이다. 저장 DA·BP 연결 스냅샷은 2026-10-16에 다시 읽었다. N086의 처치 후 연쇄 위치 조회·연결광을 새 공통 스냅샷에 연결했으며, 효과 수치와 공통 시스템은 그대로다.</p>
<p>132종: T1 60·T2 40·T3 20·T4 12 / 액티브 27·패시브 105 / 12세트·42구성품·24단계. 유물 ID 1~132는 N001~N132와 대응한다. 티어는 DA Additional Tags의 문자열 T1~T4다.</p>
<p>패시브는 등록 후 자동 처리된다. 액티브는 실제 장착한 2개 슬롯에서 사용한다. 중복 유물 출현과 버렸다 재획득하는 게임 흐름은 사용하지 않는 기획이다. T4는 세트가 없고 희박한 등장 확률의 수치는 미정이다.</p>
<p class="note">팀 0.1.6으로 이행된 실제 HP 피해 기반 그로기 수치를 설명한다. 예전 기획의 고정 추가 그로기 수치를 현재 효과로 읽지 않는다. 밸런스·모든 조합·최종 패키지 검증 완료를 뜻하는 문서는 아니다.</p>'''
    terms = table(['용어', '정확한 의미'], [
        ['위력 P', '공격력과 주문력 중 큰 값. 90%P는 방어·저항·감소 전 기본 계수 0.9×P다. 최종 HP 피해가 항상 그 값과 같지는 않다.'],
        ['최대 체력 H', '최종 최대 체력 기준. 10%H 보호막/회복과 현재 체력의 10%를 구분한다. 실제 회복은 최대치로 제한된다.'],
        ['일반 직접 적중·처치', '소유자의 직접 피해 결과이면서 OnHit 발동이 허용된 결과를 사용한다. 유물의 추가 타격·DOT는 기본적으로 OnHit 재발동을 끄므로 무한 연쇄를 만들지 않는다. 무기 테스트에서 OnHit가 꺼져 있으면 적중형 패시브가 발동하지 않는 것이 정상이다.'],
        ['직접 체력 피해', '직접 공격으로 HP에 실제 피해가 들어온 경우. 보호막에 전부 흡수된 피해나 DOT와 구분한다. 직접 피격/무피격 규칙은 개별 조건을 확인한다.'],
        ['확률 회피', '피해 판정의 확률 회피 성공 결과. 구르기 입력 자체와 다르다. %p는 확률 값에 더하는 포인트다.'],
        ['발동 간격', '패시브 고유 효과가 다시 발동할 수 있는 최소 간격. 액티브 기본 쿨다운과 다른 개념이다. 카운터 미누적·충전 저장 여부는 개별 설명을 따른다.'],
        ['지속 피해 DOT', '지정 기간·간격에 반복 피해. 같은 출처는 갱신 정책을 사용한다. 승인된 유물 DOT의 Apply Groggy Damage는 false다. 물리 DOT와 녹색 연출을 혼동하지 않는다.'],
        ['속박·기절·경직', '속박은 이동 제약, 기절은 해당 CC 상태, 경직은 별도 판정이다. 시간은 강인함 0·면역 없음 기준이며 대상 설정에 따라 단축/거절될 수 있다. 유물 추가 피해의 기본 경직 피해는 0이다. N016은 경직력 +3 스탯이다.'],
        ['그로기', '직접 피해에서 실제 HP 피해 × (1 + 공격자 그로기 증폭/100) × (1 - 대상 그로기 저항/100)을 내림한다. 보호막 흡수량은 제외한다. Damage Request가 자동 적용하며 경직 결과 함수를 다시 호출해도 그로기를 중복 차감하지 않는다.'],
        ['픽셀·월드 크기', '원본 32×32px = 게임 100×100cm(1m×1m). 기본 크기에서 48px는 1.5m, 64px는 2m다. PaperSprite PPU는 0.32이며 UI 원본 픽셀 수는 바꾸지 않는다. 장판·파동·예고 표식은 지름에 맞는 원본 해상도로 재추출한다(4m=128px, 6m=192px). 소수 픽셀은 정수로 반올림하고 미세 배율로 기존 cm를 유지한다. 광선·연쇄광은 최대 길이용 원본과 유물 전용 픽셀 머티리얼을 사용해 짧은 길이에서도 픽셀 간격을 보정한다. 반경·사거리·탄 판정·피해·비용은 바뀌지 않는다.'],
        ['시간 그룹', '모든 액티브 DA 쿨다운은 Player, 쿨감 적용 true·공속 비례 false. 이 변경이 패시브 발동 간격·DOT·장판·Action Request까지 모두 Player로 바꿨다는 뜻은 아니다. 세계/플레이어 속도를 다르게 바꾸는 시험에서는 해당 시계를 분리해 본다.'],
        ['회복력', '스테이지 클리어 회복을 위한 공통 기획이다. 현재 유물의 전투 회복에 임의 배율을 곱하지 않는다. 체력 재생으로 대기만 하여 회복하는 효과는 제외했다.'],
    ])
    setup = '''<ol><li>콘텐츠 브라우저에서 <code>BP_Pickup_N001</code>처럼 번호로 검색한다. 아래 유물별 경로에서 픽업 BP를 찾아 맵에 배치한다.</li><li>픽업의 Item Definition이 같은 번호의 DA인지 확인한다. 획득은 실제 플레이어의 상호작용 경로로 처리한다. DA나 Runtime 인스턴스를 월드에 직접 배치하지 않는다.</li><li>액티브는 획득 후 실제 슬롯 장착까지 확인한다. 단순히 아이템 설명이 보였다는 것만으로 사용 가능한 슬롯에 들어갔다고 판단하지 않는다.</li><li>일반 적, 인접 적 여러 마리, 벽 앞/뒤 적을 준비한다. 속박·기절 첫 시험은 보스/면역 적 대신 일반 적으로 한다. 적중 패시브는 무기 OnHit 허용을 확인한다.</li><li>묶음마다 새 PIE로 시작한다. 유물을 버렸다 다시 얻어서 상태를 초기화하지 않는다. 마나·스태미나·쿨다운을 충분히 준비한다.</li><li>효과는 HP/자원/최종 스탯으로 먼저 확인하고 화면을 별도 확인한다. 추가 공격 요청 섬광이 곧 실제 최종 HP 피해의 증거는 아니다.</li></ol>
<p>기본 슬롯 사용 안내는 E/R, 획득은 F지만 실제 플레이어의 입력 설정이 우선이다. 모든 키가 기본 IMC에 연결되어 있다는 가정은 하지 않는다. N119의 행동 취소를 Space로 대신 시험하지 않는다.</p>
<p class="flow">픽업 → DA 조회 → 공통 획득/등록 → 개별 런타임 구독·효과 → 세트 수 확인 → 조건 충족 → 피해/회복/CC → 연결된 연출 → 수명 종료·정리</p>
<p>Runtime·세트 보조 Actor·BP_RelicVisual·장판·투사체는 실행 중 자동 생성한다. 맵에는 테스트할 픽업을 배치하면 된다.</p>'''
    set_system = '''<p>S01~S03은 작은 2개 세트이므로 N002·N003·N005 런타임에 세트 보너스 분기가 들어 있다. S04~S12는 세트마다 보조 Actor BP 1종을 공유한다. 공용 부모는 <code>BP_Relic_N007_SetContext</code>다.</p>
<p>각 구성품 런타임이 같은 세트 보조 BP를 자동 생성할 수 있지만, 실제 등록된 패시브·장착 액티브의 서로 다른 DA를 세고 첫 등록 구성품을 리더로 선택한다. 리더만 효과를 처리한다. 구성품마다 세트 피해가 중복 실행되는 구조가 아니다.</p>
<p>예를 들어 N007과 N008은 자기 개별 효과를 각각 갖고, 천둥 S04는 <code>BP_Relic_N007_Set</code>의 2개 효과로 1회 실행한다. N009가 실제 장착되면 3개 확장이 적용된다. 인벤토리에만 있고 액티브 슬롯에 등록되지 않았다면 구성 수에 포함하지 않는다.</p>
<p>상위 단계에서도 하위 효과를 유지한다. 단, S10의 탄 수·피해 계수, S11의 음파 계수처럼 기존 효과를 교체/강화하는 단계는 같은 파동을 별도로 중복 생성하지 않는다. 세트 조건이 사라지면 세트가 소유한 버프·예약을 정리한다.</p>'''
    vfx_policy = '''<p>제작 121종·965프레임 중 실제 연결 115종·258개 호출이다. 현재 연출의 기반은 Paper2D Flipbook이며 게임 실행 시 Actor의 위치·회전·크기·추적·수명을 함께 제어한다. Niagara 제작 완료라고 설명하지 않는다.</p>
<ul><li>회복: 실제 회복량이 양수일 때 공용 체력/마나/스태미나 입자를 재생한다. 가득 찬 자원에서 회복량 0이면 입자가 없는 것이 정상이다.</li><li>DOT: 적용 섬광 1회 + 지정 시간의 부착 루프. 틱마다 최초 섬광을 반복하지 않는다.</li><li>둔화·속박·기절: 유효한 스탯/상태 핸들을 추적하고 상태가 끝나면 표시도 종료한다.</li><li>추가 공격: 피해 요청이 Applied 또는 Queued로 접수된 순간의 섬광/연쇄광. 최종 성공 이벤트가 확보되지 않은 대기열 효과도 이 규칙을 사용한다.</li><li>보호막: 유물별 생성 섬광 + 전체 보호막 공용 테두리 1개. 피해로 전체 0일 때 공용 파괴 1회, 만료·수동 제거는 조용히 종료한다. 다른 출처의 보호막이 남으면 테두리를 유지한다.</li><li>투사체: 실제 탄 Actor를 따라 이동하며 해당 탄이 소멸하면 비행 루프도 끝난다. 부착 상태의 수명은 비행 수명과 분리한다.</li><li>고정 장판/이동 파동: 공격 판정 중심과 시각 중심을 구분하지 않도록 연결한다. 효과별 종료 시간에 지운다.</li><li>삭제된 대상: 위치를 읽기 전에 유효성을 검사한다. 이미 파괴된 Actor에 새 연출을 붙이지 않는다. 이 안전 처리로 처치 순간 섬광이 생략될 수 있다.</li></ul>
<p>각 항목의 px·프레임·사이클 시간은 애니메이션 원본 규격이다. 게임 화면의 cm 크기나 효과 유지 시간과 동일한 값이 아니다. 루프 한 사이클 0.6초가 곧 DOT 총 지속 0.6초라는 뜻은 아니다. 제작 명세의 기준점도 실제 BP가 대상/파동/탄에 맞게 배치한다.</p>
<p>기본 연출은 32px=1m를 사용하며 장판·광역 파동·연쇄·광선·예고 표식은 기존 월드 범위에 맞춘다. 보호막 생성·유지·파괴는 소유자 카메라의 오른쪽/위쪽 축에 맞춰 그림 아래가 화면 아래를 보도록 정렬한다. 캐릭터 조준 방향으로 그림이 돌아가지 않는다. 고유 보호막 유지/파괴 6종은 공용 연출로 대체되어 아래 목록에는 연결된 것만 나온다.</p>'''
    known = '''<p class="note"><strong>N086 번개 자석 · 수정 완료(2026-10-16):</strong> 사망 즉시 삭제된 적의 현재 위치 대신 타격 당시 저장 위치를 사용한다. BP_TestEnemy를 사망 콜백에서 1000cm 이동한 뒤 즉시 삭제하는 시험에서 수정 전 연쇄 누락을 재현하고, 수정 후 피해·번개 연결광을 확인했다. 원점 좌표, 최근접 1명, 250cm 범위, 벽 차단, 4초 간격, OnHit 제한 및 N008 유지까지 51개 검사가 통과했다.</p>
<p>팀 0.2.1에 <strong>피해 적용 전 위치 스냅샷 API</strong>가 추가되었고 이번 main 0.3.2에 포함되었다. 피해 결과 → HitContext의 bHasTargetSpatialSnapshot을 확인한 뒤 TargetLocationSnapshot을 읽을 수 있다. 위치 (0,0,0)도 정상 값이며 저장 위치는 충돌 접점이 아닌 Actor 원점이다. Actor가 삭제된 뒤에도 복사된 위치는 남지만 HitContext.IsUsable은 살아 있는 Target을 요구한다. N086의 대상 탐색·벽 판정·연결광에 이 스냅샷을 연결했다. 원래 적의 생존 여부로 위치 읽기를 막지 않으며, 새 연쇄 피해를 받을 적은 기존 공통 API로 유효성을 확인한다.</p>
<p>0.3.2 엑스칼리버 원탁의 X 재사용 구간은 World 0.001·Player 1이다. 유물 액티브 쿨다운은 Player지만 World를 쓰는 패시브 발동 간격·DOT·장판 주기는 이 구간에서 느려진다. 이번에는 시간 그룹을 바꾸지 않았으며 원탁과 유물의 화면·체감 조합 검수는 별도다.</p>
<p>처치 후 위치를 쓰는 다른 효과의 모든 적 종류까지 즉시 삭제 상황을 보증하지 않는다. N102는 자신의 즉시 공격 경로에서 위치를 보존하는 구현이며 N086 공통 사후 이벤트와 구분한다.</p>
<p>2026-10-16 main 0.3.2 수신 후 확인: Development Editor 빌드, 공통 93/93, 유물 PIE 169/169, 연출 PIE 65/65, 유물 BP 286개 무저장 컴파일, 132종·676핵심·24세트 단계, 121연출·965프레임·258호출. 컴파일 오류는 없으며 convertible delegate 레이아웃 경고 1건은 로그에 보존했다. N001 GPU 표시와 N131 삭제된 대상 참조 회귀는 이전 검사의 근거이며 이번에는 GPU 화면을 다시 시험하지 않았다.</p>
<p>미검증: 사람의 원래 맵 전체 플레이, 모든 유물 조합, 장시간 밸런스, 모든 위치·크기·가독성, Shipping/최종 패키지, 다른 PC. 자동 PIE 검사와 별도 GPU 방향·크기 검사를 구분하며, 사람의 원래 맵 화면·입력 검수는 진행하지 않았다. 문서의 정적 검사와 이전 브라우저 확인은 별도다.</p>'''

    content = fold('overview', '01 · 현재 구현 범위', common, opened=True)
    content += fold('terms', '02 · 수치·발동 조건을 읽는 법', terms)
    content += fold('placement', '03 · 배치·획득·첫 시험', setup)
    content += fold('set-system', '04 · 세트가 중복 발동하지 않는 구조', set_system)
    content += fold('visual-policy', '05 · 연출의 재생 시점·수명', vfx_policy)
    content += fold('known-issues', '06 · 알려진 문제·검증 범위', known)
    content += '<h2 class="section-title" id="catalogue">유물 132종 상세 사전</h2>'
    content += '<p>번호·이름·효과·BP명으로 검색하거나 티어/타입/세트를 고른다. 검색어 여러 개는 모두 포함하는 유물을 찾는다. 세트 자체의 상세 규칙은 하단 별도 목록을 사용한다.</p>'
    content += '<div class="guide-tools"><label for="node-search">유물 검색</label><input id="node-search" type="search" placeholder="N001, 독, 그로기, 보호막…" autocomplete="off"><button id="clear-search" type="button">검색·필터 초기화</button></div>'
    content += '<div class="filters"><label for="tier-filter">티어<select id="tier-filter"><option value="">전체</option>' + ''.join(f'<option>{t}</option>' for t in ['T1', 'T2', 'T3', 'T4']) + '</select></label>'
    content += '<label for="kind-filter">타입<select id="kind-filter"><option value="">전체</option><option value="Passive">패시브</option><option value="Active">액티브</option></select></label>'
    content += '<label for="set-filter">세트<select id="set-filter"><option value="">전체</option><option value="없음">세트 없음</option>' + ''.join(f'<option value="{sid}">{sid} {esc(name)}</option>' for sid, name in set_names.items()) + '</select></label></div>'
    content += '<p id="search-result" role="status" aria-live="polite"></p><div id="no-results" class="empty-result" hidden>조건에 맞는 유물이 없다. 검색·필터 초기화를 사용한다.</div>'
    content += '<div class="relic-index">' + ''.join(link('#' + r['id'], r['id'] + ' ' + r['name']) for r in rows) + '</div>'
    for row in rows:
        uid = row['id']
        recorded = snap['definitions'][uid]
        body = '<p class="short"><strong>플레이어용 Short</strong><br>' + esc(row['short_description']) + '</p>'
        body += '<h3>' + esc(row.get('ability_name', '효과·수치')) + '</h3>' + bullets(re.split(r'(?<=\.)\s+', row['effect']))
        if recorded['skills']:
            skill = recorded['skills'][0]
            body += table(['기본 쿨다운', '마나 비용', '스태미나 비용', '쿨다운 그룹'], [[f"{skill['cooldown']:g}초", f"{skill['mana']:g}", f"{skill['stamina']:g}", 'Player']])
            body += para('쿨감 적용 / 공속 비례 미적용. 비용은 공통 승인 때 한 번만 차감한다. 실제 표시 쿨다운은 쿨감·최소 시간 정책에 의해 달라질 수 있다.')
            body += '<details class="asset-paths"><summary>저장된 Skill Id·Action Request</summary><code>' + esc(skill['id']) + '</code><pre>' + esc(skill['action_request']) + '</pre></details>'
        else:
            body += para('패시브: 별도 액티브 슬롯/사용 비용 없음. 조건과 고유 발동 간격을 따른다.')
        extra = list(NOTES.get(uid, []))
        if uid in shots:
            distance, speed, coefficient, attribute, piercing = shots[uid]
            extra.append(f"탄 판정 지름 20cm / 이동 속도 {speed:g}cm/s / {'관통(같은 적 1회)' if piercing else '첫 적에서 종료'} / 지형 벽에서 종료.")
            if distance > 0:
                extra.append(f'이동 탄의 최대 거리 {distance:g}cm. 도달 후 비행 효과도 종료한다.')
            if uid in ['N030', 'N032', 'N105']:
                extra.append('선택한 적을 추적한다. 대상이 죽거나 사라지면 해당 탄도 소멸한다.')
            elif uid == 'N059':
                extra.append('발사 당시 방향으로 직진한다. 적의 이동을 추적하는 유령탄과 다르다.')
        if '그로기 피해' in row['effect']:
            extra += ['발동 적중 자체에는 소급하지 않고 이후 피해에 적용한다. 같은 출처는 중첩하지 않으며 서로 다른 증폭은 합산한다. 해제 시 자기 수정치만 제거한다.']
        if uid in ['N051', 'N058', 'N085', 'N110']:
            extra += ['발동 간격 중 카운터는 누적하지 않는다. 간격 종료 후 새 적중 횟수가 필요하다. 대상별 카운터라고 적혀 있지 않은 효과는 소유자 전체 적중을 센다.']
        if uid in ['N003', 'N057', 'N079', 'N098']:
            extra += ['둔화는 같은 출처의 시간 갱신·서로 다른 출처 합산 정책이다. 가장 강한 둔화 하나만 골라 적용하는 시스템은 사용하지 않는다.']
        if extra:
            body += '<h3>재발동·조건·중첩의 세부 규칙</h3>' + bullets(extra)
        coefficients = re.findall(r'위력의\s*(\d+(?:\.\d+)?)%', row['effect'])
        if coefficients:
            body += para('계수 예시(P=100): ' + ' / '.join(f'{x}%P → 방어·감소 전 {float(x):g}' for x in dict.fromkeys(coefficients)) + '. DOT/다단 효과는 각 타격의 값이며 총 피해와 구분한다.')
        if row['set'] != '없음':
            body += '<h3>세트</h3><p>' + link('#' + row['set'], row['set'] + ' ' + set_names[row['set']]) + ' 구성품. 자신의 개별 효과와 세트 보너스는 별도로 적용된다.</p>'
        elif row['tier'] == 'T4':
            body += para('T4 전승 도구. 세트 없음. 등장 확률 미정. 단독 효과를 기준으로 시험한다.')
        body += '<h3>실제 연결된 연출</h3>' + visuals(uid)
        body += '<h3>직접 확인하는 순서</h3><div class="test-steps">' + bullets(manual_steps(row), True) + '</div>'
        body += '<details class="asset-paths"><summary>에셋·구현 경로</summary>'
        for field, label in [('pickup_asset', '맵에 배치하는 픽업'), ('definition_asset', '설명·태그·스킬 DA'), ('runtime_asset', '개별 효과 런타임'), ('set_runtime_actor', '공유 세트 보조 Actor'), ('icon_asset', '아이콘'), ('sprite_asset', '픽업 스프라이트')]:
            if row.get(field):
                body += '<p>' + label + '</p><code>' + esc(row[field]) + '</code>'
        body += '<p>실제 DA Runtime Behavior Class</p><code>' + esc(recorded['runtime_class']) + '</code>'
        if 'stat' in row:
            body += para('DA Default Stat Modifier: ' + json.dumps(row['stat'], ensure_ascii=False) + ' / 보유 수명에 귀속')
        body += '</details>'
        title = '<strong>' + uid + ' · ' + esc(row['name']) + '</strong> <span class="badge ' + row['tier'] + '">' + row['tier'] + '</span> <span class="badge">' + ('액티브' if row['kind'] == 'Active' else '패시브') + '</span>'
        card = fold(uid, title, body, 'chapter relic')
        search = ' '.join([uid, str(row['item_id']), row['name'], row['set'], set_names.get(row['set'], ''), unescape(re.sub(r'<[^>]*>', ' ', body))]).lower()
        card = card.replace('class="chapter relic"', f'class="chapter relic" data-tier="{row["tier"]}" data-kind="{row["kind"]}" data-set="{row["set"]}" data-search="{esc(search)}"', 1)
        content += card

    content += '<h2 class="section-title" id="sets">세트 12종·24단계</h2>'
    for sid, name, size, members, active, motif, purpose in sets['set_definitions']:
        member_rows = [r for r in rows if r['set'] == sid]
        body = para(purpose) + para('전체 구성 ' + str(size) + '개 / 완성에 필요한 액티브: ' + active + ' / 공통 외형: ' + motif)
        body += '<p>구성품: ' + ' · '.join(link('#' + r['id'], r['id'] + ' ' + r['name'] + ' (' + ('액티브' if r['kind'] == 'Active' else '패시브') + ')') for r in member_rows) + '</p>'
        for _, count, effect, interval, category, note in [x for x in sets['stages'] if x[0] == sid]:
            uid = f'{sid}-{count}'
            stage = '<h4>' + esc(category) + '</h4>' + para(effect) + para('구현 규칙: ' + note)
            stage += para(f'이 단계의 별도 발동 간격: {interval:g}초.' if interval else '이 단계에 별도 발동 간격은 없으며 기본 액티브/하위 단계의 주기·조건을 따른다.')
            stage += visuals(uid)
            body += fold(uid, f'{count}개 단계', stage, 'node', True)
        actor = next((r.get('set_runtime_actor') for r in member_rows if r.get('set_runtime_actor')), None)
        body += '<details class="asset-paths"><summary>구현 위치</summary>'
        body += '<code>' + esc(actor) + '</code>' if actor else para('구성품 런타임 내부 세트 분기: ' + {'S01': 'BP_Relic_N002', 'S02': 'BP_Relic_N003', 'S03': 'BP_Relic_N005'}[sid])
        body += '</details>'
        content += fold(sid, esc(sid + ' · ' + name + ' / ' + str(size) + '개 구성'), body)

    manual = (HERE / '대표_플레이검수.md').read_text(encoding='utf-8')
    # Render the existing approved walkthrough as headings, paragraphs and lists without a Markdown dependency.
    blocks = []
    list_tag = None
    def inline_md(text):
        text = esc(text)
        text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
        return re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)
    def close_list():
        nonlocal list_tag
        if list_tag:
            blocks.append('</' + list_tag + '>')
            list_tag = None
    for line in manual.splitlines():
        if not line.strip():
            close_list()
            continue
        m = re.match(r'^(\d+\. |\- )(.*)', line)
        if m:
            tag = 'ol' if m[1][0].isdigit() else 'ul'
            if tag != list_tag:
                close_list(); blocks.append('<' + tag + '>'); list_tag = tag
            blocks.append('<li>' + inline_md(m[2]) + '</li>')
        else:
            close_list()
            if line.startswith('#'):
                blocks.append('<h3>' + esc(line.lstrip('# ')) + '</h3>')
            else:
                blocks.append('<p>' + inline_md(line) + '</p>')
    close_list()
    content += fold('playtest', '대표 15종·7묶음 따라하기', ''.join(blocks))
    content += fold('maintenance', '문서 갱신·근거·다른 가이드', '''<p>132종 효과/짧은 설명/경로는 relic_manifest.json, 세트는 relic_set_manifest.json, 연출 규격은 relic_vfx_manifest.json을 사용한다. 비용·액션 설정·현재 연출 호출은 Unreal 저장 에셋을 읽은 relic_guide_snapshot.json에서 가져온다. 원본 이미지를 문서에 복사하거나 ArtSource를 공유하지 않는다.</p>
<p>효과·DA·BP 연결을 바꿨다면 --snapshot을 Unreal Python commandlet로 실행한 후 일반 Python으로 generate_relic_content_guide.py를 실행한다. --check는 생성 결과·132/27/12/24 포함 여부·258 연결·115 사용 연출·저장 파일 SHA를 검사한다. snapshot은 에셋을 저장·컴파일·재생성하지 않는다.</p>
<p>한 사이클 색·형태/프레임 구성은 제작 명세다. 사람 화면에서 실제 크기·가독성을 전부 검수했다고 뜻하지 않는다. 소스와 문서가 다르면 저장 DA·BP와 재현 결과를 함께 확인한다.</p>
<p>일반 피해/CC/시간 정책은 아래 공통 가이드를 따른다. 이 문서는 개별 유물 콘텐츠의 참고서다.</p>''' + '<p>' + ' · '.join(link(url, label) for url, label in [
        ('아이템_데이터에셋_제작가이드.html', '아이템 DA'), ('아이템_런타임_기본참고서.html', '런타임'),
        ('아이템_스킬_런타임참고서.html', '아이템 스킬'), ('../공통/피해_회복_노드와공식.html', '피해·회복 공식'),
        ('../공통/군중제어_경직_참고서.html', 'CC·경직'), ('../주의사항/시간그룹_선택과주의점.html', '시간 그룹'),
        ('../../../Scripts/Relics/README.md', '구현 기록'), ('../../Content/Relics/유물_제작_상세기록.md', '확정 규칙 상세 기록')]) + '</p>')
    html = '<!doctype html>\n<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
    html += '<title>구현 유물 132종 상세 설명 · Action RogueLike</title><link rel="stylesheet" href="../공통자료/guide.css"><style>' + CSS + '</style></head><body>\n'
    html += navigation(DEST, 'item')
    html += '<header><div class="wrap"><div class="eyebrow">Action RogueLike · 구현 콘텐츠 참고서 · 0.2.0</div><h1>구현 유물 132종 상세 설명</h1><p class="lead">효과·조건·비용·세트·연출·배치·직접 시험을 한곳에서 확인한다.</p><p class="muted">팀 0.3.2 기준 / 2026-10-16 갱신 / 인터넷 없이 열 수 있는 로컬 HTML</p></div></header>'
    html += '<nav class="local-toc" aria-label="문서 목차"><div class="wrap">' + ' '.join(link('#' + uid, title) for uid, title in [('overview', '구현 범위'), ('terms', '수치·규칙'), ('placement', '배치'), ('catalogue', '132종'), ('sets', '12세트'), ('playtest', '대표 검수'), ('known-issues', '미해결')]) + '</div></nav>'
    html += '<main class="wrap"><div class="actions"><button id="expand-all" type="button">보이는 항목 전체 펼치기</button><button id="collapse-all" type="button">전체 접기</button><button type="button" onclick="window.print()">인쇄 / PDF</button></div>' + content + '</main>'
    html += '<footer><div class="wrap">설명 파일 작성·정적/브라우저 검증은 게임의 모든 조합·사람 플레이·패키징 검증과 별개다. 실제 효과 수정은 개별 콘텐츠 담당 범위를 따른다.</div></footer><script>' + JS + '</script></body></html>\n'
    return html


def check():
    sys.path.insert(0, str(ROOT / 'Scripts'))
    from validate_development_guides import Document
    rows = read('relic_manifest.json')['relics']
    snap = read('relic_guide_snapshot.json')
    sets = read('relic_set_manifest.json')
    text = DEST.read_text(encoding='utf-8')
    assert text == generate(), 'HTML differs from current generator/data'
    doc = Document(DEST)
    assert not doc.errors, doc.errors
    assert set(r['id'] for r in rows) <= set(doc.ids)
    assert len(rows) == 132 and Counter(r['tier'] for r in rows) == {'T1': 60, 'T2': 40, 'T3': 20, 'T4': 12}
    assert len({r['ability_name'] for r in rows}) == 132
    assert all(r['detailed_description'] == '<강조>' + r['ability_name'] + '</>\n' + r['effect'] for r in rows)
    assert all(s['display_name'] == r['ability_name'] for r in rows for s in snap['definitions'][r['id']]['skills'])
    assert len(snap['definitions']) == 132
    skills = [s for d in snap['definitions'].values() for s in d['skills']]
    assert len(skills) == 27 and all('PLAYER' in s['cooldown_group'] for s in skills)
    assert all(s['cooldown_reduction'] and not s['attack_speed_scaling'] for s in skills)
    assert len(sets['set_definitions']) == 12 and len(sets['stages']) == 24
    assert {f'{s[0]}-{s[1]}' for s in sets['stages']} <= set(doc.ids)
    assert len(snap['bindings']) == 258 and len(snap['used_visuals']) == 115
    assert {b['id'] for b in snap['bindings']} <= set(r['id'] for r in rows) | {f'{s[0]}-{s[1]}' for s in sets['stages']}
    for relative, expected in snap['hashes'].items():
        assert sha(ROOT / relative) == expected, 'Snapshot stale: ' + relative
    assert 'N086' in text and '사망 즉시 삭제' in text
    assert '원본 이미지를 문서에 복사' in text and 'file://' not in text
    assert all(uid in doc.ids for uid in ['node-search', 'tier-filter', 'kind-filter', 'set-filter', 'no-results'])
    print('PASS relic guide: 132 entries / 27 active costs / 12 sets / 24 stages / 258 bindings / 115 VFX, current hashes and balanced markup')


if __name__ == '__main__':
    if '--snapshot' in sys.argv:
        snapshot()
    elif '--check' in sys.argv:
        check()
    else:
        DEST.write_text(generate(), encoding='utf-8')
        print('Generated ' + str(DEST))
