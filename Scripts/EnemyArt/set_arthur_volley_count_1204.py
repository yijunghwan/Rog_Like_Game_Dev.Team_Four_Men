"""Unreal Editor Python (editor closed), 2026-12-04 user '아서 맵에 검 소환해서 날리는거 개수 줄이자': BP_Boss_Arthur VolleyCount 10 -> 6."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
c = u.get_default_object(B.generated_class(art))
old = c.get_editor_property('VolleyCount')
c.set_editor_property('VolleyCount', 6)
B.compile_blueprint(art)
need(not bb.errors(art), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[VolleyCount] {old} -> 6')
