"""Unreal Editor Python (editor closed): Arthur rain swords hurt a little on contact (2026-11-25, user '검의비가 땅에 꽂히고 지금
플레이어를 막는거만 하는데 닿으면 피해도 조금 주는걸로').
BP_ArthurRainSword: ContactAttack = Arthur's SwordRain attack with AttackPowerCoef ContactCoef (0.2) and its own DamageName
(RainSwordContact); ContactInterval 0.5 s. Evt_Land end -> looping timer Evt_RainContact -> IsValid(Arthur) ->
Arthur.DamageCircleAt(ContactAttack, sword location, BlockRadius + 40). The sword's death destroys the timer with it.
"""
import os
import re
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[RainContact]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/RainContactBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurRainSword.uasset', bk)
EB = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
acdo = u.get_default_object(B.generated_class(art))
rain = [a for a in acdo.get_editor_property('Attacks') if str(a.get_editor_property('AttackId')) == 'SwordRain']
need(len(rain) == 1, 'SwordRain attack')
txt = rain[0].export_text()
txt = re.sub(r'(AttackPowerCoef_[0-9A-Z_]+=)[0-9.]+', r'\g<1>0.200000', txt)
txt = re.sub(r'(DamageName_[0-9A-Z_]+=)"?[^,"]*"?', r'\g<1>"RainSwordContact"', txt)
sw = bb.load(BPS + 'Final/BP_ArthurRainSword')
ev = G.get_graph_editor(B.find_event_graph(sw))
names = [str(v) for v in B.list_member_variable_names(sw)]
need('ContactAttack' not in names, 'already built')
ATT_T = bb.pin(bb.entry_of(bb.graph(bb.load(BPS + 'Base/BP_EnemyBase'), 'FireProjectile')), 'Attack', True).get_pin_type()
bb.add_var(sw, ev, 'ContactInterval', bb.T('real'), 0.5, 'RainSword', editable=True)
B.compile_blueprint(sw)
bb.add_var(sw, ev, 'ContactAttack', ATT_T, '', 'RainSword', editable=True)
ev.add_custom_event_node('Evt_RainContact')
B.compile_blueprint(sw)
cdo = u.get_default_object(B.generated_class(sw))
ca = cdo.get_editor_property('RainAttack')
need(ca.import_text(txt), 'contact attack text')
cdo.set_editor_property('ContactAttack', ca)
ev = G.get_graph_editor(B.find_event_graph(sw))


def evx(name):
    m = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name]
    need(len(m) == 1, name)
    return m[0]


land = evx('Evt_Land')
# end of the landing chain
x, seen = land, set()
ends = []
todo = [land]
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
            if str(q.get_pin_name()) in ('execute', 'exec'):
                nx.append(q.get_owning_node())
    if not nx and x.find_output_pin('then').is_valid():
        ends.append(x)
    todo += nx
need(ends, 'land ends')
g = GB(ev, 0, 40000)
j = g.branch()
lit(j, 'Condition', True)
for e in ends:
    link(e, 'then', j, 'execute')
tm = g.call(KSL + 'K2_SetTimerDelegate', bLooping=True)
chain(j, tm)
link(evx('Evt_RainContact'), 'OutputDelegate', tm, 'Delegate')
g.getv('ContactInterval', tm, 'Time')
rc = evx('Evt_RainContact')
g = GB(ev, 0, 40600)
g._place(rc, True)
iv = g.macro('IsValid')
chain(rc, iv, 'then', 'exec')
g.getv('Arthur', iv, 'InputObject')
dc = g.call(EB + '.DamageCircleAt')
g.getv('Arthur', dc, 'self')
g.getv('ContactAttack', dc, 'Attack')
al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', al, 'self')
link(al, 'ReturnValue', dc, 'Location')
r = g.pure(KML + 'Add_DoubleDouble', B=40.0)
g.getv('BlockRadius', r, 'A')
link(r, 'ReturnValue', dc, 'Radius')
link(iv, 'Is Valid', dc, 'execute')
bb.check_pending()
B.compile_blueprint(sw)
need(not bb.errors(sw), 'errors ' + str(bb.errors(sw)))
need(A.save_loaded_asset(sw, False), 'save')
u.log_warning(f'[RainContact] land ends {len(ends)}, contact coef 0.2 every 0.5 s, backup {bk}')
