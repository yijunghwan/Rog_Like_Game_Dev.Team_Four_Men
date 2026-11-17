"""Unreal Editor Python (editor closed): boss skill gating (2026-11-14, user).

User: '몇 개 스킬은 전투 시간이 일정 시간 지나야 사용 가능하게 (초반엔 기본 스킬로 상대)',
      '후딜은 그대로 두고 스킬 쓰면 일정 시간은 스킬 못 쓰게, 스킬에 따라 대기 시간 다르게', '내가 만든 몬스터 BP만'.
BP_BossBase only (in place, backup). No C++ / BP_EnemyBase / FindUsableAttack / Tick changes: gating works by writing
LastAttackTimes (the map FindUsableAttack already reads: usable when Now - LastAttackTimes[Id] >= Cooldown).
  vars (category Boss): SkillIds (Name[]), SkillFirstDelays (Real[]), SkillLocks (Real[]) - parallel arrays, filled per boss
       from ENEMY_BALANCE.xlsx (공격 sheet 구분/첫 사용/사용 후 잠금). Attacks not in SkillIds (= 기본) are never gated.
       CombatWatchTimer, LockUntil (runtime).
  PushAttackReady(Id, Cooldown, ReadyAt): LastAttackTimes[Id] = max(existing, ReadyAt - Cooldown) -> usable at ReadyAt at the earliest.
  ApplyFirstUseDelays: every listed skill: PushAttackReady(Id, Cooldown, Now + SkillFirstDelays[i]).
  BeginPlay (after the existing Bind) -> looping 0.25 s Evt_WatchCombat -> ApplyFirstUseDelays (locked from spawn,
       because the AI may pick before the first watch tick) ; Evt_WatchCombat: once TargetActor is valid (combat start)
       -> clear timer -> ApplyFirstUseDelays again (counts from first sight; only later times are written).
  OnAttackCleanup override (runs at recovery end and on cancel): Parent -> if the finished attack is a listed skill
       -> LockUntil = Now + SkillLocks[i] -> every listed skill: PushAttackReady(Id, Cooldown, LockUntil).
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

bb.TAG[0] = '[Gate]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SkillGateBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.uasset', bk)
log('backup ' + str(bk))

# children must reach BP_BossBase.OnAttackCleanup through a Parent call (or not override it at all)
for rel in ('Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur'):
    cb = bb.load(BPS + rel)
    ce = G.get_graph_editor_by_name(cb, 'OnAttackCleanup')
    if ce:
        par = [n for n in ce.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction']
        need(par and bb.pin(par[0], 'execute').list_connected_pins(), rel + ' OnAttackCleanup without Parent call')

boss = bb.load(BPS + 'Base/BP_BossBase')
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BOSS, BASE = bb.cls_path(boss), bb.cls_path(base_bp)
ev = G.get_graph_editor(B.find_event_graph(boss))
need('SkillIds' not in [str(v) for v in B.list_member_variable_names(boss)], 'already built')

REAL, NAME = bb.T('real'), bb.T('name')
TIMER_T = bb.struct_t(u.TimerHandle.static_struct())
bb.add_var(boss, ev, 'SkillIds', B.get_array_type(NAME), '', 'Boss', editable=True)
bb.add_var(boss, ev, 'SkillFirstDelays', B.get_array_type(REAL), '', 'Boss', editable=True)
bb.add_var(boss, ev, 'SkillLocks', B.get_array_type(REAL), '', 'Boss', editable=True)
bb.add_var(boss, ev, 'CombatWatchTimer', TIMER_T, '', 'Boss', editable=False)
bb.add_var(boss, ev, 'LockUntil', REAL, 0, 'Boss', editable=False)
bb.add_var(boss, ev, 'Phase2LockScale', REAL, 0.7, 'Boss', editable=True)
ev.add_custom_event_node('Evt_WatchCombat')
bb.new_function(boss, 'PushAttackReady', (('Id', NAME), ('Cooldown', REAL), ('ReadyAt', REAL)))
bb.new_function(boss, 'ApplyFirstUseDelays')
B.compile_blueprint(boss)
ev = G.get_graph_editor(B.find_event_graph(boss))
NOW = '/Script/Engine.GameplayStatics.GetTimeSeconds'
MAPLIB = '/Script/Engine.BlueprintMapLibrary.'


def now(g):
    return g.pure(KSL + 'GetGameTimeInSeconds')


def break_attack(g, src, src_pin):
    brk = g.node(g.find_action('break', 'enemyattack'), False)
    link(src, src_pin, brk, bb.input_pins(brk)[0])
    outs = bb.output_pins(brk)
    return brk, (lambda field: [p for p in outs if p.startswith(field)][0])


# ---------------------------------------------------------------- PushAttackReady
ed = bb.graph(boss, 'PushAttackReady')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
t = g.pure(KML + 'Subtract_DoubleDouble')
link(e, 'ReadyAt', t, 'A')
link(e, 'Cooldown', t, 'B')
mf = g.pure(MAPLIB + 'Map_Find')
g.getv('LastAttackTimes', mf, 'TargetMap')
link(e, 'Id', mf, 'Key')
gt = g.pure(KML + 'Greater_DoubleDouble')
link(t, 'ReturnValue', gt, 'A')
link(mf, 'Value', gt, 'B')
nf = g.pure(KML + 'Not_PreBool')
link(mf, 'ReturnValue', nf, 'A')
orr = g.pure(KML + 'BooleanOR')
link(nf, 'ReturnValue', orr, 'A')
link(gt, 'ReturnValue', orr, 'B')
br = g.branch()
chain(e, br)
link(orr, 'ReturnValue', br, 'Condition')
ma = g.call(MAPLIB + 'Map_Add')
link(br, 'then', ma, 'execute')
g.getv('LastAttackTimes', ma, 'TargetMap')
link(e, 'Id', ma, 'Key')
link(t, 'ReturnValue', ma, 'Value')


def gate_all(g, prev, prev_pin, ready_src):
    """ForEach Attacks -> listed in SkillIds -> PushAttackReady(Id, Cooldown, ready_src(index in SkillIds))."""
    fe = g.macro('ForEachLoop')
    link(prev, prev_pin, fe, 'Exec')
    g.getv('Attacks', fe, 'Array')
    brk, f = break_attack(g, fe, 'Array Element')
    fi = g.pure(ARR + 'Array_Find')
    g.getv('SkillIds', fi, 'TargetArray')
    link(brk, f('AttackId'), fi, 'ItemToFind')
    ge = g.pure(KML + 'GreaterEqual_IntInt', B=0)
    link(fi, 'ReturnValue', ge, 'A')
    b = g.branch()
    link(fe, 'LoopBody', b, 'execute')
    link(ge, 'ReturnValue', b, 'Condition')
    pr = g.call(BOSS + '.PushAttackReady')
    link(b, 'then', pr, 'execute')
    link(brk, f('AttackId'), pr, 'Id')
    link(brk, f('Cooldown'), pr, 'Cooldown')
    src, src_pin = ready_src(g, fi)
    link(src, src_pin, pr, 'ReadyAt')
    return fe


# ---------------------------------------------------------------- combat start watch
binds = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_AddDelegate']
need(len(binds) == 1 and not bb.pin(binds[0], 'then', True).list_connected_pins(), 'BeginPlay bind tail')
g = GB(ev, 0, 6000)
wev = [n for n in ev.list_all_nodes() if bb.title(n).startswith('Evt_WatchCombat')][0]
st = g.call(KSL + 'K2_SetTimerDelegate', Time=0.25, bLooping=True)
link(binds[0], 'then', st, 'execute')
link(wev, 'OutputDelegate', st, 'Delegate')
sv = g.set('CombatWatchTimer')
chain(st, sv)
link(st, 'ReturnValue', sv, 'CombatWatchTimer')

# lock right at BeginPlay too: the AI can pick an attack before the first 0.25 s watch tick (user found GroundSlam at start)
ap0 = g.call(BOSS + '.ApplyFirstUseDelays')
chain(sv, ap0)

g.row(0, 6600)
g._place(wev, True)
iv = g.macro('IsValid')
chain(wev, iv, 'then', 'exec')
g.getv('TargetActor', iv, 'InputObject')
ct = g.call(KSL + 'K2_ClearAndInvalidateTimerHandle')
link(iv, 'Is Valid', ct, 'execute')
g.getv('CombatWatchTimer', ct, 'Handle')
ap1 = g.call(BOSS + '.ApplyFirstUseDelays')
chain(ct, ap1)


def first_ready(g, fi):
    gd = g.pure(ARR + 'Array_Get')
    g.getv('SkillFirstDelays', gd, 'TargetArray')
    link(fi, 'ReturnValue', gd, 'Index')
    ad = g.pure(KML + 'Add_DoubleDouble')
    link(now(g), 'ReturnValue', ad, 'A')
    link(gd, 'Item', ad, 'B')
    return ad, 'ReturnValue'


ed = bb.graph(boss, 'ApplyFirstUseDelays')
g = GB(ed, 0, 0)
gate_all(g, g._place(bb.entry_of(ed), True), 'then', first_ready)

# ---------------------------------------------------------------- OnAttackCleanup override
ed, entry, parent = bb.override(boss, 'OnAttackCleanup')
g = GB(ed, 0, 0)
g._place(entry, True)
g._place(parent, True)
if not bb.pin(entry, 'then', True).list_connected_pins():
    link(entry, 'then', parent, 'execute')
vi = g.pure(ARR + 'Array_IsValidIndex')
g.getv('Attacks', vi, 'TargetArray')
g.getv('CurrentAttackIndex', vi, 'IndexToTest')
b1 = g.branch()
chain(parent, b1)
link(vi, 'ReturnValue', b1, 'Condition')
ga = g.pure(ARR + 'Array_Get')
g.getv('Attacks', ga, 'TargetArray')
g.getv('CurrentAttackIndex', ga, 'Index')
brk, f = break_attack(g, ga, 'Item')
mi = g.pure(ARR + 'Array_Find')
g.getv('SkillIds', mi, 'TargetArray')
link(brk, f('AttackId'), mi, 'ItemToFind')
ge = g.pure(KML + 'GreaterEqual_IntInt', B=0)
link(mi, 'ReturnValue', ge, 'A')
b2 = g.branch()
link(b1, 'then', b2, 'execute')
link(ge, 'ReturnValue', b2, 'Condition')
gl = g.pure(ARR + 'Array_Get')
g.getv('SkillLocks', gl, 'TargetArray')
link(mi, 'ReturnValue', gl, 'Index')
# phase 2: shorter lock (user 2026-11-15 '모든 보스 2페이즈에 다른 스킬 사용 불가 시간 조금씩 줄이기')
sc = g.pure(KML + 'SelectFloat', B=1.0)
g.getv('Phase2LockScale', sc, 'A')
g.getv('bPhase2', sc, 'bPickA')
ml = g.pure(KML + 'Multiply_DoubleDouble')
link(gl, 'Item', ml, 'A')
link(sc, 'ReturnValue', ml, 'B')
ad = g.pure(KML + 'Add_DoubleDouble')
link(now(g), 'ReturnValue', ad, 'A')
link(ml, 'ReturnValue', ad, 'B')
sl = g.set('LockUntil')
link(b2, 'then', sl, 'execute')
link(ad, 'ReturnValue', sl, 'LockUntil')
gate_all(g, sl, 'then', lambda g, fi: (g.get('LockUntil'), 'LockUntil'))
bb.check_pending()

B.compile_blueprint(boss)
err = bb.errors(boss)
need(not err, 'compile errors: ' + str(err))
need(u.EditorAssetLibrary.save_loaded_asset(boss, False), 'save')
log('done')
