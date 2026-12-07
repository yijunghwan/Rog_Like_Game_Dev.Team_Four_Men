"""2026-12-06 user '던전코어 폭발은 전조 원을 좀 오래 유지하고 그에 맞게 폭발도 뒤로 미뤄'.
BP_Boss_DungeonCore ZoneWarn 1.8 -> 2.4 (BP_CoreBlast Delay = Max(ZoneWarn...) = warning circle time, blast at its end).
2.4 < ZoneWaveInterval 2.5 -> waves still do not overlap."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, need
import unreal as u
bb.TAG[0] = '[CoreZoneWarn]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreZoneWarnBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
t = lambda n: bb.title(n) or ''
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
info = []
for gr in B.list_graphs(core):
    for n in G.get_graph_editor(gr).list_all_nodes():
        if t(n) in ('Reuse', 'SpawnActor BP Core Blast'):
            for p in n.list_all_pins():
                if str(p.get_pin_name()) in ('NewDelay', 'Delay'):
                    for q in p.list_connected_pins():
                        mx = q.get_owning_node()
                        info.append(t(n) + ' <- Max(' + ', '.join(f'{x.get_pin_name()}={x.get_pin_value()}<-{[t(y.get_owning_node()) for y in x.list_connected_pins()]}'
                                                         for x in mx.list_all_pins() if mx.find_input_pin(str(x.get_pin_name())).is_valid()) + ')')
c = u.get_default_object(B.generated_class(core))
old = c.get_editor_property('ZoneWarn')
c.set_editor_property('ZoneWarn', 2.4)
B.compile_blueprint(core)
need(not bb.errors(core), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
u.log_warning(f'[CoreZoneWarn] DONE ZoneWarn {old} -> 2.4\n' + '\n'.join(info) + '\nbackup ' + str(bk))
