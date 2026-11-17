"""Unreal Editor Python (editor closed): phase 2 skill lock is shorter on every boss (2026-11-15, user
'모든 보스 2페이즈에 스킬 사용 시 다른 스킬 사용 불가 시간 조금씩 줄이는 거로').
BP_BossBase in place (backup): OnAttackCleanup LockUntil = Now + SkillLocks[i] * SelectFloat(Phase2LockScale, 1, bPhase2).
New var Phase2LockScale 0.7 (Boss, Instance Editable). Same change is in setup_boss_skill_gate.py.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, log, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[P2Lock]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/Phase2LockBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.uasset', bk)
boss = bb.load(BPS + 'Base/BP_BossBase')
ev = G.get_graph_editor(B.find_event_graph(boss))
need('Phase2LockScale' not in [str(v) for v in B.list_member_variable_names(boss)], 'already built')
bb.add_var(boss, ev, 'Phase2LockScale', bb.T('real'), 0.7, 'Boss', editable=True)
B.compile_blueprint(boss)
ed = bb.graph(boss, 'OnAttackCleanup')
sl = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_VariableSet' and 'LockUntil' in bb.title(n)]
need(len(sl) == 1, 'Set LockUntil')
ad = bb.pin(sl[0], 'LockUntil').list_connected_pins()[0].get_owning_node()
bpin = bb.pin(ad, 'B')
src = bpin.list_connected_pins()
need(len(src) == 1, 'Add B source')
src_node, src_name = src[0].get_owning_node(), str(src[0].get_pin_name())
p = ad.get_node_pos()
g = GB(ed, p.x, p.y + 250)
sc = g.pure(KML + 'SelectFloat', B=1.0)
g.getv('Phase2LockScale', sc, 'A')
g.getv('bPhase2', sc, 'bPickA')
ml = g.pure(KML + 'Multiply_DoubleDouble')
bpin.break_pin_links()
link(src_node, src_name, ml, 'A')
link(sc, 'ReturnValue', ml, 'B')
link(ml, 'ReturnValue', ad, 'B')
bb.check_pending()
B.compile_blueprint(boss)
need(not bb.errors(boss), 'errors: ' + str(bb.errors(boss)))
need(u.EditorAssetLibrary.save_loaded_asset(boss, False), 'save')
log('done')
