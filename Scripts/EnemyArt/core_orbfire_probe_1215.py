"""2026-12-15 read-only: where BP_Boss_DungeonCore still asks IsTimerActive('Evt_OrbFire') (warning spam)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS
import unreal as u
W = lambda s: u.log_warning('[OFP] ' + s)
bp = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
for gr in B.list_graphs(bp):
    for n in G.get_graph_editor(gr).list_all_nodes():
        vals = {str(p.get_pin_name()): str(p.get_pin_value()) for p in n.list_all_pins()}
        if any('OrbFire' in v for v in vals.values()) or 'TimerActive' in bb.title(n).replace(' ', ''):
            W(f'{gr.get_name()} | {n.get_name()} | {bb.title(n)} | {vals}')
            for p in n.list_all_pins():
                for c in p.list_connected_pins():
                    o = c.get_owning_node()
                    W(f'   {p.get_pin_name()} <-> {o.get_name()} {bb.title(o)}.{c.get_pin_name()}')
                    if str(p.get_pin_name()) == 'ReturnValue':
                        for p2 in o.list_all_pins():
                            for c2 in p2.list_connected_pins():
                                W(f'      {o.get_name()}.{p2.get_pin_name()} <-> {bb.title(c2.get_owning_node())}.{c2.get_pin_name()}')
W('DONE')
