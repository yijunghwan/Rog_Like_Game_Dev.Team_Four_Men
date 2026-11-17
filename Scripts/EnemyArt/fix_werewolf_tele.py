"""Unreal Editor Python (editor closed): BP_Boss_Wolf GroundSlam uses BP_BossTelegraph circles timed to every hit.

  + ShowBossTele function (bpbuild.build_show_tele)
  OnAttackWindupStart GroundSlam branch: ShowCircleTelegraph -> ShowBossTele(circle, self, SlamRadius, Scaled windup)
  Evt_GroundSlam: hit -> (more hits) -> ShowBossTele(circle, self, SlamRadius, SlamInterval) -> SetTimer (next hit)
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, A, KML, KSL, BPS, log, need, link, pin, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfTele]'
P = Path(u.Paths.project_dir()).resolve()
WOLF = BPS + 'Ch1/BP_Boss_Wolf'
bk = P / ('Saved/WolfTeleBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / ('Content' + WOLF[len('/Game'):] + '.uasset'), bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
wolf = bb.load(WOLF)
WOLF_CLS = bb.cls_path(wolf)
need(not G.get_graph_editor_by_name(wolf, 'ShowBossTele'), 'already patched')
bb.build_show_tele(wolf, BASE)
B.compile_blueprint(wolf)


def self_loc(g):
    al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    return al


# windup: replace the GroundSlam ShowCircleTelegraph
ed = bb.graph(wolf, 'OnAttackWindupStart')
old = [n for n in ed.list_all_nodes() if bb.title(n) == 'ShowCircleTelegraph']
need(len(old) == 1, 'GroundSlam circle node')
old = old[0]
src = pin(old, 'execute').list_connected_pins()
need(len(src) == 1, 'circle exec source')
src_node, src_pin = src[0].get_owning_node(), str(src[0].get_pin_name())
pos = old.get_node_pos()
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallFunction'
                 and bb.title(n) in ('ShowCircleTelegraph',)])
g = GB(ed, pos.x, pos.y)
entry = bb.entry_of(ed)
bb.show_tele(g, src_node, src_pin, WOLF_CLS, 0, location=(self_loc(g), 'ReturnValue'), radius='SlamRadius',
             duration=(bb.windup_time(g, entry, 'Attack', BASE), 'Result'), color='red')
log('windup GroundSlam -> ShowBossTele')

# Evt_GroundSlam: telegraph before each following hit
ev = G.get_graph_editor(B.find_event_graph(wolf))
slam = [n for n in ev.list_all_nodes() if bb.title(n).startswith('Evt_GroundSlam')][0]
slam_path = slam.get_path_name()
timers = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallFunction'
          and n.find_input_pin('Delegate').is_valid()
          and any(x.get_owning_node().get_path_name() == slam_path for x in n.find_input_pin('Delegate').list_connected_pins())]
need(len(timers) == 1, 'GroundSlam timer node')
tm = timers[0]
br = pin(tm, 'execute').list_connected_pins()[0]
br_node, br_pin = br.get_owning_node(), str(br.get_pin_name())
pin(tm, 'execute').break_pin_links()
p = tm.get_node_pos()
g = GB(ev, p.x, p.y + 300)
t = bb.show_tele(g, br_node, br_pin, WOLF_CLS, 0, location=(self_loc(g), 'ReturnValue'), radius='SlamRadius',
                 duration='SlamInterval', color='red')
link(t, 'then', tm, 'execute')
log('Evt_GroundSlam -> ShowBossTele before each next hit')
bb.check_pending()
B.compile_blueprint(wolf)
errs = bb.errors(wolf)
need(not errs, 'errors ' + str(errs))
need(A.save_loaded_asset(wolf, False), 'save')
log('saved')
