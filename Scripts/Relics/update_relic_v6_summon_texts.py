"""유물 재설계 v6 9단계: 소환 축 7종의 DA 설명과 혼불 2·3·5세트 설명을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N028': '처치한 적에서 혼불이 나와 따라다님(최대 3, 20초).',
    'N029': '맞을 때 혼불 하나가 터지며 피해 50% 막음.',
    'N030': '4초마다 혼불들이 적에게 날아가 위력의 60%(혼불 적중 = 내 적중).',
    'N031': '혼불 1개당 회피 +4%p.',
    'N032': '혼불 최대 +3. 3개 이상이면 랜턴 빛(반경 220cm) 안 적 이동 -20%.',
    'N059': '추가 따라다니며 6초마다 돌탄(위력의 45%)이 3번 튕김(돌탄 적중 = 내 적중).',
    'N088': '적 3명 이상이 가까우면 램프가 내려앉아 3초간 돌며 6방향 빛줄기(각 위력의 60%, 빛 적중 = 내 적중).',
}
SETS = {
    ('S10', 2): '방에 들어올 때 혼불 2개로 시작, 혼불이 날아갈 때마다 분열.',
    ('S10', 3): '혼불이 적을 관통.',
    ('S10', 5): '혼불 5개 이상이면 커지고 맞힐 때 폭발(반경 120cm, 위력의 60%), 폭발로 처치하면 혼불 2개.',
}
COOLDOWNS = {}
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
