"""2026-12-09 user '1번으로' (장판·도트 방어력 무시): BP_GroundZone damage request bIgnoreDefense False -> True.
DoT requests (PoisonGauge, Boss_Wolf bleed, EnemyProjectile, WaterBounceBall) were already True (probe dot_ignore_def_probe_1209.py).
Covers every zone spawned from BP_GroundZone (slime trails, purple poison zone, tornado child, OrkLord curse, SpawnGroundZone)."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, need
import unreal as u
bb.TAG[0] = '[ZoneIgnoreDef]'
P = Path(u.Paths.project_dir()).resolve()
rel = 'Base/BP_GroundZone'
bk = P / ('Saved/ZoneIgnoreDefBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
bp = bb.load(BPS + rel)
done = []
for gr in B.list_graphs(bp):
    for n in G.get_graph_editor(gr).list_all_nodes():
        if bb.title(n).replace(' ', '') != 'MakeARCombatDamageRequest':
            continue
        before = str(bb.pin(n, 'bIgnoreDefense').get_pin_value())
        bb.lit(n, 'bIgnoreDefense', True)
        done.append(f'{gr.get_name()} {before} -> {bb.pin(n, "bIgnoreDefense").get_pin_value()}')
need(len(done) == 1, 'found ' + str(done))
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors ' + str(bb.errors(bp)))
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
u.log_warning('[ZoneIgnoreDef] DONE ' + ' | '.join(done) + f' backup {bk}')
