"""Unreal Editor Python (headless), 2026-12-06 user '공격 중 그림도 현재 단계로 맞춰줘'.
BP_Boss_DungeonCore never set AnimAttackR/L -> CDO FB_DungeonCore_Idle (stage 0, no cracks) showed while an attack was active
(base UpdateAnim plays AnimAttack when the attack action is active). Evt_CoreAwakenEnd (wave-clear stun end, core_stun_glow_1206.py)
already sets AnimHitR/L = CoreHoldFBs[stage]; it now also sets AnimAttackR/L to the same current-stage hold.
Before the first wave clear (stage 0) the attack picture stays FB_DungeonCore_Idle, same as the idle."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreAtkAnim]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreAtkAnimBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''

core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
need(not any(t(n) == 'SetAnimAttackR' for n in ev.list_all_nodes()), 'already has Set AnimAttackR')
ae = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_CoreAwakenEnd']
need(len(ae) == 1, 'Evt_CoreAwakenEnd')
r1 = bb.pin(ae[0], 'then', True).list_connected_pins()[0].get_owning_node()
need(t(r1) == 'SetAnimHitR', 'first ' + t(r1))
r2 = bb.pin(r1, 'then', True).list_connected_pins()[0].get_owning_node()
need(t(r2) == 'SetAnimHitL' and not bb.pin(r2, 'then', True).list_connected_pins(), 'second ' + t(r2))
src = bb.pin(r1, 'AnimHitR').list_connected_pins()[0]
hold_get, hold_pin = src.get_owning_node(), str(src.get_pin_name())
need(t(bb.pin(hold_get, 'TargetArray').list_connected_pins()[0].get_owning_node()) == 'GetCoreHoldFBs', 'hold array')
p = r2.get_node_pos()
g = GB(ev, p.x + 320, p.y)
a1 = g.set('AnimAttackR')
chain(r2, a1)
link(hold_get, hold_pin, a1, 'AnimAttackR')
a2 = g.set('AnimAttackL')
chain(a1, a2)
link(hold_get, hold_pin, a2, 'AnimAttackL')
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save core')
u.log_warning('[CoreAtkAnim] DONE Evt_CoreAwakenEnd -> AnimAttackR/L = CoreHoldFBs[stage], backup ' + str(bk))
