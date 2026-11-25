"""Unreal Editor Python (editor closed): Arthur passive lifesteal -> evasion 10 % (2026-11-19, user '아서 피흡 빼고 10% 회피로').

BP_Boss_Arthur (P2 inherits):
  removes what setup_arthur_lifesteal.py added: Get ARCombatSubsystem + Assign On Damage Received (BeginPlay chain is
  reconnected Parent BeginPlay -> the old next node), OnDamageReceived_Event and every node only it used, var LifestealRatio.
  StatsComponent BaseStats Evasion = 10 (common stat, % chance 0~100 that a hit is evaded; Excel 기본스탯 '회피(%)').
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurEvasion]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ArthurEvasionBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for f in ('BP_Boss_Arthur', 'BP_Boss_ArthurP2'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/Final/{f}.uasset', bk)

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
nodes = ev.list_all_nodes()
asg = [n for n in nodes if n.get_class().get_name() in ('K2Node_AssignDelegate', 'K2Node_AddDelegate') and 'DamageReceived' in bb.title(n).replace(' ', '')]
cev = [n for n in nodes if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith('OnDamageReceived_Event')]
need(len(asg) == 1 and len(cev) == 1, f'lifesteal nodes assign={len(asg)} event={len(cev)}')
asg, cev = asg[0], cev[0]
prevs = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(asg, 'execute').list_connected_pins()]
nexts = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(asg, 'then', True).list_connected_pins()]
need(len(prevs) == 1 and 'BeginPlay' in bb.title(prevs[0][0]).replace(' ', '') and nexts, 'BeginPlay chain around the bind')
sub = [p.get_owning_node() for p in bb.pin(asg, 'self').list_connected_pins()]
# nodes of the handler: everything linked to the event, not crossing back into the bind
handler, todo = set(), [cev]
by_path = {}
while todo:
    n = todo.pop()
    key = n.get_path_name()
    if key in handler or n.get_path_name() == asg.get_path_name():
        continue
    handler.add(key)
    by_path[key] = n
    for p in n.list_all_pins():
        for q in p.list_connected_pins():
            todo.append(q.get_owning_node())
need(not any('BeginPlay' in bb.title(n).replace(' ', '') for n in by_path.values()), 'handler reaches BeginPlay')
for p in bb.pin(asg, 'then', True), bb.pin(asg, 'execute'):
    p.break_pin_links()
ev.remove_nodes([asg] + sub + list(by_path.values()))
for tn, tp in nexts:
    link(prevs[0][0], prevs[0][1], tn, tp)
# comment box left by the lifesteal script (if any)
ev.remove_nodes([n for n in ev.list_all_nodes() if n.get_class().get_name() == 'EdGraphNode_Comment' and '흡혈' in str(n.get_editor_property('NodeComment'))])
B.compile_blueprint(art)
try:
    G.get_graph_editor(B.find_event_graph(art)).remove_member_variable('LifestealRatio')
except Exception as ex:
    bb.log('remove var: ' + str(ex))
B.compile_blueprint(art)
need('LifestealRatio' not in [str(v) for v in B.list_member_variable_names(art)], 'LifestealRatio still there')
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))

cdo = u.get_default_object(B.generated_class(art))
sc = cdo.get_editor_property('stats_component')
base = dict(sc.get_editor_property('BaseStats'))
base[u.ARStatType.EVASION] = 10.0
sc.set_editor_property('BaseStats', base)
need(A.save_loaded_asset(art, False), 'save Arthur')
p2 = bb.load(BPS + 'Final/BP_Boss_ArthurP2')
B.compile_blueprint(p2)
need(not bb.errors(p2), 'P2 errors ' + str(bb.errors(p2)))
need(A.save_loaded_asset(p2, False), 'save P2')
ev2 = [dict(u.get_default_object(B.generated_class(b)).get_editor_property('stats_component').get_editor_property('BaseStats')).get(u.ARStatType.EVASION)
       for b in (art, p2)]
left = [bb.title(n) for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes() if 'DamageReceived' in bb.title(n).replace(' ', '')]
u.log_warning(f'[ArthurEvasion] done removed={len(by_path) + 1 + len(sub)} nodes, evasion P1/P2={ev2}, leftover={left} backup {bk}')
