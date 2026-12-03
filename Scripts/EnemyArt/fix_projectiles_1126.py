"""Unreal Editor Python (editor closed), 2026-11-26 projectile batch.
 1 Water orbs (BP_WaterBounceBall + BP_ShamanWaterOrb / BP_LordWaterOrb): the orb picture is drawn facing right (tail on the left)
   but flew 90 deg off its flight direction (PIE measure, test_boss_soak_pie.py PROJ_CHECK=1) -> FlipbookVis relative rotation
   (0, 90, -90) -> (0, 0, -90).
 2 Arthur flying swords: the construction script turns SwordVis once (world rotation) -> after re-aim / launch the picture kept the
   spawn direction (PIE: -130..+60 deg off). Event Tick: velocity > 10 -> SwordVis world rotation = (its own roll / pitch,
   yaw = Atan2(velocity)).
 3 Orc shaman fireball / water orb use the orc lord pictures (user '오크 주술사 화염구랑 물구슬은 오크 로드꺼 같이 써줘'):
   BP_ShamanFireball FlipbookVis = FB_LordFireball, BP_ShamanWaterOrb OrbFlipbook = FB_LordWaterOrb, HitRadius = the lord's.
 4 Arthur sword rain: landed sword contact damage interval ContactInterval 0.5 -> 1.0 s (user '연속으로 받는 텀을 좀 길게').
 5 Wolf / other projectiles: report every projectile BP with a StaticMesh that is not hidden (black circle check).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Proj1126]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
ART = '/Game/Game/Art/Characters/Enemies/'
bk = P / ('Saved/Proj1126Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Base/BP_WaterBounceBall', 'Ch2/BP_ShamanWaterOrb', 'Ch2/BP_LordWaterOrb', 'Final/BP_ArthurSword', 'Ch2/BP_ShamanFireball',
          'Final/BP_ArthurRainSword'):
    rr = r if r.startswith(('Base', 'Final')) else r
    src = P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rr}.uasset'
    if not src.exists():
        src = P / f'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/{r.split("/")[-1]}.uasset'
    shutil.copy2(src, bk)
done = []
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SD = u.SubobjectDataBlueprintFunctionLibrary


def comps(bp):
    m = {}
    for h in sub.k2_gather_subobject_data_for_blueprint(bp):
        o = SD.get_object(SD.get_data(h))
        if o:
            m.setdefault(o.get_name().replace('_GEN_VARIABLE', ''), o)
    return m


def cdo(bp):
    return u.get_default_object(B.generated_class(bp))


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


def water_path(rel):
    return BPS + rel if A.does_asset_exist(BPS + rel) else BPS + 'Ch2/' + rel.split('/')[-1]


# 1 water orb rotation
for rel in ('Base/BP_WaterBounceBall', 'Ch2/BP_ShamanWaterOrb', 'Ch2/BP_LordWaterOrb'):
    bp = u.load_asset(water_path(rel))
    need(bp, rel)
    c = comps(bp).get('FlipbookVis')
    need(c, rel + ' FlipbookVis')
    r = c.get_editor_property('relative_rotation')
    if abs(r.yaw - 90) < 1:
        c.set_editor_property('relative_rotation', u.Rotator(roll=r.roll, pitch=r.pitch, yaw=0))
        save(bp)
        done.append(f'{rel} orb yaw 90->0')

# 3 shaman art -> lord art
lf = cdo(u.load_asset(BPS + 'Ch2/BP_LordFireball'))
sfb = u.load_asset(BPS + 'Ch2/BP_ShamanFireball')
fv = comps(sfb)['FlipbookVis']
fv.set_editor_property('source_flipbook', u.load_asset(ART + 'Ch2/OrcLord/Projectiles/FB_LordFireball'))
B.compile_blueprint(sfb)
cdo(sfb).set_editor_property('HitRadius', lf.get_editor_property('HitRadius'))
save(sfb)
done.append(f'shaman fireball = FB_LordFireball r={lf.get_editor_property("HitRadius")}')
lw = cdo(u.load_asset(water_path('Ch2/BP_LordWaterOrb')))
sw_ = u.load_asset(water_path('Ch2/BP_ShamanWaterOrb'))
cdo(sw_).set_editor_property('OrbFlipbook', u.load_asset(ART + 'Ch2/OrcLord/Projectiles/FB_LordWaterOrb'))
cdo(sw_).set_editor_property('HitRadius', lw.get_editor_property('HitRadius'))
save(sw_)
done.append(f'shaman water orb = FB_LordWaterOrb r={lw.get_editor_property("HitRadius")}')

# 4 rain contact interval
rs = bb.load(BPS + 'Final/BP_ArthurRainSword')
B.compile_blueprint(rs)
cdo(rs).set_editor_property('ContactInterval', 1.0)
save(rs)
done.append('rain sword ContactInterval 1.0')

# 2 Arthur sword picture follows the velocity
sw = bb.load(BPS + 'Final/BP_ArthurSword')
ev = G.get_graph_editor(B.find_event_graph(sw))
ticks = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Tick' in bb.title(n)]
if ticks:
    x = ticks[0]
    while True:
        nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if x.find_output_pin('then').is_valid() else []
        if not nx:
            break
        x = nx[0]
    tail, tail_pin = x, 'then'
    g = GB(ev, x.get_node_pos().x + 320, x.get_node_pos().y)
else:
    tk = B.add_event_override(sw, 'ReceiveTick', u.IntPoint(0, 30000))   # BP_EnemyProjectile has no Tick: no parent call
    need(tk, 'Event Tick')
    tail, tail_pin = tk, 'then'
    g = GB(ev, tk.get_node_pos().x + 600, tk.get_node_pos().y)
need(not [n for n in ev.list_all_nodes() if 'SwordFaceVel' in bb.title(n)], 'already built')
vel = g.pure('/Script/Engine.Actor.GetVelocity')
link(g.self_(), 'self', vel, 'self')
vs = g.pure(KML + 'VSize')
link(vel, 'ReturnValue', vs, 'A')
gt = g.pure(KML + 'Greater_DoubleDouble', B=10.0)
link(vs, 'ReturnValue', gt, 'A')
br = g.branch()
link(gt, 'ReturnValue', br, 'Condition')
link(tail, tail_pin, br, 'execute')
bv = g.pure(KML + 'BreakVector')
link(vel, 'ReturnValue', bv, 'InVec')
at = g.pure(KML + 'DegAtan2')
link(bv, 'Y', at, 'Y')
link(bv, 'X', at, 'X')
cur = g.pure('/Script/Engine.SceneComponent.K2_GetComponentRotation')
g.getv('SwordVis', cur, 'self')
brk = g.pure(KML + 'BreakRotator')
link(cur, 'ReturnValue', brk, 'InRot')
mk = g.pure(KML + 'MakeRotator')
link(brk, 'Roll', mk, 'Roll')
link(brk, 'Pitch', mk, 'Pitch')
link(at, 'ReturnValue', mk, 'Yaw')
wr = g.call('/Script/Engine.SceneComponent.K2_SetWorldRotation', bSweep=False, bTeleport=True)
g.getv('SwordVis', wr, 'self')
link(mk, 'ReturnValue', wr, 'NewRotation')
link(br, 'then', wr, 'execute')
try:
    wr.set_node_comment('SwordFaceVel') if hasattr(wr, 'set_node_comment') else None
except Exception:
    pass
bb.check_pending()
save(sw)
done.append('Arthur sword faces velocity every tick')

# 5 visible static meshes on projectile BPs
for ad in u.AssetRegistryHelpers.get_asset_registry().get_assets_by_path('/Game/Game/Objects/Characters/Enemies/Blueprints', True):
    if str(ad.asset_class_path.asset_name) != 'Blueprint':
        continue
    bp = ad.get_asset()
    try:
        m = comps(bp)
    except Exception:
        continue
    if not any(isinstance(o, u.ProjectileMovementComponent) for o in m.values()):
        continue
    vis = [n for n, o in m.items() if isinstance(o, u.StaticMeshComponent) and o.get_editor_property('static_mesh')
           and o.get_editor_property('visible') and not o.get_editor_property('hidden_in_game')]
    paper = [n for n, o in m.items() if isinstance(o, (u.PaperSpriteComponent, u.PaperFlipbookComponent))]
    done.append(f'MESH {bp.get_name()} visible={vis} paper={paper}')
u.log_warning('[Proj1126] ' + ' | '.join(done) + f' backup {bk}')
