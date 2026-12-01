"""유물 재설계 v6 4단계: 원소 불·서리 세로 구현 11종의 DA 설명과 화로·서리 2세트 설명을 v6 효과로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29).
문구는 재설계안 v6과 실제 구현(create_relic_v6_element_batch.py)의 값이다. 위력 = 공격력·주문력 중 큰 값, 거리 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N001': '적중마다 불씨 1. 불씨 3이면 점화: 3초간 매초 위력의 15% 화염 피해.',
    'N002': '불타는 적이 죽으면 불덩이가 가까운 적 2명에게 날아가 바로 점화.',
    'N003': '적중마다 냉기 1. 냉기 5면 1.5초 빙결. 빙결 중 적중은 금(최대 3)을 내고, 3번째 금이나 빙결이 끝날 때 금마다 위력의 60%로 깨짐.',
    'N004': '앞쪽 부채꼴(약 340cm)에 냉기 파동: 위력의 30%·냉기 +3. 이미 언 적은 깨지며 위력의 150%.',
    'N055': '켜져 있으면 적중마다 불씨 1. 피격되면 꺼지고 5초 뒤 다시 켜짐.',
    'N057': '공격을 피한 자리에 얼음 발자국 2초. 처음 밟은 적 냉기 +2.',
    'N071': '불씨·점화·전하가 걸린 적이 죽으면 소금 결정이 가까운 적(500cm 안)에게 그 상태를 옮김.',
    'N076': '10초마다 다음 무기 적중이 불꽃 폭발: 반경 95cm 위력의 40%, 불씨 2.',
    'N079': '가까운 적 발밑에 잉크 웅덩이 3초(반경 125cm): 이동 속도 -40%, 매초 냉기 +1.',
    'N083': '가까운 적 발밑에 기름 웅덩이 6초. 위의 적은 불씨가 2배로 쌓이고, 점화되면 폭발해 반경 160cm에 위력의 120%·점화.',
    'N115': '6초마다 혜성 낙하: 반경 125cm 위력의 180%, 맞은 적의 원소 상태 2배. 1.6초간 불탄 자리(0.5초마다 위력의 10%).',
}
SETS = {
    'S01': '점화된 적을 때리면 그 자리에서 작은 폭발(반경 125cm, 위력의 60%, 불씨 1). 불이 흰빛이 되어 불탐 피해 2배·불씨 5개에 점화. 불타던 적이 죽은 자리에 2초 불 장판(불씨).',
    'S02': '얼음이 깨질 때 얼음 파편 8개(위력의 50%, 냉기 +2)와 얼음 가시가 솟고, 반경 2m 적을 곧바로 빙결(적마다 6초에 한 번).',
}
COOLDOWNS = {'N004': 5.0, 'N079': 6.0, 'N083': 8.0}  # 시연 relics_v7 qcd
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
    if sid in SETS:
        stages = list(info.get_editor_property('stages'))
        for st in stages:
            if st.get_editor_property('count') == 2:
                st.set_editor_property('summary', SETS[sid])
        info.set_editor_property('stages', stages)
        u.log('[relic v6 text] set ' + sid)
settings.set_editor_property('sets', sets)
u.EditorAssetLibrary.save_asset(PRESENTATION, only_if_is_dirty=False)
u.log('[relic v6 text] 완료')
