"""2026-12-09 read-only probe: damage requests in ground zone / DoT enemy BPs and what they feed."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS
import unreal as u
bb.TAG[0] = '[DotProbe]'
for rel in ['Base/BP_GroundZone', 'Base/BP_PoisonGauge', 'Ch1/BP_Boss_Wolf', 'Base/BP_EnemyProjectile', 'Ch2/BP_WaterBounceBall', 'Base/BP_Tornado']:
    bp = bb.load(BPS + rel)
    for gr in B.list_graphs(bp):
        for n in G.get_graph_editor(gr).list_all_nodes():
            t = bb.title(n)
            tt = t.replace(' ', '')
            if 'DamageRequest' in tt or 'DamageOverTime' in tt:
                ign = ''
                for p in n.list_all_pins():
                    pn = str(p.get_pin_name())
                    if 'IgnoreDefense' in pn:
                        ign += f' {pn}={p.get_pin_value()}'
                outs = []
                for p in n.list_all_pins():
                    if n.find_input_pin(str(p.get_pin_name())).is_valid():
                        continue
                    for c in p.list_connected_pins():
                        try:
                            outs.append(str(p.get_pin_name()) + '->' + bb.title(c.get_owning_node()) + '.' + str(c.get_pin_name()))
                        except Exception as e:
                            outs.append('?' + str(e)[:60])
                u.log_warning(f'[DotProbe] {rel} | {gr.get_name()} | {t} |{ign} | {outs}')
u.log_warning('[DotProbe] DONE')
