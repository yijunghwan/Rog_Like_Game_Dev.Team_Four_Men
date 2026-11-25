"""Unreal Editor Python (editor closed): Arthur Backstab (blink behind) -> whirl slash walking at the player (2026-11-21, user
'기본 공격 말고 순간이동하는게 ... 자기를 중심으로 원반경에 칼질을 해대면서 플레이어 쪽으로 이동하는거로').
Also the hit flash (user '아서 피격시 흰색으로 안 바뀌는거 같아'): Arthur overrides Event On Damage Applied without a parent call,
so BP_EnemyBase.HitFlash never ran -> HitFlash is called first in Arthur's event.

BP_Boss_Arthur (AttackId stays 'Backstab': gates, Excel and the BlinkStrike body keep working):
  OnAttackWindupStart: the Backstab PrepBackstab call (circle on the player) -> circle telegraph WhirlRadius around Arthur (windup).
  OnAttackRelease: StartBackstab -> CastWhirl(Attack): WhirlAttack, WhirlHit 0 -> Evt_WhirlStart.
  Evt_WhirlStart: looping timer Evt_WhirlMove (WhirlMoveTick) kept in WhirlMoveTimer -> Evt_WhirlHit.
  Evt_WhirlHit: DamageCircleAt(WhirlAttack, Arthur, WhirlRadius) + orange circle flash -> WhirlHit + 1 -> again after
    WhirlInterval until WhirlHits, then the move timer is cleared.
  Evt_WhirlMove: player valid and farther than WhirlStopDistance (2D) -> SetActorLocation(+ dir * WhirlSpeed * WhirlMoveTick, sweep).
  Recovery (Excel) must cover WhirlHits * WhirlInterval (no other attack meanwhile).
  Old CastBackstab / StartBackstab / Evt_Backstab* stay in the graph unused (BackstabDistance is still used by the basic blink slash).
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

bb.TAG[0] = '[Whirl]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ArthurWhirlBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
REAL, INT = bb.T('real'), bb.T('int')
names = [str(v) for v in B.list_member_variable_names(art)]
need('WhirlRadius' not in names, 'already built')
ev = G.get_graph_editor(B.find_event_graph(art))
attack_t = bb.pin(bb.entry_of(bb.graph(art, 'CastFeathers')), 'Attack', True).get_pin_type()
probe = ev.add_call_function_node(KSL + 'K2_SetTimerDelegate')
handle_t = bb.pin(probe, 'ReturnValue', True).get_pin_type()
ev.remove_nodes([probe])
for n, t, d, e_ in (('WhirlRadius', REAL, 280, True), ('WhirlHits', INT, 8, True), ('WhirlInterval', REAL, 0.25, True),
                    ('WhirlSpeed', REAL, 450, True), ('WhirlStopDistance', REAL, 120, True), ('WhirlMoveTick', REAL, 0.03, True),
                    ('WhirlHit', INT, 0, False), ('WhirlAttack', attack_t, '', False), ('WhirlMoveTimer', handle_t, '', False)):
    bb.add_var(art, ev, n, t, d, 'Arthur', editable=e_)
for e_name in ('Evt_WhirlStart', 'Evt_WhirlHit', 'Evt_WhirlMove'):
    ev.add_custom_event_node(e_name)
bb.new_function(art, 'CastWhirl', (('Attack', attack_t),))
B.compile_blueprint(art)


def evn(name):
    return [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes()
            if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith(name)][0]


def self_loc(g):
    al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    return al


def swap_call(ed, old_title, make):
    """replace the single call node titled old_title: same exec in / out, new node from make(g, entry)."""
    olds = [n for n in ed.list_all_nodes() if bb.title(n).splitlines()[0].strip() == old_title]
    need(len(olds) == 1, f'{old_title}: {len(olds)}')
    old = olds[0]
    ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(old, 'execute').list_connected_pins()]
    outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(old, 'then', True).list_connected_pins()]
    p = old.get_node_pos()
    g = GB(ed, p.x, p.y + 250)
    first, last = make(g, bb.entry_of(ed))
    for n, pn in ins:
        link(n, pn, first, 'execute')
    for n, pn in outs:
        link(last, 'then', n, pn)
    ed.remove_nodes([old])


# ---- windup: circle around Arthur
def windup_tele(g, e):
    c = bb.show_tele(g, e, 'then', ART, 0, location=(self_loc(g), 'ReturnValue'), radius='WhirlRadius',
                     duration=(bb.windup_time(g, e, 'Attack', BASE), 'Result'), color='red')
    bb.pin(c, 'execute').break_pin_links()
    return c, c


swap_call(bb.graph(art, 'OnAttackWindupStart'), 'PrepBackstab', windup_tele)


# ---- release: CastWhirl
def cast_whirl(g, e):
    c = g.call(ART + '.CastWhirl')
    link(e, 'Attack', c, 'Attack')
    return c, c


swap_call(bb.graph(art, 'OnAttackRelease'), 'StartBackstab', cast_whirl)

ed = bb.graph(art, 'CastWhirl')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
s1 = g.set('WhirlAttack')
chain(e, s1)
link(e, 'Attack', s1, 'WhirlAttack')
s2 = g.set('WhirlHit')
lit(s2, 'WhirlHit', 0)
chain(s1, s2)
chain(s2, g.call(ART + '.Evt_WhirlStart'))

evg = G.get_graph_editor(B.find_event_graph(art))
# Evt_WhirlStart
g = GB(evg, 0, 40000)
es = evn('Evt_WhirlStart')
g._place(es, True)
tm = g.call(KSL + 'K2_SetTimerDelegate', bLooping=True)
chain(es, tm)
link(evn('Evt_WhirlMove'), 'OutputDelegate', tm, 'Delegate')
g.getv('WhirlMoveTick', tm, 'Time')
sh = g.set('WhirlMoveTimer')
chain(tm, sh)
link(tm, 'ReturnValue', sh, 'WhirlMoveTimer')
chain(sh, g.call(ART + '.Evt_WhirlHit'))

# Evt_WhirlHit
g = GB(evg, 0, 40800)
eh = evn('Evt_WhirlHit')
g._place(eh, True)
dc = g.call(BASE + '.DamageCircleAt')
chain(eh, dc)
g.getv('WhirlAttack', dc, 'Attack')
link(self_loc(g), 'ReturnValue', dc, 'Location')
g.getv('WhirlRadius', dc, 'Radius')
fl = bb.show_tele(g, dc, 'then', ART, 0, location=(self_loc(g), 'ReturnValue'), radius='WhirlRadius', duration=0.04, hold=0.1,
                  color='orange')
inc = g.set('WhirlHit')
chain(fl, inc)
ai = g.pure(KML + 'Add_IntInt', B=1)
g.getv('WhirlHit', ai, 'A')
link(ai, 'ReturnValue', inc, 'WhirlHit')
lt = g.pure(KML + 'Less_IntInt')
g.getv('WhirlHit', lt, 'A')
g.getv('WhirlHits', lt, 'B')
more = g.branch()
chain(inc, more)
link(lt, 'ReturnValue', more, 'Condition')
t2 = g.call(KSL + 'K2_SetTimerDelegate')
link(more, 'then', t2, 'execute')
link(eh, 'OutputDelegate', t2, 'Delegate')
g.getv('WhirlInterval', t2, 'Time')
ct = g.call(KSL + 'K2_ClearAndInvalidateTimerHandle')
link(more, 'else', ct, 'execute')
g.getv('WhirlMoveTimer', ct, 'Handle')

# Evt_WhirlMove
g = GB(evg, 0, 41600)
em = evn('Evt_WhirlMove')
g._place(em, True)
iv = g.macro('IsValid')
chain(em, iv, 'then', 'exec')
g.getv('TargetActor', iv, 'InputObject')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
me = self_loc(g)
d2 = g.pure(KML + 'Vector_Distance2D')
link(tl, 'ReturnValue', d2, 'V1')
link(me, 'ReturnValue', d2, 'V2')
far = g.pure(KML + 'Greater_DoubleDouble')
link(d2, 'ReturnValue', far, 'A')
g.getv('WhirlStopDistance', far, 'B')
br = g.branch()
link(iv, 'Is Valid', br, 'execute')
link(far, 'ReturnValue', br, 'Condition')
dv = g.pure(KML + 'Subtract_VectorVector')
link(tl, 'ReturnValue', dv, 'A')
link(me, 'ReturnValue', dv, 'B')
bv = g.pure(KML + 'BreakVector')
link(dv, 'ReturnValue', bv, 'InVec')
flat = g.pure(KML + 'MakeVector', Z=0.0)
link(bv, 'X', flat, 'X')
link(bv, 'Y', flat, 'Y')
nr = g.pure(KML + 'Normal')
link(flat, 'ReturnValue', nr, 'A')
step = g.pure(KML + 'Multiply_DoubleDouble')
g.getv('WhirlSpeed', step, 'A')
g.getv('WhirlMoveTick', step, 'B')
off = g.pure(KML + 'Multiply_VectorFloat')
link(nr, 'ReturnValue', off, 'A')
link(step, 'ReturnValue', off, 'B')
np_ = g.pure(KML + 'Add_VectorVector')
link(me, 'ReturnValue', np_, 'A')
link(off, 'ReturnValue', np_, 'B')
sl = g.call('/Script/Engine.Actor.K2_SetActorLocation', bSweep=True)
link(br, 'then', sl, 'execute')
link(np_, 'ReturnValue', sl, 'NewLocation')

# ---- hit flash: Arthur's On Damage Applied -> HitFlash first
evg = G.get_graph_editor(B.find_event_graph(art))
oda = [n for n in evg.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Damage Applied' in bb.title(n)]
need(len(oda) == 1, 'On Damage Applied event')
oda = oda[0]
need(not any('HitFlash' in bb.title(q.get_owning_node()) for q in bb.pin(oda, 'then', True).list_connected_pins()), 'flash already')
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(oda, 'then', True).list_connected_pins()]
bb.pin(oda, 'then', True).break_pin_links()
p = oda.get_node_pos()
g = GB(evg, p.x + 50, p.y - 250)
hf = g.call(BASE + '.HitFlash')
chain(oda, hf)
for n, pn in nxt:
    link(hf, 'then', n, pn)

bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
cdo = u.get_default_object(B.generated_class(art))
gce = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in gce + ['Evt_WhirlHit', 'Evt_WhirlMove']])
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f'[Whirl] done backup {bk}')
