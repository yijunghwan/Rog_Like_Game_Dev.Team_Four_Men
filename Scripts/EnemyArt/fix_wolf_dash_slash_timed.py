"""Unreal Editor Python (editor closed): wolf boss dash slashes one at a time during the dash (2026-11-16, user '늑대가 돌진할 때
참격 날리는 거는 하나씩 돌진 중에 날리라고').

BP_Boss_Wolf only, in place (backup). Replaces the fan ForLoop that fix_wolf_swap_slam_leap.py put at the end of StartDash.
  StartDash: ... SetCollisionResponse -> DashSlashLeft = DashSlashCount -> timer DashSlashInterval -> Evt_DashSlash
  Evt_DashSlash: Branch(bDashing AND DashSlashLeft > 0) -> FireSlash(DashAttack, 0 = dash direction) -> DashSlashLeft - 1
                 -> Branch(DashSlashLeft > 0) -> timer DashSlashInterval -> Evt_DashSlash
  DashSlashInterval 0.15. Groggy cancel list += Evt_DashSlash.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfDashSlash]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfDashSlashBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
WOLF = bb.cls_path(wolf)
need('DashSlashLeft' not in [str(v) for v in B.list_member_variable_names(wolf)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(wolf))
bb.add_var(wolf, ev, 'DashSlashLeft', bb.T('int'), 0, 'Wolf', editable=False)
bb.add_var(wolf, ev, 'DashSlashInterval', bb.T('real'), 0.15, 'Wolf', editable=True)
ev.add_custom_event_node('Evt_DashSlash')
B.compile_blueprint(wolf)


def is_exec(n):
    return 'execute' in bb.input_pins(n) or 'then' in bb.output_pins(n)


def timer(g, prev, prev_pin):
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(prev, prev_pin, tm, 'execute')
    cd = g.node(g.find_action('createevent'), False)
    B.set_create_delegate_function(cd, 'Evt_DashSlash')
    link(cd, 'OutputDelegate', tm, 'Delegate')
    g.getv('DashSlashInterval', tm, 'Time')
    return tm


# ---------------------------------------------------------------- StartDash: remove the fan loop, start the timer
sd = bb.graph(wolf, 'StartDash')
tail = [n for n in sd.list_all_nodes() if 'SetCollisionResponseToChannel' in bb.title(n).replace(' ', '')]
need(len(tail) == 1, 'StartDash tail')
tail = tail[0]
loop = [q.get_owning_node() for q in bb.pin(tail, 'then', True).list_connected_pins()]
need(len(loop) == 1 and 'Loop' in bb.title(loop[0]), 'fan loop after the tail')
rem, stack = set(), [loop[0]]
while stack:   # loop + everything after it + their pure inputs
    n = stack.pop()
    if n.get_name() in rem:
        continue
    rem.add(n.get_name())
    for pn in bb.output_pins(n):
        for q in bb.pin(n, pn, True).list_connected_pins():
            if is_exec(q.get_owning_node()):
                stack.append(q.get_owning_node())
    for pn in bb.input_pins(n):
        for q in bb.pin(n, pn).list_connected_pins():
            c = q.get_owning_node()
            if not is_exec(c) and c.get_name() != tail.get_name() and 'Entry' not in c.get_class().get_name():
                stack.append(c)
byname = {n.get_name(): n for n in sd.list_all_nodes()}
sd.remove_nodes([byname[k] for k in rem if k in byname])
p = tail.get_node_pos()
g = GB(sd, p.x + 360, p.y)
sl = g.set('DashSlashLeft')
link(tail, 'then', sl, 'execute')
g.getv('DashSlashCount', sl, 'DashSlashLeft')
timer(g, sl, 'then')

# ---------------------------------------------------------------- Evt_DashSlash
ev = G.get_graph_editor(B.find_event_graph(wolf))
es = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_DashSlash'][0]
g = GB(ev, 0, -2000)
es.set_node_pos(u.IntPoint(g.x, g.y))
gt = g.pure(KML + 'Greater_IntInt', B=0)
g.getv('DashSlashLeft', gt, 'A')
an = g.pure(KML + 'BooleanAND')
g.getv('bDashing', an, 'A')
link(gt, 'ReturnValue', an, 'B')
b1 = g.branch()
chain(es, b1)
link(an, 'ReturnValue', b1, 'Condition')
fs = g.call(WOLF + '.FireSlash', AngleOffset=0.0)
link(b1, 'then', fs, 'execute')
g.getv('DashAttack', fs, 'Attack')
dec = g.set('DashSlashLeft')
sub = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('DashSlashLeft', sub, 'A')
link(sub, 'ReturnValue', dec, 'DashSlashLeft')
chain(fs, dec)
gt2 = g.pure(KML + 'Greater_IntInt', B=0)
g.getv('DashSlashLeft', gt2, 'A')
b2 = g.branch()
chain(dec, b2)
link(gt2, 'ReturnValue', b2, 'Condition')
timer(g, b2, 'then')
bb.check_pending()
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors: ' + str(bb.errors(wolf)))
cdo = u.get_default_object(B.generated_class(wolf))
names = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
if 'Evt_DashSlash' not in names:
    cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in names + ['Evt_DashSlash']])
B.compile_blueprint(wolf)
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
u.log_warning(f'[WolfDashSlash] done removed {len(rem)} nodes, backup {bk}')
