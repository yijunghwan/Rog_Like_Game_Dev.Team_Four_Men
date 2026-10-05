"""Checks for the per-execution item-skill concurrency reference contract."""
from pathlib import Path

from organize_development_guides import DetailBlocks, block, upsert_reference

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / 'Docs/Guides'


def main():
    item = (GUIDES / 'nsh/ITEM_ASSET_CREATION_GUIDE_KO.html').read_text(encoding='utf-8')
    for name in ['Allow Other Skill Actions While Active', 'Cancel On Other Skill Action']:
        assert item.count(f'<code>Action Request → {name}</code>') == 1, name
    assert '위 Allow를 켰을 때만 편집 가능합니다' in item

    for path in ['nsh/SKILL_RUNTIME_ACTION_GUIDE_KO.html',
                 'precautions/ACTION_LIFECYCLE_GUIDE_KO.html',
                 'precautions/SKILL_PRIORITY_GUIDE_KO.html']:
        text = (GUIDES / path).read_text(encoding='utf-8')
        assert 'other-skill-actions' in DetailBlocks(text).blocks, path
        section = block(text, 'other-skill-actions')
        for phrase in ['기본 False', 'Allow=True', '같은 승인 Skill Group',
                       '그룹 없이 직접 시작한', 'Set Action Other Skill Rules',
                       'Is Other Skill Action Blocked', '거절되면 이전 액션을 취소하지',
                       'Reason=OtherSkill', '자동 회수', '자동 환불되지']:
            assert phrase in section, (path, phrase)
        assert '현재 시스템은 활성 그룹이 남아 있으면 새 스킬 요청을 차단합니다.' not in text
        # Replacing a generated chapter must not accumulate duplicate sections.
        body = '<p>regeneration check</p>'
        once = upsert_reference(text, 'other-skill-actions', '검사', body)
        assert upsert_reference(once, 'other-skill-actions', '검사', body) == once

    print('PASS: DA conditional editing, per-action policy, transactional cancellation and guide regeneration')


if __name__ == '__main__':
    main()
