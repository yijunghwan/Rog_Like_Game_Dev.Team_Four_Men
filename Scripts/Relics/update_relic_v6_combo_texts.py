"""유물 재설계 v6 8단계: 연타 축 10종의 DA 설명·액티브 쿨다운과 성가 2·3·5세트 설명을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N033': '적중마다 음표(최대 4)가 내 주위를 돈다. 2초 적중이 없으면 흩어짐.',
    'N035': '음표 4 이상일 때 처치하면 체력 3%.',
    'N036': '음표를 다 쓰는 순간 음표들이 퍼지며 음파(음표당 위력의 40%).',
    'N037': '5초 연주: 매초 주변(반경 190cm) 위력의 60% + 음표 +2.',
    'N043': '3번째 적중마다 같은 적 위치에 숫돌 불꽃이 튀며 추가 타격(위력의 50%).',
    'N066': '처음 때리는 적마다 2초간 공격 속도 +15%(겹치지 않고 시간만 갱신).',
    'N101': '관통 볼트 3발(위력의 100%) 후 5초간 공격마다 볼트 1발 추가(볼트 적중 = 내 적중).',
    'N108': '5초 공격 속도 +50%. 대가: 끝나면 2초간 공격 속도 -30%.',
    'N117': '처치할 때마다 발밑에 군기(6초). 군기 2m 안에서 공격 속도 +20%(군기마다, 최대 4개), 4개면 보호막 20%.',
    'N130': '모든 적중이 한 번 더: 0.15초 뒤 같은 적 위치에 붉은 칼날(위력의 60%), 적중 효과도 다시 발동. 대가: 받는 피해 +20%.',
}
SETS = {
    ('S11', 2): '음표가 가득 차면 자동으로 음파를 쏘고(음표당 위력의 40%) 다시 쌓기 시작.',
    ('S11', 3): '음표 최대 6, 흩어지기까지 4초.',
    ('S11', 5): '합창: 음표 6에서 5초간 모든 적중이 맞은 적 위치에서 음파(반경 1m, 위력의 30%). 8초에 한 번.',
}
COOLDOWNS = {'N037': 9.0, 'N101': 6.0, 'N108': 9.0}  # 시연 relics_v7·builds qcd
# 재설계안 v6에서 효과가 바뀌어 옛 기본 스탯을 뺀다(N043 옛 공격력 +4 → 3번째 적중 추가 타격)
CLEAR_STATS = ['N043']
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
