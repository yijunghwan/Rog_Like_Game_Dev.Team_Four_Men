"""Idempotent current-guide migration for damage-owned groggy; no game asset writes."""
from pathlib import Path
import re
from organize_development_guides import node, pins, note, replace_block

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / 'Docs/Guides'


def remove_base_groggy_inputs(text):
    """Remove only obsolete input explanations, not groggy outputs/formulas."""
    text = re.sub(r'<dt>(?:Template\.)?Base Groggy Damage[^<]*</dt>\s*<dd>.*?</dd>', '', text, flags=re.S)
    text = re.sub(r'<div class="pin-entry">\s*<h4>(?:Template\.)?Base Groggy Damage[^<]*</h4>.*?</div>\s*', '', text, flags=re.S)
    return text


def update_damage():
    path = GUIDES / 'common/DAMAGE_NODES_FORMULA_GUIDE_KO.html'
    text = path.read_text(encoding='utf-8')
    text = text.replace('충돌 탐색, 경직·그로기, 개별 상태 이상은 별도로 연결합니다.',
                        'Apply Groggy Damage 체크(기본 켜짐)로 실제 체력 피해 기반 그로기를 자동 적용합니다. 경직과 개별 상태 이상은 별도로 연결합니다.')
    text = text.replace('피해 결과에 경직/그로기 추가', '피해 결과에 경직 추가')
    text = text.replace('별도 경직/그로기 요청에 전달', '별도 경직 요청에 전달. 그로기는 이 피해에서 이미 처리됨')
    text = text.replace('경직·그로기 노드에 전달할 근거', '경직 노드에 전달할 근거')
    text = text.replace('각 Applied 틱에 별도 경직/그로기 호출', '각 Applied 틱에 경직만 추가 적용')
    text = text.replace('매 틱 경직·그로기 수치 펼치기', '매 틱 경직 수치 펼치기')
    text = text.replace('새 Spec 기본 True. 켜면 유효 Hit Context를 자동 전달하고 해제하면 경직·그로기 모두 생략합니다. 기존 그래프에 저장된 False는 별도로 확인하세요.',
                        '경직만 제어합니다. 그로기는 Damage Request 안의 Apply Groggy Damage(기본 True)로 따로 선택합니다. 기존 False는 이제 경직만 생략하므로 그로기를 원치 않는 DOT는 새 체크도 해제하세요.')
    text = text.replace('Apply Stagger And Groggy Each Tick', 'Apply Stagger Each Tick')
    text = text.replace('기존 BP 호환용 옛 필드이며 계산에서는 무시합니다. 실제 체력 감소량을 사용합니다. 0으로 두어도 그로기 비활성화가 아닙니다.',
                        '기존 BP 연결 보존용이며 계산에서는 무시합니다. 0으로 두어도 그로기를 끄지 않습니다. 그로기를 끄려면 Damage Request → Apply Groggy Damage를 해제하세요. 별도 경직 노드에서는 그로기를 적용하지 않습니다.')
    text = text.replace('결과 연결/DOT 체크', 'Request의 Apply Groggy Damage 체크')
    text = text.replace('Apply Stagger And Groggy Damage From Result', 'Apply Stagger Damage From Result')
    pin = '<div class="pin-entry"><h4>Apply Groggy Damage = True</h4><p><span class="pin-label">용도</span> 정상 적용된 피해의 실제 체력 감소량을 기준으로 그로기를 자동 적용합니다. 기본 켜짐이며 별도 경직 노드가 필요하지 않습니다.</p><p><span class="pin-label">해제하면</span> 체력·실드 피해는 그대로이고 그로기만 생략합니다. 경직·온힛과 독립적입니다. 실드 피해, 초과 피해, 회피·무적·피해 이름 제한으로 거절된 피해는 그로기에 포함되지 않습니다.</p></div>\n'
    if '<h4>Apply Groggy Damage = True</h4>' not in text:
        text = text.replace('<div class="pin-entry">\n<h4>Apply On Hit Effects = True</h4>', pin + '<div class="pin-entry">\n<h4>Apply On Hit Effects = True</h4>')
    if '<h4>Final Groggy Damage / Groggy Depleted</h4>' not in text:
        text = text.replace('<h4>Hit Context</h4>', '<h4>Final Groggy Damage / Groggy Depleted</h4><p>이번 피해 노드가 계산한 그로기 피해 / 실제 게이지 소진 여부입니다. 소진 후 반응은 On Groggy Gauge Depleted 이벤트에서 만듭니다.</p></div><div class="pin-entry"><h4>Hit Context</h4>', 1)
    body = '<div class="flow">Apply Combat Damage 실행 출력 → 경직 노드 실행 입력<br>Damage Return Value → Damage Result</div>' + pins([
        ('Damage Result', '정상 적중·타격 기록·대상 컴포넌트를 내부 검사합니다. Applied가 아닌 결과는 무시합니다. 구조체 통째 연결을 권장합니다.'),
        ('Base Stagger Damage · 기본 0', '기본 경직 피해입니다. 0이면 경직 시도 없음. 실제 체력 피해량과 독립적입니다.'),
        ('Stagger Multiplier · 기본 1', '경직 피해 배율. 그로기에 곱하지 않습니다.'),
        ('Source / Effect Name · 고급 입력', '경직 요청의 출처와 효과 이름. 피해 이름 제한이나 중복 제거를 대신하지 않습니다.'),
        ('Return Value · 경직 결과', 'Valid Request / Stagger Attempted / Staggered / Blocked By Super Armor / Final Stagger Damage를 확인합니다. Staggered만 실제 경직 성공입니다.'),
        ('호환 출력 Final Groggy Damage / Groggy Depleted', '원래 피해 노드가 이미 처리한 그로기 결과를 보고할 뿐 다시 게이지를 깎거나 소진 이벤트를 호출하지 않습니다. 새 콘텐츠는 Damage Result 출력 또는 소진 이벤트를 사용하세요.'),
        ('Current Groggy', '이 경직 노드를 실행한 시점의 현재 게이지. 원래 타격 직후의 값과 다를 수 있습니다.')])
    body += note('기존 함수명·경직 입력·반환 구조체는 유지하고 불필요한 Base Groggy Damage 입력만 제거했습니다. 연결되지 않은 기본값 핀은 노드 갱신에서 정리됩니다. 예전에 해당 입력에 선이나 기본값 외의 수치를 저장했다면 제거된 핀 오류가 남을 수 있으므로 그 옛 핀만 정리한 뒤 컴파일하세요. 같은 결과로 경직은 타격당 한 번만 호출하세요. 피해 콜백에서 대상이 파괴되면 후속 그로기/경직 처리는 생략됩니다.')
    body += '<h3>DOT의 두 체크는 독립적</h3><p>Spec → Damage Request → Apply Groggy Damage: 각 성공 틱의 그로기 적용. Spec → Apply Stagger Each Tick: 각 성공 틱의 경직 적용. 경직 없이 그로기만 주려면 경직 체크를 해제하세요. 둘 다 끄면 체력 피해만 줍니다. DOT Return Value는 등록 핸들이므로 경직 Damage Result에 연결하지 않습니다.</p>'
    body += note('기존 콘텐츠 확인: 새 Apply Groggy Damage는 기본 켜짐입니다. 예전 DOT 체크가 꺼져 있어도 이제 그로기는 자동 적용됩니다. 그로기를 주지 않는 DOT·공격은 Damage Request의 새 체크를 해제하세요. BP 연결 보존과 기존 게임플레이의 완전 동일 보장은 다릅니다.')
    body += '<h3>피해 이벤트에서 결과를 읽을 때</h3><p>피해 노드의 Return Value와 전투 시스템의 On Damage Received / On Damage Hit에는 처리된 그로기 결과가 들어 있습니다. 체력 컴포넌트의 On Damage Applied는 그보다 먼저 호출되므로 이 이벤트 안에서는 아직 이번 그로기 결과가 계산되지 않았습니다. 그로기 소진 반응은 On Groggy Gauge Depleted를 사용하세요.</p>'
    text = replace_block(text, 'apply-stagger', node('apply-stagger', 'Apply Stagger Damage From Result', '직접 피해 결과를 받아 경직만 적용하는 노드입니다. 체력 피해나 그로기 피해를 다시 적용하지 않습니다. 기존 이름 Apply Stagger And Groggy Damage From Result의 호환 변경입니다.', body, '실행 · 권장'))
    text = replace_block(text, 'stagger-template', node('stagger-template', 'Stagger Template · DOT 경직 수치', 'Apply Stagger Each Tick이 켜졌을 때만 사용합니다. 그로기 체크와 독립적인 경직 설정입니다.', pins([
        ('Base Stagger Damage / Stagger Multiplier', '기본 경직 피해와 배율. 기본 0 / 1.'),
        ('Source / Effect Name', '출처와 효과 이름.')]), 'DOT 구조체'))
    if '피해 노드에서 자동 적용' not in text:
        text = text.replace('<div class="node-body"><pre>G = max(0, 1 + HitContext.GroggyDamageAmplificationSnapshot / 100)', '<div class="node-body"><p>직접 피해와 DOT 모두 피해 Request의 Apply Groggy Damage가 켜졌을 때 피해 노드에서 자동 적용합니다. 별도 경직 노드 연결은 필요하지 않습니다.</p><pre>G = max(0, 1 + HitContext.GroggyDamageAmplificationSnapshot / 100)')
    path.write_text(remove_base_groggy_inputs(text), encoding='utf-8')


