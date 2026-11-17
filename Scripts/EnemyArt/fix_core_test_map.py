"""Unreal Editor Python (editor closed): dungeon core summons waves only in real maps (2026-11-15, user
'코어 소환은 진짜 맵에서만 작동하게, 테스트 맵에서는 빼줘').

BP_Boss_DungeonCore only (in place, backup). New var TestMapNames (Name[], Core, Instance Editable) = Test_Level,
Test_Level2. BeginPlay: Parent -> Branch(TestMapNames contains GetCurrentLevelName) ->
  true  (test map): RandomArenaPoint (arena center for the patterns) only -> no waves, no wave invulnerability
                    (the core can be hit there, so damage / groggy can be tested)
  false (real map): the existing chain (invulnerable -> wave check timer -> first wave).
Re-run after setup_dungeon_core.py rebuilds the core.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, ARR, GPS, BPS, log, need, link, lit, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreTestMap]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreTestMapBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
ev = G.get_graph_editor(B.find_event_graph(core))
need('TestMapNames' not in [str(v) for v in B.list_member_variable_names(core)], 'already built')
bb.add_var(core, ev, 'TestMapNames', B.get_array_type(bb.T('name')), '', 'Core', editable=True)
B.compile_blueprint(core)
ev = G.get_graph_editor(B.find_event_graph(core))
par = [n for n in ev.list_all_nodes() if bb.title(n) == 'Parent: BeginPlay']
need(len(par) == 1, 'Parent: BeginPlay')
par = par[0]
nxt = list(bb.pin(par, 'then', True).list_connected_pins())
need(len(nxt) == 1, 'BeginPlay chain after Parent')
p = par.get_node_pos()
g = GB(ev, p.x + 100, p.y - 400)
lv = g.call(GPS + 'GetCurrentLevelName', bRemovePrefixString=True)   # impure: must be on the exec line
cn = g.pure('/Script/Engine.KismetStringLibrary.Conv_StringToName')
link(lv, 'ReturnValue', cn, 'InString')
has = g.pure(ARR + 'Array_Contains')
g.getv('TestMapNames', has, 'TargetArray')
link(cn, 'ReturnValue', has, 'ItemToFind')
br = g.branch()
bb.pin(par, 'then', True).break_pin_links()
link(par, 'then', lv, 'execute')
link(lv, 'then', br, 'execute')
link(has, 'ReturnValue', br, 'Condition')
link(br, 'else', nxt[0].get_owning_node(), str(nxt[0].get_pin_name()))
home = g.call(CORE + '.RandomArenaPoint')
link(br, 'then', home, 'execute')
bb.check_pending()
B.compile_blueprint(core)
cdo = u.get_default_object(B.generated_class(core))
cdo.set_editor_property('TestMapNames', [u.Name('Test_Level'), u.Name('Test_Level2')])
B.compile_blueprint(core)
need(not bb.errors(core), 'errors: ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
log('done')
