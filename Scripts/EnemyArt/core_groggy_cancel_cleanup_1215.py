"""2026-12-15 user '지워도 문제 없는거면 지워': BP_Boss_DungeonCore GroggyCancelEvents still listed retired SplitOrb events
(Evt_OrbFire, removed 11-21) -> BP_BossBase BlockSkillsWhileBusy 'Is Timer Active by Function Name' warned every call.
Remove only names with no custom event / function in the core or its parents (a timer can never run on them, so nothing changes)."""
import os, sys, shutil, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, need
import unreal as u
bb.TAG[0] = '[CoreGCE]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreGroggyCancelBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
existing = set()
for rel in ('Ch3/BP_Boss_DungeonCore', 'Base/BP_BossBase', 'Base/BP_EnemyBase'):
    bp = bb.load(BPS + rel)
    for gr in B.list_graphs(bp):
        existing.add(gr.get_name())
        for n in G.get_graph_editor(gr).list_all_nodes():
            if n.get_class().get_name() in ('K2Node_CustomEvent', 'K2Node_Event'):
                existing.add(bb.title(n).split(' ')[0].replace('\n', ''))
                existing.add(bb.title(n).replace(' ', ''))
core_bp = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
cdo = u.get_default_object(B.generated_class(core_bp))
old = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
keep = [x for x in old if x in existing]
gone = [x for x in old if x not in existing]
need(gone and all('Orb' in g for g in gone), f'unexpected removals {gone} (existing check)')
cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in keep])
B.compile_blueprint(core_bp)
need(not bb.errors(core_bp), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(core_bp, False), 'save')
u.log_warning(f'[CoreGCE] DONE removed {gone} kept {keep} backup {bk}')
