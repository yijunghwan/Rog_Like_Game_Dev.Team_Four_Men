"""Unreal Editor Python (editor closed): normal + elite monsters drawn at scale 1.3 (2026-11-25, user '일반하고 엘리트 몬스터들
스케일을 1.3으로 올려주고'). Sprite component RelativeScale3D only (goblin warrior / archer were 1.2, the rest 1.0); capsule,
attack ranges and hit radius are not changed. Bosses, summons and projectiles are not touched. Env MOB_SCALE overrides."""
import os
import shutil
import time
from pathlib import Path
import unreal as u

S = float(os.environ.get('MOB_SCALE', '1.3'))
MOBS = ['Ch1/BP_Goblin', 'Ch1/BP_Goblin_Archer', 'Ch1/BP_Blue_Slime', 'Ch1/BP_Wolf', 'Ch2/BP_Ork', 'Ch2/BP_Ork_Archer',
        'Ch2/BP_Ork_Shaman', 'Ch2/BP_Green_Slime', 'Ch3/BP_StoneGolem', 'Ch3/BP_Golem_Archer', 'Ch3/BP_purple_Slime',
        'Ch3/BP_GiantStoneGolem']
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/MobScaleBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
SS = u.get_engine_subsystem(u.SubobjectDataSubsystem)
L = u.SubobjectDataBlueprintFunctionLibrary
out = []
for rel in MOBS:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/' + rel)
    hit = [L.get_object(L.get_data(h)) for h in SS.k2_gather_subobject_data_for_blueprint(bp)
           if str(L.get_variable_name(L.get_data(h))) == 'Sprite']
    assert len(hit) == 1, rel
    old = hit[0].get_editor_property('relative_scale3d')
    hit[0].set_editor_property('relative_scale3d', u.Vector(S, S, S))
    u.BlueprintEditorLibrary.compile_blueprint(bp)
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False), rel
    now = u.get_default_object(u.BlueprintEditorLibrary.generated_class(bp)).get_editor_property('sprite').get_editor_property('relative_scale3d')
    out.append(f'{rel} {old.x:.2f}->{now.x:.2f}')
u.log_warning('[MobScale] ' + ', '.join(out) + f' backup {bk}')
