"""Unreal Editor Python (headless), 2026-12-04 user '아서 검의비로 꽂힌 검의 체력은 100으로': BP_ArthurRainSword MaxHealth 500 -> 100."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402
bp = bb.load(BPS + 'Final/BP_ArthurRainSword')
sc = u.get_default_object(B.generated_class(bp)).get_editor_property('stats_component')
base = dict(sc.get_editor_property('BaseStats'))
old = base.get(u.ARStatType.MAX_HEALTH)
base[u.ARStatType.MAX_HEALTH] = 100.0
sc.set_editor_property('BaseStats', base)
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
u.log_warning('[RainHP] DONE MaxHealth %s -> 100' % old)
