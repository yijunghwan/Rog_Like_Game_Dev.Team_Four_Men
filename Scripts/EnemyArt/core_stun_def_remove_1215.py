"""2026-12-15 user '던전 코어가 그로기에 방어력 수정하는게 있는데 그거 아예 빼줘':
remove the two stun defense modifiers (Physical/Magic Defense Flat -40, Duration GroggyStunTime) after Apply Crowd Control,
and link Apply Crowd Control.then -> CancelBossEffects directly. Wave invulnerability (OverallDamageReduction) untouched."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, need
import unreal as u
bb.TAG[0] = '[CoreStunDefRm]'
P = Path(u.Paths.project_dir()).resolve()
rel = 'Ch3/BP_Boss_DungeonCore'
bk = P / ('Saved/CoreStunDefRemoveBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
bp = bb.load(BPS + rel)
gr = [g for g in B.list_graphs(bp) if g.get_name() == 'EventGraph'][0]
ed = G.get_graph_editor(gr)
def owner(p):
    return p.get_owning_node()
kill, applies = [], []
for n in ed.list_all_nodes():
    if bb.title(n).replace(' ', '') != 'MakeARStatModifierSpec':
        continue
    st = str(bb.pin(n, 'StatType').get_pin_value())
    if st in ('PhysicalDefense', 'MagicDefense') and abs(float(str(bb.pin(n, 'Value').get_pin_value())) + 40) < 0.01:
        outp = bb.pin(n, 'ARStatModifierSpec', True)
        tgt = [owner(c) for c in outp.list_connected_pins()]
        need(len(tgt) == 1, 'spec target')
        kill += [n, tgt[0]]; applies.append(tgt[0])
need(len(applies) == 2, f'found {len(applies)}')
# chain: CC.then -> A1 -> A2 -> CancelBossEffects
names = {a.get_name() for a in applies}
first = [a for a in applies if owner(bb.pin(a, 'execute').list_connected_pins()[0]).get_name() not in names][0]
last = [a for a in applies if owner(bb.pin(a, 'then', True).list_connected_pins()[0]).get_name() not in names][0]
prev_pin = bb.pin(first, 'execute').list_connected_pins()[0]
next_pin = bb.pin(last, 'then', True).list_connected_pins()[0]
prev, nxt = owner(prev_pin), owner(next_pin)
need('CrowdControl' in bb.title(prev).replace(' ', '') and 'CancelBossEffects' in bb.title(nxt).replace(' ', ''), f'{bb.title(prev)} / {bb.title(nxt)}')
ed.remove_nodes(kill)
need(prev_pin.try_create_connection(next_pin), 'relink')
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors ' + str(bb.errors(bp)))
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
u.log_warning(f'[CoreStunDefRm] DONE removed {len(kill)} nodes, {bb.title(prev)}.{prev_pin.get_pin_name()} -> {bb.title(nxt)} backup {bk}')
