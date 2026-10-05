"""Checks for DA-keyed item acquisition/cooldown memory reference coverage."""
from pathlib import Path

from organize_development_guides import DetailBlocks, block, upsert_reference

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / 'Docs/Guides'


def main():
    for path in ['nsh/RELIC_RUNTIME_BLUEPRINT_NODE_GUIDE_KO.html',
                 'nsh/SKILL_RUNTIME_ACTION_GUIDE_KO.html',
                 'precautions/ACTION_LIFECYCLE_GUIDE_KO.html']:
        text = (GUIDES / path).read_text(encoding='utf-8')
        assert 'item-memory' in DetailBlocks(text).blocks, path
        section = block(text, 'item-memory')
        for phrase in ['On Item First Acquired', 'Has Acquired Item Definition',
                       'Get Remembered Item Skill Cooldown',
                       'Clear Item Acquisition And Cooldown Records',
                       '다른 DA·다른 플레이어', '스킬 등록 전',
                       '콜백이 등록을 중단해도 이력을 되돌리지',
                       '조회·등록·변경·해제', '현재 등록 스킬 쿨타임',
                       '변경 없이 버리는 것만으로', 'BP 변수 자동 저장']:
            assert phrase in section, (path, phrase)
        once = upsert_reference(text, 'item-memory', '검사', '<p>regeneration check</p>')
        assert upsert_reference(once, 'item-memory', '검사', '<p>regeneration check</p>') == once

    search = (GUIDES / 'common/BLUEPRINT_NODE_SEARCH_KO.html').read_text(encoding='utf-8')
    for name in ['ReceiveItemFirstAcquired', 'HasAcquiredItemDefinition',
                 'GetRememberedItemSkillCooldown', 'ClearItemAcquisitionAndCooldownRecords']:
        assert name in search, name
    assert '같은 이름의 다른 아이템 스킬은 건드리지 않습니다' not in search
    print('PASS: item memory nodes, callback rules, dropped clocks, reset scope and regeneration')


if __name__ == '__main__':
    main()
