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
    assert '호환 핀' in block(damage, 'apply-stagger')
    assert '기본 켜짐' in block(damage, 'apply-stagger')
    assert 'Base Stagger Damage=0' in block(damage, 'apply-stagger')
    dot = read('Source/Action_RogueLike/Public/Foundation/Combat/ARDotTypes.h')
    assert 'bApplyStaggerAndGroggyEachTick = true' in dot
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
    print('PASS: 53 stat entries, stable IDs, HP snapshot/formula, DOT default and current guide contracts')


if __name__ == '__main__':
    main()
