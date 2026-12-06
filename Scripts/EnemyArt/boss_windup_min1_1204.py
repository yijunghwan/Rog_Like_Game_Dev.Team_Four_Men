"""Unreal Editor Python (headless), 2026-12-04 user '모든 스킬들 탐색해서 전조가 약 1초보다 적은것들 다 1초 쯤 되도록 올려'
(answer: boss base windups only, base value 1 s - attack speed buffs still shorten it). Every boss attack WindupSeconds < 1.0 -> 1.0.
Windup telegraphs (ShowBossTele / sector / line) read the same windup, so they grow with it."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402
done = []
for rel in ('Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur'):
    bp = bb.load(BPS + rel)
    c = u.get_default_object(B.generated_class(bp))
    atk = list(c.get_editor_property('Attacks'))
    for a in atk:
        w = a.get_editor_property('WindupSeconds')
        if w < 0.999:
            a.set_editor_property('WindupSeconds', 1.0)
            done.append(f'{rel} {a.get_editor_property("AttackId")} {round(w, 3)} -> 1.0')
    c.set_editor_property('Attacks', atk)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors')
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
u.log_warning('[Windup1] DONE\n' + '\n'.join(done))
