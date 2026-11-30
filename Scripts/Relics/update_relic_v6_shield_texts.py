"""유물 재설계 v6 6단계: 보호막 축 12종의 DA 설명·액티브 쿨다운과 장벽 2·3세트 설명을 v6 구현 값으로 바꾼다.
보호막 %는 최대 체력 기준. 액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N010': '방 입장 시 보호막 15%(벽돌 고리). 보호막이 있는 동안 밀려나지 않음.',
    'N011': '보호막이 있는 동안 받은 피해의 50%를 공격자에게 반사. 대가: 보호막이 없을 때 받는 피해 +15%.',
    'N012': '보호막이 깨지면 그 자리에 수호 말뚝 4초(반경 2m: 안에서 받는 피해 -30%, 적 이동 -30%).',
    'N045': '방 입장 시 보호막 10%. 보호막이 있는 동안 밀려나지 않음.',
    'N052': '보호막이 없을 때 맞으면 완장이 펴지며 보호막 10%(8초에 한 번).',
    'N061': '보호막이 깨질 때 가장 가까운 적(810cm 안)에게 반사 광선: 깨진 보호막 양의 300% 피해.',
    'N067': '치명타 시 보호막 6%(4초에 한 번).',
    'N070': '맞으면 공격자에게 가시 반격(위력의 150%). 대가: 받는 피해 +5%.',
    'N078': '주변(반경 190cm) 적 0.7초 속박 + 보호막 15%.',
    'N090': '보호막이 깨지면 다음 구르기가 방패 돌진(위력의 80% + 밀쳐냄). 돌진이 적을 맞히면 보호막 10%.',
    'N112': '보호막이 깨지면 가장 가까운 적에게 종 낙하(반경 125cm, 위력의 230% + 1초 기절). 종에 맞은 적 수만큼 보호막 5%.',
    'N128': '보호막이 깨지면 붉은 십자 → 4방향 광선(위력의 200% + 1초 기절). 광선에 맞은 적마다 보호막 4%. 4초에 한 번.',
}
SETS = {
    ('S05', 2): '보호막이 깨질 때 벽돌 파편 8개가 사방으로(위력의 50%).',
    ('S05', 3): '무한 보호막: 깨지면 2초 뒤 벽돌이 모여 보호막 15%(6초에 한 번). 수호 말뚝 안에서는 초당 보호막 3%.',
}
COOLDOWNS = {'N078': 6.0}  # 시연 relics_v7 qcd
# 재설계안 v6에서 효과가 바뀌어 옛 기본 스탯을 뺀다(N045 옛 최대 체력 +15 → 방 입장 보호막 10%·밀려나지 않음)
CLEAR_STATS = ['N045']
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
