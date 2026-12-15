"""2026-12-15 read-only: the name array that BP_BossBase BlockSkillsWhileBusy / CancelBossEffects loop over, and its core value."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS
import unreal as u
W = lambda s: u.log_warning('[OFP] ' + s)
bp = bb.load(BPS + 'Base/BP_BossBase')
names = set()
for gr in B.list_graphs(bp):
    if gr.get_name() not in ('BlockSkillsWhileBusy', 'CancelBossEffects'):
        continue
    for n in G.get_graph_editor(gr).list_all_nodes():
        if 'ForEach' in bb.title(n).replace(' ', ''):
            for p in n.list_all_pins():
                if str(p.get_pin_name()) == 'Array':
                    for c in p.list_connected_pins():
                        t = bb.title(c.get_owning_node()); W(f'{gr.get_name()} loop array <- {t}')
                        names.add(t.replace('Get ', '').strip())
core = u.get_default_object(B.generated_class(bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')))
for vn in names:
    try: W(f'core {vn} = {list(core.get_editor_property(vn))}')
    except Exception as e: W(f'core {vn} err {e}')
W('DONE')
