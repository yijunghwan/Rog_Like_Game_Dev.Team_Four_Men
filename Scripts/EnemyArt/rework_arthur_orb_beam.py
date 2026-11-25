"""Unreal Editor Python (editor closed): Arthur 2026-11-24 (user):
 '난무 아예 없애고'
 '안전지대 폭발은 ... 점점 구체를 키우면서 에너지를 모으고 그동안 가만히 있으면서 차징, 차징이 다 끝나면 맵 중간에 투척하고 거기서 폭발 ...
  1회 ... 전조가 3, 4초 길고 유지 시간도 5초정도 ... 플레이어 화면에는 섬광이 터지듯이 흰색으로 싹 덮는 느낌'
 '새로운 스킬 2페이즈에만 사용 ... 아서의 중점으로 레이저 발사, 전조때 잠깐 기 모으고 발사, 시전 중 이동은 하지 않고 플레이어 방향으로
  일정 속도로 회전'

1) Flurry: attack + skill gate entry removed (graph leftovers: clean_boss_graphs.py, DISPATCH / RETIRED lists updated there).
2) SafeBlast = charged orb (same safe zones / damage ticks, one round):
   Evt_SafeRound, after the telegraphs: SafeStart = now, orb = BP_EnemyLoopFX(LoopFB FB_Arthur_CrescentCharge) above Arthur,
     looping timer Evt_SafeOrb (SafeOrbTick).
   Evt_SafeOrb: t = now - SafeStart, charge = SafeWarn - SafeThrowTime.
     t < charge: orb scale = lerp(SafeOrbStartScale, SafeOrbEndScale, t / charge), orb at Arthur + (0, 0, SafeOrbHeight)
     else: orb flies to the room centre: lerp(above Arthur, SafeCenter, (t - charge) / SafeThrowTime).
   Evt_SafeBlast first: clear the orb timer, destroy the orb, player camera StartCameraFade(1 -> 0, SafeFlashTime, white).
   CDO: SafeRounds 1, SafeWarn 3.5, SafeTicks 11 (0..5 s every 0.5 s). Attack recovery = SafeWarn + 0.2 (still while charging).
3) EnergyBeam (phase 2 only): new Final/BP_ArthurBeam = copy of Ch3/BP_CoreLaser whose tick turns Dir toward the player by at
   most RotateSpeed (deg/s) instead of spinning. Windup: CrescentCharge on the body. Release: CastEnergyBeam -> BP_ArthurBeam at
   Arthur (StartDirection = AttackDirection, BeamLength / BeamWidth / BeamWarn / BeamActive / BeamTurnRate / BeamCoef).
   Recovery = BeamWarn + BeamActive + 0.2 (Arthur does not move). Gate first use 9999 + OnPhase2Start writes LastAttackTimes like
   SafeBlast (usable BeamP2Delay after phase 2 starts).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, GPS, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[OrbBeam]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/OrbBeamBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
ACT = '/Script/Engine.Actor.'
MAPLIB = '/Script/Engine.BlueprintMapLibrary.'
REAL, INT = bb.T('real'), bb.T('int')
FXC = B.generated_class(bb.load(BPS + 'Base/BP_EnemyLoopFX'))
CHARGE = u.load_asset('/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/FB_Arthur_CrescentCharge')
need(CHARGE, 'charge flipbook')

# ================================================================ BP_ArthurBeam (copy of the core laser, turning toward the player)
BEAM = BPS + 'Final/BP_ArthurBeam'
need(not A.does_asset_exist(BEAM), 'BP_ArthurBeam exists')
need(A.duplicate_asset(BPS + 'Ch3/BP_CoreLaser', BEAM), 'duplicate laser')
beam = bb.load(BEAM)
lev = G.get_graph_editor(B.find_event_graph(beam))
sa = [n for n in lev.list_all_nodes() if bb.title(n).splitlines()[0].strip() == 'Set Angle']
need(len(sa) == 1, 'beam Set Angle')
sa = sa[0]
sd = [q.get_owning_node() for q in bb.pin(sa, 'then', True).list_connected_pins()]
need(len(sd) == 1 and bb.title(sd[0]).startswith('Set Dir'), 'Set Angle -> Set Dir')
sd = sd[0]
ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sa, 'execute').list_connected_pins()]
outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sd, 'then', True).list_connected_pins()]
tick = [n for n in lev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Tick' in bb.title(n)]
need(len(tick) == 1, 'beam tick')
tick = tick[0]
lev.remove_nodes([sa, sd])
p = tick.get_node_pos()
g = GB(lev, p.x + 600, p.y + 1300)
pl = g.pure(ACT + 'K2_GetActorLocation')
g.getv('Player', pl, 'self')
tv = g.pure(KML + 'Subtract_VectorVector')
link(pl, 'ReturnValue', tv, 'A')
g.getv('Origin', tv, 'B')
tb = g.pure(KML + 'BreakVector')
link(tv, 'ReturnValue', tb, 'InVec')
tf = g.pure(KML + 'MakeVector', Z=0.0)
link(tb, 'X', tf, 'X')
link(tb, 'Y', tf, 'Y')
cr = g.pure(KML + 'Cross_VectorVector')
g.getv('Dir', cr, 'A')
link(tf, 'ReturnValue', cr, 'B')
crb = g.pure(KML + 'BreakVector')
link(cr, 'ReturnValue', crb, 'InVec')
dt = g.pure(KML + 'Dot_VectorVector')
g.getv('Dir', dt, 'A')
link(tf, 'ReturnValue', dt, 'B')
ang = g.pure(KML + 'DegAtan2')
link(crb, 'Z', ang, 'Y')
link(dt, 'ReturnValue', ang, 'X')
mx = g.pure(KML + 'Multiply_DoubleDouble')
g.getv('RotateSpeed', mx, 'A')
link(tick, 'DeltaSeconds', mx, 'B')
mn = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
link(mx, 'ReturnValue', mn, 'A')
cl = g.pure(KML + 'FClamp')
link(ang, 'ReturnValue', cl, 'Value')
link(mn, 'ReturnValue', cl, 'Min')
link(mx, 'ReturnValue', cl, 'Max')
rv = g.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
g.getv('Dir', rv, 'InVect')
link(cl, 'ReturnValue', rv, 'AngleDeg')
pv = g.pure(KSL + 'IsValid')
g.getv('Player', pv, 'Object')
sel = g.pure(KML + 'SelectVector')
link(rv, 'ReturnValue', sel, 'A')
g.getv('Dir', sel, 'B')
link(pv, 'ReturnValue', sel, 'bPickA')
nd = g.set('Dir')
for n, pn in ins:
    link(n, pn, nd, 'execute')
link(sel, 'ReturnValue', nd, 'Dir')
for n, pn in outs:
    link(nd, 'then', n, pn)
bb.check_pending()
B.compile_blueprint(beam)
need(not bb.errors(beam), 'beam errors ' + str(bb.errors(beam)))
need(A.save_loaded_asset(beam, False), 'save beam')
BEAM_CLS = B.generated_class(beam)

# ================================================================ Arthur
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
ev = G.get_graph_editor(B.find_event_graph(art))
names = [str(v) for v in B.list_member_variable_names(art)]
need('SafeOrbTick' not in names and 'BeamLength' not in names, 'already built')
probe = ev.add_call_function_node(KSL + 'K2_SetTimerDelegate')
handle_t = bb.pin(probe, 'ReturnValue', True).get_pin_type()
ev.remove_nodes([probe])
actor_t = B.get_object_reference_type(u.Actor)
for n, t, d, e_ in (('SafeThrowTime', REAL, 0.5, True), ('SafeOrbHeight', REAL, 300, True), ('SafeOrbStartScale', REAL, 0.5, True),
                    ('SafeOrbEndScale', REAL, 5.0, True), ('SafeFlashTime', REAL, 1.0, True), ('SafeOrbTick', REAL, 0.03, True),
                    ('SafeStart', REAL, 0, False), ('SafeOrb', actor_t, '', False), ('SafeOrbTimer', handle_t, '', False),
                    ('BeamLength', REAL, 3000, True), ('BeamWidth', REAL, 160, True), ('BeamWarn', REAL, 0.3, True),
                    ('BeamActive', REAL, 3.0, True), ('BeamTurnRate', REAL, 35, True), ('BeamCoef', REAL, 0.5, True),
                    ('BeamP2Delay', REAL, 5.0, True)):
    bb.add_var(art, ev, n, t, d, 'Arthur', editable=e_)
ev.add_custom_event_node('Evt_SafeOrb')
attack_t = bb.pin(bb.entry_of(bb.graph(art, 'CastFeathers')), 'Attack', True).get_pin_type()
bb.new_function(art, 'CastEnergyBeam', (('Attack', attack_t),))
B.compile_blueprint(art)


def evn(name):
    return [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes()
            if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name][0]


def above_arthur(g):
    al = g.pure(ACT + 'K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    up = g.pure(KML + 'MakeVector', X=0.0, Y=0.0)
    g.getv('SafeOrbHeight', up, 'Z')
    ad = g.pure(KML + 'Add_VectorVector')
    link(al, 'ReturnValue', ad, 'A')
    link(up, 'ReturnValue', ad, 'B')
    return ad


evg = G.get_graph_editor(B.find_event_graph(art))
# ---- Evt_SafeRound: the timer to Evt_SafeBlast is its last node -> insert the orb start in front of it
er = evn('Evt_SafeRound')
tms = [n for n in evg.list_all_nodes() if 'SetTimerbyEvent' in bb.title(n).replace(' ', '')
       and any(q.get_owning_node() == evn('Evt_SafeBlast') for q in bb.pin(n, 'Delegate').list_connected_pins())]
need(len(tms) == 1, 'SafeRound -> SafeBlast timer')
tm = tms[0]
ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tm, 'execute').list_connected_pins()]
bb.pin(tm, 'execute').break_pin_links()
p = tm.get_node_pos()
g = GB(evg, p.x, p.y + 500)
ss = g.set('SafeStart')
for n, pn in ins:
    link(n, pn, ss, 'execute')
link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', ss, 'SafeStart')
sp = g.spawn(FXC)
chain(ss, sp)
mt = g.pure(KML + 'MakeTransform')
link(above_arthur(g), 'ReturnValue', mt, 'Location')
link(mt, 'ReturnValue', sp, 'SpawnTransform')
lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
lit(sp, 'LoopFB', CHARGE)
lf = g.pure(KML + 'Add_DoubleDouble', B=0.2)
g.getv('SafeWarn', lf, 'A')
link(lf, 'ReturnValue', sp, 'Life')
for pn, v in (('FXScale', 1.0), ('StretchY', 1.0)):
    if bb.has_pin(sp, pn):
        lit(sp, pn, v)
so = g.set('SafeOrb')
chain(sp, so)
link(sp, 'ReturnValue', so, 'SafeOrb')
tr = g.call(bb.TRACK)
chain(so, tr)
link(g.self_(), 'self', tr, 'Source')
link(sp, 'ReturnValue', tr, 'Effect')
ot = g.call(KSL + 'K2_SetTimerDelegate', bLooping=True)
chain(tr, ot)
link(evn('Evt_SafeOrb'), 'OutputDelegate', ot, 'Delegate')
g.getv('SafeOrbTick', ot, 'Time')
sh = g.set('SafeOrbTimer')
chain(ot, sh)
link(ot, 'ReturnValue', sh, 'SafeOrbTimer')
chain(sh, tm)

# ---- Evt_SafeOrb
g = GB(evg, 0, 46000)
eo = evn('Evt_SafeOrb')
g._place(eo, True)
iv = g.macro('IsValid')
chain(eo, iv, 'then', 'exec')
g.getv('SafeOrb', iv, 'InputObject')
el = g.pure(KML + 'Subtract_DoubleDouble')
link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', el, 'A')
g.getv('SafeStart', el, 'B')
chg = g.pure(KML + 'Subtract_DoubleDouble')
g.getv('SafeWarn', chg, 'A')
g.getv('SafeThrowTime', chg, 'B')
lt = g.pure(KML + 'Less_DoubleDouble')
link(el, 'ReturnValue', lt, 'A')
link(chg, 'ReturnValue', lt, 'B')
br = g.branch()
link(iv, 'Is Valid', br, 'execute')
link(lt, 'ReturnValue', br, 'Condition')
# charging: grow above Arthur
al1 = g.pure(KML + 'FClamp', Min=0.0, Max=1.0)
d1 = g.pure(KML + 'SafeDivide')
link(el, 'ReturnValue', d1, 'A')
link(chg, 'ReturnValue', d1, 'B')
link(d1, 'ReturnValue', al1, 'Value')
sc = g.pure(KML + 'Lerp')
g.getv('SafeOrbStartScale', sc, 'A')
g.getv('SafeOrbEndScale', sc, 'B')
link(al1, 'ReturnValue', sc, 'Alpha')
sv = g.pure(KML + 'Conv_DoubleToVector')
link(sc, 'ReturnValue', sv, 'InDouble')
ssc = g.call(ACT + 'SetActorScale3D')
link(br, 'then', ssc, 'execute')
g.getv('SafeOrb', ssc, 'self')
link(sv, 'ReturnValue', ssc, 'NewScale3D')
sl1 = g.call(ACT + 'K2_SetActorLocation')
chain(ssc, sl1)
g.getv('SafeOrb', sl1, 'self')
link(above_arthur(g), 'ReturnValue', sl1, 'NewLocation')
# thrown: fly to the room centre
a2 = g.pure(KML + 'FClamp', Min=0.0, Max=1.0)
d2 = g.pure(KML + 'SafeDivide')
ex = g.pure(KML + 'Subtract_DoubleDouble')
link(el, 'ReturnValue', ex, 'A')
link(chg, 'ReturnValue', ex, 'B')
link(ex, 'ReturnValue', d2, 'A')
g.getv('SafeThrowTime', d2, 'B')
link(d2, 'ReturnValue', a2, 'Value')
vl = g.pure(KML + 'VLerp')
link(above_arthur(g), 'ReturnValue', vl, 'A')
g.getv('SafeCenter', vl, 'B')
link(a2, 'ReturnValue', vl, 'Alpha')
sl2 = g.call(ACT + 'K2_SetActorLocation')
link(br, 'else', sl2, 'execute')
g.getv('SafeOrb', sl2, 'self')
link(vl, 'ReturnValue', sl2, 'NewLocation')

# ---- Evt_SafeBlast first: orb gone + white flash
eb = evn('Evt_SafeBlast')
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(eb, 'then', True).list_connected_pins()]
bb.pin(eb, 'then', True).break_pin_links()
p = eb.get_node_pos()
g = GB(evg, p.x + 100, p.y - 500)
ct = g.call(KSL + 'K2_ClearAndInvalidateTimerHandle')
chain(eb, ct)
g.getv('SafeOrbTimer', ct, 'Handle')
iv2 = g.macro('IsValid')
chain(ct, iv2, 'then', 'exec')
g.getv('SafeOrb', iv2, 'InputObject')
de = g.call(ACT + 'K2_DestroyActor')
link(iv2, 'Is Valid', de, 'execute')
g.getv('SafeOrb', de, 'self')
cm = g.pure(GPS + 'GetPlayerCameraManager', PlayerIndex=0)
fd = g.call('/Script/Engine.PlayerCameraManager.StartCameraFade', FromAlpha=1.0, ToAlpha=0.0, Color='(R=1.0,G=1.0,B=1.0,A=1.0)',
            bShouldFadeAudio=False, bHoldWhenFinished=False)
link(cm, 'ReturnValue', fd, 'self')
g.getv('SafeFlashTime', fd, 'Duration')
for src, pn in ((de, 'then'), (iv2, 'Is Not Valid')):
    link(src, pn, fd, 'execute')
for n, pn in nxt:
    link(fd, 'then', n, pn)

# ---- CastEnergyBeam
ed = bb.graph(art, 'CastEnergyBeam')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
bs = g.spawn(BEAM_CLS)
chain(e, bs)
fl = g.pure(BASE + '.GetFloorLocation', Offset=26.0)
mt = g.pure(KML + 'MakeTransform')
link(fl, 'Location', mt, 'Location')
link(mt, 'ReturnValue', bs, 'SpawnTransform')
lit(bs, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', bs, 'Core')
link(fl, 'Location', bs, 'Origin')
g.getv('AttackDirection', bs, 'StartDirection')
for v, pn in (('BeamLength', 'Length'), ('BeamWidth', 'Width'), ('BeamWarn', 'WarnTime'), ('BeamActive', 'ActiveTime'),
              ('BeamTurnRate', 'RotateSpeed'), ('BeamCoef', 'AttackCoef')):
    g.getv(v, bs, pn)
lit(bs, 'DamageName', 'Arthur_Beam')
tr = g.call(bb.TRACK)
chain(bs, tr)
link(g.self_(), 'self', tr, 'Source')
link(bs, 'ReturnValue', tr, 'Effect')

# ---- OnAttackRelease / OnAttackWindupStart: EnergyBeam branch at the very front (after the transform guard)
for fn, build in (('OnAttackRelease', 'release'), ('OnAttackWindupStart', 'windup')):
    ed = bb.graph(art, fn)
    en = bb.entry_of(ed)
    first = [q.get_owning_node() for q in bb.pin(en, 'then', True).list_connected_pins()]
    need(len(first) == 1, fn + ' first node')
    guard = first[0]
    if guard.get_class().get_name() == 'K2Node_IfThenElse' and 'bTransforming' in ' '.join(
            bb.title(q.get_owning_node()) for q in bb.pin(guard, 'Condition').list_connected_pins()):
        src_node, src_pin = guard, 'else'
    else:
        src_node, src_pin = en, 'then'
    old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(src_node, src_pin, True).list_connected_pins()]
    bb.pin(src_node, src_pin, True).break_pin_links()
    p = en.get_node_pos()
    g = GB(ed, p.x + 300, p.y - 1300)
    brk = g.node(g.find_action('break', 'enemyattack'), False)
    link(en, 'Attack', brk, bb.input_pins(brk)[0])
    eq = g.pure(KML + 'EqualEqual_NameName', B='EnergyBeam')
    link(brk, [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0], eq, 'A')
    br = g.branch()
    link(src_node, src_pin, br, 'execute')
    link(eq, 'ReturnValue', br, 'Condition')
    if build == 'release':
        c = g.call(ART + '.CastEnergyBeam')
        link(br, 'then', c, 'execute')
        link(en, 'Attack', c, 'Attack')
        for n, pn in old:
            link(br, 'else', n, pn)
    else:   # windup: charge on the body, then the normal windup chain (anim etc.) for every attack
        c = g.call(BASE + '.SpawnBodyFX', LoopFB=CHARGE, Scale=1.5, OffsetX=0.0, OffsetY=60.0, Depth=3.0)
        link(br, 'then', c, 'execute')
        link(bb.windup_time(g, en, 'Attack', BASE), 'Result', c, 'Life')
        for n, pn in old:
            link(br, 'else', n, pn)
            link(c, 'then', n, pn)

# ---- OnPhase2Start: EnergyBeam usable BeamP2Delay after phase 2 starts (same as SafeBlast)
ed, entry, parent = bb.override(art, 'OnPhase2Start')
tail, tail_pin = parent, 'then'
while True:
    t = tail.find_output_pin('then')
    if not t.is_valid():
        t = tail.find_output_pin('Completed')
    tail_pin = str(t.get_pin_name()) if t.is_valid() else 'then'
    nx = t.list_connected_pins() if t.is_valid() else []
    if not nx:
        break
    tail = nx[0].get_owning_node()
p = tail.get_node_pos()
g = GB(ed, p.x + 360, p.y)
fe = g.macro('ForEachLoop')
link(tail, tail_pin, fe, 'Exec')
g.getv('Attacks', fe, 'Array')
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(fe, 'Array Element', brk, bb.input_pins(brk)[0])
outs_ = bb.output_pins(brk)
eq = g.pure(KML + 'EqualEqual_NameName', B='EnergyBeam')
link(brk, [x for x in outs_ if x.startswith('AttackId')][0], eq, 'A')
b = g.branch()
link(fe, 'LoopBody', b, 'execute')
link(eq, 'ReturnValue', b, 'Condition')
ra = g.pure(KML + 'Add_DoubleDouble')
link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', ra, 'A')
g.getv('BeamP2Delay', ra, 'B')
rs = g.pure(KML + 'Subtract_DoubleDouble')
link(ra, 'ReturnValue', rs, 'A')
link(brk, [x for x in outs_ if x.startswith('Cooldown')][0], rs, 'B')
ma = g.call(MAPLIB + 'Map_Add')
link(b, 'then', ma, 'execute')
g.getv('LastAttackTimes', ma, 'TargetMap')
lit(ma, 'Key', 'EnergyBeam')
link(rs, 'ReturnValue', ma, 'Value')

bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))

# ---- data: Flurry out, EnergyBeam in, SafeBlast one charged round
cdo = u.get_default_object(B.generated_class(art))
atks = [a for a in cdo.get_editor_property('Attacks') if str(a.get_editor_property('AttackId')) != 'Flurry']
feat = [a for a in atks if str(a.get_editor_property('AttackId')) == 'Feathers']
need(len(feat) == 1, 'Feathers template')
new = cdo.get_editor_property('Attacks')[0]
need(new.import_text(bb.make_attack(feat[0].export_text(), AttackId='EnergyBeam', MinRange=0.0, MaxRange=3000.0, Cooldown=14.0,
                                    WindupSeconds=1.0, RecoverySeconds=3.5, AttackPowerCoef=0.0, HalfAngle=0.0,
                                    bShowTelegraph=False)), 'import beam attack')
atks.append(new)
for a in atks:
    if str(a.get_editor_property('AttackId')) == 'SafeBlast':
        a.set_editor_property('RecoverySeconds', 3.7)
atks.sort(key=lambda a: -float(a.get_editor_property('Cooldown')))
cdo.set_editor_property('Attacks', atks)
ids = [str(x) for x in cdo.get_editor_property('SkillIds')]
arrs = {k: list(cdo.get_editor_property(k)) for k in ('SkillIds', 'SkillFirstDelays', 'SkillLocks')}
if 'Flurry' in ids:
    i = ids.index('Flurry')
    for k in arrs:
        del arrs[k][i]
arrs['SkillIds'].append(u.Name('EnergyBeam'))
arrs['SkillFirstDelays'].append(9999.0)
arrs['SkillLocks'].append(2.0)
for k, v in arrs.items():
    cdo.set_editor_property(k, v)
for k, v in (('SafeRounds', 1), ('SafeWarn', 3.5), ('SafeTicks', 11), ('SafeTickInterval', 0.5)):
    cdo.set_editor_property(k, v)
gce = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in gce + ['Evt_SafeOrb']])
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f"[OrbBeam] done attacks={[str(a.get_editor_property('AttackId')) for a in cdo.get_editor_property('Attacks')]} backup {bk}")
