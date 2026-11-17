"""Unreal Editor Python (editor closed): bosses use the usable skill that was used longest ago (2026-11-15, user chose
'오래 안 쓴 스킬 우선' after the simulation showed priority starvation: with long effects + recovery + lock, the top
2-3 skills by cooldown came back before lower skills ever got a turn).

BP_BossBase only (in place, backup). Normal enemies and BP_EnemyBase.FindUsableAttack are unchanged.
  UsedTimesByIndex (Real[], index = Attacks index): OnAttackCleanup override records Now for CurrentAttackIndex
      (Array_Set size-to-fit) right after Parent, before the skill gate.
  FindUsableAttack override: same usable test as the base (MinRange <= XY distance <= MaxRange and cooldown over via
      LastAttackTimes), key = UsedTimesByIndex[i] or -1 when never used -> the smallest key wins; ties keep the array
      order (boss Attacks are sorted by cooldown, longest first).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[OldestPick]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/OldestPickBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
boss = bb.load(BPS + 'Base/BP_BossBase')
need(not G.get_graph_editor_by_name(boss, 'FindUsableAttack'), 'FindUsableAttack already overridden')
ev = G.get_graph_editor(B.find_event_graph(boss))
names = [str(v) for v in B.list_member_variable_names(boss)]
for n, t, d in (('UsedTimesByIndex', B.get_array_type(bb.T('real')), ''), ('PickBestIdx', bb.T('int'), -1),
                ('PickBestTime', bb.T('real'), 0)):
    if n not in names:
        bb.add_var(boss, ev, n, t, d, 'Boss', editable=False)
B.compile_blueprint(boss)

# ---------------------------------------------------------------- record use time in OnAttackCleanup
ed = bb.graph(boss, 'OnAttackCleanup')
par = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction']
need(len(par) == 1, 'OnAttackCleanup parent')
par = par[0]
nxt = list(bb.pin(par, 'then', True).list_connected_pins())
p = par.get_node_pos()
g = GB(ed, p.x + 100, p.y - 300)
vi = g.pure(ARR + 'Array_IsValidIndex')
g.getv('Attacks', vi, 'TargetArray')
g.getv('CurrentAttackIndex', vi, 'IndexToTest')
rb = g.branch()
bb.pin(par, 'then', True).break_pin_links()
link(par, 'then', rb, 'execute')
link(vi, 'ReturnValue', rb, 'Condition')
st = g.call(ARR + 'Array_Set')
link(rb, 'then', st, 'execute')
g.getv('UsedTimesByIndex', st, 'TargetArray')
g.getv('CurrentAttackIndex', st, 'Index')
link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', st, 'Item')
lit(st, 'bSizeToFit', True)
join = g.branch()
lit(join, 'Condition', True)
link(st, 'then', join, 'execute')
link(rb, 'else', join, 'execute')
for q in nxt:
    link(join, 'then', q.get_owning_node(), str(q.get_pin_name()))
bb.check_pending()

# ---------------------------------------------------------------- FindUsableAttack override
ed, entry, parent = bb.override(boss, 'FindUsableAttack')
ed.remove_nodes([parent])
ret = bb.result_of(ed)
g = GB(ed, 0, 0)
g._place(entry, True)
s1 = g.set('PickBestIdx')
lit(s1, 'PickBestIdx', -1)
chain(entry, s1)
s2 = g.set('PickBestTime')
lit(s2, 'PickBestTime', 1.0e12)
chain(s1, s2)
dist = g.call(BASE + '.GetXYDistanceToTarget', exec_node=False)
prev = (s2, 'then')
if bb.has_pin(dist, 'execute'):
    link(s2, 'then', dist, 'execute')
    prev = (dist, 'then')
dout = [x for x in bb.output_pins(dist) if x != 'then'][0]
now = g.pure(KSL + 'GetGameTimeInSeconds')
fe = g.macro('ForEachLoop')
link(prev[0], prev[1], fe, 'Exec')
g.getv('Attacks', fe, 'Array')
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(fe, 'Array Element', brk, bb.input_pins(brk)[0])
f = lambda name: [x for x in bb.output_pins(brk) if x.startswith(name)][0]  # noqa: E731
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
usable = g.pure(KML + 'BooleanAND')
link(a1, 'ReturnValue', usable, 'A')
link(ready, 'ReturnValue', usable, 'B')
# key = UsedTimesByIndex[i] if recorded else -1
kv = g.pure(ARR + 'Array_IsValidIndex')
g.getv('UsedTimesByIndex', kv, 'TargetArray')
link(fe, 'Array Index', kv, 'IndexToTest')
kg = g.pure(ARR + 'Array_Get')
g.getv('UsedTimesByIndex', kg, 'TargetArray')
link(fe, 'Array Index', kg, 'Index')
key = g.pure(KML + 'SelectFloat', B=-1.0)
link(kg, bb.output_pins(kg)[0], key, 'A')
link(kv, 'ReturnValue', key, 'bPickA')
older = g.pure(KML + 'Less_DoubleDouble')
link(key, 'ReturnValue', older, 'A')
g.getv('PickBestTime', older, 'B')
both = g.pure(KML + 'BooleanAND')
link(usable, 'ReturnValue', both, 'A')
link(older, 'ReturnValue', both, 'B')
br = g.branch()
link(fe, 'LoopBody', br, 'execute')
link(both, 'ReturnValue', br, 'Condition')
bt = g.set('PickBestTime')
link(br, 'then', bt, 'execute')
link(key, 'ReturnValue', bt, 'PickBestTime')
bi = g.set('PickBestIdx')
chain(bt, bi)
link(fe, 'Array Index', bi, 'PickBestIdx')
g.row(g.x + 320, 0)
g._place(ret, True)
link(fe, 'Completed', ret, 'execute')
outp = [x for x in bb.input_pins(ret) if x != 'execute'][0]
g.getv('PickBestIdx', ret, outp)
bb.check_pending()
B.compile_blueprint(boss)
need(not bb.errors(boss), 'errors: ' + str(bb.errors(boss)))
need(u.EditorAssetLibrary.save_loaded_asset(boss, False), 'save')
log('done')
