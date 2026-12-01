"""Merlin staff passive texts fitted to the 'stars and moon' kit (2026-11-28, C:/rog_ai/MerlinPassive_v1/PASSIVE_PROPOSAL_KO_v1.md).

Names: 천구의 운행 (the star / moon gauges), 별지기의 서고 (was 수정 동굴의 서고), 별의 표식 (was 예언의 표식),
호수의 달빛 (was 니무에의 가르침, tier 2+). Rules are unchanged except the library's 100-stack discount, which now
applies to the star-moon skills (build_merlin_spells.library_mana: 8/15/20 -> 6/12/16 MP).
Internal ids (MerlinStaff.Library, ProphecyMark, Nimue ...) stay.

Writes the three staff definitions: short description, basic attack description and the passive description
(shown in the inventory 'skills / effects' tab). Run: MERLIN_STEP=build_merlin_passives (one editor).
"""

import json
import traceback

import unreal

SHORT_TEXT = '별과 달을 모아 싸우는 원거리 지팡이'
BASIC_TEXT = '별탄을 두 번 쏜 뒤 3타에 관통하는 초승달을 던집니다. 달빛 상태면 초승달이 되돌아옵니다.'
STAGES = ('OakStaff', 'CrystalCaveStaff', 'MerlinStaff')


def passive_text(tier):
    cap, coeff = (3, 4, 5)[tier - 1], (.3, .35, .4)[tier - 1]
    costs = '별 유도탄 6, 달무리 결계 12' + (', 별자리 완성 16' if tier >= 2 else '')
    detonate = '별자리 완성(Q)과 달 충돌(X)' if tier == 3 else '별자리 완성(Q)'
    lines = [
        '천구의 운행',
        '별탄·별 유도탄을 맞히면 별이, 달무리 결계·초승달로 달이 찹니다. 60 이상이면 별빛(좌클릭 공격 속도 +20%, 유도탄 쪼개짐)'
        '·달빛(받는 피해 −15%, 마나 회복 2배, 초승달 되돌아옴). 둘 다 100이면 8초 천구 정렬: 별빛·달빛이 모두 켜지고 '
        '유도탄 재충전 3배, 마나 회복 +100%.',
        '',
        '별지기의 서고',
        f'적을 쓰러뜨릴 때마다 SP +1, 최대 MP +1, 마법 방어 +0.5(최대 100번). 100번이 되면 스킬 MP −20%({costs}). '
        '진화해도 유지됩니다.',
        '',
        '별의 표식',
        f'공격이 적에게 금별을 새깁니다(최대 {cap}개, 10초). 가득 찬 적은 받는 마법 피해 +10%.'
        + (f' {detonate}이 표식을 터뜨립니다(금별 1개당 SP×{coeff:g}).' if tier >= 2 else ''),
    ]
    if tier >= 2:
        lines += ['', '호수의 달빛',
                  '표식을 터뜨리면 3초 동안 받는 피해 −10%, 터뜨려 쓰러뜨리면 MP 5 회복. 호수의 요정 니무에가 내린 가호입니다.']
    return '\n'.join(lines)


def main():
    from build_merlin_staff import ITEMS, need, save
    A = unreal.EditorAssetLibrary
    out = {}
    for tier, stage in enumerate(STAGES, start=1):
        d = A.load_asset(f'{ITEMS}/{stage}/DA/DA_{stage}')
        need(d, stage)
        d.set_editor_property('short_description', SHORT_TEXT)
        d.set_editor_property('passive_description', passive_text(tier))
        rows = list(d.get_editor_property('skill_definitions'))
        for row in rows:
            if str(row.get_editor_property('skill_id')) == 'BasicAttack':
                row.set_editor_property('skill_description', BASIC_TEXT)
        d.set_editor_property('skill_definitions', rows)
        save(d)
        out[stage] = passive_text(tier)
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    need(errors is not None and not errors, str(errors))
    return dict(success=True, texts=out)


if __name__ == '__main__':
    from build_merlin_staff import OUT
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / 'MerlinPassives.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
