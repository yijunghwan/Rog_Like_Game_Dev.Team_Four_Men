"""Unreal Editor Python (editor closed), 2026-12-04 user '아서 +랑 x 패턴은 +가 나온거면 계속 플러스로 하고 x가 나온거면 x만 나오게':
the + / X choice (bSpikeX = RandomBool) moves from Evt_SpikeMark (every round) to Evt_SpikeStart (once per SwordSpike attack).
Evt_SpikeStart -> Set bSpikeX(RandomBool) -> Evt_SpikeMark ... ; Evt_SpikeMark -> (old next node) directly."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SpikeShape]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SpikeShapeBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '')
ce = lambda name: [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == name]
st, mk = ce('Evt_SpikeStart'), ce('Evt_SpikeMark')
need(len(st) == 1 and len(mk) == 1, 'spike events')
st, mk = st[0], mk[0]
sv = [q.get_owning_node() for q in bb.pin(mk, 'then', True).list_connected_pins()]
need(len(sv) == 1 and t(sv[0]) == 'SetbSpikeX', 'Evt_SpikeMark -> Set bSpikeX')
sv = sv[0]
after_sv = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sv, 'then', True).list_connected_pins()]
after_st = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(st, 'then', True).list_connected_pins()]
need(after_sv and after_st, 'links')
bb.pin(mk, 'then', True).break_pin_links()
bb.pin(sv, 'then', True).break_pin_links()
bb.pin(st, 'then', True).break_pin_links()
for o, p in after_sv:
    link(mk, 'then', o, p)
link(st, 'then', sv, 'execute')
for o, p in after_st:
    link(sv, 'then', o, p)
B.compile_blueprint(art)
need(not bb.errors(art), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[SpikeShape] ok: Evt_SpikeStart -> bSpikeX once -> {[t(o) for o, _ in after_st]}; Evt_SpikeMark -> {[t(o) for o, _ in after_sv]} | backup {bk}')
