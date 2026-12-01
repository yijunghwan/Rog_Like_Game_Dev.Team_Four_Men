"""유물 재설계 v6 11단계: 처치 연쇄·사냥 축 10종의 DA 설명·액티브 쿨다운과 사냥 2·3·4세트 설명을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N020': '처음 때린 적이 사냥감(올가미). 사냥감을 맞힐 때마다 2초 이동 속도 +15%.',
    'N021': '사냥감 처치 → 올가미가 가장 가까운 적에게 날아감 + 2초 공격 속도 +25%.',
    'N022': '사냥감에게 주는 피해 +30%.',
    'N023': '사냥감에게 위력의 200% + 2초 속박, 사냥감이 아닌 적은 사냥감이 됨.',
    'N049': '처치마다 동전(최대 5). 맞으면 동전이 튀어 적을 때리고(개당 위력의 30%), 남은 동전은 방 클리어 때 골드.',
    'N099': '새 적을 때리면 현으로 1초 묶고 가까운 적 1명과 연결. 연결된 적이 죽으면 다른 적이 그 자리로 끌려옴.',
    'N105': '적 3명에게 별 표식. 표식 적이 죽으면 남은 표식 적에게 별똥별(위력의 80%), 모두 죽으면 쿨다운 초기화.',
    'N106': '1초간 적을 끌어모은 뒤 터짐(위력의 70% + 속박).',
    'N113': '적중한 적과 주변 2명을 사슬로 묶어 끌어모음(4초에 한 번). 묶인 적 하나가 죽으면 나머지가 1초 기절하고 위력의 100% 피해.',
    'N132': '처치하면 가장 가까운 적에게 자동 돌진해 벤다(돌진 중 무적). 연쇄 상한 없음, 연쇄마다 위력 +20%. 연쇄가 끝나면 칼날 파동이 적을 밀쳐내고 무적 0.5초.',
}
SETS = {
    ('S08', 2): '사냥감 처치 시 스태미나 가득 + 다음 사냥감까지 돌진(무적).',
    ('S08', 3): '사냥감에게는 모든 적중이 치명.',
    ('S08', 4): '사냥감 2명. 하나를 처치하면 다른 하나가 그 자리로 끌려옴.',
}
COOLDOWNS = {'N023': 4.0, 'N105': 8.0, 'N106': 7.0}  # 시연 relics_v7 qcd
CLEAR_STATS = []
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
