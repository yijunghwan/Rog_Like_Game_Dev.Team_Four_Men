"""Unreal Editor Python (editor closed): Arthur basic slash warning after the blink (2026-11-16, user '아서 기본 베기가 순간이동한
후 전조 선이 나오게, 부채꼴 범위로 피해, 전조선도 부채꼴로').

BP_Boss_Arthur only, in place (backup). Re-run after fix_arthur_blink_slash.py + fix_arthur_melee_reach.py.
  OnAttackWindupStart: Slash PrepBackstab (circle on the player) removed -> no warning before the blink.
  CastSlash: entry -> Branch(bSlashStrikeNow)
     true  -> bSlashStrikeNow = false -> the old hit chain (MeleeReachAttack -> SpawnMeleeHitbox sector -> after images)
     false -> IsValid(Target) -> blink behind -> walking -> AimAtTarget -> PendingSlashAttack = Attack
              -> ShowSectorTelegraph(MeleeReachAttack(Attack)) (fan: ArthurMeleeReach x HalfAngle) -> timer ArthurSlashTele 0.4
  Evt_BlinkSlashHit: ClearAttackTelegraph -> bSlashStrikeNow = true -> CastSlash(PendingSlashAttack).
  Groggy cancel list += Evt_BlinkSlashHit.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurSlashTele]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurSlashTeleBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
ATTACK_T = bb.pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
need('bSlashStrikeNow' not in [str(v) for v in B.list_member_variable_names(art)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(art))
bb.add_var(art, ev, 'bSlashStrikeNow', bb.T('bool'), 'false', 'Arthur', editable=False)
bb.add_var(art, ev, 'PendingSlashAttack', ATTACK_T, '', 'Arthur', editable=False)
bb.add_var(art, ev, 'ArthurSlashTele', bb.T('real'), 0.4, 'Arthur', editable=True)
ev.add_custom_event_node('Evt_BlinkSlashHit')
B.compile_blueprint(art)

# ---------------------------------------------------------------- windup: drop the pre-blink circle
ws = bb.graph(art, 'OnAttackWindupStart')
pbs = [n for n in ws.list_all_nodes() if bb.title(n).splitlines()[0].strip() == 'PrepBackstab'
       and any('Branch' in bb.title(q.get_owning_node()) for q in bb.pin(n, 'execute').list_connected_pins())]
# the Slash branch one: its Branch compares with 'Slash' -> pick the PrepBackstab whose exec comes from the Slash branch
slash_pb = None
for n in pbs:
    br = bb.pin(n, 'execute').list_connected_pins()[0].get_owning_node()
    # name_dispatch order starts with 'Slash': its Branch is the one fed straight from the function entry
    srcs = [q.get_owning_node() for q in bb.pin(br, 'execute').list_connected_pins()]
    if any(s.get_class().get_name() == 'K2Node_FunctionEntry' for s in srcs):
        slash_pb = n
need(slash_pb, 'Slash PrepBackstab in windup')
ins = list(bb.pin(slash_pb, 'execute').list_connected_pins())
outs = list(bb.pin(slash_pb, 'then', True).list_connected_pins())
for i in ins:
    for o in outs:
        link(i.get_owning_node(), str(i.get_pin_name()), o.get_owning_node(), str(o.get_pin_name()))
ws.remove_nodes([slash_pb])

# ---------------------------------------------------------------- CastSlash
ed = bb.graph(art, 'CastSlash')
e = bb.entry_of(ed)
first = list(bb.pin(e, 'then', True).list_connected_pins())
need(len(first) == 1, 'CastSlash entry chain')
aim = [n for n in ed.list_all_nodes() if 'AimAtTarget' in bb.title(n).replace(' ', '')]
need(len(aim) == 1, 'CastSlash AimAtTarget')
aim = aim[0]
hit_start = list(bb.pin(aim, 'then', True).list_connected_pins())
need(len(hit_start) == 1, 'hit chain after aim')
hs = (hit_start[0].get_owning_node(), str(hit_start[0].get_pin_name()))
p = e.get_node_pos()
g = GB(ed, p.x + 60, p.y - 600)
br = g.branch()
bb.pin(e, 'then', True).break_pin_links()
link(e, 'then', br, 'execute')
g.getv('bSlashStrikeNow', br, 'Condition')
off = g.set('bSlashStrikeNow')
lit(off, 'bSlashStrikeNow', False)
link(br, 'then', off, 'execute')
link(off, 'then', *hs)
link(br, 'else', first[0].get_owning_node(), str(first[0].get_pin_name()))
p = aim.get_node_pos()
g = GB(ed, p.x + 300, p.y + 500)
bb.pin(aim, 'then', True).break_pin_links()
sp = g.set('PendingSlashAttack')
link(aim, 'then', sp, 'execute')
link(e, 'Attack', sp, 'PendingSlashAttack')
mr = g.call(ART + '.MeleeReachAttack')
chain(sp, mr)
link(e, 'Attack', mr, 'Attack')
st = g.call(BASE + '.ShowSectorTelegraph')
chain(mr, st)
link(mr, 'Out', st, 'Attack')
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(st, tm)
cd = g.node(g.find_action('createevent'), False)
B.set_create_delegate_function(cd, 'Evt_BlinkSlashHit')
link(cd, 'OutputDelegate', tm, 'Delegate')
g.getv('ArthurSlashTele', tm, 'Time')

# ---------------------------------------------------------------- Evt_BlinkSlashHit
ev = G.get_graph_editor(B.find_event_graph(art))
eb = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_BlinkSlashHit'][0]
g = GB(ev, 0, -3000)
eb.set_node_pos(u.IntPoint(g.x, g.y))
cl = g.call(BASE + '.ClearAttackTelegraph')
chain(eb, cl)
on = g.set('bSlashStrikeNow')
lit(on, 'bSlashStrikeNow', True)
chain(cl, on)
cs = g.call(ART + '.CastSlash')
chain(on, cs)
g.getv('PendingSlashAttack', cs, 'Attack')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors: ' + str(bb.errors(art)))
cdo = u.get_default_object(B.generated_class(art))
names = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
if 'Evt_BlinkSlashHit' not in names:
    cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in names + ['Evt_BlinkSlashHit']])
B.compile_blueprint(art)
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[ArthurSlashTele] done, backup {bk}')
