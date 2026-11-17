"""Unreal Editor Python (editor closed): orc shaman + orc lord water = wall-bouncing projectiles (2026-11-16, user '오크 로드랑
주술사 물 스킬을 그냥 벽에 튕겨나가는 투사체로'; chose: no bounce limit, time only / both aimed fan / short slow on hit).

New Ch2/BP_WaterBounceBall = copy of Base/BP_EnemyProjectile (separate copy, the shared projectile is untouched):
  ProjectileMovement bShouldBounce true, Bounciness 1, Friction 0 (walls reflect it; it ends by life span = MaxDistance/speed);
  overlap: after ApplyCombatDamage -> ApplyStatModifier(OtherActor, MoveSpeed AdditivePercent SlowPercent(-40), SlowDuration 2).
BP_Ork_Shaman: windup Water PrepareLob -> ShowFanLineTelegraph; release Water StartLob -> FireWaterFan.
BP_Boss_OrkLord: PrepWater -> AimAtTarget + ShowFanLineTelegraph; CastWater -> FireWaterFan (ground zones gone).
FireWaterFan(Attack): AimAtTarget -> SavedProjClass = ProjectileClass -> ProjectileClass = WaterBallClass -> ForLoop WaterShots:
  FireAtAngle(Attack, WaterBallSpeed, WaterBallSpeed * WaterBallLifetime, 36, (i - (n-1)/2) * WaterAngleStep) -> restore class.
Vars (category Water): WaterShots (3 / 5), WaterAngleStep 15, WaterBallSpeed 700, WaterBallLifetime 4, WaterTeleLength 800.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WaterBounce]'
P = Path(u.Paths.project_dir()).resolve()
E = u.EditorAssetLibrary
bk = P / ('Saved/WaterBounceBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Ch2/BP_Ork_Shaman', 'Ch2/BP_Boss_OrkLord'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
STATS = '/Script/Action_RogueLike.ARStatsBlueprintLibrary.ApplyStatModifier'
BALL = BPS + 'Ch2/BP_WaterBounceBall'


def ops(g):
    def op(name, a, b):
        n = g.pure(KML + name)
        lits = []
        for pn, v in (('A', a), ('B', b)):
            if isinstance(v, tuple):
                link(v[0], v[1], n, pn)
            elif isinstance(v, str):
                g.getv(v, n, pn)
            else:
                lits.append((pn, v))
        for pn, v in lits:
            bb.lit_later(n, pn, v)
        return (n, 'ReturnValue')
    return op


# ================================================================ BP_WaterBounceBall
if E.does_asset_exist(BALL):   # built by the first run
    ball = bb.load(BALL)
else:
    need(E.duplicate_asset(BPS + 'Base/BP_EnemyProjectile', BALL), 'duplicate')
    ball = bb.load(BALL)
    ev = G.get_graph_editor(B.find_event_graph(ball))
    bb.add_var(ball, ev, 'SlowPercent', bb.T('real'), -40, 'Water', editable=True)
    bb.add_var(ball, ev, 'SlowDuration', bb.T('real'), 2, 'Water', editable=True)
    B.compile_blueprint(ball)
    ev = G.get_graph_editor(B.find_event_graph(ball))
    dmg = [n for n in ev.list_all_nodes() if 'ApplyCombatDamage' in bb.title(n).replace(' ', '')]
    need(len(dmg) == 1, 'ball ApplyCombatDamage')
    dmg = dmg[0]
    ovl = [n for n in ev.list_all_nodes() if 'BeginOverlap' in bb.title(n).replace(' ', '')]
    need(len(ovl) == 1, 'ball overlap event')
    nxt = list(bb.pin(dmg, 'then', True).list_connected_pins())
    p = dmg.get_node_pos()
    g = GB(ev, p.x + 40, p.y + 420)
    ap = g.call(STATS)
    spec = ev.create_node_from_name('Utilities|Struct|MakeARStatModifierSpec', u.Vector2D(p.x - 200, p.y + 600), [])
    need(spec, 'MakeARStatModifierSpec')
    lit(spec, 'StatType', 'MoveSpeed')
    lit(spec, 'Operation', 'AdditivePercent')
    g.getv('SlowPercent', spec, 'Value')
    g.getv('SlowDuration', spec, 'Duration')
    link(spec, 'ARStatModifierSpec', ap, 'Spec')
    link(ovl[0], 'OtherActor', ap, 'Target')
    bb.pin(dmg, 'then', True).break_pin_links()
    link(dmg, 'then', ap, 'execute')
    for q in nxt:
        link(ap, 'then', q.get_owning_node(), str(q.get_pin_name()))
    B.compile_blueprint(ball)
    need(not bb.errors(ball), 'ball errors ' + str(bb.errors(ball)))
    # bounce settings on the copy's own ProjectileMovement template
    sds = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    done = False
    for h in sds.k2_gather_subobject_data_for_blueprint(ball):
        obj = u.SubobjectDataBlueprintFunctionLibrary.get_object(u.SubobjectDataBlueprintFunctionLibrary.get_data(h))
        if isinstance(obj, u.ProjectileMovementComponent):
            for k, v in (('should_bounce', True), ('bounciness', 1.0), ('friction', 0.0), ('bounce_velocity_stop_simulating_threshold', 1.0)):
                obj.set_editor_property(k, v)
            done = True
    need(done, 'ProjectileMovement template')
    B.compile_blueprint(ball)
    need(E.save_loaded_asset(ball, False), 'save ball')
BALL_CLS = B.generated_class(ball)
log('BP_WaterBounceBall built')


# ================================================================ casters
def add_water_vars(bp, shots):
    ev = G.get_graph_editor(B.find_event_graph(bp))
    cls_t = B.get_class_reference_type(BALL_CLS)
    for n, t, d, e_ in (('WaterShots', bb.T('int'), shots, True), ('WaterAngleStep', bb.T('real'), 15, True),
                        ('WaterBallSpeed', bb.T('real'), 700, True), ('WaterBallLifetime', bb.T('real'), 4, True),
                        ('WaterTeleLength', bb.T('real'), 800, True), ('WaterBallClass', cls_t, '', True)):
        bb.add_var(bp, ev, n, t, d, 'Water', editable=e_)
    bb.new_function(bp, 'FireWaterFan', (('Attack', bb.pin(bb.entry_of(bb.graph(bp, 'OnAttackRelease')), 'Attack', True).get_pin_type()),), ())
    B.compile_blueprint(bp)
    ed = bb.graph(bp, 'FireWaterFan')
    g = GB(ed, 0, 0)
    op = ops(g)
    e = g._place(bb.entry_of(ed), True)
    aim = g.call(BASE + '.AimAtTarget')
    chain(e, aim)
    lp = g.macro('ForLoop')
    link(aim, 'then', lp, 'execute')
    lit(lp, 'FirstIndex', 0)
    last = op('Subtract_IntInt', 'WaterShots', 1)
    link(last[0], last[1], lp, 'LastIndex')
    idd = g.pure(KML + 'Conv_IntToDouble')
    link(lp, 'Index', idd, 'InInt')
    cnt = g.pure(KML + 'Conv_IntToDouble')
    g.getv('WaterShots', cnt, 'InInt')
    mid = op('Multiply_DoubleDouble', op('Subtract_DoubleDouble', (cnt, 'ReturnValue'), 1.0), 0.5)
    ang = op('Multiply_DoubleDouble', op('Subtract_DoubleDouble', (idd, 'ReturnValue'), mid), 'WaterAngleStep')
    dist = op('Multiply_DoubleDouble', 'WaterBallSpeed', 'WaterBallLifetime')
    face = g.pure(KML + 'RotateAngleAxis', Axis='0,0,1')
    g.getv('AttackDirection', face, 'InVect')
    link(ang[0], ang[1], face, 'AngleDeg')
    sp = g.spawn(BALL_CLS)
    link(lp, 'LoopBody', sp, 'execute')
    fl = g.pure(BASE + '.GetFloorLocation', Offset=36.0)
    mt = g.pure(KML + 'MakeTransform')
    link(fl, 'Location', mt, 'Location')
    link(mt, 'ReturnValue', sp, 'SpawnTransform')
    lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
    link(e, 'Attack', sp, 'Attack')
    link(g.self_(), 'self', sp, 'Source')
    link(face, 'ReturnValue', sp, 'Facing')
    g.getv('WaterBallSpeed', sp, 'speed')
    link(dist[0], dist[1], sp, 'MaxDistance')
    if bb.has_pin(sp, 'BurnCoef'):
        lit(sp, 'BurnCoef', 0.0)
    tr = g.call(bb.TRACK)
    chain(sp, tr)
    link(g.self_(), 'self', tr, 'Source')
    link(sp, 'ReturnValue', tr, 'Effect')
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' FireWaterFan errors ' + str(bb.errors(bp)))


def fan_tele(g, prev, prev_pin, attack_src):
    c = g.call(BASE + '.ShowFanLineTelegraph', Width=40.0)
    link(prev, prev_pin, c, 'execute')
    link(attack_src[0], attack_src[1], c, 'Attack')
    g.getv('WaterTeleLength', c, 'Length')
    g.getv('WaterShots', c, 'Count')
    g.getv('WaterAngleStep', c, 'AngleStep')
    return c


def replace_call(ed, old_title, new_fn, with_tele=False):
    olds = [n for n in ed.list_all_nodes() if bb.title(n).splitlines()[0].strip() == old_title]
    need(len(olds) == 1, f'{ed.get_name()}: {old_title}')
    o = olds[0]
    ins = list(bb.pin(o, 'execute').list_connected_pins())
    outs = list(bb.pin(o, 'then', True).list_connected_pins())
    entry = bb.entry_of(ed)
    p = o.get_node_pos()
    g = GB(ed, p.x, p.y + 220)
    if with_tele:
        n = fan_tele(g, ins[0].get_owning_node(), str(ins[0].get_pin_name()), (entry, 'Attack'))
    else:
        n = g.call(new_fn)
        link(ins[0].get_owning_node(), str(ins[0].get_pin_name()), n, 'execute')
        link(entry, 'Attack', n, 'Attack')
    for q in outs:
        link(n, 'then', q.get_owning_node(), str(q.get_pin_name()))
    ed.remove_nodes([o])


# shaman
sh = bb.load(BPS + 'Ch2/BP_Ork_Shaman')
SH = bb.cls_path(sh)
add_water_vars(sh, 3)
replace_call(bb.graph(sh, 'OnAttackWindupStart'), 'PrepareLob', None, with_tele=True)
replace_call(bb.graph(sh, 'OnAttackRelease'), 'StartLob', SH + '.FireWaterFan')
B.compile_blueprint(sh)
need(not bb.errors(sh), 'shaman errors ' + str(bb.errors(sh)))
u.get_default_object(B.generated_class(sh)).set_editor_property('WaterBallClass', BALL_CLS)
B.compile_blueprint(sh)
need(E.save_loaded_asset(sh, False), 'save shaman')

# orc lord
lord = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
LORD = bb.cls_path(lord)
add_water_vars(lord, 5)
for fn in ('PrepWater', 'CastWater'):
    ed = bb.graph(lord, fn)
    ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
ed = bb.graph(lord, 'PrepWater')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
aim = g.call(BASE + '.AimAtTarget')
chain(e, aim)
fan_tele(g, aim, 'then', (e, 'Attack'))
ed = bb.graph(lord, 'CastWater')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
fw = g.call(LORD + '.FireWaterFan')
chain(e, fw)
link(e, 'Attack', fw, 'Attack')
bb.check_pending()
B.compile_blueprint(lord)
need(not bb.errors(lord), 'lord errors ' + str(bb.errors(lord)))
u.get_default_object(B.generated_class(lord)).set_editor_property('WaterBallClass', BALL_CLS)
B.compile_blueprint(lord)
need(E.save_loaded_asset(lord, False), 'save lord')
u.log_warning('[WaterBounce] done, backup ' + str(bk))
