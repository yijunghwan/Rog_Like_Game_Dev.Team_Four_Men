"""Unreal Editor Python (editor closed): 2026-11-25 user '아서 난도질 갯수도 1.5배 늘리고 보라색 전조선 지워 이미 전조 있는데 ...
반복 수 증가시키고 맵 전체에 검 소환하는거도 5번 반복 그동안 다른 스킬 사용가능'.
 1 BP_ArthurBeam (slash lines + energy beam, copied from the core laser) spawned a BP_BossTelegraph box at BeginPlay on top of
   its own warning art -> that telegraph is hidden right after the spawn (the actor stays for the code that reads Line).
   Excel: SlashLines 18 -> 27, SlashRounds 3 -> 5.
 2 SwordVolley 5 rounds: Evt_VolleyFire last sword (Branch else) -> VolleyRound + 1 < VolleyRounds (5) ? reset VolleySpawned /
   VolleyFired / VolleyPoints, timer Evt_VolleySpawn after VolleyRoundGap (0.6 s). CastSwordVolley sets VolleyRound 0. The attack
   recovery stays short, so other skills run while the rounds continue.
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

bb.TAG[0] = '[Fix1125g]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Fix1125gBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_ArthurBeam', 'Final/BP_Boss_Arthur'):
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


# 1 beam telegraph hidden
beam = bb.load(BPS + 'Final/BP_ArthurBeam')
ev = G.get_graph_editor(B.find_event_graph(beam))
sl = [n for n in ev.list_all_nodes() if t(n) == 'SetLine']
need(len(sl) == 1, 'Set Line')
if not [n for n in ev.list_all_nodes() if 'SetActorHiddenInGame' in t(n)]:
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sl[0], 'then', True).list_connected_pins()]
    bb.pin(sl[0], 'then', True).break_pin_links()
    g = GB(ev, sl[0].get_node_pos().x + 320, sl[0].get_node_pos().y - 300)
    h = g.call('/Script/Engine.Actor.SetActorHiddenInGame', bNewHidden=True)
    g.getv('Line', h, 'self')
    chain(sl[0], h)
    for n, pn in nxt:
        link(h, 'then', n, pn)
    finish(beam, 'arthur beam')
done.append('beam box telegraph hidden')

# 2 volley rounds
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ARTC = bb.cls_path(art)
ev = G.get_graph_editor(B.find_event_graph(art))
need('VolleyRounds' not in [str(v) for v in B.list_member_variable_names(art)], 'already built')
bb.add_var(art, ev, 'VolleyRounds', bb.T('int'), 5, 'Arthur', editable=True)
bb.add_var(art, ev, 'VolleyRound', bb.T('int'), 0, 'Arthur', editable=False)
bb.add_var(art, ev, 'VolleyRoundGap', bb.T('real'), 0.6, 'Arthur', editable=True)
B.compile_blueprint(art)
ev = G.get_graph_editor(B.find_event_graph(art))
vf = evx(art, 'Evt_VolleyFire')
brs = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_IfThenElse' and any(
    'SetTimerbyEvent' in t(q.get_owning_node()) and any('Evt_VolleyFire' in bb.title(d.get_owning_node())
                                                        for d in bb.pin(q.get_owning_node(), 'Delegate').list_connected_pins())
    for q in bb.pin(n, 'then', True).list_connected_pins())]
need(len(brs) == 1, 'volley fire repeat branch ' + str(len(brs)))
br = brs[0]
need(not bb.pin(br, 'else', True).list_connected_pins(), 'volley else used')
g = GB(ev, br.get_node_pos().x + 320, br.get_node_pos().y + 400)
inc = g.set('VolleyRound')
ad = g.pure(KML + 'Add_IntInt', B=1)
g.getv('VolleyRound', ad, 'A')
link(ad, 'ReturnValue', inc, 'VolleyRound')
link(br, 'else', inc, 'execute')
lt = g.pure(KML + 'Less_IntInt')
g.getv('VolleyRound', lt, 'A')
g.getv('VolleyRounds', lt, 'B')
b2 = g.branch()
link(lt, 'ReturnValue', b2, 'Condition')
chain(inc, b2)
s1 = g.set('VolleySpawned')
lit(s1, 'VolleySpawned', 0)
link(b2, 'then', s1, 'execute')
s2 = g.set('VolleyFired')
lit(s2, 'VolleyFired', 0)
chain(s1, s2)
cl = g.call(ARR + 'Array_Clear')
g.getv('VolleyPoints', cl, 'TargetArray')
chain(s2, cl)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(cl, tm)
link(evx(art, 'Evt_VolleySpawn'), 'OutputDelegate', tm, 'Delegate')
g.getv('VolleyRoundGap', tm, 'Time')
ed = bb.graph(art, 'CastSwordVolley')
sa = [n for n in ed.list_all_nodes() if t(n) == 'SetSwordAttack']
need(len(sa) == 1, 'cast volley head')
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sa[0], 'then', True).list_connected_pins()]
bb.pin(sa[0], 'then', True).break_pin_links()
g = GB(ed, sa[0].get_node_pos().x + 320, sa[0].get_node_pos().y - 300)
r0 = g.set('VolleyRound')
lit(r0, 'VolleyRound', 0)
chain(sa[0], r0)
for n, pn in nxt:
    link(r0, 'then', n, pn)
finish(art, 'arthur')
done.append('volley 5 rounds')
u.log_warning('[Fix1125g] ' + ' | '.join(done) + f' backup {bk}')
