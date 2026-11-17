"""Unreal Editor Python (editor closed): idle + walk images for the Ch2 / Ch3 / Final enemies (2026-11-16, user
'다른 몬스터도 기본 상태로 이미지 일단 씌워줘', '걷기랑'). Run after import_enemy_anim_flipbooks.py.

Per BP CDO (backup first): AnimIdleR/L, AnimMoveR/L (core: idle only, one direction for both sides); attack / hit images that
are still empty get the idle image so the sprite never goes blank; Sprite starts on Idle R. Values / graphs otherwise unchanged.
"""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
E = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
BP = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
ART = '/Game/Game/Art/Characters/Enemies/'
MAP = [('Ch2/BP_Green_Slime', 'Ch2/GreenSlime'), ('Ch2/BP_Ork', 'Ch2/OrcWarrior'), ('Ch2/BP_Ork_Archer', 'Ch2/OrcArcher'),
       ('Ch2/BP_Ork_Shaman', 'Ch2/OrcShaman'), ('Ch2/BP_Boss_OrkLord', 'Ch2/OrcLord'), ('Ch3/BP_StoneGolem', 'Ch3/GolemKnight'),
       ('Ch3/BP_Golem_Archer', 'Ch3/GolemArcher'), ('Ch3/BP_GiantStoneGolem', 'Ch3/GiantGolemKnight'),
       ('Ch3/BP_purple_Slime', 'Ch3/PurpleSlime'), ('Ch3/BP_Boss_DungeonCore', 'Ch3/DungeonCore'), ('Final/BP_Boss_Arthur', 'Final/Arthur')]
bk = P / ('Saved/EnemyIdleMoveBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
report, problems = [], []


def fb(path):
    if not E.does_asset_exist(path):
        problems.append('missing ' + path)
        return None
    return u.load_asset(path)


for rel, art in MAP:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = u.load_asset(BP + rel + '.' + rel.split('/')[-1])
    cdo = u.get_default_object(B.generated_class(bp))
    name = art.split('/')[-1]
    base = f'{ART}{art}/Flipbooks/FB_{name}_'
    if name == 'DungeonCore':
        idle_r = idle_l = fb(base + 'Idle')
        move_r, move_l = idle_r, idle_l
    else:
        idle_r, idle_l = fb(base + 'Idle_R'), fb(base + 'Idle_L')
        move_r, move_l = fb(base + 'Move_R'), fb(base + 'Move_L')
    if not idle_r:
        continue
    for k, v in (('AnimIdleR', idle_r), ('AnimIdleL', idle_l), ('AnimMoveR', move_r), ('AnimMoveL', move_l)):
        cdo.set_editor_property(k, v)
    filled = []
    for k, v in (('AnimAttackR', idle_r), ('AnimAttackL', idle_l), ('AnimHitR', idle_r), ('AnimHitL', idle_l)):
        if cdo.get_editor_property(k) is None:
            cdo.set_editor_property(k, v)
            filled.append(k)
    cdo.get_editor_property('sprite').set_flipbook(idle_r)
    B.compile_blueprint(bp)
    if not E.save_loaded_asset(bp, False):
        problems.append('save ' + rel)
    report.append(f"{rel}: {idle_r.get_name()} fill={filled}")
u.log_warning('[IdleMove] ' + ' | '.join(report) + ' || problems ' + str(problems) + ' backup ' + str(bk))
