"""Unreal Editor Python (editor closed): hit area (capsule radius) fits each enemy's body (2026-11-16, user '몸 크기에 맞게 피격
범위 맞춰줘 모든 몬스터', '그림은 그대로 피격 범위만').

Images lie flat on the floor, so the body footprint = opaque width x height of the idle image (32 px = 1 m, 3.125 cm/px).
Radius = half of the smaller side, capped at the capsule half height (UE needs radius <= half height; raising the half height
would lift the sprite towards the 200 cm room occlusion). Half height, sprite and everything else unchanged. Backup first.
"""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
BODY = {  # opaque body in the idle image, cm (measured 2026-11-16)
    'Ch1/BP_Goblin': (56, 75), 'Ch1/BP_Goblin_Archer': (59, 75), 'Ch1/BP_Blue_Slime': (84, 66), 'Ch1/BP_Wolf': (188, 112),
    'Ch1/BP_Boss_Wolf': (488, 350), 'Ch2/BP_Ork': (119, 159), 'Ch2/BP_Ork_Archer': (103, 159), 'Ch2/BP_Ork_Shaman': (112, 175),
    'Ch2/BP_Green_Slime': (84, 66), 'Ch2/BP_Boss_OrkLord': (247, 350), 'Ch3/BP_StoneGolem': (75, 169),
    'Ch3/BP_Golem_Archer': (141, 166), 'Ch3/BP_purple_Slime': (84, 66), 'Ch3/BP_GiantStoneGolem': (144, 225),
    'Ch3/BP_Boss_DungeonCore': (394, 688), 'Final/BP_Boss_Arthur': (234, 259)}
bk = P / ('Saved/HitRadiusBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
rep = []
for rel, (w, h) in BODY.items():
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = u.load_asset(R + rel + '.' + rel.split('/')[-1])
    cap = u.get_default_object(B.generated_class(bp)).get_editor_property('capsule_component')
    old, hh = cap.get_unscaled_capsule_radius(), cap.get_unscaled_capsule_half_height()
    want = round(min(w, h) / 2)
    new = min(want, hh)
    cap.set_capsule_radius(float(new), False)
    B.compile_blueprint(bp)
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False), rel
    rep.append(f'{rel} {old:.0f}->{new:.0f} (body {w}x{h}, want {want}, hh {hh:.0f})')
u.log_warning('[HitRadius] ' + ' | '.join(rep) + ' | backup ' + str(bk))
