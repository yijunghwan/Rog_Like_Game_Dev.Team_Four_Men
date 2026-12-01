"""유물 재설계 v6 10단계: 구르기 축 11종의 DA 설명·액티브 쿨다운과 야전 식기 2세트 설명을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N005': '처치 시 35% 전투 식량. 주우면 스태미나 가득 + 다음 구르기 거리 2배. 1.5m 안이면 끌려옴.',
    'N006': '전투 중 10초마다 온기 1(최대 3). 맞을 때 1을 써서 김이 터지며 피해 50% 감소 + 주변 밀쳐냄.',
    'N047': '구르기 거리 +40%, 지나간 자리에 구름 실(1초 둔화).',
    'N050': '적 2m 안에서 구르면 구르기 스태미나 환불(2초 간격).',
    'N060': '회피 +15%. 회피하면 바람에 1m 밀려나며 다음 구르기 무료.',
    'N068': '스태미나 25% 이하에서 스태미나 회복 +60%.',
    'N081': '스태미나 가득 + 3초간 구르기 무료. 대가: 끝나면 2초간 스태미나 회복 정지.',
    'N092': '구르기 끝에 돌이 떨어진다(위력의 60% + 그로기 +40). 대가: 구르기 스태미나 +5.',
    'N097': '구르기·달린 경로에 불꽃 실(2초, 0.4초마다 밟은 적 위력의 20%).',
    'N098': '회피 자리에 안개 3초: 적 이동 -30%, 안에서 회피 +20%p.',
    'N126': '회피할 때마다 잔상이 남아 0.4초 뒤 폭발(위력의 150%). 적 3명 이상에게 둘러싸여 있으면 포위 밖으로 순간이동.',
}
SETS = {
    ('S03', 2): '스태미나가 가득 찬 동안 구르기는 스태미나를 쓰지 않는다. 식량 확률 60%, 식량을 주우면 수통 1칸.',
}
COOLDOWNS = {'N081': 8.0}  # 시연 builds qcd
# 재설계안 v6에서 효과가 바뀌어 옛 기본 스탯을 뺀다(N047 옛 구르기 스태미나 -3 → 거리 +40%·구름 실)
CLEAR_STATS = ['N047']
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
