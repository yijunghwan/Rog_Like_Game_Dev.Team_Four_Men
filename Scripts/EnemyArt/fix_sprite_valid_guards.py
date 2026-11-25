"""Unreal Editor Python (editor closed): guard the sprite users in BP_EnemyBase (2026-11-25 boss soak PIE run: 12 x 'Attempted
to access Sprite0 via property Sprite, but Sprite0 is not valid (pending kill or garbage)' in SpawnBodyFX / PlayAnim - delayed FX /
animation calls landing after the enemy died and was removed).
PlayAnim, SpawnBodyFX, PlayAttackFX, ShowStatusMark, HideStatusMark, HitFlash: entry -> IsValid(Sprite) -> Is Valid: the old body;
Is Not Valid: the function's return node (or nothing).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SpriteGuard]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SpriteGuardBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.uasset', bk)
eb = bb.load(BPS + 'Base/BP_EnemyBase')
done = []
for fn in ('PlayAnim', 'SpawnBodyFX', 'PlayAttackFX', 'ShowStatusMark', 'HideStatusMark', 'HitFlash'):
    ed = G.get_graph_editor_by_name(eb, fn)
    if not ed:
        done.append('no ' + fn)
        continue
    en = bb.entry_of(ed)
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(en, 'then', True).list_connected_pins()]
    if nxt and nxt[0][0].get_class().get_name() == 'K2Node_MacroInstance':
        done.append('already ' + fn)
        continue
    bb.pin(en, 'then', True).break_pin_links()
    g = GB(ed, en.get_node_pos().x + 200, en.get_node_pos().y + 250)
    iv = g.macro('IsValid')
    link(en, 'then', iv, 'exec')
    g.getv('Sprite', iv, 'InputObject')
    for n, pn in nxt:
        link(iv, 'Is Valid', n, pn)
    res = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionResult']
    if res:
        link(iv, 'Is Not Valid', res[0], 'execute')
    done.append(fn)
bb.check_pending()
B.compile_blueprint(eb)
need(not bb.errors(eb), 'errors ' + str(bb.errors(eb)))
need(u.EditorAssetLibrary.save_loaded_asset(eb, False), 'save')
u.log_warning('[SpriteGuard] ' + ' | '.join(done) + f' backup {bk}')
