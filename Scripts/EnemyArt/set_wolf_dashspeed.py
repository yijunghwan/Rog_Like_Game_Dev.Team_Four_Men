"""Unreal Editor Python (editor closed), 2026-12-04 user '늑대 돌진 속도 5200으로': BP_Boss_Wolf DashSpeed -> 5200."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402
w = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
c = u.get_default_object(B.generated_class(w))
old = c.get_editor_property('DashSpeed')
c.set_editor_property('DashSpeed', 5200.0)
B.compile_blueprint(w)
need(not bb.errors(w), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(w, False), 'save')
u.log_warning(f'[WolfDash] DashSpeed {old} -> {c.get_editor_property("DashSpeed")}')
