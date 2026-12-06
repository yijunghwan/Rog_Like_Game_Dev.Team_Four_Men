"""Unreal Editor Python (editor closed), 2026-12-03 fix for import_wire_boss_bgm.py.
Bug: the chain-end walk used bb.has_pin (input pins only) so it stopped at Event BeginPlay, and linking BeginPlay.then -> the BGM
timer replaced the BeginPlay -> Parent: BeginPlay link (bosses lost BP_EnemyBase BeginPlay: ActionComp / MoveComp None, no health bind).
Fix: Event BeginPlay.then -> Parent: BeginPlay (restored); the BGM timer moves to the real end of the chain.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BossBGMFix]'
A = u.EditorAssetLibrary
base = bb.load(BPS + 'Base/BP_BossBase')
ev = G.get_graph_editor(B.find_event_graph(base))


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


bp = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and t(n) == 'EventBeginPlay'][0]
par = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction' and 'BeginPlay' in t(n)]
need(len(par) == 1, 'parent beginplay')
par = par[0]
tms = [q.get_owning_node() for q in bb.pin(bp, 'then', True).list_connected_pins()]
need(len(tms) == 1 and t(tms[0]) == 'SetTimerbyEvent', 'timer on beginplay ' + str([t(x) for x in tms]))
tm = tms[0]
bb.pin(bp, 'then', True).break_pin_links()
link(bp, 'then', par, 'execute')


def outs(n):
    p = n.find_output_pin('then')
    return [q.get_owning_node() for q in p.list_connected_pins()] if p.is_valid() else []


x = par
seen = set()
while True:
    nx = [q for q in outs(x) if q != tm]
    if not nx or x.get_name() in seen:
        break
    seen.add(x.get_name())
    x = nx[0]
need(not outs(x), 'chain end has links: ' + t(x))
link(x, 'then', tm, 'execute')
bb.check_pending()
B.compile_blueprint(base)
need(not bb.errors(base), 'errors ' + str(bb.errors(base)))
need(A.save_loaded_asset(base, False), 'save')
u.log_warning(f'[BossBGMFix] BeginPlay -> Parent restored, BGM timer after {t(x)}')
