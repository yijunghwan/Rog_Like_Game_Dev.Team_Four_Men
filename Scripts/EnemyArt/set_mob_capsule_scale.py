"""Unreal Editor Python (editor closed): hit / collision capsule follows the 1.3 drawing (2026-11-25, user '충돌도 같이 해야지'
after set_mob_sprite_scale.py). Capsule radius = set_enemy_hit_radius.py body size (half of the smaller side of the idle image,
measured at scale 1) x MOB_SCALE 1.3, capped at the capsule half height (UE needs radius <= half height; the half height is kept
so the sprite does not rise towards the room occlusion). Bosses unchanged."""
import os
import shutil
import time
from pathlib import Path
import unreal as u

S = float(os.environ.get('MOB_SCALE', '1.3'))
B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
BODY = {  # same measurements as set_enemy_hit_radius.py (cm at scale 1)
    'Ch1/BP_Goblin': (56, 75), 'Ch1/BP_Goblin_Archer': (59, 75), 'Ch1/BP_Blue_Slime': (84, 66), 'Ch1/BP_Wolf': (188, 112),
    'Ch2/BP_Ork': (119, 159), 'Ch2/BP_Ork_Archer': (103, 159), 'Ch2/BP_Ork_Shaman': (112, 175), 'Ch2/BP_Green_Slime': (84, 66),
    'Ch3/BP_StoneGolem': (75, 169), 'Ch3/BP_Golem_Archer': (141, 166), 'Ch3/BP_purple_Slime': (84, 66),
    'Ch3/BP_GiantStoneGolem': (144, 225)}
bk = P / ('Saved/MobCapsuleBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
rep = []
for rel, (w, h) in BODY.items():
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = u.load_asset(R + rel)
    cap = u.get_default_object(B.generated_class(bp)).get_editor_property('capsule_component')
    old, hh = cap.get_unscaled_capsule_radius(), cap.get_unscaled_capsule_half_height()
    want = min(round(min(w, h) / 2 * S), hh)
    cap.set_capsule_radius(want, True)
    B.compile_blueprint(bp)
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False), rel
    now = u.get_default_object(B.generated_class(bp)).get_editor_property('capsule_component').get_unscaled_capsule_radius()
    rep.append(f'{rel.split("/")[-1]} {old:.0f}->{now:.0f}' + (' (cap)' if want == hh else ''))
u.log_warning('[MobCapsule] ' + ', '.join(rep) + f' backup {bk}')
