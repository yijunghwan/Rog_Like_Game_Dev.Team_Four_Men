"""Unreal Editor Python (editor closed), 2026-12-04 user '아서 레이저 추적 속도도 조금 줄이고', '코어 폭발 전조 원 보이고 터질 때 까지의
시간도 늘리고': BP_Boss_Arthur BeamTurnRate 28 -> 22 deg/s, BP_Boss_DungeonCore ZoneWarn 1.2 -> 1.8 s."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

for rel, var, val in (('Final/BP_Boss_Arthur', 'BeamTurnRate', 22.0), ('Ch3/BP_Boss_DungeonCore', 'ZoneWarn', 1.8)):
    bp = bb.load(BPS + rel)
    c = u.get_default_object(B.generated_class(bp))
    old = c.get_editor_property(var)
    c.set_editor_property(var, val)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), 'errors ' + rel)
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
    u.log_warning(f'[Tune1204] {rel} {var} {old} -> {val}')
