"""Unreal Editor Python (editor closed): dungeon core split orb repeats (2026-11-16, user '코어 중에 4개로 분열하는 거는 여러 번
반복하게끔 해도 되고').

BP_Boss_DungeonCore only, in place (backup).
  CastOrb start: Branch(bOrbRepeat) false (= cast from the attack) -> OrbIndex 0; then bOrbRepeat = false.
  CastOrb end:   Branch(OrbIndex + 1 < OrbRepeats) -> OrbIndex + 1, OrbAttack = Attack, timer OrbRepeatGap -> Evt_OrbAgain.
  Evt_OrbAgain:  AimAtTarget -> PrepOrb(OrbAttack) (purple line warning) -> timer OrbRepeatWarn -> Evt_OrbFire.
  Evt_OrbFire:   bOrbRepeat = true -> CastOrb(OrbAttack).
  OrbRepeats 3, OrbRepeatGap 0.5, OrbRepeatWarn 0.5. Groggy cancel list += Evt_OrbAgain, Evt_OrbFire.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreOrbRepeat]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreOrbRepeatBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
ATTACK_T = bb.pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
need('OrbRepeats' not in [str(v) for v in B.list_member_variable_names(core)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(core))
for n, t, d, ed_ in (('OrbRepeats', bb.T('int'), 3, True), ('OrbRepeatGap', bb.T('real'), 0.5, True),
                     ('OrbRepeatWarn', bb.T('real'), 0.5, True), ('OrbIndex', bb.T('int'), 0, False),
                     ('OrbAttack', ATTACK_T, '', False), ('bOrbRepeat', bb.T('bool'), 'false', False)):
    bb.add_var(core, ev, n, t, d, 'CoreOrb', editable=ed_)
for evn in ('Evt_OrbAgain', 'Evt_OrbFire'):
    ev.add_custom_event_node(evn)
B.compile_blueprint(core)


def timer(g, prev, prev_pin, event_name, time_var):
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(prev, prev_pin, tm, 'execute')
    cd = g.node(g.find_action('createevent'), False)
    B.set_create_delegate_function(cd, event_name)
    link(cd, 'OutputDelegate', tm, 'Delegate')
    g.getv(time_var, tm, 'Time')
    return tm


# ---------------------------------------------------------------- CastOrb start / end
ed = bb.graph(core, 'CastOrb')
e = bb.entry_of(ed)
first = list(bb.pin(e, 'then', True).list_connected_pins())
need(len(first) == 1, 'CastOrb chain')
n, seen = e, set()
while True:
    nx = [q.get_owning_node() for q in bb.pin(n, 'then', True).list_connected_pins()] if 'then' in bb.output_pins(n) else []
    if not nx or nx[0].get_name() in seen:
        break
    seen.add(nx[0].get_name())
    n = nx[0]
tail = n
need(tail.get_name() != e.get_name() and 'then' in bb.output_pins(tail), 'CastOrb tail: ' + bb.title(tail))
p = e.get_node_pos()
g = GB(ed, p.x + 100, p.y - 400)
br = g.branch()
bb.pin(e, 'then', True).break_pin_links()
link(e, 'then', br, 'execute')
g.getv('bOrbRepeat', br, 'Condition')
z = g.set('OrbIndex')
lit(z, 'OrbIndex', 0)
link(br, 'else', z, 'execute')
cl = g.set('bOrbRepeat')
lit(cl, 'bOrbRepeat', False)
link(br, 'then', cl, 'execute')
chain(z, cl)
link(cl, 'then', first[0].get_owning_node(), str(first[0].get_pin_name()))
p = tail.get_node_pos()
g = GB(ed, p.x + 360, p.y)
nx = g.pure(KML + 'Add_IntInt', B=1)
g.getv('OrbIndex', nx, 'A')
more = g.pure(KML + 'Less_IntInt')
link(nx, 'ReturnValue', more, 'A')
g.getv('OrbRepeats', more, 'B')
b2 = g.branch()
link(tail, 'then', b2, 'execute')
link(more, 'ReturnValue', b2, 'Condition')
si = g.set('OrbIndex')
link(b2, 'then', si, 'execute')
link(nx, 'ReturnValue', si, 'OrbIndex')
sa = g.set('OrbAttack')
chain(si, sa)
link(e, 'Attack', sa, 'OrbAttack')
timer(g, sa, 'then', 'Evt_OrbAgain', 'OrbRepeatGap')

# ---------------------------------------------------------------- Evt_OrbAgain / Evt_OrbFire
ev = G.get_graph_editor(B.find_event_graph(core))
ea = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_OrbAgain'][0]
ef = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_OrbFire'][0]
g = GB(ev, 0, 0)
ea.set_node_pos(u.IntPoint(g.x, g.y))
aim = g.call(BASE + '.AimAtTarget')
chain(ea, aim)
po = g.call(CORE + '.PrepOrb')
chain(aim, po)
g.getv('OrbAttack', po, 'Attack')
timer(g, po, 'then', 'Evt_OrbFire', 'OrbRepeatWarn')
g.row(0, 400)
ef.set_node_pos(u.IntPoint(g.x, g.y))
sr = g.set('bOrbRepeat')
lit(sr, 'bOrbRepeat', True)
chain(ef, sr)
co = g.call(CORE + '.CastOrb')
chain(sr, co)
g.getv('OrbAttack', co, 'Attack')
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'errors: ' + str(bb.errors(core)))
cdo = u.get_default_object(B.generated_class(core))
names = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in names + [y for y in ('Evt_OrbAgain', 'Evt_OrbFire') if y not in names]])
B.compile_blueprint(core)
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
u.log_warning(f"[CoreOrbRepeat] done tail={bb.title(tail).splitlines()[0]} cancel={[str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]} backup {bk}")
