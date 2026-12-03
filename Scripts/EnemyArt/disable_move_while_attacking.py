"""Unreal Editor Python (editor closed): undo move-while-casting for the orc lord and Arthur (2026-11-25, user '아서랑 오크로드
스킬 사용시 움직이는거 취소해줘'). bMoveWhileAttacking = false on both (they stop for skills again, like every other enemy);
the BP_EnemyBase opt-in (setup_move_while_attacking.py) stays, default off."""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/MoveCastOffBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
out = []
for rel in ('Ch2/BP_Boss_OrkLord', 'Final/BP_Boss_Arthur'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/' + rel)
    cdo = u.get_default_object(B.generated_class(bp))
    cdo.set_editor_property('bMoveWhileAttacking', False)
    B.compile_blueprint(bp)
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False), rel
    out.append(f"{rel} {cdo.get_editor_property('bMoveWhileAttacking')}")
u.log_warning('[MoveCastOff] ' + ' | '.join(out) + f' backup {bk}')
