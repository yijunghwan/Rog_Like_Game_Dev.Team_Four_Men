"""Unreal Editor Python (editor closed), 2026-12-04 fix for ork_water_chain_1204.py: ChainFire cleared ChainLord before calling
ChainLord.WaterChainNext (PIE: Accessed None ChainLord, chain stopped after the first ball). New order: IsValid -> WaterChainNext -> clear."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


ball = bb.load(BPS + 'Ch2/BP_WaterBounceBall')
ed = bb.graph(ball, 'ChainFire')
ns = ed.list_all_nodes()
iv = [n for n in ns if t(n) == 'IsValid' or 'IsValid' in t(n)][0]
cl = [n for n in ns if n.get_class().get_name() == 'K2Node_VariableSet'][0]
nx = [n for n in ns if t(n) == 'WaterChainNext'][0]
for n, p in ((iv, 'Is Valid'), (cl, 'then')):
    bb.pin(n, p, True).break_pin_links()
link(iv, 'Is Valid', nx, 'execute')
link(nx, 'then', cl, 'execute')
B.compile_blueprint(ball)
need(not bb.errors(ball), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(ball, False), 'save')
u.log_warning('[WaterChainFix] ChainFire: call then clear')
