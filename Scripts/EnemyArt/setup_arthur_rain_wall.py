"""Unreal Editor Python (editor closed): Arthur sword rain = a few swords that stick in the ground and become breakable walls
(2026-11-20, user '지금 거 컨셉은 버리고 맵에 랜덤 부분에 검의 비 ... 조금만 소환 ... 땅에 꽂힐 때 데미지 ... 그대로 박혀서 플레이어가 못
지나가는 벽 ... 플레이어가 공격하면 일정 피해를 입으면 부서지게'; answers: 5 swords, sword HP 500, stays until broken, blocks the
player only).

New Final/BP_ArthurRainSword (parent AARBaseEnemy like BP_OrkTotem, no AI, team enemy so only the player can hit it):
  exposed Arthur, RainAttack, HitRadius, Delay, BlockRadius.
  BeginPlay: hidden, capsule NoCollision, movement off -> timer Delay -> Evt_Land: visible, capsule radius BlockRadius,
  QueryAndPhysics (blocks the player) -> Arthur.DamageCircleAt(RainAttack, here, HitRadius).  Death -> destroy.
  BaseStats MaxHealth 500 (Excel 기본스탯), placeholder flipbook FB_Enemy_Temp (sword art not made yet), damage numbers.
BP_Boss_Arthur:
  CastSwordRain rebuilt: RandomArenaPoint -> RainRoomCenter = GetRoomCenter(Home) -> RainCells = 0..Cols*Rows-1 shuffled ->
  for each of RainSwordCount swords: one distinct cell of the room (inside RainEdgeMargin), random spot in the cell ->
  RainPoint -> ShowBossTele circle (RainSwordRadius, Delay = RainSwordWarn + i * RainSwordStagger) -> spawn sword ->
  TrackEnemyEffect + RegisterSummon (Arthur death -> KillSummons) + Arthur capsule ignores the sword (Arthur walks through).
  The old zone-blast rain is removed: Evt_ZoneWave, ZoneLineEx, ZoneShapeWave, Zone* variables, GroggyCancelEvents entry.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[RainWall]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
L = u.SubobjectDataBlueprintFunctionLibrary
bk = P / ('Saved/ArthurRainWallBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
SWORD_PATH = BPS + 'Final/BP_ArthurRainSword'
need(not A.does_asset_exist(SWORD_PATH), 'BP_ArthurRainSword exists')
VEC = bb.types()
REAL, INT = bb.T('real'), bb.T('int')
ACT = '/Script/Engine.Actor.'
PRIM = '/Script/Engine.PrimitiveComponent.'
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
ATTACK_T = bb.pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
ENEMY_T = B.get_object_reference_type(B.generated_class(base_bp))
TEMP_FB = u.load_asset('/Game/Game/Objects/Characters/Enemies/Data/FB_Enemy_Temp')
PROFILE = u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation.DA_CombatPresentation')

# ================================================================= BP_ArthurRainSword
sw = bb.recreate(SWORD_PATH, u.load_class(None, '/Script/Action_RogueLike.ARBaseEnemy'))
sev = bb.remove_default_events(sw)
for name, t, d in (('Arthur', ENEMY_T, ''), ('RainAttack', ATTACK_T, ''), ('HitRadius', REAL, 120), ('Delay', REAL, 1.2),
                   ('BlockRadius', REAL, 40)):
    bb.add_var(sw, sev, name, t, d, 'RainSword', editable=True, expose=True)
sev.add_custom_event_node('Evt_Land')
need(B.add_event_override(sw, 'ReceiveBeginPlay', u.IntPoint(0, 0)), 'sword BeginPlay')
need(B.add_event_override(sw, 'ReceiveCharacterDeath', u.IntPoint(0, 1600)), 'sword death')
B.compile_blueprint(sw)
sev = G.get_graph_editor(B.find_event_graph(sw))
evs = {bb.title(n).replace(' ', '').lower(): n for n in sev.list_all_nodes() if n.get_class().get_name() in ('K2Node_Event', 'K2Node_CustomEvent')}
bp_ev = [n for k, n in evs.items() if 'beginplay' in k][0]
de = [n for k, n in evs.items() if 'characterdeath' in k][0]
land = [n for k, n in evs.items() if k.startswith('evt_land')][0]
g = GB(sev, 0, 0)
g._place(bp_ev, True)
h1 = g.call(ACT + 'SetActorHiddenInGame', bNewHidden=True)
chain(bp_ev, h1)
c1 = g.call(PRIM + 'SetCollisionEnabled', NewType='NoCollision')
g.getv('CapsuleComponent', c1, 'self')
chain(h1, c1)
dm = g.call('/Script/Engine.CharacterMovementComponent.DisableMovement')
g.getv('CharacterMovement', dm, 'self')
chain(c1, dm)
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(dm, tm)
link(land, 'OutputDelegate', tm, 'Delegate')
g.getv('Delay', tm, 'Time')
g.row(0, 700)
g._place(land, True)
h2 = g.call(ACT + 'SetActorHiddenInGame', bNewHidden=False)
chain(land, h2)
cs = g.call('/Script/Engine.CapsuleComponent.SetCapsuleSize', InHalfHeight=88.0)
g.getv('CapsuleComponent', cs, 'self')
g.getv('BlockRadius', cs, 'InRadius')
chain(h2, cs)
c2 = g.call(PRIM + 'SetCollisionEnabled', NewType='QueryAndPhysics')
g.getv('CapsuleComponent', c2, 'self')
chain(cs, c2)
iv = g.macro('IsValid')
chain(c2, iv, 'then', 'exec')
g.getv('Arthur', iv, 'InputObject')
dc = g.call(BASE + '.DamageCircleAt')
link(iv, 'Is Valid', dc, 'execute')
g.getv('Arthur', dc, 'self')
g.getv('RainAttack', dc, 'Attack')
al = g.pure(ACT + 'K2_GetActorLocation')
link(g.self_(), 'self', al, 'self')
link(al, 'ReturnValue', dc, 'Location')
g.getv('HitRadius', dc, 'Radius')
g.row(0, 1600)
g._place(de, True)
dd = g.call(ACT + 'K2_DestroyActor')
chain(de, dd)
bb.check_pending()
B.compile_blueprint(sw)
need(not bb.errors(sw), 'sword errors ' + str(bb.errors(sw)))
h, why = S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=S.k2_gather_subobject_data_for_blueprint(sw)[0],
                                                     new_class=u.ARDamageNumberComponent, blueprint_context=sw))
need(not str(why), 'damage numbers: ' + str(why))
S.rename_subobject(h, u.Text('DamageNumber'))
L.get_associated_object(L.get_data(h)).set_editor_property('Profile', PROFILE)
B.compile_blueprint(sw)
scdo = u.get_default_object(B.generated_class(sw))
sc = scdo.get_editor_property('stats_component')
st = dict(sc.get_editor_property('BaseStats'))
st[u.ARStatType.MAX_HEALTH] = 500.0
sc.set_editor_property('BaseStats', st)
scdo.get_editor_property('sprite').set_editor_property('source_flipbook', TEMP_FB)
need(not bb.errors(sw), 'sword errors 2 ' + str(bb.errors(sw)))
need(A.save_loaded_asset(sw, False), 'save sword')
SWORD = B.generated_class(sw)

# ================================================================= BP_Boss_Arthur
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)


def evg():
    return G.get_graph_editor(B.find_event_graph(art))


def flood(start):
    seen, todo = {}, [start]
    while todo:
        n = todo.pop()
        k = n.get_path_name()
        if k in seen:
            continue
        need('BeginPlay' not in bb.title(n).replace(' ', ''), 'flood reached BeginPlay')
        seen[k] = n
        for p in n.list_all_pins():
            for q in p.list_connected_pins():
                todo.append(q.get_owning_node())
    return list(seen.values())


# new CastSwordRain (first, so nothing calls the zone graph any more)
ev = evg()
for name, t, d, e_ in (('RainSwordCount', INT, 5, True), ('RainSwordWarn', REAL, 1.2, True), ('RainSwordStagger', REAL, 0.15, True),
                       ('RainSwordRadius', REAL, 120, True), ('RainSwordBlockRadius', REAL, 40, True), ('RainGridCols', INT, 4, True),
                       ('RainGridRows', INT, 3, True), ('RainEdgeMargin', REAL, 250, True),
                       ('RainCells', B.get_array_type(INT), '', False), ('RainRoomCenter', VEC, '', False), ('RainPoint', VEC, '', False)):
    bb.add_var(art, ev, name, t, d, 'Arthur', editable=e_)
B.compile_blueprint(art)
ed = bb.graph(art, 'CastSwordRain')
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
need(e.find_output_pin('Attack').is_valid(), 'CastSwordRain Attack input')


def op(name, *args, **named):
    n = g.pure(KML + name)
    pins = list(named.items()) or list(zip(('A', 'B'), args))
    later = []
    for pn, v in pins:
        if isinstance(v, tuple):
            link(v[0], v[1], n, pn)
        elif isinstance(v, str):
            g.getv(v, n, pn)
        else:
            later.append((pn, v))
    for pn, v in later:
        bb.lit_later(n, pn, v)
    return (n, 'ReturnValue')


def dbl(src):
    c = g.pure(KML + 'Conv_IntToDouble')
    link(src[0], src[1], c, 'InInt')
    return (c, 'ReturnValue')


rp = g.call(ART + '.RandomArenaPoint')
chain(e, rp)
gc = g.call(BOSS + '.GetRoomCenter')
chain(rp, gc)
g.getv('HomeLocation', gc, 'Fallback')
src = g.set('RainRoomCenter')
chain(gc, src)
link(gc, 'Center', src, 'RainRoomCenter')
clr = g.call(ARR + 'Array_Clear')
chain(src, clr)
g.getv('RainCells', clr, 'TargetArray')
lp1 = g.macro('ForLoop')
chain(clr, lp1)
lit(lp1, 'FirstIndex', 0)
link(*op('Subtract_IntInt', op('Multiply_IntInt', 'RainGridCols', 'RainGridRows'), 1), lp1, 'LastIndex')
ad = g.call(ARR + 'Array_Add')
link(lp1, 'LoopBody', ad, 'execute')
g.getv('RainCells', ad, 'TargetArray')
link(lp1, 'Index', ad, 'NewItem')
shf = g.call(ARR + 'Array_Shuffle')
link(lp1, 'Completed', shf, 'execute')
g.getv('RainCells', shf, 'TargetArray')
lp2 = bb.counted_loop(g, 'RainSwordCount', shf)
idx = (lp2, 'Index')
ln = g.pure(ARR + 'Array_Length')
g.getv('RainCells', ln, 'TargetArray')
k = op('Percent_IntInt', idx, (ln, 'ReturnValue'))
cg = g.pure(ARR + 'Array_Get')
g.getv('RainCells', cg, 'TargetArray')
link(k[0], k[1], cg, 'Index')
cell = (cg, bb.output_pins(cg)[0])
cx = op('Percent_IntInt', cell, 'RainGridCols')   # column -> world Y (screen left/right)
cy = op('Divide_IntInt', cell, 'RainGridCols')    # row    -> world X (screen up/down)
cb = g.pure(KML + 'BreakVector')
g.getv('RainRoomCenter', cb, 'InVec')
inner_x = op('Subtract_DoubleDouble', 'RoomHalfX', 'RainEdgeMargin')
inner_y = op('Subtract_DoubleDouble', 'RoomHalfY', 'RainEdgeMargin')
cell_x = op('SafeDivide', op('Multiply_DoubleDouble', inner_x, 2.0), dbl((g.get('RainGridRows'), 'RainGridRows')))
cell_y = op('SafeDivide', op('Multiply_DoubleDouble', inner_y, 2.0), dbl((g.get('RainGridCols'), 'RainGridCols')))
px = op('Add_DoubleDouble', op('Subtract_DoubleDouble', (cb, 'X'), inner_x),
        op('Multiply_DoubleDouble', op('Add_DoubleDouble', dbl(cy), op('RandomFloatInRange', Min=0.25, Max=0.75)), cell_x))
py = op('Add_DoubleDouble', op('Subtract_DoubleDouble', (cb, 'Y'), inner_y),
        op('Multiply_DoubleDouble', op('Add_DoubleDouble', dbl(cx), op('RandomFloatInRange', Min=0.25, Max=0.75)), cell_y))
pz = op('Add_DoubleDouble', 'HomeFloorZ', 70.0)
mv = g.pure(KML + 'MakeVector')
for pn, v in (('X', px), ('Y', py), ('Z', pz)):
    link(v[0], v[1], mv, pn)
sp_ = g.set('RainPoint')
link(lp2, 'LoopBody', sp_, 'execute')
link(mv, 'ReturnValue', sp_, 'RainPoint')
delay = op('Add_DoubleDouble', 'RainSwordWarn', op('Multiply_DoubleDouble', dbl(idx), 'RainSwordStagger'))
te = bb.show_tele(g, sp_, 'then', ART, 0, location='RainPoint', radius='RainSwordRadius', duration=delay, color='red')
sp = g.spawn(SWORD)
chain(te, sp)
mt = g.pure(KML + 'MakeTransform')
g.getv('RainPoint', mt, 'Location')
link(mt, 'ReturnValue', sp, 'SpawnTransform')
lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', sp, 'Arthur')
link(e, 'Attack', sp, 'RainAttack')
g.getv('RainSwordRadius', sp, 'HitRadius')
link(delay[0], delay[1], sp, 'Delay')
g.getv('RainSwordBlockRadius', sp, 'BlockRadius')
tr = g.call(bb.TRACK)
chain(sp, tr)
link(g.self_(), 'self', tr, 'Source')
link(sp, 'ReturnValue', tr, 'Effect')
reg = g.call(BOSS + '.RegisterSummon')
chain(tr, reg)
link(sp, 'ReturnValue', reg, 'Summon')
ig = g.call(PRIM + 'IgnoreActorWhenMoving', bShouldIgnore=True)
chain(reg, ig)
g.getv('CapsuleComponent', ig, 'self')
link(sp, 'ReturnValue', ig, 'Actor')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'CastSwordRain errors ' + str(bb.errors(art)))

# remove the old zone-blast rain
ev = evg()
zw = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).startswith('Evt_ZoneWave')]
if zw:
    ev.remove_nodes(flood(zw[0]))
B.compile_blueprint(art)
for fn in ('ZoneLineEx', 'ZoneShapeWave'):
    if G.get_graph_editor_by_name(art, fn):
        B.remove_function_graph(art, fn)
B.compile_blueprint(art)
gone, kept = [], []
for v in [str(x) for x in B.list_member_variable_names(art)]:
    if v.startswith('Zone') or v == 'bZoneReverse':
        try:
            evg().remove_member_variable(v)
            gone.append(v)
        except Exception as ex:
            kept.append(f'{v}: {ex}')
B.compile_blueprint(art)
need(not bb.errors(art), 'after zone cleanup ' + str(bb.errors(art)))
cdo = u.get_default_object(B.generated_class(art))
names = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in names if x != 'Evt_ZoneWave'])
need(A.save_loaded_asset(art, False), 'save Arthur')

errs = {}
for path in A.list_assets(BPS, recursive=True, include_folder=False):
    b = u.load_asset(path)
    if isinstance(b, u.Blueprint):
        B.compile_blueprint(b)
        if bb.errors(b):
            errs[path] = bb.errors(b)
left = [str(x) for x in B.list_member_variable_names(art) if str(x).startswith('Zone')]
u.log_warning(f'[RainWall] done removed_vars={len(gone)} kept={kept} zone_left={left} errors={errs} backup {bk}')
