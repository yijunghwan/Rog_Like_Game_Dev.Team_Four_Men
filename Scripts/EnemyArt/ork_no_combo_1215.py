"""2026-12-15 user '오크 전사 연속 배기 빼고 그냥 근접으로': BP_Ork OnAttackRelease StartCombo(3, 0.4) -> one SpawnMeleeHitbox(Attack),
same as BP_Melee_Base release (other melee enemies). Sound nodes kept. BP_Ork only."""
import os, sys, shutil, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, need
import unreal as u
bb.TAG[0] = '[OrkNC]'
W = lambda s: u.log_warning('[OrkNC] ' + s)
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/OrkNoComboBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Ork.uasset', bk)
# reference literals from Melee_Base's hitbox call
mb = bb.load(BPS + 'Base/BP_Melee_Base')
ref = [n for n in bb.graph(mb, 'OnAttackRelease').list_all_nodes() if 'SpawnMeleeHitbox' in bb.title(n).replace(' ', '')]
need(len(ref) == 1, 'melee base hitbox')
ref_vals = {str(p.get_pin_name()): str(p.get_pin_value()) for p in ref[0].list_all_pins() if ref[0].find_input_pin(str(p.get_pin_name())).is_valid()}
W(f'MeleeBase SpawnMeleeHitbox pins {ref_vals}')
bp = bb.load(BPS + 'Ch2/BP_Ork')
ed = bb.graph(bp, 'OnAttackRelease')
sc = [n for n in ed.list_all_nodes() if bb.title(n).replace(' ', '') == 'StartCombo']
need(len(sc) == 1, 'StartCombo')
sc = sc[0]
ins = list(bb.pin(sc, 'execute').list_connected_pins())
outs = list(bb.pin(sc, 'then', True).list_connected_pins())
att = list(bb.pin(sc, 'Attack').list_connected_pins())
need(ins and att, 'combo links')
gb = bb.GB(ed)
h = gb.call(bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase')) + '.SpawnMeleeHitbox')
pos = sc.get_node_pos() if hasattr(sc, 'get_node_pos') else None
for n in [str(p.get_pin_name()) for p in h.list_all_pins() if h.find_input_pin(str(p.get_pin_name())).is_valid()]:
    if n in ref_vals and ref_vals[n] not in ('',) and n not in ('execute', 'Attack', 'self'):
        bb.lit(h, n, ref_vals[n])
for s in ins: need(s.try_create_connection(bb.pin(h, 'execute')), 'exec in')
for t in outs: need(bb.pin(h, 'then', True).try_create_connection(t), 'exec out')
for s in att: need(s.try_create_connection(bb.pin(h, 'Attack')), 'attack')
ed.remove_nodes([sc])
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors ' + str(bb.errors(bp)))
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
left = [bb.title(n) for n in ed.list_all_nodes()]
W(f'DONE nodes {left} backup {bk}')
