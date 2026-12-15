"""2026-12-15 read-only: BP_Ork attack graph (OnAttackRelease StartCombo) and the parent BP_Melee_Base release."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS
import unreal as u
W = lambda s: u.log_warning('[ORK] ' + s)
for rel in ('Ch2/BP_Ork', 'Base/BP_Melee_Base'):
    bp = bb.load(BPS + rel)
    cdo = u.get_default_object(B.generated_class(bp))
    try:
        for i, a in enumerate(cdo.get_editor_property('Attacks')):
            W(f'{rel} attack[{i}] {a}')
    except Exception as e: W(f'{rel} attacks err {e}')
    for gr in B.list_graphs(bp):
        nodes = G.get_graph_editor(gr).list_all_nodes()
        W(f'{rel} graph {gr.get_name()} nodes={len(nodes)}')
        for n in nodes:
            t = bb.title(n).replace('\n', ' ')
            if any(k in t for k in ('Release', 'Combo', 'Parent', 'Attack')):
                vals = {str(p.get_pin_name()): str(p.get_pin_value()) for p in n.list_all_pins() if str(p.get_pin_value()) not in ('', 'None')}
                links = [f'{p.get_pin_name()}->{bb.title(c.get_owning_node())[:30]}' for p in n.list_all_pins() for c in p.list_connected_pins()]
                W(f'   {n.get_name()} | {t[:60]} | {vals} | {links[:6]}')
W('DONE')
