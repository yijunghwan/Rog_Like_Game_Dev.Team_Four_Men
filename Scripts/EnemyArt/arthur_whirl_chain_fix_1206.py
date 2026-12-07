"""Unreal Editor Python (headless), 2026-12-06 user '아서 회전배기 데미지가 안 입는 거 같고'.
Cause (PIE w1206_whirl2: DamageCircleAt alone = 4 damage, CastWhirl = 1 hit and WhirlHit stays 0): in Evt_WhirlHit the chain
DamageCircleAt -> IsValid(TargetActor) had only 'Is Not Valid' wired to Branch(true) -> Set WhirlHit+1 -> next-hit timer.
'Is Valid' went to the per-hit lunge (LaunchCharacter), removed on 12-03 (continuous spin) without re-wiring, so with a player
present the spin stopped after the first hit (1 of WhirlHits 8). Fix: 'Is Valid' -> the same Branch (no lunge, as on 12-03)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WhirlChain]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WhirlChainBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0] if bb.title(n) else ''
bp = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(bp))
dc = [n for n in ev.list_all_nodes() if t(n) == 'DamageCircleAt'
      and any(t(q.get_owning_node()) == 'Get WhirlAttack' for q in bb.pin(n, 'Attack').list_connected_pins())]
need(len(dc) == 1, 'whirl DamageCircleAt ' + str(len(dc)))
iv = [q.get_owning_node() for q in bb.pin(dc[0], 'then', True).list_connected_pins()]
need(len(iv) == 1 and t(iv[0]) == 'Is Valid', 'IsValid after damage')
iv = iv[0]
need(not bb.pin(iv, 'Is Valid', True).list_connected_pins(), 'Is Valid already wired')
br = [q.get_owning_node() for q in bb.pin(iv, 'Is Not Valid', True).list_connected_pins()]
need(len(br) == 1 and t(br[0]) == 'Branch', 'Is Not Valid -> Branch')
nxt = [t(q.get_owning_node()) for q in bb.pin(br[0], 'then', True).list_connected_pins()]
need(nxt == ['Set WhirlHit'], 'Branch -> Set WhirlHit ' + str(nxt))
link(iv, 'Is Valid', br[0], 'execute')
bb.check_pending()
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors ' + str(bb.errors(bp)))
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
u.log_warning('[WhirlChain] DONE IsValid.IsValid -> Branch -> Set WhirlHit, backup ' + str(bk))
