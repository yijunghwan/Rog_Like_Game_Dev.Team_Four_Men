"""Unreal Editor Python (editor closed): Arthur sword rain = several swords falling into one zone that the player cannot cross
(2026-11-21, user '검의 비는 여러 검이 한 구역에 떨어지는 느낌으로 하는거고 거기 플레이어가 못 지나가게 하라니까').

Why the old walls did not block: BP_ArthurRainSword capsule is object type Pawn and the player capsule IGNORES Pawn (players pass
through enemies). Enemy capsules stay as they are (player attacks still hit the swords).
BP_ArthurRainSword: new SphereComponent 'Blocker' (object WorldDynamic, Block only Pawn, NoCollision until it lands);
  Evt_Land after the capsule enable: Blocker radius = BlockRadius, QueryAndPhysics. Arthur ignores the swords (IgnoreActorWhenMoving).
BP_Boss_Arthur CastSwordRain rebuilt: RainZoneCount zones in different room cells; one red circle per zone (RainZoneRadius +
  RainSwordBlockRadius); each zone gets RainZoneSwords swords: the first in the centre (lands first, deals the damage once over the
  whole zone), the others on a ring RainZoneRadius * 0.6 (+- RainZoneJitter) landing RainZoneSwordGap apart; zones RainSwordStagger
  apart. Each sword Z gets a small extra lift so overlapping flat sprites never share one depth (flicker).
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

bb.TAG[0] = '[RainCluster]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/RainClusterBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Final/BP_ArthurRainSword', 'Final/BP_Boss_Arthur'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
PRIM = '/Script/Engine.PrimitiveComponent.'
REAL, INT = bb.T('real'), bb.T('int')
VEC = bb.types()
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
L = u.SubobjectDataBlueprintFunctionLibrary

# ================================================================ sword: player blocker
sw = bb.load(BPS + 'Final/BP_ArthurRainSword')
hs = S.k2_gather_subobject_data_for_blueprint(sw)
need(not any(str(L.get_variable_name(L.get_data(h))) == 'Blocker' for h in hs), 'Blocker exists')
cap = [h for h in hs if isinstance(L.get_object(L.get_data(h)), u.CapsuleComponent)]
need(cap, 'sword capsule')
h, why = S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=cap[0], new_class=u.SphereComponent, blueprint_context=sw))
need(not str(why), 'blocker ' + str(why))
S.rename_subobject(h, u.Text('Blocker'))
bl = L.get_object(L.get_data(h))
bl.set_collision_profile_name('Custom')
bl.set_collision_object_type(u.CollisionChannel.ECC_WORLD_DYNAMIC)
bl.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
bl.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN, u.CollisionResponseType.ECR_BLOCK)
bl.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
bl.set_editor_property('sphere_radius', 60.0)
bl.set_editor_property('can_character_step_up_on', u.CanBeCharacterBase.ECB_NO)
B.compile_blueprint(sw)
sev = G.get_graph_editor(B.find_event_graph(sw))
c2 = [n for n in sev.list_all_nodes() if 'SetCollisionEnabled' in bb.title(n).replace(' ', '')
      and 'QueryAndPhysics' in str(n.find_input_pin('NewType').get_pin_value())]
need(len(c2) == 1, 'capsule enable on land')
c2 = c2[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(c2, 'then', True).list_connected_pins()]
bb.pin(c2, 'then', True).break_pin_links()
p = c2.get_node_pos()
g = GB(sev, p.x, p.y + 400)
ss = g.call('/Script/Engine.SphereComponent.SetSphereRadius')
chain(c2, ss)
g.getv('Blocker', ss, 'self')
g.getv('BlockRadius', ss, 'InSphereRadius')
c3 = g.call(PRIM + 'SetCollisionEnabled', NewType='QueryAndPhysics')
chain(ss, c3)
g.getv('Blocker', c3, 'self')
for n, pn in nxt:
    link(c3, 'then', n, pn)
bb.check_pending()
B.compile_blueprint(sw)
need(not bb.errors(sw), 'sword errors ' + str(bb.errors(sw)))
need(A.save_loaded_asset(sw, False), 'save sword')
SWORD = B.generated_class(sw)

# ================================================================ Arthur CastSwordRain
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
ev = G.get_graph_editor(B.find_event_graph(art))
names = [str(v) for v in B.list_member_variable_names(art)]
need('RainZoneCount' not in names, 'already built')
for name, t, d in (('RainZoneCount', INT, 3), ('RainZoneSwords', INT, 7), ('RainZoneRadius', REAL, 160),
                   ('RainZoneJitter', REAL, 20), ('RainZoneSwordGap', REAL, 0.05)):
    bb.add_var(art, ev, name, t, d, 'Arthur', editable=True)
bb.add_var(art, ev, 'RainZoneCenter', VEC, '', 'Arthur', editable=False)
bb.add_var(art, ev, 'RainZoneSpin', REAL, 0, 'Arthur', editable=False)
B.compile_blueprint(art)
ed = bb.graph(art, 'CastSwordRain')
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)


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


gc = g.call(BOSS + '.GetRoomCenter')
chain(e, gc)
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

# zones
zl = bb.counted_loop(g, 'RainZoneCount', shf)
zi = (zl, 'Index')
ln = g.pure(ARR + 'Array_Length')
g.getv('RainCells', ln, 'TargetArray')
k = op('Percent_IntInt', zi, (ln, 'ReturnValue'))
cg = g.pure(ARR + 'Array_Get')
g.getv('RainCells', cg, 'TargetArray')
link(k[0], k[1], cg, 'Index')
cell = (cg, bb.output_pins(cg)[0])
cx = op('Percent_IntInt', cell, 'RainGridCols')
cy = op('Divide_IntInt', cell, 'RainGridCols')
cb = g.pure(KML + 'BreakVector')
g.getv('RainRoomCenter', cb, 'InVec')
inner_x = op('Subtract_DoubleDouble', 'RoomHalfX', 'RainEdgeMargin')
inner_y = op('Subtract_DoubleDouble', 'RoomHalfY', 'RainEdgeMargin')
cell_x = op('SafeDivide', op('Multiply_DoubleDouble', inner_x, 2.0), dbl((g.get('RainGridRows'), 'RainGridRows')))
cell_y = op('SafeDivide', op('Multiply_DoubleDouble', inner_y, 2.0), dbl((g.get('RainGridCols'), 'RainGridCols')))
px = op('Add_DoubleDouble', op('Subtract_DoubleDouble', (cb, 'X'), inner_x),
        op('Multiply_DoubleDouble', op('Add_DoubleDouble', dbl(cy), op('RandomFloatInRange', Min=0.35, Max=0.65)), cell_x))
py = op('Add_DoubleDouble', op('Subtract_DoubleDouble', (cb, 'Y'), inner_y),
        op('Multiply_DoubleDouble', op('Add_DoubleDouble', dbl(cx), op('RandomFloatInRange', Min=0.35, Max=0.65)), cell_y))
zmv = g.pure(KML + 'MakeVector')
link(px[0], px[1], zmv, 'X')
link(py[0], py[1], zmv, 'Y')
link(*op('Add_DoubleDouble', 'HomeFloorZ', 70.0), zmv, 'Z')
szc = g.set('RainZoneCenter')
link(zl, 'LoopBody', szc, 'execute')
link(zmv, 'ReturnValue', szc, 'RainZoneCenter')
ssp = g.set('RainZoneSpin')
chain(szc, ssp)
link(*op('RandomFloatInRange', Min=0.0, Max=360.0), ssp, 'RainZoneSpin')
zdelay = op('Add_DoubleDouble', 'RainSwordWarn', op('Multiply_DoubleDouble', dbl(zi), 'RainSwordStagger'))
te = bb.show_tele(g, ssp, 'then', ART, 0, location='RainZoneCenter', radius=op('Add_DoubleDouble', 'RainZoneRadius', 'RainSwordBlockRadius'),
                  duration=zdelay, color='red')

# swords in the zone
sl = bb.counted_loop(g, 'RainZoneSwords', te)
si = (sl, 'Index')
is_c = op('EqualEqual_IntInt', si, 0)
ring = op('Subtract_IntInt', 'RainZoneSwords', 1)
ang = op('Add_DoubleDouble', 'RainZoneSpin',
         op('Multiply_DoubleDouble', dbl(op('Subtract_IntInt', si, 1)), op('SafeDivide', 360.0, dbl(op('Max', ring, 1)))))
dirv = g.pure(KML + 'RotateAngleAxis', InVect='1,0,0', Axis='0,0,1')
link(ang[0], ang[1], dirv, 'AngleDeg')
rad = op('SelectFloat', 0.0, op('Multiply_DoubleDouble', 'RainZoneRadius', 0.6))
link(is_c[0], is_c[1], rad[0], 'bPickA')
off = g.pure(KML + 'Multiply_VectorFloat')
link(dirv, 'ReturnValue', off, 'A')
link(rad[0], rad[1], off, 'B')
jit = g.pure(KML + 'MakeVector')
for ax in ('X', 'Y'):
    r = g.pure(KML + 'RandomFloatInRange')
    link(*op('Multiply_DoubleDouble', 'RainZoneJitter', -1.0), r, 'Min')
    g.getv('RainZoneJitter', r, 'Max')
    link(r, 'ReturnValue', jit, ax)
lift = op('Multiply_DoubleDouble', dbl(op('Add_IntInt', op('Multiply_IntInt', zi, 'RainZoneSwords'), si)), 0.6)   # flat sprites never share a depth
link(lift[0], lift[1], jit, 'Z')
p1 = op('Add_VectorVector', (g.get('RainZoneCenter'), 'RainZoneCenter'), (off, 'ReturnValue'))
pt = op('Add_VectorVector', p1, (jit, 'ReturnValue'))
sp_ = g.set('RainPoint')
link(sl, 'LoopBody', sp_, 'execute')
link(pt[0], pt[1], sp_, 'RainPoint')
sp = g.spawn(SWORD)
chain(sp_, sp)
mt = g.pure(KML + 'MakeTransform')
g.getv('RainPoint', mt, 'Location')
link(mt, 'ReturnValue', sp, 'SpawnTransform')
lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', sp, 'Arthur')
link(e, 'Attack', sp, 'RainAttack')
hit = op('SelectFloat', op('Add_DoubleDouble', 'RainZoneRadius', 'RainSwordBlockRadius'), 0.0)   # only the centre sword hits
link(is_c[0], is_c[1], hit[0], 'bPickA')
link(hit[0], hit[1], sp, 'HitRadius')
link(*op('Add_DoubleDouble', zdelay, op('Multiply_DoubleDouble', dbl(si), 'RainZoneSwordGap')), sp, 'Delay')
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
cdo = u.get_default_object(B.generated_class(art))
cdo.set_editor_property('RainSwordBlockRadius', 60.0)
cdo.set_editor_property('RainSwordStagger', 0.3)
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f'[RainCluster] done backup {bk}')
