"""유물 획득·세트 알림 위젯 WBP_RelicBanner만 다시 만든다(다른 위젯·데이터는 건드리지 않음).
사양은 build_relic_presentation.py의 banner_spec을 그대로 읽어 쓴다(한곳에서만 고친다).
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import json
from pathlib import Path

import unreal as u

SRC = Path(u.Paths.project_dir()) / 'Scripts/Relics/build_relic_presentation.py'
text = SRC.read_text(encoding='utf-8')
start = text.index('def node(')
end = text.index('REBUILD_BANNER =')
ns = {}
exec(text[start:end], ns)
BANNER = '/Game/Game/UI/Designer/WBP_RelicBanner'
ok = u.ARRunUIAuthoringLibrary.build_designer_view(BANNER, '/Script/UMG.UserWidget', json.dumps(ns['banner_spec'], ensure_ascii=False), True)
if not ok:
    raise RuntimeError('알림 위젯 만들기 실패')
u.log('[relic banner] 다시 만듦: ' + BANNER)
