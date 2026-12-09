"""2026-12-09 user '던전 코어 기절일 때 방어력 60으로되게': wave-clear stun defense modifiers (Physical / Magic, Flat) -60 -> -40,
so base 100 becomes 60 while stunned (was 40). Duration and everything else unchanged."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, need
import unreal as u
bb.TAG[0] = '[CoreStunDef]'
P = Path(u.Paths.project_dir()).resolve()
rel = 'Ch3/BP_Boss_DungeonCore'
bk = P / ('Saved/CoreStunDefBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
core = bb.load(BPS + rel)
done = []
for gr in B.list_graphs(core):
    for n in G.get_graph_editor(gr).list_all_nodes():
        tt = (bb.title(n) or '').replace(' ', '')
        if not tt.startswith('MakeARStatModifierSpec'):
            continue
        st = str(bb.pin(n, 'StatType').get_pin_value()); val = str(bb.pin(n, 'Value').get_pin_value())
        if 'Defense' in st and abs(float(val) + 60) < 0.01:
            bb.lit(n, 'Value', -40.0)
            done.append(f'{gr.get_name()} {st} {val} -> -40')
need(len(done) == 2, 'found ' + str(done))
B.compile_blueprint(core)
need(not bb.errors(core), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
u.log_warning('[CoreStunDef] DONE ' + ' | '.join(done) + f' backup {bk}')
