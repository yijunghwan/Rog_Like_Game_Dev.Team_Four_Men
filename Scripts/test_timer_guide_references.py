"""Content regressions for timer guidance (not a browser/runtime test)."""
from pathlib import Path
from organize_development_guides import DetailBlocks, block
from validate_development_guides import Document

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / 'Docs/Guides'


def read(url):
    return (GUIDES / url).read_text(encoding='utf-8')


def main():
    manuals = [
        '아이템제작/아이템_런타임_기본참고서.html',
        '아이템제작/아이템_스킬_런타임참고서.html',
        '적제작/적_액션_공격_참고서.html',
        '주의사항/액션핸들_생명주기_정리책임.html',
    ]
    for url in manuals:
        text = read(url)
        chapter = block(text, 'managed-timers')
        assert len([key for key in DetailBlocks(text).blocks if key == 'managed-timers']) == 1
        assert ('#managed-timers', True) in Document(GUIDES / url).links, url
        assert 'Set Action Timer by Event' in chapter
        for phrase in ['Time', 'Looping', 'Initial Start Delay', 'Max Once Per Frame',
                       'Success / Return Value', '예약 직후', '실제 Cancel', 'End Action',
                       '중복 예약', '이미 적용한 효과', 'Cancelled 출력이 없습니다']:
            assert phrase in chapter, (url, phrase)
        for phrase in ['Time Group', 'World / Player', '기본 World', 'Variance', '기본 0',
                       '기본 false', '같은 Action Handle', 'Pause Time Group Timer']:
            assert phrase in chapter, (url, phrase)
        assert 'Legacy' not in chapter, url
        if '/적제작/' in '/' + url:
            assert 'set-item-timer' not in DetailBlocks(chapter).blocks
            assert '적 Self에는 사용할 수 없습니다' in chapter
        else:
            assert 'set-item-timer' in DetailBlocks(chapter).blocks
            assert 'On Item Unregistered 호출 전에' in chapter

    runtime = read(manuals[0])
    assert '타이머는 자동 정리 대상이 아닙니다.' not in runtime
    assert runtime.index('id="managed-timers"') < runtime.index('id="lifecycle"')
    assert '기존 일반' in runtime and '이미 자동 제거' in runtime
    skill = read(manuals[1])
    assert skill.index('id="managed-timers"') < skill.index('id="handle"')
    assert '해당 스킬의 Timer Handle Clear' not in skill
    assert 'Set Action Timer by Event' in block(skill, 'cleanup')
    lifecycle = read(manuals[3])
    assert '일반 엔진 Timer가 필요한 예외' in block(lifecycle, 'timer-cleanup')
    assert 'Set Item Timer by Event' in block(lifecycle, 'owned-resources')

    expected = {
        '아이템제작/아이템_데이터에셋_제작가이드.html': 'runtime-timing',
        '공통/객체별_스탯_가이드.html': 'stat-timing',
        '공통/피해_회복_노드와공식.html': 'damage-timing',
        '주의사항/스탯조작_노드와생명주기.html': 'timer-stat-lifetime',
        '적제작/적_이동_내비메시_참고서.html': 'ai-timer-lifetime',
        '주의사항/적_이동_주의점과진단.html': 'ai-timer-lifetime',
        '맵환경/적소환_확률_참고서.html': 'spawner-timing',
        '맵환경/아이템_유물_픽업소환.html': 'pickup-timing',
    }
    for url, key in expected.items():
        assert key in DetailBlocks(read(url)).blocks, url
        assert ('#' + key, True) in Document(GUIDES / url).links, url
    damage = block(read('공통/피해_회복_노드와공식.html'), 'damage-timing')
    assert '틱마다 DOT 등록 노드를 다시 부르는 타이머를 추가하지' in damage
    assert '별도 BP 타이머가 필요 없습니다' in damage
    catalog = read('공통/전체_블루프린트_노드검색.html')
    assert '../주의사항/액션핸들_생명주기_정리책임.html#managed-timers' in catalog
    assert '../아이템제작/아이템_런타임_기본참고서.html#managed-timers' in catalog
    time = read('주의사항/시간그룹_선택과주의점.html')
    assert '모두 World로 맞추는 것을 권장' in time
    assert '플레이어 측 무기·유물 제작 시에는 의도에 따라' in time
    assert '자동 복구되지 않습니다' in time
    assert '게임 Pause' in time and 'Legacy' not in time
    assert '시간 그룹을 지원하는 Set Item Timer by Event / Set Action Timer by Event만 제공합니다' in time
    print('PASS: timer recommendations, TOC entries, callback/cleanup rules, enemy scope, '
          'independent AI/spawner/pickup exceptions and DOT/stat lifetime boundaries.')


if __name__ == '__main__':
    main()
