"""Groggy health-loss contract and guide regressions; never changes gameplay/assets."""
from pathlib import Path
import re

from generate_foundation_html_reference import stat_rows
from organize_development_guides import block

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / 'Docs/Guides'


def read(relative):
    return (ROOT / relative).read_text(encoding='utf-8')


def main():
    enum = read('Source/Action_RogueLike/Public/Foundation/Core/ARFoundationTypes.h')
    assert 'GroggyDamageResistance = 52' in enum
    assert 'MaxGroggy = 32' in enum and 'Count = 53' in enum
    names = [row[0] for row in stat_rows()]
    assert len(names) == 53 and len(set(names)) == 53
    assert names.index('GroggyDamageResistance') == names.index('StaggerResistance') + 1
    stats = read('Docs/Guides/common/OBJECT_STAT_GUIDE_KO.html')
    array = stats.split('const stats = [', 1)[1].split('];', 1)[0]
    assert re.findall(r"\['([A-Za-z]+)'", array) == names
    damage = read('Docs/Guides/common/DAMAGE_NODES_FORMULA_GUIDE_KO.html')
    formula = block(damage, 'groggy-formula')
    for phrase in ['HealthDamageSnapshot', 'GroggyDamageResistanceSnapshot', '실드 피해', '초과 피해', '경직력']:
        assert phrase in formula, phrase
    assert 'BaseGroggyDamage × K' not in damage
    assert '입력만 제거' in block(damage, 'apply-stagger')
    assert '<dt>Base Groggy Damage' not in damage
    assert '<h4>Template.Base Groggy Damage' not in damage
    assert 'Apply Groggy Damage' in block(damage, 'apply-stagger')
    assert '그로기만 주려면 경직 체크를 해제' in block(damage, 'apply-stagger')
    assert '기존 콘텐츠 확인' in block(damage, 'apply-stagger')
    assert '그로기 결과가 계산되지 않았습니다' in block(damage, 'apply-stagger')
    assert damage.count('<h4>Apply Groggy Damage = True</h4>') == 2
    assert '피해 노드에서 자동 적용' in formula
    assert '그로기 모두 생략' not in damage
    dot = read('Source/Action_RogueLike/Public/Foundation/Combat/ARDotTypes.h')
    assert 'bApplyStaggerAndGroggyEachTick = true' in dot
    request = read('Source/Action_RogueLike/Public/Foundation/Combat/ARDamageTypes.h')
    assert 'bApplyGroggyDamage = true' in request
    template = read('Source/Action_RogueLike/Public/Foundation/Combat/ARStaggerTypes.h')
    assert 'BaseGroggyDamage' not in template
    library = read('Source/Action_RogueLike/Public/Foundation/Blueprint/ARCombatBlueprintLibrary.h')
    assert 'BaseGroggyDamage' not in library
    subsystem = read('Source/Action_RogueLike/Private/Foundation/Combat/ARCombatSubsystem.cpp')
    assert 'Request.bApplyGroggyDamage' in subsystem and 'ApplyGroggyFromHealthDamage(Result)' in subsystem
    assert 'A.DamageRequest.bApplyGroggyDamage == B.DamageRequest.bApplyGroggyDamage' in subsystem
    for relative in ['hhc/ENEMY_ACTION_GUIDE_KO.html', 'hhc/ENEMY_DETAILS_GUIDE_KO.html',
                     'common/CC_STAGGER_GUIDE_KO.html', 'common/BLUEPRINT_NODE_SEARCH_KO.html']:
        content = (GUIDES / relative).read_text(encoding='utf-8')
        assert '체력' in content and '그로기' in content
        assert '0이면 그로기를 깎지 않습니다' not in content
    search = read('Docs/Guides/common/BLUEPRINT_NODE_SEARCH_KO.html')
    for field in ['Health Damage Snapshot', 'Groggy Damage Resistance Snapshot', 'GroggyDamageResistance']:
        assert field in search, field
    health = read('Source/Action_RogueLike/Private/Foundation/Components/ARHealthComponent.cpp')
    assert health.index('HitContext.HealthDamageSnapshot = ActualHealthDamage') < health.index('OnDamageApplied.Broadcast')
    stagger = read('Source/Action_RogueLike/Private/Foundation/Components/ARStaggerComponent.cpp')
    assert 'Request.Template.BaseGroggyDamage *' not in stagger
    assert 'Hit.HealthDamageSnapshot' in stagger and 'Hit.GroggyDamageResistanceSnapshot' in stagger
    stagger_only = stagger.split('void UARStaggerComponent::ApplyGroggyFromHealthDamage', 1)[0]
    assert 'CurrentGroggy -' not in stagger_only.split('FARStaggerResult UARStaggerComponent::ApplyStaggerAndGroggyDamage', 1)[1]
    assert 'Result.FinalGroggyDamage = Request.HitContext.GroggyDamageSnapshot' in stagger_only
    print('PASS: 53 stable stat IDs, automatic damage checkbox, independent DOT stagger, no duplicate groggy and guide contracts')


if __name__ == '__main__':
    main()
