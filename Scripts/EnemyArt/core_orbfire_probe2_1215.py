"""2026-12-15 read-only: IsTimerActive-by-name callers in BossBase/EnemyBase and 'OrbFire' in core CDO values."""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS
import unreal as u
from pathlib import Path
W = lambda s: u.log_warning('[OFP] ' + s)
for rel in ('Base/BP_BossBase', 'Base/BP_EnemyBase'):
    bp = bb.load(BPS + rel)
    for gr in B.list_graphs(bp):
        for n in G.get_graph_editor(gr).list_all_nodes():
            t = bb.title(n).replace(' ', '')
            if 'TimerActive' in t or 'TimerbyFunctionName' in t or 'ClearTimer' in t:
                vals = {str(p.get_pin_name()): str(p.get_pin_value()) for p in n.list_all_pins()}
                src = [f'{p.get_pin_name()}<-{bb.title(c.get_owning_node())}' for p in n.list_all_pins() for c in p.list_connected_pins()]
                W(f'{rel} | {gr.get_name()} | {bb.title(n)} | {vals} | {src[:6]}')
P = Path(u.Paths.project_dir()).resolve()
raw = (P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset').read_bytes()
W('core bytes OrbFire count ' + str(raw.count(b'OrbFire')) + ' ' + str(set(m.decode() for m in re.findall(rb'[A-Za-z_]*OrbFire[A-Za-z_]*', raw))))
cdo = u.get_default_object(B.generated_class(bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')))
for vn in ('SkillTimerNames', 'TimerNames', 'SkillEvents', 'SkillIds', 'CancelEvents', 'BossTimers', 'LoopEvents'):
    try: W(f'{vn} = {cdo.get_editor_property(vn)}')
    except Exception: pass
W('DONE')
