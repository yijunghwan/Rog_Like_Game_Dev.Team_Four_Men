"""Unreal Editor Python (editor closed), 2026-12-04 user '아서 기본 공격은 선딜 그대로': undo the x1.2 of tune_arthur_golem_earth_1204.py for the
basic attack only: Slash WindupSeconds 0.384 -> 0.32, ArthurSlashTele (basic slash telegraph) 0.42 -> 0.35."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
c = u.get_default_object(B.generated_class(art))
atk = list(c.get_editor_property('Attacks'))
n = 0
for a in atk:
    if str(a.get_editor_property('AttackId')) == 'Slash':
        a.set_editor_property('WindupSeconds', 0.32)
        n += 1
need(n == 1, 'Slash')
c.set_editor_property('Attacks', atk)
c.set_editor_property('ArthurSlashTele', 0.35)
B.compile_blueprint(art)
need(not bb.errors(art), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning('[ArthurSlashRestore] Slash windup 0.32, ArthurSlashTele 0.35')
