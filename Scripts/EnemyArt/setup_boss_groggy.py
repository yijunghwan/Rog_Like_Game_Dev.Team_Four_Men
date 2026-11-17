"""Unreal Editor Python (editor closed): boss groggy gauge (2026-11-14, user: '그로기 너가 적당히 넣어줘').

BP_BossBase only (in place, backup first). No C++ / BP_EnemyBase / AI loop changes.
  * StaggerComponent.bUseGroggyGauge = true on the BP_BossBase CDO (children inherit).
  * New vars (category Boss): GroggyStunTime 3.0 (Instance Editable), GaugeGroggyTimer (TimerHandle).
  * Event On Groggy Gauge Depleted (C++ only notifies, no auto stun):
      IsDead? -> nothing
      phase-2 groggy running (IsTimerActive GroggyTimer)? -> ResetGroggyGauge(-1) (no double groggy)
      else ApplyCrowdControl(Self, Stun, GroggyStunTime, not tenacity) -> timer Evt_EndGaugeGroggy (GroggyStunTime)
  * Evt_EndGaugeGroggy -> StaggerComponent.ResetGroggyGauge(-1) (refills and unlocks the gauge).
Gauge numbers (MaxGroggy / GroggyRecoveryDelay / GroggyRecoveryPerSecond) are per-boss BaseStats (apply_enemy_balance.py).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, COMBAT, BPS, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Groggy]'
P = Path(u.Paths.project_dir()).resolve()
SRC = P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.uasset'
bk = P / ('Saved/GroggyBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(SRC, bk)
log('backup ' + str(bk))

boss = bb.load(BPS + 'Base/BP_BossBase')
BOSS = bb.cls_path(boss)
ev = G.get_graph_editor(B.find_event_graph(boss))
need(not [n for n in ev.list_all_nodes() if bb.title(n).startswith('Evt_EndGaugeGroggy')], 'already built')

TIMER_T = bb.struct_t(u.TimerHandle.static_struct())
bb.add_var(boss, ev, 'GroggyStunTime', bb.T('real'), 3.0, 'Boss', editable=True)
bb.add_var(boss, ev, 'GaugeGroggyTimer', TIMER_T, '', 'Boss', editable=False)
ev.add_custom_event_node('Evt_EndGaugeGroggy')
dep = B.add_event_override(boss, 'ReceiveGroggyGaugeDepleted', u.IntPoint(0, 4000))
need(dep, 'event ReceiveGroggyGaugeDepleted')
B.compile_blueprint(boss)
ev = G.get_graph_editor(B.find_event_graph(boss))


def find(prefix):
    m = [n for n in ev.list_all_nodes() if bb.title(n).startswith(prefix)]
    need(m, prefix)
    return m[0]


dep = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Groggy' in bb.title(n)][0]
end = find('Evt_EndGaugeGroggy')

# depleted -> not dead -> not in phase groggy -> stun + end timer
g = GB(ev, 0, 4000)
g._place(dep, True)
hc = g.pure('/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent')
dead = g.pure('/Script/Action_RogueLike.ARHealthComponent.IsDead')
link(hc, 'ReturnValue', dead, 'self')
b1 = g.branch()
chain(dep, b1)
link(dead, 'ReturnValue', b1, 'Condition')
act = g.pure(KSL + 'K2_IsTimerActiveHandle')
g.getv('GroggyTimer', act, 'Handle')
b2 = g.branch()
link(b1, 'else', b2, 'execute')
link(act, 'ReturnValue', b2, 'Condition')
sc = g.pure('/Script/Action_RogueLike.ARBaseCharacter.GetStaggerComponent')
rs = g.call('/Script/Action_RogueLike.ARStaggerComponent.ResetGroggyGauge')
lit(rs, 'NewCurrentValue', -1.0)
link(sc, 'ReturnValue', rs, 'self')
link(b2, 'then', rs, 'execute')
g.row(g.x - 320, 4500)
cc = g.call(COMBAT + 'ApplyCrowdControl', CCType='Stun', bAffectedByTenacity=False)
link(b2, 'else', cc, 'execute')
link(g.self_(), 'self', cc, 'Target')
g.getv('GroggyStunTime', cc, 'Duration')
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(cc, tm)
link(end, 'OutputDelegate', tm, 'Delegate')
g.getv('GroggyStunTime', tm, 'Time')
st = g.set('GaugeGroggyTimer')
chain(tm, st)
link(tm, 'ReturnValue', st, 'GaugeGroggyTimer')

# end -> refill gauge (also unlocks it)
g.row(0, 5000)
g._place(end, True)
sc2 = g.pure('/Script/Action_RogueLike.ARBaseCharacter.GetStaggerComponent')
rs2 = g.call('/Script/Action_RogueLike.ARStaggerComponent.ResetGroggyGauge')
lit(rs2, 'NewCurrentValue', -1.0)
link(sc2, 'ReturnValue', rs2, 'self')
chain(end, rs2)
bb.check_pending()

B.compile_blueprint(boss)
cdo = u.get_default_object(B.generated_class(boss))
stc = cdo.get_editor_property('stagger_component')
stc.set_editor_property('bUseGroggyGauge', True)
B.compile_blueprint(boss)
err = bb.errors(boss)
need(not err, 'compile errors: ' + str(err))
need(u.EditorAssetLibrary.save_loaded_asset(boss, False), 'save')
log('done; bUseGroggyGauge=' + str(stc.get_editor_property('bUseGroggyGauge')))
