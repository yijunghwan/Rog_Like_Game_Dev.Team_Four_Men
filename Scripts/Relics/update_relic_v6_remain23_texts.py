"""유물 재설계 v6: 남은 21종 2·3묶음 9종(N104 N111 N121 N122 N123 N124 N125 N129 N131)의 DA 설명·액티브 쿨다운을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N104': '가까운 적 쪽에 성벽 3초(적 투사체를 막음) + 보호막 20%.',
    'N111': '공격을 피하면 근처에 거울 분신 3초(주변 적을 끌어옴). 분신이 가까운 적을 향해 내 공격을 따라 한다.',
    'N121': '성창을 던져 박음: 4초 빛 기둥이 적을 끌어모으고, 기둥 곁 적은 다음 적중에 즉시 그로기. 다시 쓰면 회수하며 경로 위 그로기 적 위력의 300%(나머지 60%).',
    'N122': '구르기 시작 자리에 그림자(1.5초, 최대 3)가 남아 공격을 따라 한다. 구르기 뒤 1.5초 그림자 상태의 첫 적중은 등 뒤 단검(위력의 250%, 방어 무시).',
    'N123': '조각 6개가 돌며 투사체를 하나씩 되쏜다(근접은 피해 절반). 되쏜 적중마다 보호막 3%, 8번 막으면 거대한 방패 3초.',
    'N124': '회피하면 2초 은신(적이 대상을 잃고 모든 적중 확정 치명), 은신 중 치명 처치면 1초 늘어남. 대가: 은신이 아니면 받는 피해 +10%.',
    'N125': '받은 피해 절반을 3초에 나눠 받고 그 피가 칼집에 쌓인다. 최대 체력 50%면 붉은 엑스칼리버(쌓인 피 ×3). 처치하면 남은 지연 피해만큼 회복. 대가: 최대 체력 -10%.',
    'N129': '처치마다 유령 검에 매듭(최대 10). 공격마다 검기(매듭 × 10% + 20%, 관통), 10이면 각성해 두 자루가 광선(120%).',
    'N131': '공격마다 체력 1%로 성창(최대 5). 적중하면 창을 모두 던져 각 40%·꽂힌 적 흡혈 10%. 액티브: 일직선으로 모두 던져 (100 + 30 × 창)%, 갈라진 땅 4초(받는 피해 +30%). 대가: 최대 체력 -10%.',
}
SETS = {}
COOLDOWNS = {'N104': 7.0, 'N121': 1.2, 'N131': 6.0}  # 시연 relics_v7 qcd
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
