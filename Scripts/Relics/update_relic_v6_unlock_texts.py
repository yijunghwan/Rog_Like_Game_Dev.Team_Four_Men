"""유물 재설계 v6: 공용 기능 대신 유물 쪽 장치로 풀린 12종의 DA 설명·액티브 쿨다운과 순환 2·3·4세트 설명을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N019': '4타마다 충격파(위력의 75%, 그로기 +30) + 바닥 균열.',
    'N024': '마나를 쓰면 HUD 마나 바 밑 물줄기가 차고, 가득 차면 스태미나 바로 흘러가 스태미나 30.',
    'N025': '스태미나를 쓰면 물줄기가 차고, 가득 차면 마나 바로 흘러가 마나 20.',
    'N026': '두 쪽이 한 번씩 흘러가면 물레가 돌며 3초간 쿨다운이 3배로 흐름.',
    'N027': '마나·스태미나 모두 80% 이상이면 공격마다 물방울 탄(위력의 30%). 대가: 둘 중 하나라도 30% 이하면 받는 피해 +15%.',
    'N040': '체력이 20% 넘게 남았으면 공격마다 체력 1%를 쓰고 피해 +25%.',
    'N042': '체력 40% 이하면 공격마다 핏빛 초승달(관통, 위력의 120%).',
    'N044': '액티브를 쓴 뒤 3초간 적중마다 먹 방울이 HUD로 날아가 쿨다운 -0.3초.',
    'N046': '구르기 뒤 1.5초 이동 속도 +30%, 그동안 적을 통과.',
    'N082': '3초간 이동 속도 +25%, 기절·속박 면역, 적을 통과하면 박차 불꽃(위력의 30%).',
    'N084': '주변 밀쳐내기 + 위력의 65% + 마나 10 + 다른 액티브 쿨다운 -2초.',
    'N116': '스태미나 30을 쓸 때마다 책장이 넘어가 액티브 쿨다운 -2초, 마나 20.',
}
SETS = {
    ('S09', 2): '물줄기 필요량 절반.',
    ('S09', 3): '물레가 돌 때 액티브 쿨다운을 바로 초기화.',
    ('S09', 4): '물레가 돌 때 주변 물 파동(위력의 150%) + 3초간 마나 스킬 비용 0.',
}
COOLDOWNS = {'N082': 7.0, 'N084': 6.0}  # 시연 relics_v7 qcd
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
