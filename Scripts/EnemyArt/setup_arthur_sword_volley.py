"""Unreal Editor Python (editor closed): Arthur new skill SwordVolley (2026-11-21, user '맵 랜덤 위치에 검이 0.1초 정도 마다
검이 소환되서 소환된 순서대로 플레이어쪽으로 발사되는 느낌의 스킬').

BP_Boss_Arthur:
  CastSwordVolley(Attack): SwordAttack = Attack, counters 0, VolleyPoints cleared, VolleyCenter = GetRoomCenter(HomeLocation)
    -> Evt_VolleySpawn now, Evt_VolleyFire after VolleyAim.
  Evt_VolleySpawn: random point in the room (centre +- (RoomHalf - VolleyEdgeMargin)) -> VolleyPoints, hovering BP_ArthurSword there
    (speed 1, no Source = harmless, life VolleyAim, facing the player) -> next after VolleyInterval until VolleyCount.
  Evt_VolleyFire: point VolleyPoints[fired] -> flying BP_ArthurSword (Source = Arthur) aimed at the player NOW, VolleySpeed /
    VolleyDistance -> next after VolleyInterval. So every sword waits VolleyAim and they fly in spawn order.
  OnAttackRelease: Branch(AttackId == SwordVolley) -> CastSwordVolley, in front of the existing dispatch.
  Attack SwordVolley (copy of Feathers): range 0-3000, cooldown 10, windup 0.9, recovery 1.6, coef 0.6, no telegraph;
  skill gate first use 8 s, lock 1.5. GroggyCancelEvents + Evt_VolleySpawn / Evt_VolleyFire.
  Body: SkillAnimSwordVolleyR/L = the SwordRain summon bodies (P1), P2 swap added to OnPhase2Start.
Also reverts the 11-21 'Source = Self' on the Feathers HOVER sword (by design harmless; only its location clamp stays).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, TRACK, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SwordVolley]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/SwordVolleyBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
SWORD = B.generated_class(bb.load(BPS + 'Final/BP_ArthurSword'))
FBR = '/Game/Game/Art/Characters/Enemies/Final/Arthur/Flipbooks/'
VEC = bb.types()
REAL, INT = bb.T('real'), bb.T('int')
names = [str(v) for v in B.list_member_variable_names(art)]
need('VolleyCount' not in names, 'already built')

# ---------------------------------------------------------------- revert: feathers hover sword has no Source again
ev = G.get_graph_editor(B.find_event_graph(art))
hov = [n for n in ev.list_all_nodes() if 'ArthurSword' in bb.title(n).replace(' ', '') and n.find_input_pin('speed').is_valid()
       and str(n.find_input_pin('speed').get_pin_value()) in ('1.0', '1', '1.000000') and n.find_input_pin('Source').list_connected_pins()]
need(len(hov) == 1, 'feathers hover sword with Source: ' + str(len(hov)))
hov[0].find_input_pin('Source').break_pin_links()

# ---------------------------------------------------------------- vars / events / function
attack_t = bb.pin(bb.entry_of(bb.graph(art, 'CastFeathers')), 'Attack', True).get_pin_type()
for n, t, d, e_ in (('VolleyCount', INT, 15, True), ('VolleyInterval', REAL, 0.1, True), ('VolleyAim', REAL, 0.8, True),
                    ('VolleySpeed', REAL, 1600, True), ('VolleyDistance', REAL, 3000, True), ('VolleyEdgeMargin', REAL, 200, True),
                    ('VolleySpawned', INT, 0, False), ('VolleyFired', INT, 0, False), ('VolleyPoints', B.get_array_type(VEC), '', False),
                    ('VolleyCenter', VEC, '', False)):
    bb.add_var(art, ev, n, t, d, 'Arthur', editable=e_)
ev.add_custom_event_node('Evt_VolleySpawn')
ev.add_custom_event_node('Evt_VolleyFire')
bb.new_function(art, 'CastSwordVolley', (('Attack', attack_t),))
B.compile_blueprint(art)


def evn(name):
    return [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes()
            if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith(name)][0]


def aim_at_player(g, from_src):
    """normalized XY direction from from_src to the player (pure)."""
    tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    g.getv('TargetActor', tl, 'self')
    d = g.pure(KML + 'Subtract_VectorVector')
    link(tl, 'ReturnValue', d, 'A')
    link(from_src[0], from_src[1], d, 'B')
    b = g.pure(KML + 'BreakVector')
    link(d, 'ReturnValue', b, 'InVec')
    mv = g.pure(KML + 'MakeVector', Z=0.0)
    link(b, 'X', mv, 'X')
    link(b, 'Y', mv, 'Y')
    nr = g.pure(KML + 'Normal')
    link(mv, 'ReturnValue', nr, 'A')
    return (nr, 'ReturnValue')


def timer(g, prev, prev_pin, event, time_var):
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(prev, prev_pin, tm, 'execute')
    link(event, 'OutputDelegate', tm, 'Delegate')
    g.getv(time_var, tm, 'Time')
    return tm


# CastSwordVolley
ed = bb.graph(art, 'CastSwordVolley')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
s1 = g.set('SwordAttack')
chain(e, s1)
link(e, 'Attack', s1, 'SwordAttack')
prev = s1
for v in ('VolleySpawned', 'VolleyFired'):
    s = g.set(v)
    lit(s, v, 0)
    chain(prev, s)
    prev = s
clr = g.call(ARR + 'Array_Clear')
chain(prev, clr)
g.getv('VolleyPoints', clr, 'TargetArray')
rp = g.call(ART + '.RandomArenaPoint')
chain(clr, rp)
gc = g.call(BOSS + '.GetRoomCenter')
chain(rp, gc)
g.getv('HomeLocation', gc, 'Fallback')
sc = g.set('VolleyCenter')
chain(gc, sc)
link(gc, 'Center', sc, 'VolleyCenter')
cs = g.call(ART + '.Evt_VolleySpawn')   # the fire timer is started from the event graph (first spawn): a function graph
chain(sc, cs)                            # cannot link an event-graph event's delegate pin

# Evt_VolleySpawn
evg = G.get_graph_editor(B.find_event_graph(art))
g = GB(evg, 0, 30000)
es = evn('Evt_VolleySpawn')
g._place(es, True)
tv = g.macro('IsValid')
chain(es, tv, 'then', 'exec')
g.getv('TargetActor', tv, 'InputObject')
cb = g.pure(KML + 'BreakVector')
g.getv('VolleyCenter', cb, 'InVec')
mv = g.pure(KML + 'MakeVector')
for ax, half in (('X', 'RoomHalfX'), ('Y', 'RoomHalfY')):
    h = g.pure(KML + 'Subtract_DoubleDouble')
    g.getv(half, h, 'A')
    g.getv('VolleyEdgeMargin', h, 'B')
    ng = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
    link(h, 'ReturnValue', ng, 'A')
    r = g.pure(KML + 'RandomFloatInRange')
    link(ng, 'ReturnValue', r, 'Min')
    link(h, 'ReturnValue', r, 'Max')
    s = g.pure(KML + 'Add_DoubleDouble')
    link(cb, ax, s, 'A')
    link(r, 'ReturnValue', s, 'B')
    link(s, 'ReturnValue', mv, ax)
z = g.pure(KML + 'Add_DoubleDouble', B=36.0)
g.getv('HomeFloorZ', z, 'A')
link(z, 'ReturnValue', mv, 'Z')
ad = g.call(ARR + 'Array_Add')
link(tv, 'Is Valid', ad, 'execute')
g.getv('VolleyPoints', ad, 'TargetArray')
link(mv, 'ReturnValue', ad, 'NewItem')
lastp = g.pure(ARR + 'Array_Get')          # the point just added (index = Spawned)
g.getv('VolleyPoints', lastp, 'TargetArray')
g.getv('VolleySpawned', lastp, 'Index')
pt = (lastp, bb.output_pins(lastp)[0])
hs = g.spawn(SWORD)
chain(ad, hs)
hm = g.pure(KML + 'MakeTransform')
link(pt[0], pt[1], hm, 'Location')
link(hm, 'ReturnValue', hs, 'SpawnTransform')
lit(hs, 'CollisionHandlingOverride', 'AlwaysSpawn')
g.getv('SwordAttack', hs, 'Attack')
link(*aim_at_player(g, pt), hs, 'Facing')
lit(hs, 'speed', 1.0)
g.getv('VolleyAim', hs, 'MaxDistance')
lit(hs, 'BurnCoef', 0.0)
t1 = g.call(TRACK)
chain(hs, t1)
link(g.self_(), 'self', t1, 'Source')
link(hs, 'ReturnValue', t1, 'Effect')
inc = g.set('VolleySpawned')
chain(t1, inc)
ai = g.pure(KML + 'Add_IntInt', B=1)
g.getv('VolleySpawned', ai, 'A')
link(ai, 'ReturnValue', inc, 'VolleySpawned')
first = g.pure(KML + 'EqualEqual_IntInt', B=1)
g.getv('VolleySpawned', first, 'A')
fb_ = g.branch()
chain(inc, fb_)
link(first, 'ReturnValue', fb_, 'Condition')
ft = timer(g, fb_, 'then', evn('Evt_VolleyFire'), 'VolleyAim')   # first sword up -> firing starts VolleyAim later
lt = g.pure(KML + 'Less_IntInt')
g.getv('VolleySpawned', lt, 'A')
g.getv('VolleyCount', lt, 'B')
more = g.branch()
link(ft, 'then', more, 'execute')
link(fb_, 'else', more, 'execute')
link(lt, 'ReturnValue', more, 'Condition')
timer(g, more, 'then', es, 'VolleyInterval')

# Evt_VolleyFire
g = GB(evg, 0, 31600)
ef = evn('Evt_VolleyFire')
g._place(ef, True)
ln = g.pure(ARR + 'Array_Length')
g.getv('VolleyPoints', ln, 'TargetArray')
has = g.pure(KML + 'Less_IntInt')
g.getv('VolleyFired', has, 'A')
link(ln, 'ReturnValue', has, 'B')
okb = g.branch()
chain(ef, okb)
link(has, 'ReturnValue', okb, 'Condition')
fp = g.pure(ARR + 'Array_Get')
g.getv('VolleyPoints', fp, 'TargetArray')
g.getv('VolleyFired', fp, 'Index')
fpt = (fp, bb.output_pins(fp)[0])
tv2 = g.pure(KSL + 'IsValid')
g.getv('TargetActor', tv2, 'Object')
sel = g.pure(KML + 'SelectVector', B='1,0,0')
link(*aim_at_player(g, fpt), sel, 'A')
link(tv2, 'ReturnValue', sel, 'bPickA')
fs = g.spawn(SWORD)
link(okb, 'then', fs, 'execute')
fm = g.pure(KML + 'MakeTransform')
link(fpt[0], fpt[1], fm, 'Location')
link(fm, 'ReturnValue', fs, 'SpawnTransform')
lit(fs, 'CollisionHandlingOverride', 'AlwaysSpawn')
g.getv('SwordAttack', fs, 'Attack')
link(g.self_(), 'self', fs, 'Source')
link(sel, 'ReturnValue', fs, 'Facing')
g.getv('VolleySpeed', fs, 'speed')
g.getv('VolleyDistance', fs, 'MaxDistance')
lit(fs, 'BurnCoef', 0.0)
t2 = g.call(TRACK)
chain(fs, t2)
link(g.self_(), 'self', t2, 'Source')
link(fs, 'ReturnValue', t2, 'Effect')
inc2 = g.set('VolleyFired')
chain(t2, inc2)
ai2 = g.pure(KML + 'Add_IntInt', B=1)
g.getv('VolleyFired', ai2, 'A')
link(ai2, 'ReturnValue', inc2, 'VolleyFired')
lt2 = g.pure(KML + 'Less_IntInt')
g.getv('VolleyFired', lt2, 'A')
g.getv('VolleyCount', lt2, 'B')
more2 = g.branch()
chain(inc2, more2)
link(lt2, 'ReturnValue', more2, 'Condition')
timer(g, more2, 'then', ef, 'VolleyInterval')

# ---------------------------------------------------------------- OnAttackRelease dispatch
ed = bb.graph(art, 'OnAttackRelease')
en = bb.entry_of(ed)
old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(en, 'then', True).list_connected_pins()]
bb.pin(en, 'then', True).break_pin_links()
p = en.get_node_pos()
g = GB(ed, p.x + 200, p.y - 500)
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(en, 'Attack', brk, bb.input_pins(brk)[0])
aidp = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
eq = g.pure(KML + 'EqualEqual_NameName', B='SwordVolley')
link(brk, aidp, eq, 'A')
br = g.branch()
link(en, 'then', br, 'execute')
link(eq, 'ReturnValue', br, 'Condition')
cv = g.call(ART + '.CastSwordVolley')
link(br, 'then', cv, 'execute')
link(en, 'Attack', cv, 'Attack')
for tn, tp in old:
    link(br, 'else', tn, tp)
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))

# ---------------------------------------------------------------- attack data + gates + cancel list
cdo = u.get_default_object(B.generated_class(art))
atks = list(cdo.get_editor_property('Attacks'))
feat = [a for a in atks if str(a.get_editor_property('AttackId')) == 'Feathers']
need(len(feat) == 1, 'Feathers attack as template')
tmpl = feat[0].export_text()
new = cdo.get_editor_property('Attacks')[0]
need(new.import_text(bb.make_attack(tmpl, AttackId='SwordVolley', MinRange=0.0, MaxRange=3000.0, Cooldown=10.0, WindupSeconds=0.9,
                                    RecoverySeconds=1.6, AttackPowerCoef=0.6, HalfAngle=0.0, bShowTelegraph=False)), 'import attack')
atks.append(new)
atks.sort(key=lambda a: -float(a.get_editor_property('Cooldown')))
cdo.set_editor_property('Attacks', atks)
for k, v in (('SkillIds', u.Name('SwordVolley')), ('SkillFirstDelays', 8.0), ('SkillLocks', 1.5)):
    arr = list(cdo.get_editor_property(k))
    arr.append(v)
    cdo.set_editor_property(k, arr)
gce = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in gce + ['Evt_VolleySpawn', 'Evt_VolleyFire'] if True])
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f"[SwordVolley] done attacks={[str(a.get_editor_property('AttackId')) for a in cdo.get_editor_property('Attacks')]} "
              f"gates={[str(x) for x in cdo.get_editor_property('SkillIds')]} backup {bk}")
