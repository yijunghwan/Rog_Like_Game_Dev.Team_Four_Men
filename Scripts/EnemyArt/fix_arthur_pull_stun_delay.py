"""Unreal Editor Python (editor closed): Arthur pull + stun gets a short warning between pull and stun (2026-11-21, user
'끌어당기고 기절하는게 전조를 좀 늘리고 끌고 온 다음에도 잠깐 전조 가진 후 기절 시도를 하는거야').

BP_Boss_Arthur only:
  CastShadowHand: the CastStunWave call (after the pull / out of range) -> PullStunAttack = Attack -> purple circle telegraph
    StunRadius around Arthur for PullStunDelay -> Evt_PullStunArm (event graph: timers cannot be made in a function graph).
  Evt_PullStunArm: timer Evt_PullStun after PullStunDelay.   Evt_PullStun: CastStunWave(PullStunAttack).
  GroggyCancelEvents + Evt_PullStun.  New var PullStunDelay 0.5 (Excel).
Numbers through Excel afterwards: ShadowHand windup 1.2 -> 1.6, recovery 0.2 -> 0.7 (= 0.2 + PullStunDelay, so no other attack
starts before the stun).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[PullStunDelay]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/PullStunDelayBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
names = [str(v) for v in B.list_member_variable_names(art)]
need('PullStunDelay' not in names, 'already built')
ev = G.get_graph_editor(B.find_event_graph(art))
attack_t = bb.pin(bb.entry_of(bb.graph(art, 'CastShadowHand')), 'Attack', True).get_pin_type()
bb.add_var(art, ev, 'PullStunDelay', bb.T('real'), 0.5, 'Arthur', editable=True)
bb.add_var(art, ev, 'PullStunAttack', attack_t, '', 'Arthur', editable=False)
ev.add_custom_event_node('Evt_PullStunArm')
ev.add_custom_event_node('Evt_PullStun')
B.compile_blueprint(art)


def evn(name):
    return [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes()
            if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith(name)][0]


# ---- CastShadowHand: stun call -> store attack, warn, arm timer
ed = bb.graph(art, 'CastShadowHand')
e = bb.entry_of(ed)
st = [n for n in ed.list_all_nodes() if 'CastStunWave' in bb.title(n).replace(' ', '')]
need(len(st) == 1, 'stun call in CastShadowHand: ' + str(len(st)))
st = st[0]
ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(st, 'execute').list_connected_pins()]
need(len(ins) >= 1 and not bb.pin(st, 'then', True).list_connected_pins(), 'stun call is the end of the chain')
p = st.get_node_pos()
g = GB(ed, p.x, p.y + 300)
sa = g.set('PullStunAttack')
for n, pn in ins:
    link(n, pn, sa, 'execute')
link(e, 'Attack', sa, 'PullStunAttack')
al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', al, 'self')
tele = bb.show_tele(g, sa, 'then', ART, 0, location=(al, 'ReturnValue'), radius='StunRadius', duration='PullStunDelay',
                    hold=0.12, color='purple')
chain(tele, g.call(ART + '.Evt_PullStunArm'))
ed.remove_nodes([st])

# ---- event graph: arm -> timer -> stun
evg = G.get_graph_editor(B.find_event_graph(art))
g = GB(evg, 0, 38000)
ea = evn('Evt_PullStunArm')
g._place(ea, True)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(ea, tm)
link(evn('Evt_PullStun'), 'OutputDelegate', tm, 'Delegate')
g.getv('PullStunDelay', tm, 'Time')
g = GB(evg, 0, 38600)
es = evn('Evt_PullStun')
g._place(es, True)
cs = g.call(ART + '.CastStunWave')
chain(es, cs)
g.getv('PullStunAttack', cs, 'Attack')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))

cdo = u.get_default_object(B.generated_class(art))
gce = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in gce + ['Evt_PullStun']])
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f'[PullStunDelay] done backup {bk}')
