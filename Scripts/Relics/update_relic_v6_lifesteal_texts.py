"""유물 재설계 v6 7단계: 흡혈 축 13종의 DA 설명·액티브 쿨다운과 혈맹 2·3세트 설명을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N038': '잃은 체력 10%당 피해 +5%(붉은 끈이 몸을 감음). 대가: 최대 체력 -15%.',
    'N039': '방마다 1번, 체력 30% 아래로 떨어지면 2초 무적 + 이동 속도 +30%.',
    'N041': '잃은 체력이 저장고에 쌓이고, 처치하면 저장고의 15%를 시체에서 되찾음.',
    'N056': '치명타 +20%. 치명 시 출혈 4초(매초 위력의 15%). 출혈 적을 때리면 피해의 3% 흡혈. 대가: 받는 피해 +5%.',
    'N062': '체력 50% 이하면 이동·공격 속도 +15%(갈대가 흔들림).',
    'N063': '체력 50% 이하에서 처치하면 씨앗이 터져 체력 3%.',
    'N080': '체력 10% 회복 + 4초간 적중 흡혈 4%. 대가: 그동안 받는 피해 +20%.',
    'N089': '받은 피해의 25%가 온기로 쌓이고, 처치하면 온기만큼 회복.',
    'N095': '처치마다 피 1칸(최대 3). 체력 50% 아래면 자동으로 마셔 10% 회복.',
    'N109': '체력 20% 회복 + 차임 소리 반경 190cm 적 0.5초 기절.',
    'N114': '전투방을 클리어할 때마다 최대 체력 +6(이번 런, 최대 +72). 대가: 처음엔 최대 체력 -25%.',
    'N118': '회복할 때마다(흡혈 포함) 회복량의 300%를 주변(반경 220cm) 파동 피해로.',
    'N120': '가까운 적(750cm 안)의 체력%가 내 체력%보다 높으면 그 차이만큼 판결의 검 피해(최대 위력의 500%). 내 체력%가 높으면 실패하고 쿨다운만 돈다.',
}
SETS = {
    ('S12', 2): '적중 흡혈 4%(체력 50% 이하 8%, 화면 가장자리가 붉게 맥동). 흡혈로는 체력 50%를 넘지 않고 넘친 피는 몸 주위 핏빛 칼날(최대 5)이 되어 다음 공격과 함께 날아감(칼날당 위력의 40%). 대가: 받는 피해 +15%.',
    ('S12', 3): '체력을 쓴 만큼 + 넘친 흡혈만큼 다음 직접 적중에 고정 피해 3배.',
}
COOLDOWNS = {'N080': 9.0, 'N109': 8.0, 'N120': 6.0}  # 시연 relics_v7 qcd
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
