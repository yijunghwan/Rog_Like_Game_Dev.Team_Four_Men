"""유물 재설계 v6: 공용 훅으로 풀린 1묶음 12종의 DA 설명·액티브 쿨다운과 공성 2·3·4세트 설명을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N016': '같은 적을 연속으로 때릴수록 금이 커지며 그로기 +25%씩(최대 +125%).',
    'N017': '그로기 적을 때리면 위력의 40% 추가 + 돌먼지.',
    'N018': '적이 그로기에 빠지면 종이 울려 주변 적 그로기 +30.',
    'N034': '음표 4면 다음 마나 스킬 비용 0, 그 스킬이 음표를 모두 쓴다.',
    'N053': '1.5초 쉬었다 치면 위력 +60%, 그로기 2배.',
    'N054': '체력이 가득 찬 적의 첫 적중은 확정 치명.',
    'N064': '4초 무피격이면 방울이 울리고 다음 마나 스킬 비용 0.',
    'N065': '치명이 급소 표식을 남기고, 그 적의 다음 적중은 확정 치명(표식이 이어짐).',
    'N072': '마나가 바닥나면 분필 선이 그려지며 3초간 마나 스킬 비용 절반.',
    'N094': "5초 무피격이면 '정적': 다음 피격 무효 + 무효로 한 피해만큼 보호막.",
    'N100': '방마다 3번 기절·속박을 대신 깨지며 무효. 깨질 때 보호막 10%.',
    'N107': '스태미나 25 → 마나 35 + 5초간 마나 스킬 피해 +40%.',
}
SETS = {
    ('S07', 2): '그로기 시간 2배, 그로기 적에게 주는 피해 +50%.',
    ('S07', 3): '종소리가 연쇄: 종소리로 그로기에 빠진 적도 종을 울린다.',
    ('S07', 4): '4타 충격파가 공성 망치 낙하로 바뀌고, 맞은 적 모두 즉시 그로기.',
}
COOLDOWNS = {'N107': 6.0}  # 시연 relics_v7 qcd
# 재설계안 v6에서 효과가 바뀌어 옛 기본 스탯을 뺀다(N016 옛 경직 +3 → 연속 그로기, N034 옛 최대 마나 +15 → 다음 마나 스킬 비용 0)
CLEAR_STATS = ['N016', 'N034']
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
