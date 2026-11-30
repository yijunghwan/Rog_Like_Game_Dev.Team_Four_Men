"""유물 재설계 v6 12단계: 그로기 축 5종의 DA 설명·액티브 쿨다운(공성 세트는 공통 기능 대기라 그대로)을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N058': '그로기 피해 +40%, 적중마다 쇠구슬이 묵직하게 침. 대가: 공격 속도 -10%.',
    'N073': '적이 그로기에 빠질 때마다 1초간 받는 피해 -30%.',
    'N077': '돌 조각 3개(각 위력의 35%, 그로기 +30), 한 번 튕김.',
    'N085': '3타째 사슬로 바닥에 0.5초 묶고 위력의 70% + 그로기 +30.',
    'N093': '같은 적 5타째 갑옷이 깨져 4초간 받는 피해 +30%.',
}
SETS = {}
COOLDOWNS = {'N077': 4.0}  # 시연 relics_v7 qcd
# 재설계안 v6에서 효과가 바뀌어 옛 기본 스탯을 뺀다(N073 옛 최대 그로기 +15 → 그로기 때 받는 피해 -30%)
CLEAR_STATS = ['N073']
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
