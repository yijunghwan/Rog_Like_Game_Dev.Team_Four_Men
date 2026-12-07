"""Unreal Editor Python (headless), 2026-12-06 follow-up of batch_fixes_1206c.py (Arthur 0.33 s P1 idle at the transform end).
Cause: BP_BossBase EnterPhase2 stores the current flipbook in SavedFlipbook (P1 Idle_R) and Evt_EndPhase2Groggy puts it back
while Arthur's transform AnimLockUntil still blocks UpdateAnim -> Idle_R for ~0.33 s, then P2Hover.
Fix (Arthur only, BossBase unchanged): the transform start chain added in batch_fixes_1206c (Set AnimIdle/Move = P2Hover) now also
sets SavedFlipbook = AnimP2HoverR before the Evt_P2Knock timer."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurSavedFB]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurSavedFBBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
tm = [n for n in ev.list_all_nodes() if n.get_name() == 'K2Node_CallFunction_255']
need(len(tm) == 1, 'P2Knock timer')
tm = tm[0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tm, 'execute').list_connected_pins()]
need(len(src) == 1 and t(src[0][0]) == 'SetAnimMoveL', 'timer input ' + str([t(x[0]) for x in src]))
bb.pin(tm, 'execute').break_pin_links()
p = src[0][0].get_node_pos()
g = GB(ev, p.x + 320, p.y)
s = g.set('SavedFlipbook')
link(src[0][0], src[0][1], s, 'execute')
g.getv('AnimP2HoverR', s, 'SavedFlipbook')
chain(s, tm)
bb.check_pending()
B.compile_blueprint(ar)
need(not bb.errors(ar), 'errors ' + str(bb.errors(ar)))
need(u.EditorAssetLibrary.save_loaded_asset(ar, False), 'save')
u.log_warning('[ArthurSavedFB] DONE transform start: SavedFlipbook = AnimP2HoverR, backup ' + str(bk))
