"""Unreal Editor Python (editor closed), 2026-11-26.
 A Wolf leader shockwave (BP_WolfSlash, FireShockwave) showed only the projectile base sphere (black circle; user '늑대 투사체도
   검은색 원'). New component WaveVis (flipbook, flat on the floor like the other projectile pictures, +X = flight) + var WaveFB
   (default FB_WolfLeader_SlamTravelWaveWorld = the WorldPlane travel wave drawn for this shot). Construction script end:
   SetFlipbook(WaveVis, WaveFB) -> every StaticMesh hidden. BP_ArthurCrescent (child) keeps its own FlightVis: WaveFB = None.
 B Orc tornado (BP_Tornado, shaman + lord wind skill; user '슈퍼아머나 저지불가 상태일 때 끌어당기지 않게', '데미지가 토네이도
   이펙트에 닿았을 때만'):
   - pull: Branch(dist <= PullRadius) -> NOT(StaggerComponent.IsSuperArmorActive OR StatusEffectComponent.IsCCImmunityActive)
     -> AddImpulse.
   - damage: BP_GroundZone damages when distance <= Radius (a circle around the tornado base, also under the picture where
     nothing is drawn). Event Tick, before Parent Tick: the player's position in the tornado picture plane (picture right /
     up of the visible loop sprite, its world scale) inside the drawn body box (BodyHalfW, BodyBottom..BodyTop at scale 1,
     measured from the loop frames, + TouchMargin 30 cm for the player's body) -> Radius = 1e6, else -1 (no damage).
     Shaman art FB_WindLoop: half width 41 px, -16..+36 px around the pivot; lord FB_LordWindLoop: 62 px, 0..+70 px (32 px = 1 m).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WaveTornado]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/WaveTornadoBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Base/BP_WolfSlash', 'Final/BP_ArthurCrescent', 'Base/BP_Tornado'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SD = u.SubobjectDataBlueprintFunctionLibrary
SC = '/Script/Engine.SceneComponent.'
PX = 3.125
done = []


def subobjects(bp):
    m = {}
    for h in sub.k2_gather_subobject_data_for_blueprint(bp):
        o = SD.get_object(SD.get_data(h))
        if o:
            m.setdefault(o.get_name().replace('_GEN_VARIABLE', ''), (h, o))
    return m


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


def tail_of(ed, start):
    x = start
    while True:
        nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if x.find_output_pin('then').is_valid() else []
        if not nx:
            return x
        x = nx[0]


# ------------------------------------------------------------------ A wolf shockwave picture
ws = bb.load(BPS + 'Base/BP_WolfSlash')
m = subobjects(ws)
need('WaveVis' not in m, 'already built')
root = [k for k, (h, o) in m.items() if isinstance(o, u.SphereComponent)]
need(root, 'sphere root ' + str(sorted(m)))
h, fail = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=m[root[0]][0], new_class=u.PaperFlipbookComponent, blueprint_context=ws))
need(not str(fail), 'add WaveVis ' + str(fail))
sub.rename_subobject(h, u.Text('WaveVis'))
wv = subobjects(ws)['WaveVis'][1]
wv.set_editor_property('relative_rotation', u.Rotator(roll=-90, pitch=0, yaw=0))   # flat, picture +X = flight (same as the water orbs)
wv.set_editor_property('relative_location', u.Vector(0, 0, 0))
try:
    wv.set_collision_profile_name('NoCollision')
except Exception:
    pass
ev = G.get_graph_editor(B.find_event_graph(ws))
bb.add_var(ws, ev, 'WaveFB', B.get_object_reference_type(u.PaperFlipbook), '', 'Wave', editable=True)
B.compile_blueprint(ws)
ucs = bb.graph(ws, 'UserConstructionScript')
x = tail_of(ucs, bb.entry_of(ucs))
g = GB(ucs, x.get_node_pos().x + 320, x.get_node_pos().y)
sf = g.call('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook')
g.getv('WaveVis', sf, 'self')
g.getv('WaveFB', sf, 'NewFlipbook')
chain(x, sf)
gc = g.pure('/Script/Engine.Actor.K2_GetComponentsByClass', ComponentClass=u.StaticMeshComponent.static_class())
link(g.self_(), 'self', gc, 'self')
fe = g.macro('ForEachLoop')
chain(sf, fe, 'then', 'Exec')
link(gc, 'ReturnValue', fe, 'Array')
hg = g.call(SC + 'SetHiddenInGame', NewHidden=True, bPropagateToChildren=False)
link(fe, 'LoopBody', hg, 'execute')
link(fe, 'Array Element', hg, 'self')
sv = g.call(SC + 'SetVisibility', bNewVisibility=False, bPropagateToChildren=False)
chain(hg, sv)
link(fe, 'Array Element', sv, 'self')
bb.check_pending()
B.compile_blueprint(ws)
u.get_default_object(B.generated_class(ws)).set_editor_property(
    'WaveFB', u.load_asset('/Game/Game/Art/Characters/Enemies/Ch1/WolfLeader/FX/FB_WolfLeader_SlamTravelWaveWorld'))
save(ws)
cr = bb.load(BPS + 'Final/BP_ArthurCrescent')
B.compile_blueprint(cr)
u.get_default_object(B.generated_class(cr)).set_editor_property('WaveFB', None)
save(cr)
done.append('wolf shockwave: WaveVis = SlamTravelWaveWorld, meshes hidden (crescent WaveFB None)')

# ------------------------------------------------------------------ B tornado
tb = bb.load(BPS + 'Base/BP_Tornado')
ev = G.get_graph_editor(B.find_event_graph(tb))
R = bb.T('real')
for n_, d_ in (('BodyHalfW', 41 * PX), ('BodyTop', 36 * PX), ('BodyBottom', -16 * PX), ('TouchMargin', 30.0)):
    bb.add_var(tb, ev, n_, R, d_, 'Tornado', editable=True)
B.compile_blueprint(tb)
ev = G.get_graph_editor(B.find_event_graph(tb))
nodes = ev.list_all_nodes()


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


imp = [n for n in nodes if t(n) == 'AddImpulse']
need(len(imp) == 1, 'AddImpulse')
imp = imp[0]
src = bb.pin(imp, 'execute').list_connected_pins()
need(len(src) == 1, 'impulse source')
pb, pbn = src[0].get_owning_node(), str(src[0].get_pin_name())
bb.pin(imp, 'execute').break_pin_links()
g = GB(ev, imp.get_node_pos().x, imp.get_node_pos().y + 500)


def comp_of(cls):
    pc = g.pure('/Script/Engine.GameplayStatics.GetPlayerCharacter', PlayerIndex=0)
    gcs = g.pure('/Script/Engine.Actor.K2_GetComponentsByClass', ComponentClass=cls.static_class())
    link(pc, 'ReturnValue', gcs, 'self')
    ag = g.pure(ARR + 'Array_Get')
    link(gcs, 'ReturnValue', ag, 'TargetArray')
    return ag, bb.output_pins(ag)[0]


st, stp = comp_of(u.ARStaggerComponent)
sa = g.pure('/Script/Action_RogueLike.ARStaggerComponent.IsSuperArmorActive')
link(st, stp, sa, 'self')
se, sep = comp_of(u.ARStatusEffectComponent)
ci = g.pure('/Script/Action_RogueLike.ARStatusEffectComponent.IsCCImmunityActive')
link(se, sep, ci, 'self')
orn = g.pure(KML + 'BooleanOR')
link(sa, 'ReturnValue', orn, 'A')
link(ci, 'ReturnValue', orn, 'B')
bp_ = g.branch()
link(orn, 'ReturnValue', bp_, 'Condition')
link(pb, pbn, bp_, 'execute')
link(bp_, 'else', imp, 'execute')
done.append('tornado pull skipped under super armor / CC immunity')

# damage box before Parent: Tick
evt = [n for n in nodes if n.get_class().get_name() == 'K2Node_Event' and 'Tick' in bb.title(n)]
need(len(evt) == 1, 'tick event')
evt = evt[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(evt, 'then', True).list_connected_pins()]
need(len(nxt) == 1 and 'Parent' in bb.title(nxt[0][0]), 'parent tick after event')
par, parp = nxt[0]
bb.pin(evt, 'then', True).break_pin_links()
g = GB(ev, evt.get_node_pos().x, evt.get_node_pos().y - 1600)
iv1 = g.macro('IsValid')
g.getv('VisActor', iv1, 'InputObject')
link(evt, 'then', iv1, 'exec')
pc = g.pure('/Script/Engine.GameplayStatics.GetPlayerCharacter', PlayerIndex=0)
iv2 = g.macro('IsValid')
link(pc, 'ReturnValue', iv2, 'InputObject')
link(iv1, 'Is Valid', iv2, 'exec')
gcs = g.pure('/Script/Engine.Actor.K2_GetComponentsByClass', ComponentClass=u.PaperFlipbookComponent.static_class())
g.getv('VisActor', gcs, 'self')
ag = g.pure(ARR + 'Array_Get')
link(gcs, 'ReturnValue', ag, 'TargetArray')
spr = (ag, bb.output_pins(ag)[0])


def on_spr(fn):
    n = g.pure(SC + fn)
    link(spr[0], spr[1], n, 'self')
    return n


rel = g.pure(KML + 'Subtract_VectorVector')
pl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(pc, 'ReturnValue', pl, 'self')
link(pl, 'ReturnValue', rel, 'A')
link(on_spr('K2_GetComponentLocation'), 'ReturnValue', rel, 'B')
du = g.pure(KML + 'Dot_VectorVector')
link(rel, 'ReturnValue', du, 'A')
link(on_spr('GetForwardVector'), 'ReturnValue', du, 'B')
dv = g.pure(KML + 'Dot_VectorVector')
link(rel, 'ReturnValue', dv, 'A')
link(on_spr('GetUpVector'), 'ReturnValue', dv, 'B')
bs = g.pure(KML + 'BreakVector')
link(on_spr('K2_GetComponentScale'), 'ReturnValue', bs, 'InVec')


def scaled(var, add_margin):
    mu = g.pure(KML + 'Multiply_DoubleDouble')
    g.getv(var, mu, 'A')
    link(bs, 'X', mu, 'B')
    ad = g.pure(KML + ('Add_DoubleDouble' if add_margin else 'Subtract_DoubleDouble'))
    link(mu, 'ReturnValue', ad, 'A')
    g.getv('TouchMargin', ad, 'B')
    return ad


ab = g.pure(KML + 'Abs')
link(du, 'ReturnValue', ab, 'A')
c1 = g.pure(KML + 'LessEqual_DoubleDouble')
link(ab, 'ReturnValue', c1, 'A')
link(scaled('BodyHalfW', True), 'ReturnValue', c1, 'B')
c2 = g.pure(KML + 'GreaterEqual_DoubleDouble')
link(dv, 'ReturnValue', c2, 'A')
link(scaled('BodyBottom', False), 'ReturnValue', c2, 'B')
c3 = g.pure(KML + 'LessEqual_DoubleDouble')
link(dv, 'ReturnValue', c3, 'A')
link(scaled('BodyTop', True), 'ReturnValue', c3, 'B')
a1 = g.pure(KML + 'BooleanAND')
link(c1, 'ReturnValue', a1, 'A')
link(c2, 'ReturnValue', a1, 'B')
a2 = g.pure(KML + 'BooleanAND')
link(a1, 'ReturnValue', a2, 'A')
link(c3, 'ReturnValue', a2, 'B')
sel = g.pure(KML + 'SelectFloat', A=1000000.0, B=-1.0)
link(a2, 'ReturnValue', sel, 'bPickA')
sr = g.set('Radius')
link(sel, 'ReturnValue', sr, 'Radius')
link(iv2, 'Is Valid', sr, 'execute')
link(sr, 'then', par, parp)
off = g.set('Radius')
lit(off, 'Radius', -1.0)
link(iv1, 'Is Not Valid', off, 'execute')
link(iv2, 'Is Not Valid', off, 'execute')
link(off, 'then', par, parp)
done.append('tornado damage only inside the drawn body box')

# lord body size after SetVisual (BeginPlay lord branch)
setv = [n for n in nodes if t(n) == 'SetVisual']
need(len(setv) == 1, 'SetVisual call')
setv = setv[0]
need(not bb.pin(setv, 'then', True).list_connected_pins(), 'SetVisual then free')
g = GB(ev, setv.get_node_pos().x + 400, setv.get_node_pos().y)
prev = setv
for n_, v_ in (('BodyHalfW', 62 * PX), ('BodyTop', 70 * PX), ('BodyBottom', 0.0)):
    s_ = g.set(n_)
    lit(s_, n_, v_)
    chain(prev, s_)
    prev = s_
bb.check_pending()
save(tb)
done.append('lord tornado body 62px / 0..70px')
u.log_warning('[WaveTornado] ' + ' | '.join(done) + f' backup {bk}')
