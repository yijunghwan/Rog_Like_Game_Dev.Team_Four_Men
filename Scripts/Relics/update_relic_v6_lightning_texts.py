"""유물 재설계 v6 5단계(5a): 원소 번개 묶음 7종의 DA 설명·액티브 쿨다운과 천둥 2·3세트 설명을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N007': '적중마다 전하 5초(몸에 스파크). 전하 적은 그로기 피해 +20%.',
    'N008': '이미 전하인 적을 때리면 번개가 옆 적(375cm 안)으로 튐: 위력의 45%·전하. 0.5초 간격.',
    'N009': '가까운 적(810cm 안) 쪽으로 벼락 광선(940cm): 위력의 150%·전하. 이미 전하였던 적은 0.8초 기절.',
    'N086': '적중 대상 쪽으로 반경 280cm 안 적을 약 1m 끌어당기고 끌려온 적에게 전하(4초 간격).',
    'N096': '불 피해를 받으면 불씨, 마법 피해를 받으면 전하를 기억. 다음 무기 적중에 그 원소로 위력의 90% + 불씨 3 또는 전하.',
    'N102': '연쇄 벼락 5번: 위력의 60%에서 튈 때마다 +25%(점점 굵어짐), 맞은 적 전하.',
    'N119': '따라오는 폭풍 5초: 1초마다 반경 200cm 적에게 번개 위력의 90%·전하. 폭풍 안 처치마다 1초 연장.',
}
SETS = {
    ('S04', 2): '연쇄 번개가 2갈래로, 튈 때마다 다음 갈래로 이어짐(최대 3번).',
    ('S04', 3): '번개가 멈추지 않는다: 전하 적에게 들어가는 무기 외 모든 적중(소환·추가 타격 포함)이 연쇄를 일으킴. 전하 적이 3명 이상이면 5초마다 번개 그물(위력의 50%).',
}
COOLDOWNS = {'N009': 6.0, 'N102': 5.0, 'N119': 10.0}  # 시연 relics_v7 qcd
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
