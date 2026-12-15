"""2026-12-15 read-only: Dungeon Core stat modifier specs and their wiring."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS
import unreal as u
bp = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
def links(n):
    out = []
    for p in n.list_all_pins():
        for c in p.list_connected_pins():
            out.append(f'{p.get_pin_name()}<->{bb.title(c.get_owning_node())}.{c.get_pin_name()}')
    return out
for gr in B.list_graphs(bp):
    for n in G.get_graph_editor(gr).list_all_nodes():
        t = bb.title(n); tt = t.replace(' ', '')
        if 'StatModifier' in tt or 'Modifier' in tt:
            vals = {str(p.get_pin_name()): str(p.get_pin_value()) for p in n.list_all_pins() if str(p.get_pin_name()) in ('StatType', 'Value', 'Operation', 'Duration', 'Op', 'ModifierType')}
            u.log_warning(f'[CSP] {gr.get_name()} | {n.get_name()} | {t} | {vals} | {links(n)}')
u.log_warning('[CSP] DONE')
