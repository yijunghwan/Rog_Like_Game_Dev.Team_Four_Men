"""유물 재설계 v6 5단계(5b): 원소 독 묶음 5종의 DA 설명·액티브 쿨다운과 독초 2·3세트 설명을 v6 구현 값으로 바꾼다.
액티브 쿨다운은 시연 HTML(qcd) 값, 마나 비용은 지금 DA 값 유지(사용자 결정 2026-11-29). 위력 = 공격력·주문력 중 큰 값, 1px = 3.125cm.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_batch as base  # noqa: E402

TEXTS = {
    'N013': '적중마다 독 1(몸이 짙게 물듦, 최대 5): 중첩마다 매초 위력의 5% 마법 피해.',
    'N014': '독이 가득 찬 적이 죽으면 뿌리가 솟아 반경 155cm 적을 1초 속박하고 남은 독을 옮김.',
    'N015': '가까운 적(750cm 안) 발밑에 독안개 4초(반경 160cm, 1초마다 독 +1).',
    'N103': '가까운 적(750cm 안)에 잉크주사기: 5초 부식(받는 피해 +30%, 매초 위력의 15%). 부식 적이 죽으면 잉크가 옆 적 2명(280cm 안)에게 튀어 부식.',
    'N127': '은그릇을 놓고(1단계 반경 220cm) 부을수록 2단계(375cm)·3단계(방 전체). 범위 안 원소 상태가 2배로 쌓이고, 불과 전하가 함께 걸린 적에게 0.8초마다 낙뢰(위력의 80%). 3단계는 3초 동안 무작위 낙뢰(위력의 100%·전하) 후 사라짐.',
}
SETS = {
    ('S06', 2): '독 최대 8. 독 적이 죽으면 중첩의 절반이 가까운 적에게 전염되고, 독 적에게서 2m 안의 적으로 매초 독 1이 옮아감.',
    ('S06', 3): '독 폭발: 독 6중첩이 되면 적이 터지며(위력의 120%) 주변 150cm 적 독 +4 → 연쇄 폭발.',
}
COOLDOWNS = {'N015': 8.0, 'N103': 4.0, 'N127': 2.5}  # 시연 relics_v7·builds qcd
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
