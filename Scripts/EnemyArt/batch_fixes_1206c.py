"""Unreal Editor Python (headless), 2026-12-06 user requests (one batch, every BP backed up first):
 1 Runtime error 'BP_ShamanWaterOrb ... not valid' at StartTurns (BP_Ork_Shaman FireWaterFan, same graph in BP_Boss_OrkLord):
   SpawnActor -> IsValid(orb) -> Branch: valid -> StartTurns -> TrackEnemyEffect (unchanged); invalid -> skip (ork: chain branch).
 2 '피격 그림을 그럼 아예 빼자': BP_EnemyBase PlayHit calls disconnected (EventGraph hit reaction + 01_AttackFlow action cancel).
   HitFlash (white flash) stays. The PlayHit function itself is left in place (unused).
   Arthur: transform start also sets AnimIdleR/L + AnimMoveR/L = AnimP2HoverR/L, so the 0.33 s P1 idle at the transform end is gone.
 3 '보스늑대 전조 -> 전조 사라지는 동시에 그 위치에 공격': BP_Boss_Wolf new ShowBiteTelegraph = sector at the landing point of the
   next lunge (floor + AttackDirection x ComboLungeSpeed x ComboLungeTime), Duration ComboInterval + ComboLungeTime.
   ComboLand override: ... Parent -> if ComboHitsLeft > 0 -> ClearAttackTelegraph -> ShowBiteTelegraph.
 4 '돌 마법은 시전 직전에 재 타겟팅': BP_Boss_OrkLord OnAttackRelease Earth branch: AimAtTarget -> Set EarthBaseDir -> CastEarth.
 5 '늑대 보스가 하울링으로 소환할 때 늑대들이랑 같이 버프': CastRoar = sound -> FX -> SummonAround (synchronous spawn) ->
   ApplyAreaStatBuff(1000, MoveSpeed, RoarMoveSpeedPercent, RoarBuffDuration) -> ApplyAreaStatBuff(AttackSpeed ...).
   The two self-only ApplyStatModifier nodes are removed (the area buff includes the boss).
 6 '아서 검의비로 꽂혀있는 검에 닿았을 때 10 데미지': BP_ArthurRainSword ContactAttack AttackPowerCoef 0.2 -> 0.1 (power 100).
 7 '던전 코어 투사체 속도 조금 느리게': BP_Boss_DungeonCore BulletSpeed 630 -> 567, BulletSlowSpeed 380 -> 342 (x0.9).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Batch1206c]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
BASE = '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.BP_EnemyBase_C'
TELE = '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyTelegraph.BP_EnemyTelegraph_C'
REL = ['Ch2/BP_Ork_Shaman', 'Ch2/BP_Boss_OrkLord', 'Base/BP_EnemyBase', 'Final/BP_Boss_Arthur', 'Ch1/BP_Boss_Wolf',
       'Final/BP_ArthurRainSword', 'Ch3/BP_Boss_DungeonCore']
bk = P / ('Saved/Batch1206cBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''


def save(bp, nm):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), nm + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + nm)


def node(ed, name):
    m = [n for n in ed.list_all_nodes() if n.get_name() == name]
    need(len(m) == 1, 'node ' + name)
    return m[0]


def ppin(n, prefix, out=False):
    m = [p for p in n.list_all_pins() if str(p.get_pin_name()).split('_')[0] == prefix
         and (n.find_input_pin(str(p.get_pin_name())).is_valid() != out)]
    need(len(m) == 1, f'ppin {t(n)}.{prefix}')
    return str(m[0].get_pin_name())


def outs(n, pn='then'):
    return [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, pn, True).list_connected_pins()]


# ---------------------------------------------------------------- 1 water orb IsValid
for rel in ('Ch2/BP_Ork_Shaman', 'Ch2/BP_Boss_OrkLord'):
    bp = bb.load(BPS + rel)
    ed = bb.graph(bp, 'FireWaterFan')
    sp = node(ed, 'K2Node_SpawnActorFromClass_0')
    st = node(ed, 'K2Node_CallFunction_7')
    tr = node(ed, 'K2Node_CallFunction_6')
    need(t(st) == 'StartTurns' and [x[0] for x in outs(sp)] == [st], rel + ' spawn -> StartTurns')
    after = outs(tr)   # ork: -> chain Branch, shaman: nothing
    bb.pin(sp, 'then', True).break_pin_links()
    p = sp.get_node_pos()
    g = GB(ed, p.x + 260, p.y - 260)
    br = g.branch()
    link(sp, 'then', br, 'execute')
    iv = g.pure(KSL + 'IsValid')
    link(sp, 'ReturnValue', iv, 'Object')
    link(iv, 'ReturnValue', br, 'Condition')
    link(br, 'then', st, 'execute')
    for n2, pn in after:
        link(br, 'else', n2, pn)
    save(bp, rel)
    done.append(f'{rel} FireWaterFan: SpawnActor -> IsValid Branch -> StartTurns (invalid -> {[t(x[0]) for x in after] or "skip"})')

# ---------------------------------------------------------------- 2 hit picture off
eb = bb.load(BPS + 'Base/BP_EnemyBase')
for gname, nname in (('EventGraph', 'K2Node_CallFunction_1'), ('01_AttackFlow', 'K2Node_CallFunction_0')):
    ed = G.get_graph_editor(B.find_event_graph(eb)) if gname == 'EventGraph' else bb.graph(eb, gname)
    n = node(ed, nname)
    need(t(n) == 'PlayHit', gname + ' PlayHit ' + t(n))
    src = [(t(q.get_owning_node()), str(q.get_pin_name())) for q in bb.pin(n, 'execute').list_connected_pins()]
    need(not bb.pin(n, 'then', True).list_connected_pins(), gname + ' PlayHit has a continuation')
    bb.pin(n, 'execute').break_pin_links()
    done.append(f'BP_EnemyBase {gname}: PlayHit disconnected (was after {src})')
save(eb, 'BP_EnemyBase')

ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
lk = node(ev, 'K2Node_VariableSet_14')
tm = node(ev, 'K2Node_CallFunction_255')
need(t(lk) == 'SetAnimLockUntil' and [x[0] for x in outs(lk)] == [tm], 'arthur transform lock -> P2Knock timer')
bb.pin(lk, 'then', True).break_pin_links()
p = lk.get_node_pos()
g = GB(ev, p.x + 40, p.y + 420)
prev = lk
for var, src in (('AnimIdleR', 'AnimP2HoverR'), ('AnimIdleL', 'AnimP2HoverL'), ('AnimMoveR', 'AnimP2HoverR'), ('AnimMoveL', 'AnimP2HoverL')):
    s = g.set(var)
    chain(prev, s)
    g.getv(src, s, var)
    prev = s
chain(prev, tm)
save(ar, 'BP_Boss_Arthur')
done.append('Arthur transform start: AnimIdle/Move R/L = AnimP2Hover R/L (before Evt_P2Knock timer)')

# ---------------------------------------------------------------- 3 wolf bite telegraph at the landing point
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
need(not G.get_graph_editor_by_name(wolf, 'ShowBiteTelegraph'), 'ShowBiteTelegraph exists')
ed = bb.new_function(wolf, 'ShowBiteTelegraph')
en = bb.entry_of(ed)
p = en.get_node_pos()
g = GB(ed, p.x + 300, p.y)
fl = g.pure(BASE + '.GetFloorLocation')
g.getv('TelegraphHeight', fl, 'Offset')
m1 = g.pure('/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble')
g.getv('ComboLungeSpeed', m1, 'A')
g.getv('ComboLungeTime', m1, 'B')
sc = g.pure('/Script/Engine.KismetMathLibrary.Multiply_VectorFloat')
g.getv('AttackDirection', sc, 'A')
link(m1, 'ReturnValue', sc, 'B')
ad = g.pure('/Script/Engine.KismetMathLibrary.Add_VectorVector')
link(fl, 'Location', ad, 'A')
link(sc, 'ReturnValue', ad, 'B')
mt = g.pure('/Script/Engine.KismetMathLibrary.MakeTransform')
link(ad, 'ReturnValue', mt, 'Location')
dur = g.pure('/Script/Engine.KismetMathLibrary.Add_DoubleDouble')
g.getv('ComboInterval', dur, 'A')
g.getv('ComboLungeTime', dur, 'B')
brk = g.node(g.find_action('BreakSEnemyAttack'), False)
g.getv('ComboAttack', brk, [str(x.get_pin_name()) for x in brk.list_all_pins() if brk.find_input_pin(str(x.get_pin_name())).is_valid()][0])
sp = g.spawn(TELE)
chain(en, sp)
link(mt, 'ReturnValue', sp, 'SpawnTransform')
bb.lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(brk, ppin(brk, 'MaxRange', True), sp, 'Radius')
link(brk, ppin(brk, 'HalfAngle', True), sp, 'HalfAngle')
g.getv('AttackDirection', sp, 'Facing')
link(dur, 'ReturnValue', sp, 'Duration')
trk = g.call(bb.TRACK)
chain(sp, trk)
link(sp, 'ReturnValue', trk, 'Effect')
link(g.self_(), 'self', trk, 'Source')
sat = g.set('ActiveTelegraph')
chain(trk, sat)
link(sp, 'ReturnValue', sat, 'ActiveTelegraph')
reg = g.node(g.find_action('RegisterActionHitbox'))
chain(sat, reg)
g.getv('ActionComp', reg, 'self')
g.getv('CurrentAttackHandle', reg, 'Handle')
link(sp, 'ReturnValue', reg, 'HitboxActor')
B.compile_blueprint(wolf)
ed, entry, parent = bb.override(wolf, 'ComboLand')
need(not bb.pin(parent, 'then', True).list_connected_pins(), 'wolf ComboLand parent continuation')
p = parent.get_node_pos()
g = GB(ed, p.x + 320, p.y)
br = g.branch()
chain(parent, br)
gt = g.pure('/Script/Engine.KismetMathLibrary.Greater_IntInt', B=0)
g.getv('ComboHitsLeft', gt, 'A')
link(gt, 'ReturnValue', br, 'Condition')
cl = g.call(BASE + '.ClearAttackTelegraph')
link(br, 'then', cl, 'execute')
sb = g.call(B.generated_class(wolf).get_path_name() + '.ShowBiteTelegraph')
chain(cl, sb)
save(wolf, 'BP_Boss_Wolf (bite)')
done.append('Wolf ShowBiteTelegraph (landing point, ComboInterval+ComboLungeTime), ComboLand: Parent -> hits>0 -> Clear -> ShowBite')

# ---------------------------------------------------------------- 5 wolf roar area buff after summon
ed = bb.graph(wolf, 'CastRoar')
fx = node(ed, 'K2Node_CallFunction_5')
sm = node(ed, 'K2Node_CallFunction_2')
a0, a1 = node(ed, 'K2Node_CallFunction_0'), node(ed, 'K2Node_CallFunction_1')
need(t(fx) == 'SpawnGroundFX' and t(sm) == 'SummonAround' and t(a0) == t(a1) == 'ApplyStatModifier', 'roar nodes')
need(not bb.pin(sm, 'then', True).list_connected_pins(), 'summon continuation')
rm = [a0, a1]
for n in (a0, a1):
    for p_ in n.list_all_pins():
        for q in p_.list_connected_pins():
            o = q.get_owning_node()
            if o not in rm and t(o) in ('MakeARStatModifierSpec', 'Self-Reference', 'GetRoarMoveSpeedPercent', 'GetRoarAttackSpeedPercent',
                                        'GetRoarBuffDuration'):
                rm.append(o)
for n in list(rm):
    if t(n) == 'MakeARStatModifierSpec':
        for p_ in n.list_all_pins():
            for q in p_.list_connected_pins():
                if q.get_owning_node() not in rm:
                    rm.append(q.get_owning_node())
bb.pin(fx, 'then', True).break_pin_links()
ed.remove_nodes(rm)
link(fx, 'then', sm, 'execute')
p = sm.get_node_pos()
g = GB(ed, p.x + 340, p.y)
prev = sm
for stat, var in (('MoveSpeed', 'RoarMoveSpeedPercent'), ('AttackSpeed', 'RoarAttackSpeedPercent')):
    ab = g.call(BASE + '.ApplyAreaStatBuff', Radius=1000.0, StatType=stat)
    chain(prev, ab)
    g.getv(var, ab, 'Percent')
    g.getv('RoarBuffDuration', ab, 'Duration')
    prev = ab
save(wolf, 'BP_Boss_Wolf (roar)')
done.append(f'Wolf CastRoar: FX -> SummonAround -> ApplyAreaStatBuff(1000, MoveSpeed/AttackSpeed) x2, removed {len(rm)} self-buff nodes')

# ---------------------------------------------------------------- 4 ork Earth retarget at release
ork = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
ed = bb.graph(ork, 'OnAttackRelease')
br4 = node(ed, 'K2Node_IfThenElse_4')
ce = node(ed, 'K2Node_CallFunction_8')
need(t(ce) == 'CastEarth' and [x[0] for x in outs(br4)] == [ce], 'earth branch -> CastEarth')
bb.pin(br4, 'then', True).break_pin_links()
p = ce.get_node_pos()
g = GB(ed, p.x, p.y + 360)
aim = g.call(BASE + '.AimAtTarget')
link(br4, 'then', aim, 'execute')
se = g.set('EarthBaseDir')
chain(aim, se)
g.getv('AttackDirection', se, 'EarthBaseDir')
chain(se, ce)
save(ork, 'BP_Boss_OrkLord')
done.append('OrkLord OnAttackRelease Earth: AimAtTarget -> EarthBaseDir = AttackDirection -> CastEarth')

# ---------------------------------------------------------------- 6 rain sword contact 10
rs = bb.load(BPS + 'Final/BP_ArthurRainSword')
c = u.get_default_object(B.generated_class(rs))
ca = c.get_editor_property('ContactAttack')
old = ca.get_editor_property('AttackPowerCoef')
ca.set_editor_property('AttackPowerCoef', 0.1)
c.set_editor_property('ContactAttack', ca)
save(rs, 'BP_ArthurRainSword')
done.append(f"RainSword ContactAttack coef {old} -> {u.get_default_object(B.generated_class(rs)).get_editor_property('ContactAttack').get_editor_property('AttackPowerCoef')}")

# ---------------------------------------------------------------- 7 core bullet speed x0.9
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
c = u.get_default_object(B.generated_class(core))
for v, val in (('BulletSpeed', 567.0), ('BulletSlowSpeed', 342.0)):
    done.append(f'Core {v} {c.get_editor_property(v)} -> {val}')
    c.set_editor_property(v, val)
save(core, 'BP_Boss_DungeonCore')

done.append('backup ' + str(bk))
u.log_warning('[Batch1206c] DONE\n' + '\n'.join(done))
