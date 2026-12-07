"""2026-12-07 follow-up of wolf_ork_batch_1207.py: wolf Bite SpawnMeleeHitbox Lifetime 0 -> 0.2 (same as golem parry hitbox)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
bb.TAG[0] = '[WolfBiteLT]'
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
ed = bb.graph(wolf, 'OnAttackRelease')
n = [x for x in ed.list_all_nodes() if (bb.title(x) or '').startswith('SpawnMeleeHitbox')]
need(len(n) == 1, 'smh')
bb.lit(n[0], 'Lifetime', 0.2)
B.compile_blueprint(wolf); need(not bb.errors(wolf), 'err'); need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
u.log_warning('[WolfBiteLT] DONE Lifetime ' + str(bb.pin(n[0], 'Lifetime').get_pin_value()))
