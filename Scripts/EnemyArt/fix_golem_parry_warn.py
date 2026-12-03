"""Unreal Editor Python (editor closed), 2026-12-01 user '거대 골렘 기사가 맞고 패링을 할 때 전조 보여주고 잠깐 피할 시간은 주고 기절 시전해'.
BP_GiantStoneGolem DoParry used to hit at once (SetAttackAnim GuardHit -> bParried -> SpawnMeleeHitbox(stun) -> ShieldShock FX).
Now:
  DoParry: SetAttackAnim(GuardHit) -> bParried -> ShowSectorTelegraph(ParryWarnAttack()) -> timer Evt_ParryStrike after ParryWarn.
  ParryWarnAttack (new pure-ish function): GuardAttack copied with bShowTelegraph = true and WindupSeconds = ParryWarn, so the
  sector telegraph (same range / angle as the stun hit) shows for exactly the warning time even though mob telegraphs are off.
  Evt_ParryStrike: not dead -> ClearAttackTelegraph -> the old SpawnMeleeHitbox(GuardAttack, 0.2, ParryStunDuration) -> ShieldShock FX.
ParryWarn = 0.5 s (editable).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ParryWarn]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ParryWarnBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_GiantStoneGolem.uasset', bk)
GETHC = '/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent'
ISDEAD = '/Script/Action_RogueLike.ARHealthComponent.IsDead'


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


gg = bb.load(BPS + 'Ch3/BP_GiantStoneGolem')
EB = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
GC = bb.cls_path(gg)
ev = G.get_graph_editor(B.find_event_graph(gg))
need('ParryWarn' not in [str(v) for v in B.list_member_variable_names(gg)], 'already built')
bb.add_var(gg, ev, 'ParryWarn', bb.T('real'), 0.5, 'Guard', editable=True)
ev.add_custom_event_node('Evt_ParryStrike')
ev.add_custom_event_node('Evt_ParryWarn')
B.compile_blueprint(gg)
st = u.load_object(None, '/Game/Game/Objects/Characters/Enemies/Data/S_EnemyAttack.S_EnemyAttack')
need(st, 'S_EnemyAttack struct')
ed = bb.new_function(gg, 'ParryWarnAttack', outputs=(('Out', bb.struct_t(st)),))
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
brk = g.node(g.find_action('break', 'enemyattack'), False)
g.getv('GuardAttack', brk, bb.input_pins(brk)[0])
mk = g.node(g.find_action('make', 'enemyattack'), False)
copied = 0
for pn in bb.output_pins(brk):
    if pn in bb.input_pins(mk):
        if pn.startswith('bShowTelegraph'):
            lit(mk, pn, True)
        elif pn.startswith('WindupSeconds'):
            g.getv('ParryWarn', mk, pn)
        else:
            link(brk, pn, mk, pn)
            copied += 1
need(copied >= 6, f'copied only {copied}')
ret = g._place(bb.result_of(ed), True)
link(e, 'then', ret, 'execute')
link(mk, bb.output_pins(mk)[0], ret, 'Out')
B.compile_blueprint(gg)

# DoParry: keep SetAttackAnim + Set bParried, move hitbox + FX to Evt_ParryStrike
ed = bb.graph(gg, 'DoParry')
nodes = ed.list_all_nodes()
sp = [n for n in nodes if t(n) == 'SpawnMeleeHitbox'][0]
fx = [n for n in nodes if t(n) == 'PlayAttackFX'][0]
sb = [q.get_owning_node() for q in bb.pin(sp, 'execute').list_connected_pins()][0]   # Set bParried
need('bParried' in t(sb), 'Set bParried before the hitbox')
keep = {}
for pn in bb.input_pins(fx):
    if pn not in ('execute', 'self'):
        keep[pn] = str(bb.pin(fx, pn).get_pin_value())
ed.remove_nodes([sp, fx])
B.compile_blueprint(gg)
ed = bb.graph(gg, 'DoParry')
sb = [n for n in ed.list_all_nodes() if 'bParried' in t(n) and n.get_class().get_name() == 'K2Node_VariableSet'][0]
g = GB(ed, sb.get_node_pos().x + 300, sb.get_node_pos().y)
cw = g.call(GC + '.Evt_ParryWarn')
chain(sb, cw)
B.compile_blueprint(gg)
ev = G.get_graph_editor(B.find_event_graph(gg))
ew = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_ParryWarn'][0]
go = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_ParryStrike'][0]
g = GB(ev, 0, 41000)
g._place(ew, True)
pw = g.call(GC + '.ParryWarnAttack')
link(ew, 'then', pw, 'execute')
sst = g.call(EB + '.ShowSectorTelegraph')
link(pw, 'Out', sst, 'Attack')
chain(pw, sst)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(sst, tm)
link(go, 'OutputDelegate', tm, 'Delegate')
g.getv('ParryWarn', tm, 'Time')
# Evt_ParryStrike body
ev = G.get_graph_editor(B.find_event_graph(gg))
go = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_ParryStrike'][0]
g = GB(ev, 0, 42000)
g._place(go, True)
hc = g.pure(GETHC)
link(g.self_(), 'self', hc, 'self')
dd = g.pure(ISDEAD)
link(hc, 'ReturnValue', dd, 'self')
br = g.branch()
link(go, 'then', br, 'execute')
link(dd, 'ReturnValue', br, 'Condition')
cl = g.call(EB + '.ClearAttackTelegraph')
link(br, 'else', cl, 'execute')
hb = g.call(EB + '.SpawnMeleeHitbox', Lifetime=0.2)
g.getv('GuardAttack', hb, 'Attack')
g.getv('ParryStunDuration', hb, 'StunDuration')
chain(cl, hb)
pf = g.call(EB + '.PlayAttackFX')
FXP = '/Game/Game/Art/Characters/Enemies/Ch3/GiantGolemKnight/FX/'
lit(pf, 'Right', u.load_asset(FXP + 'FB_GiantGolemKnight_ShieldShock_R'))
lit(pf, 'Left', u.load_asset(FXP + 'FB_GiantGolemKnight_ShieldShock_L'))
lit(pf, 'Depth', -0.4)
lit(pf, 'bAttach', False)
chain(hb, pf)
bb.check_pending()
B.compile_blueprint(gg)
need(not bb.errors(gg), 'errors ' + str(bb.errors(gg)))
need(u.EditorAssetLibrary.save_loaded_asset(gg, False), 'save')
u.log_warning(f'[ParryWarn] telegraph {0.5}s then stun, FX pins {keep} backup {bk}')
