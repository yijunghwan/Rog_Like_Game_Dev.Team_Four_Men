"""Read-only source/HTML checks for the player's direct roll animation events."""
from pathlib import Path
import re

from generate_node_search_guide import extract, describe, render_node
from organize_development_guides import DetailBlocks, HOME_NAME, block, upsert_reference, roll_portal_note
from validate_development_guides import Document

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / 'Docs/Guides'


def main():
    nodes, structs = extract()
    expected = {
        'ReceiveRollStarted': ('On Roll Started', ['Direction', 'Duration', 'Distance', 'ActionHandle']),
        'ReceiveRollEnded': ('On Roll Ended', ['ActionHandle']),
        'ReceiveRollCancelled': ('On Roll Cancelled', ['ActionHandle', 'Reason']),
    }
    catalogue = (GUIDES / '공통/전체_블루프린트_노드검색.html').read_text(encoding='utf-8')
    for name, (label, output_names) in expected.items():
        matches = [n for n in nodes if n['owner'] == 'AARPlayerCharacter' and n['name'] == name]
        assert len(matches) == 1, name
        entry = matches[0]
        assert entry['label'] == label and entry['kind'] == '구현 이벤트' and entry['event_form'], name
        assert not entry['inputs'], name
        assert [p['name'] for p in entry['outputs']] == output_names, name
        assert all(p['direction'] == '출력' for p in entry['outputs']), name
        rendered = render_node(entry, structs)
        assert rendered in catalogue, name
        assert '기본조작_키배치_참고서.html#roll-animation-events' in rendered
        assert 'EndPlay' in rendered and '구르기 애니메이션' in rendered
    assert 'Player 초' in describe('Duration', 'float', 'ReceiveRollStarted', 'AARPlayerCharacter')
    assert '누적 거리' in describe('Distance', 'float', 'ReceiveRollStarted', 'AARPlayerCharacter')
    for url in ('공통/기본조작_키배치_참고서.html', '주의사항/액션핸들_생명주기_정리책임.html'):
        path = GUIDES / url
        text = path.read_text(encoding='utf-8')
        chapter = block(text, 'roll-animation-events')
        for term in ('On Roll Started', 'On Roll Ended', 'On Roll Cancelled', 'Direction', 'Duration', 'Distance',
                     'Action Handle', 'WASD', 'MouseOnly', 'Player', 'EndPlay', '실패', '확정 회피', 'PLAYER_ANIMATION_STATUS_KO.md'):
            assert term in chapter, (url, term)
        for key in ('roll-animation-events', 'roll-started', 'roll-ended', 'roll-cancelled'):
            assert key in DetailBlocks(text).blocks, (url, key)
            assert Document(path).ids.count(key) == 1, (url, key)
        assert ('#roll-animation-events', True) in Document(path).links
        body = re.search(r'<div class="chapter-body">(.*)</div></details>$', chapter, re.S).group(1)
        assert upsert_reference(text, 'roll-animation-events', '플레이어 구르기 · 애니메이션 이벤트', body) == text
    home = (GUIDES / HOME_NAME).read_text(encoding='utf-8')
    assert home.count(roll_portal_note()) == 1
    for folder, filename in (('Docs/Content/Player', 'README.md'), ('Docs/Content/Player/YJH', 'PLAYER_ANIMATION_SPEC_KO.md'),
                             ('Docs/Content/Player/YJH', 'PLAYER_BLUEPRINT_SIGNAL_AUDIT_KO.md'), ('Docs/Content/Player/YJH', 'PLAYER_ROLL_EVENTS_KO.md')):
        assert 'roll-animation-events' in (ROOT / folder / filename).read_text(encoding='utf-8'), filename
    status = (ROOT / 'Docs/Content/Player/YJH/PLAYER_ANIMATION_STATUS_KO.md').read_text(encoding='utf-8')
    for term in ('시안', '미제작', '찌르기', 'BP 인터페이스', '경직', '사망', '보류', '게임에 미적용'):
        assert term in status, term
    print('PASS: 3 direct roll events, exact output pins/purposes, 2 foldout guides, idempotence, portal and related MDs.')


if __name__ == '__main__':
    main()
