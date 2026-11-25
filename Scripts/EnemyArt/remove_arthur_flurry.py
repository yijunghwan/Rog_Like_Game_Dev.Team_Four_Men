"""Unreal Editor Python (editor closed): remove Arthur Flurry leftovers (2026-11-24, user '난무 아예 없애고').
The attack / gate / dispatch / CastFlurry were removed by rework_arthur_orb_beam.py + clean_boss_graphs.py; custom events are never
auto-deleted there, so here: every node connected to Evt_FlurryBurst / Evt_FlurryLunge / Evt_FlurryHit (flood over all pins, must not
reach BeginPlay or another live event), the OnPhase2Start SkillAnimFlurry swaps (bypassed), Flurry names in GroggyCancelEvents,
then every Flurry* variable.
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

bb.TAG[0] = '[NoFlurry]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/NoFlurryBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
EVTS = ('Evt_FlurryBurst', 'Evt_FlurryLunge', 'Evt_FlurryHit')


def flood(starts):
    seen, todo = {}, list(starts)
    while todo:
        n = todo.pop()
        k = n.get_path_name()
        if k in seen:
            continue
        t = bb.title(n).splitlines()[0].strip()
        if n.get_class().get_name() in ('K2Node_Event', 'K2Node_CustomEvent') and not t.startswith('Evt_Flurry'):
            need(False, 'flood reached live event ' + t)
        seen[k] = n
        for p in n.list_all_pins():
            for q in p.list_connected_pins():
                todo.append(q.get_owning_node())
    return list(seen.values())


starts = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() in EVTS]
need(starts, 'flurry events')
nodes = flood(starts)
ev.remove_nodes(nodes)
# OnPhase2Start: bypass the Flurry anim swaps
ed = bb.graph(art, 'OnPhase2Start')
for s in [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_VariableSet' and 'Flurry' in bb.title(n)]:
    ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(s, 'execute').list_connected_pins()]
    outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(s, 'then', True).list_connected_pins()]
    for a, ap in ins:
        for b, bp_ in outs:
            link(a, ap, b, bp_)
    gets = [q.get_owning_node() for p in s.list_all_pins()
            for q in p.list_connected_pins() if q.get_owning_node().get_class().get_name() == 'K2Node_VariableGet']
    ed.remove_nodes([s] + gets)
B.compile_blueprint(art)
left = [n for gr in B.list_graphs(art) for n in (G.get_graph_editor(gr).list_all_nodes() if G.get_graph_editor(gr) else [])
        if 'Flurry' in bb.title(n)]
need(not left, 'Flurry nodes left: ' + str([bb.title(n) for n in left][:8]))
for v in [str(v) for v in B.list_member_variable_names(art) if 'Flurry' in str(v)]:
    ev.remove_member_variable(u.Name(v))
cdo = u.get_default_object(B.generated_class(art))
cdo.set_editor_property('GroggyCancelEvents', [x for x in cdo.get_editor_property('GroggyCancelEvents') if 'Flurry' not in str(x)])
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(not [v for v in B.list_member_variable_names(art) if 'Flurry' in str(v)], 'vars left')
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f'[NoFlurry] done nodes removed {len(nodes)} backup {bk}')
