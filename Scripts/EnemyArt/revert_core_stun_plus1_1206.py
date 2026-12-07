"""Unreal Editor Python (headless), 2026-12-06 user '코어 기절 시간은 그대로하자': undo item 2 of
core_zone_stun_arthur_spike_beam_1206.py. Wave-clear Set GroggyStunTime <- (WaveInterval + WavePrePause) again (the + 1.0 node removed).
ZoneWaveInterval 2.5 and the 5 reshaped zone patterns stay."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreStunRevert]'
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
hit = []
for n in ev.list_all_nodes():
    if t(n) != 'SetGroggyStunTime':
        continue
    src = [q.get_owning_node() for q in bb.pin(n, 'GroggyStunTime').list_connected_pins()]
    if len(src) != 1 or t(src[0]) != 'float+float' or str(bb.pin(src[0], 'B').get_pin_value()).startswith('0'):
        continue
    inner = [q.get_owning_node() for q in bb.pin(src[0], 'A').list_connected_pins()]
    if len(inner) == 1 and t(inner[0]) == 'float+float' and not bb.pin(src[0], 'B').list_connected_pins():
        hit.append((n, src[0], inner[0]))
need(len(hit) == 1, 'plus-one node ' + str(len(hit)))
sn, plus, sumn = hit[0]
need(str(bb.pin(plus, 'B').get_pin_value()).startswith('1'), 'B ' + str(bb.pin(plus, 'B').get_pin_value()))
ev.remove_nodes([plus])
link(sumn, 'ReturnValue', sn, 'GroggyStunTime')
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save core')
ins = [t(q.get_owning_node()) for p in ('A', 'B') for q in bb.pin(sumn, p).list_connected_pins()]
u.log_warning('[CoreStunRevert] DONE GroggyStunTime <- ' + str(ins))
