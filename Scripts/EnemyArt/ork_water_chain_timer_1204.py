"""Unreal Editor Python (editor closed), 2026-12-04 replaces the ball-driven chain of ork_water_chain_1204.py (BP_WaterBounceBall restored from
its backup by file copy first). PIE water2: a ball that hit the player before its first turn fired the next one at once (0.08 s apart).
Now the lord times it: FireWaterFan -> (WaterChainLeft > 0) -> timer WaterTurnDistance / WaterBallSpeed (= the moment the ball changes
direction, same formula as the ball's own turn timer) -> K2_SetTimer(self, 'WaterChainNext') (re-aim at the player, fire, -1)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WaterTimer]'


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


lord = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
LORD = bb.cls_path(lord)
ed = bb.graph(lord, 'FireWaterFan')
sc = [n for n in ed.list_all_nodes() if 'SetChainLord' in t(n)]
need(len(sc) == 1, 'SetChainLord node')
sc = sc[0]
prev = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sc, 'execute').list_connected_pins()]
after = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sc, 'then', True).list_connected_pins()]
ed.remove_nodes([sc])
for o, op in prev:
    for a, ap in after:
        link(o, op, a, ap)
reg = after[0][0]                          # register effect = end of the spawn chain
B.compile_blueprint(lord)
ed = bb.graph(lord, 'FireWaterFan')
reg = [n for n in ed.list_all_nodes() if n.get_name() == reg.get_name()][0]
need(not bb.pin(reg, 'then', True).list_connected_pins(), 'register is chain end')
g = GB(ed, reg.get_node_pos().x + 300, reg.get_node_pos().y)
gt = g.pure(KML + 'Greater_IntInt', B=0)
g.getv('WaterChainLeft', gt, 'A')
br = g.branch()
link(reg, 'then', br, 'execute')
link(gt, 'ReturnValue', br, 'Condition')
tm = g.call(KSL + 'K2_SetTimer', FunctionName='WaterChainNext', bLooping=False)
link(br, 'then', tm, 'execute')
link(g.self_(), 'self', tm, 'Object')
dv = g.pure(KML + 'Divide_DoubleDouble')
g.getv('WaterTurnDistance', dv, 'A')
g.getv('WaterBallSpeed', dv, 'B')
link(dv, 'ReturnValue', tm, 'Time')
bb.check_pending()
B.compile_blueprint(lord)
errs = bb.errors(lord)
need(not errs, 'errors ' + str(errs))
need(u.EditorAssetLibrary.save_loaded_asset(lord, False), 'save')
u.log_warning('[WaterTimer] chain timed by the lord (turn distance / speed)')
