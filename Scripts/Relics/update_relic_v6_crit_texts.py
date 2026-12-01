"""유물 재설계 v6 13단계: 치명 축 3종의 DA 설명을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N048': '치명 확률 +15%p. 대가: 치명 피해 -25%.',
    'N087': '치명 맞은 적이 금 간 상태(3초). 다음 적중에 깨지며 파편(위력의 60%, 파편도 치명 가능).',
    'N110': '치명을 맞은 적 발밑에 시계(바늘 1/3씩). 한 바퀴면 2초 뒤 종이 울려 시계가 있는 적이 모두 터짐(위력의 160%, 이 폭발도 치명 가능).',
}
SETS = {}
COOLDOWNS = {}
# 재설계안 v6에서 수치가 바뀌어 옛 기본 스탯을 뺀다(N048 옛 치명 +4 → BP가 치명 +15%p·치명 피해 -25%)
CLEAR_STATS = ['N048']
PRESENTATION = '/Game/Game/Objects/Items/Relics/Presentation/DA_RelicPresentation'

for key, text in TEXTS.items():
    da = base.load(base.definition_path(key), u.ARItemDefinition)
    da.set_editor_property('short_description', text)
    da.set_editor_property('detailed_description', text)
    skills = list(da.get_editor_property('skill_definitions'))
    for s in skills:
        s.set_editor_property('skill_description', text)
        if key in COOLDOWNS:
            s.set_editor_property('base_cooldown', COOLDOWNS[key])
    if skills:
        da.set_editor_property('skill_definitions', skills)
    if key in CLEAR_STATS:
        da.set_editor_property('default_stat_modifiers', [])
    base.save(da)
    u.log('[relic v6 text] ' + key)

settings = u.load_asset(PRESENTATION)
sets = list(settings.get_editor_property('sets'))
for info in sets:
    sid = str(info.get_editor_property('set_id'))
    if any(k[0] == sid for k in SETS):
        stages = list(info.get_editor_property('stages'))
        for st in stages:
            key = (sid, st.get_editor_property('count'))
            if key in SETS:
                st.set_editor_property('summary', SETS[key])
        info.set_editor_property('stages', stages)
        u.log('[relic v6 text] set ' + sid)
settings.set_editor_property('sets', sets)
u.EditorAssetLibrary.save_asset(PRESENTATION, only_if_is_dirty=False)
u.log('[relic v6 text] 완료')
