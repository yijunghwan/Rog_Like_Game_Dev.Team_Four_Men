"""Unreal Editor Python (editor closed): 2026-11-25 user requests.
 1 '아서 이기어검이 한번에 날라가는게 아니고 하나 발사하고 다음거 발사하고': Evt_FeatherFire fired every ring sword in one
   ForEach. Now Evt_FeatherFire -> FeatherShotIdx 0 -> Evt_FeatherShot; Evt_FeatherShot = the old loop body with
   FeatherPoints[FeatherShotIdx] / FeatherShotIdx in place of the loop element / index -> FeatherShotIdx + 1 -> more left ?
   timer Evt_FeatherShot after FeatherShotGap (0.08 s) : the old 'Completed' chain (next volley).
 2 '버프 표시도 이런식으로' (wolf leader roar with the chevrons just above the head, howl rings under the feet; review composite
   Status/haste head (14,-14), Status/Howl at the feet): head heights from the art (top of the body in the skill frames +
   the review offset): wolf leader 124 px, golem knight 67, giant golem 73, core 236 (x 3.125 cm) -> StatusMarkHeadZ;
   HowlPulse on the floor at scale 1 (drawn squashed like the review), not 2 x stretched.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Fix1125e]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
REL = ['Final/BP_Boss_Arthur', 'Ch1/BP_Boss_Wolf', 'Ch3/BP_StoneGolem', 'Ch3/BP_GiantStoneGolem', 'Ch3/BP_Boss_DungeonCore']
bk = P / ('Saved/Fix1125eBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def finish(bp, rel):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)


def evx(bp, name):
    m = [n for n in G.get_graph_editor(B.find_event_graph(bp)).list_all_nodes()
         if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name]
    need(len(m) == 1, name)
    return m[0]


def outs(n, pin):
    p = n.find_output_pin(pin)
    return [(q.get_owning_node(), str(q.get_pin_name())) for q in p.list_connected_pins()] if p.is_valid() else []


# ================================================================= 1 feathers one by one
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ARTC = bb.cls_path(art)
ev = G.get_graph_editor(B.find_event_graph(art))
need('FeatherShotIdx' not in [str(v) for v in B.list_member_variable_names(art)], 'already built')
bb.add_var(art, ev, 'FeatherShotIdx', bb.T('int'), 0, 'Arthur', editable=False)
bb.add_var(art, ev, 'FeatherShotGap', bb.T('real'), 0.08, 'Arthur', editable=True)
ev.add_custom_event_node('Evt_FeatherShot')
B.compile_blueprint(art)
ev = G.get_graph_editor(B.find_event_graph(art))
ff = evx(art, 'Evt_FeatherFire')
fe = [n for n, _ in outs(ff, 'then')]
need(len(fe) == 1 and 'ForEachLoop' in t(fe[0]), 'feather loop')
fe = fe[0]
body = outs(fe, 'LoopBody')
done_ = outs(fe, 'Completed')
need(len(body) == 1, 'loop body')
# end of the loop body = exec nodes reached from the body whose 'then' is free
seen, todo, ends = set(), [body[0][0]], []
while todo:
    x = todo.pop()
    if x.get_path_name() in seen:
        continue
    seen.add(x.get_path_name())
    nx = []
    for p in x.list_all_pins():
        pn = str(p.get_pin_name())
        if x.find_input_pin(pn).is_valid():
            continue
        for q in p.list_connected_pins():
            if str(q.get_pin_name()) in ('execute', 'exec', 'Exec'):
                nx.append(q.get_owning_node())
    if not nx and x.find_output_pin('then').is_valid():
        ends.append(x)
    todo += nx
need(len(ends) == 1, 'loop body ends ' + str([bb.title(e) for e in ends]))
g = GB(ev, fe.get_node_pos().x, fe.get_node_pos().y + 700)
ag = g.pure(ARR + 'Array_Get')
g.getv('FeatherPoints', ag, 'TargetArray')
g.getv('FeatherShotIdx', ag, 'Index')
el = [q for q in fe.find_output_pin('Array Element').list_connected_pins()]
ix = [q for q in fe.find_output_pin('Array Index').list_connected_pins()]
for q in el:
    link(ag, bb.output_pins(ag)[0], q.get_owning_node(), str(q.get_pin_name()))
for q in ix:
    g.getv('FeatherShotIdx', q.get_owning_node(), str(q.get_pin_name()))
shot = evx(art, 'Evt_FeatherShot')
g._place(shot, True)
ev.remove_nodes([fe])
link(shot, 'then', body[0][0], body[0][1])
s0 = g.set('FeatherShotIdx')
lit(s0, 'FeatherShotIdx', 0)
chain(ff, s0)
c = g.call(ARTC + '.Evt_FeatherShot')
chain(s0, c)
g = GB(ev, ends[0].get_node_pos().x + 320, ends[0].get_node_pos().y)
inc = g.set('FeatherShotIdx')
ad = g.pure(KML + 'Add_IntInt', B=1)
g.getv('FeatherShotIdx', ad, 'A')
link(ad, 'ReturnValue', inc, 'FeatherShotIdx')
chain(ends[0], inc)
ln = g.pure(ARR + 'Array_Length')
g.getv('FeatherPoints', ln, 'TargetArray')
lt = g.pure(KML + 'Less_IntInt')
g.getv('FeatherShotIdx', lt, 'A')
link(ln, 'ReturnValue', lt, 'B')
br = g.branch()
link(lt, 'ReturnValue', br, 'Condition')
chain(inc, br)
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(br, 'then', tm, 'execute')
link(shot, 'OutputDelegate', tm, 'Delegate')
g.getv('FeatherShotGap', tm, 'Time')
for n, pn in done_:
    link(br, 'else', n, pn)
finish(art, 'arthur')
done.append('feathers one by one')

# ================================================================= 2 head marks / howl
for rel, px in (('Ch1/BP_Boss_Wolf', 124), ('Ch3/BP_StoneGolem', 67), ('Ch3/BP_GiantStoneGolem', 73), ('Ch3/BP_Boss_DungeonCore', 236)):
    bp = bb.load(BPS + rel)
    cdo = u.get_default_object(B.generated_class(bp))
    cdo.set_editor_property('StatusMarkHeadZ', px * 3.125)
    if rel == 'Ch1/BP_Boss_Wolf':
        ed = bb.graph(bp, 'CastRoar')
        for n in ed.list_all_nodes():
            if 'SpawnGroundFX' in t(n) and 'HowlPulse' in str(bb.pin(n, 'StartFB').get_pin_value()):
                lit(n, 'Scale', 1.0)
                lit(n, 'StretchY', 1.0)
    finish(bp, rel)
done.append('head marks from the art, howl at scale 1')
u.log_warning('[Fix1125e] ' + ' | '.join(done) + f' backup {bk}')
