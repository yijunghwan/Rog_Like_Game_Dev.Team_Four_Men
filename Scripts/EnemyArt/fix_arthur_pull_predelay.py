"""Unreal Editor Python (editor closed): Arthur ShadowHand pull gets its own warning at release (2026-11-21, user '끌어당기기가
즉발느낌인데 이거 선딜 넣어주고').

OnAttackRelease ShadowHand branch: CastShadowHand(Attack) -> PullAttack = Attack -> purple line telegraph from Arthur along
AttackDirection (PullRange x PullTeleWidth) for PullDelay -> Evt_PullArm -> timer PullDelay -> Evt_PullDo -> CastShadowHand(PullAttack)
(range check + pull + stun warning as before). GroggyCancelEvents + Evt_PullDo. PullDelay 0.6 (Excel). Recovery (Excel) must cover
PullDelay + PullStunDelay + 0.2.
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

bb.TAG[0] = '[PullPreDelay]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/PullPreDelayBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
need('PullDelay' not in [str(v) for v in B.list_member_variable_names(art)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(art))
attack_t = bb.pin(bb.entry_of(bb.graph(art, 'CastShadowHand')), 'Attack', True).get_pin_type()
bb.add_var(art, ev, 'PullDelay', bb.T('real'), 0.6, 'Arthur', editable=True)
bb.add_var(art, ev, 'PullTeleWidth', bb.T('real'), 160, 'Arthur', editable=True)
bb.add_var(art, ev, 'PullAttack', attack_t, '', 'Arthur', editable=False)
ev.add_custom_event_node('Evt_PullArm')
ev.add_custom_event_node('Evt_PullDo')
B.compile_blueprint(art)


def evn(name):
    return [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes()
            if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith(name)][0]


ed = bb.graph(art, 'OnAttackRelease')
e = bb.entry_of(ed)
old = [n for n in ed.list_all_nodes() if bb.title(n).splitlines()[0].strip() == 'CastShadowHand']
need(len(old) == 1, 'CastShadowHand call')
old = old[0]
ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(old, 'execute').list_connected_pins()]
outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(old, 'then', True).list_connected_pins()]
p = old.get_node_pos()
g = GB(ed, p.x, p.y + 300)
sa = g.set('PullAttack')
for n, pn in ins:
    link(n, pn, sa, 'execute')
link(e, 'Attack', sa, 'PullAttack')
al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', al, 'self')
te = bb.show_tele(g, sa, 'then', ART, 2, location=(al, 'ReturnValue'), length='PullRange', width='PullTeleWidth',
                  facing='AttackDirection', duration='PullDelay', hold=0.1, color='purple')
arm = g.call(ART + '.Evt_PullArm')
chain(te, arm)
for n, pn in outs:
    link(arm, 'then', n, pn)
ed.remove_nodes([old])

evg = G.get_graph_editor(B.find_event_graph(art))
g = GB(evg, 0, 43000)
ea = evn('Evt_PullArm')
g._place(ea, True)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(ea, tm)
link(evn('Evt_PullDo'), 'OutputDelegate', tm, 'Delegate')
g.getv('PullDelay', tm, 'Time')
g = GB(evg, 0, 43600)
ed_ = evn('Evt_PullDo')
g._place(ed_, True)
cs = g.call(ART + '.CastShadowHand')
chain(ed_, cs)
g.getv('PullAttack', cs, 'Attack')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
cdo = u.get_default_object(B.generated_class(art))
gce = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in gce + ['Evt_PullDo']])
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f'[PullPreDelay] done backup {bk}')
