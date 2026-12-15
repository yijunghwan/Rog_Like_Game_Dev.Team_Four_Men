"""2026-12-15 read-only: BP_CoreBlast setup and graphs (pool size check)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS
import unreal as u
bp = bb.load(BPS + 'Ch3/BP_CoreBlast')
gc = B.generated_class(bp); cdo = u.get_default_object(gc)
W = lambda s: u.log_warning('[CBP] ' + s)
PC = u.SystemLibrary.get_super_class(gc) if hasattr(u.SystemLibrary,'get_super_class') else None
W('parent ' + str(PC.get_path_name() if PC else gc.get_super_struct().get_path_name() if hasattr(gc,'get_super_struct') else '?'))
for k in ('auto_possess_ai', 'ai_controller_class', 'auto_possess_player'):
    try: W(f'{k} = {cdo.get_editor_property(k)}')
    except Exception as e: W(f'{k} err {e}')
pt = cdo.get_editor_property('primary_actor_tick')
W(f"tick start={pt.get_editor_property('start_with_tick_enabled')} interval={pt.get_editor_property('tick_interval')}")
for c in cdo.get_components_by_class(u.ActorComponent):
    try:
        ct = c.get_editor_property('primary_component_tick')
        W(f"comp {c.get_name()} {c.get_class().get_name()} tick={ct.get_editor_property('start_with_tick_enabled')} canTick={ct.get_editor_property('can_ever_tick')}")
    except Exception as e:
        W(f"comp {c.get_name()} {c.get_class().get_name()} ?")
def links(n):
    out = []
    for p in n.list_all_pins():
        for c in p.list_connected_pins():
            if not bb.input_pins(n) or str(p.get_pin_name()) in bb.output_pins(n):
                out.append(f'{p.get_pin_name()}->{bb.title(c.get_owning_node())}')
    return out
for gr in B.list_graphs(bp):
    for n in G.get_graph_editor(gr).list_all_nodes():
        W(f'{gr.get_name()} | {n.get_name()} | {bb.title(n)} | {links(n)[:6]}')
# parent BP chain
W('DONE')
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
for gr in B.list_graphs(core):
    for n in G.get_graph_editor(gr).list_all_nodes():
        t = bb.title(n)
        if 'CoreBlast' in t or 'Pool' in t or 'Reuse' in t or 'Blast' in t:
            W(f'CORE {gr.get_name()} | {n.get_name()} | {t} | {links(n)[:6]}')
