"""Unreal Editor Python (editor closed): bosses pick a random usable skill (2026-11-15, user '스킬 사용 메커니즘을 아예 랜덤으로,
랜덤으로 하되 쿨타임 지났나 판단해서 아직 안 되면 다시 뽑고' - drawing again until usable = picking at random among the
usable ones).

BP_BossBase only (in place, backup): override of BP_EnemyBase.FindUsableAttack (the base function and the AI loop are not
changed; normal enemies keep the first-usable rule). Same usable test as the base:
  MinRange <= XY distance <= MaxRange  and  (never used  or  Now - LastAttackTimes[Id] >= Cooldown)
every usable index goes into UsableAttackIdx, the result is a random element of it (or -1).
The skill gate (first use / lock after a skill) still works, it writes LastAttackTimes.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, log, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[RandomPick]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/RandomPickBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
boss = bb.load(BPS + 'Base/BP_BossBase')
need(not G.get_graph_editor_by_name(boss, 'FindUsableAttack'), 'already overridden')
ev = G.get_graph_editor(B.find_event_graph(boss))
bb.add_var(boss, ev, 'UsableAttackIdx', B.get_array_type(bb.T('int')), '', 'Boss', editable=False)
B.compile_blueprint(boss)

ed, entry, parent = bb.override(boss, 'FindUsableAttack')
ed.remove_nodes([parent])
ret = bb.result_of(ed)
g = GB(ed, 0, 0)
g._place(entry, True)
clr = g.call(ARR + 'Array_Clear')
chain(entry, clr)
g.getv('UsableAttackIdx', clr, 'TargetArray')
dist = g.call(BASE + '.GetXYDistanceToTarget', exec_node=False)
prev = (clr, 'then')
if bb.has_pin(dist, 'execute'):
    link(clr, 'then', dist, 'execute')
    prev = (dist, 'then')
dout = [p for p in bb.output_pins(dist) if p != 'then'][0]
now = g.pure(KSL + 'GetGameTimeInSeconds')
fe = g.macro('ForEachLoop')
link(prev[0], prev[1], fe, 'Exec')
g.getv('Attacks', fe, 'Array')
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(fe, 'Array Element', brk, bb.input_pins(brk)[0])
f = lambda name: [p for p in bb.output_pins(brk) if p.startswith(name)][0]  # noqa: E731
ge = g.pure(KML + 'GreaterEqual_DoubleDouble')
link(dist, dout, ge, 'A')
link(brk, f('MinRange'), ge, 'B')
le = g.pure(KML + 'LessEqual_DoubleDouble')
link(dist, dout, le, 'A')
link(brk, f('MaxRange'), le, 'B')
mf = g.pure('/Script/Engine.BlueprintMapLibrary.Map_Find')
g.getv('LastAttackTimes', mf, 'TargetMap')
link(brk, f('AttackId'), mf, 'Key')
el = g.pure(KML + 'Subtract_DoubleDouble')
link(now, 'ReturnValue', el, 'A')
link(mf, 'Value', el, 'B')
cdok = g.pure(KML + 'GreaterEqual_DoubleDouble')
link(el, 'ReturnValue', cdok, 'A')
link(brk, f('Cooldown'), cdok, 'B')
nf = g.pure(KML + 'Not_PreBool')
link(mf, 'ReturnValue', nf, 'A')
ready = g.pure(KML + 'BooleanOR')
link(nf, 'ReturnValue', ready, 'A')
link(cdok, 'ReturnValue', ready, 'B')
a1 = g.pure(KML + 'BooleanAND')
link(ge, 'ReturnValue', a1, 'A')
link(le, 'ReturnValue', a1, 'B')
a2 = g.pure(KML + 'BooleanAND')
link(a1, 'ReturnValue', a2, 'A')
link(ready, 'ReturnValue', a2, 'B')
br = g.branch()
link(fe, 'LoopBody', br, 'execute')
link(a2, 'ReturnValue', br, 'Condition')
ad = g.call(ARR + 'Array_Add')
link(br, 'then', ad, 'execute')
g.getv('UsableAttackIdx', ad, 'TargetArray')
link(fe, 'Array Index', ad, 'NewItem')
g.row(g.x + 320, 0)
g._place(ret, True)
link(fe, 'Completed', ret, 'execute')
rnd = g.pure(ARR + 'Array_Random')
g.getv('UsableAttackIdx', rnd, 'TargetArray')
ln = g.pure(ARR + 'Array_Length')
g.getv('UsableAttackIdx', ln, 'TargetArray')
has = g.pure(KML + 'Greater_IntInt', B=0)
link(ln, 'ReturnValue', has, 'A')
sel = g.pure(KML + 'SelectInt', B=-1)
link(rnd, 'OutItem', sel, 'A')
link(has, 'ReturnValue', sel, 'bPickA')
outp = [p for p in bb.input_pins(ret) if p not in ('execute',)][0]
link(sel, 'ReturnValue', ret, outp)
bb.check_pending()
B.compile_blueprint(boss)
need(not bb.errors(boss), 'errors: ' + str(bb.errors(boss)))
need(u.EditorAssetLibrary.save_loaded_asset(boss, False), 'save')
log('done')