def update_other_guides():
    replacements = {
        'Apply Stagger And Groggy Damage From Result': 'Apply Stagger Damage From Result',
        'Apply Stagger And Groggy Each Tick': 'Apply Stagger Each Tick',
        '공격력 비례 피해, 결과→경직/그로기': '공격력 비례 피해, 피해 체크→그로기, 결과→경직',
        '직접 피해 결과를 받아 성공한 타격에 경직/그로기만 추가합니다.': '직접 피해 결과를 받아 성공한 타격에 경직만 추가합니다. 그로기는 실제 체력 피해에서 이미 자동 처리됩니다.',
        '현재 대상에게 공통 공식의 직접 피해를 요청합니다.': '공통 공식으로 현재 대상에게 직접 피해를 요청합니다. Request → Apply Groggy Damage(기본 켜짐)가 실제 체력 피해 기반 그로기를 자동 적용합니다.',
        '일반 HP 피해만으로 그로기를 줄이지 않습니다. 공격 측에서 양수 그로기 피해를 전투 결과 경로에 연결해야 합니다.': '피해 Request의 Apply Groggy Damage 체크(기본 켜짐)로 실제 체력 피해 기반 그로기를 자동 적용합니다. 별도 경직 연결은 그로기에 필요하지 않습니다.',
        '같은 성공 결과를 여러 번 전달하는 자동 중복 방지 노드는 아닙니다. 타격당 한 번 호출하세요. DOT는 별도 Spec의 매 틱 경직/그로기 체크를 사용합니다(새 Spec 기본 true). 경직 없이 그로기만 주려면 체크를 켜고 Base Stagger Damage=0으로 둡니다.': '같은 성공 결과의 경직은 타격당 한 번만 호출하세요. 그로기는 피해 Request → Apply Groggy Damage 체크(기본 true)로 자동 적용되므로 이 노드를 재호출해도 중복되지 않습니다. DOT의 Apply Stagger Each Tick은 경직만 제어합니다.',
        '호환용 옛 고급 핀이며 무시됩니다. 실제 체력 감소량 × 그로기 증폭 × 저항 잔여 비율로 계산합니다. 실드 피해는 제외하며 0이어도 끄지 않습니다.': '호환용 옛 고급 핀이며 무시합니다. 그로기 적용 여부는 피해 Request의 Apply Groggy Damage 체크로 정합니다.',
        '그로기는 피해 Request → Apply Groggy Damage 체크(기본 켜짐)에서 자동 적용합니다.': '그로기는 피해 Request → Apply Groggy Damage 체크(기본 켜짐)에서 실제 체력 감소량을 기준으로 자동 적용합니다.',
    }
    for relative in ['hhc/ENEMY_ACTION_GUIDE_KO.html', 'hhc/ENEMY_BLUEPRINT_CREATION_GUIDE_KO.html', 'common/CC_STAGGER_GUIDE_KO.html']:
        path = GUIDES / relative
        text = path.read_text(encoding='utf-8')
        for old, new in replacements.items(): text = text.replace(old, new)
        phrase = ' Request → Apply Groggy Damage(기본 켜짐)가 실제 체력 피해 기반 그로기를 자동 적용합니다.'
        text = re.sub('(?:' + re.escape(phrase) + '){2,}', lambda _: phrase, text)
        if 'Apply Groggy Damage' not in text:
            text = text.replace('</main>', '<p class="note">그로기는 피해 Request → Apply Groggy Damage 체크(기본 켜짐)에서 자동 적용합니다. 직접 피해 결과→경직 노드와 DOT의 Apply Stagger Each Tick은 경직만 제어합니다.</p></main>')
        path.write_text(remove_base_groggy_inputs(text), encoding='utf-8')


def main():
    update_damage()
    update_other_guides()
    print('Updated damage-owned groggy guides; no Blueprint or data assets saved.')


if __name__ == '__main__':
    main()
