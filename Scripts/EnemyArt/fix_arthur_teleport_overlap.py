"""Unreal Editor Python (editor closed): Arthur teleport FX no longer overlaps the body (2026-11-24, user '순간이동 할 때 순간이동 이펙트랑
몸이랑 겹쳐서 이상한데'). CastSlash: after the teleport the TeleportArrive body FX now sits behind the body (Depth -2) and the body
sprite is hidden for TeleportHideTime (0.25 s, Excel) while the arrive light forms: Evt_TeleportHide (hide + timer) ->
Evt_TeleportShow (show). The depart FX stays where Arthur left (separate actor). Not in the groggy cancel list on purpose (the body
must always come back)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[TeleportOverlap]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/TeleportOverlapBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
ev = G.get_graph_editor(B.find_event_graph(art))
need('TeleportHideTime' not in [str(v) for v in B.list_member_variable_names(art)], 'already built')
bb.add_var(art, ev, 'TeleportHideTime', bb.T('real'), 0.25, 'Arthur', editable=True)
ev.add_custom_event_node('Evt_TeleportHide')
ev.add_custom_event_node('Evt_TeleportShow')
B.compile_blueprint(art)


def evx(name):
    m = [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes()
         if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name]
    need(len(m) == 1, name)
    return m[0]


evg = G.get_graph_editor(B.find_event_graph(art))
g = GB(evg, 0, 50000)
eh = evx('Evt_TeleportHide')
g._place(eh, True)
v1 = g.call('/Script/Engine.SceneComponent.SetVisibility', bNewVisibility=False, bPropagateToChildren=False)
chain(eh, v1)
g.getv('Sprite', v1, 'self')
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(v1, tm)
link(evx('Evt_TeleportShow'), 'OutputDelegate', tm, 'Delegate')
g.getv('TeleportHideTime', tm, 'Time')
g = GB(evg, 0, 50600)
es = evx('Evt_TeleportShow')
g._place(es, True)
v2 = g.call('/Script/Engine.SceneComponent.SetVisibility', bNewVisibility=True, bPropagateToChildren=False)
chain(es, v2)
g.getv('Sprite', v2, 'self')

ed = bb.graph(art, 'CastSlash')
arr = [n for n in ed.list_all_nodes() if 'SpawnBodyFX' in bb.title(n).replace(' ', '')
       and 'TeleportArrive' in str(n.find_input_pin('StartFB').get_pin_value())]
need(len(arr) == 1, 'arrive FX node: ' + str(len(arr)))
a = arr[0]
lit(a, 'Depth', -2.0)
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(a, 'then', True).list_connected_pins()]
bb.pin(a, 'then', True).break_pin_links()
p = a.get_node_pos()
g = GB(ed, p.x + 100, p.y + 350)
c = g.call(ART + '.Evt_TeleportHide')
chain(a, c)
for n, pn in nxt:
    link(c, 'then', n, pn)
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f'[TeleportOverlap] done backup {bk}')
