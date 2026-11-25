"""Unreal Editor Python (editor closed): shared skill-FX actor + spawn helpers (2026-11-18, user '다른 이미지도 다 적용').

New Base/BP_EnemyLoopFX (Actor): FX = PaperFlipbook lying in the enemy sprite plane (0,90,-90).
  Exposed: StartFB (played once), LoopFB (repeated), EndFB (played once at the end), Life (s, <= 0 = no timed end),
           FXScale, StretchY (image-vertical stretch, 2 = un-squash a camera-view ground drawing), Direction (turns an
           R/right-facing drawing toward it, same maths as BP_GoblinArrow).
  BeginPlay: scale/turn -> Sequence
    0: StartFB ? play once -> Delay(length) -> (not ending) LoopFB ? loop : DestroyActor        |  no StartFB -> LoopFB loop
    1: Life > 0 ? Delay(Life) -> bEnding -> EndFB ? play once -> Delay(length) -> DestroyActor : DestroyActor
  (StartFB only, Life 0 = one-shot: destroys itself when the clip ends.)
BP_EnemyBase (new functions, nothing else changed):
  SpawnBodyFX(StartFB, LoopFB, EndFB, Life, Scale, OffsetX, OffsetY, Depth) -> FX
     at Sprite location + Sprite right(image) x OffsetX (mirrored when facing left) + Sprite up(image) x OffsetY + normal x Depth
  SpawnGroundFX(StartFB, LoopFB, EndFB, Life, Scale, StretchY, Location, Direction) -> FX
     at (Location.X, Location.Y, floor + TelegraphHeight + 3) - just above the floor telegraphs, below the bodies.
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

bb.TAG[0] = '[LoopFX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
FXP = BPS + 'Base/BP_EnemyLoopFX'
PFC = '/Script/Paper2D.PaperFlipbookComponent.'
SC = '/Script/Engine.SceneComponent.'
bk = P / ('Saved/LoopFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.uasset', bk)
REAL, BOOL = bb.T('real'), bb.T('bool')
VEC = bb.struct_t(u.Vector.static_struct())
FB_T = B.get_object_reference_type(u.PaperFlipbook)

# ================================================================ BP_EnemyLoopFX
need(not A.does_asset_exist(FXP), 'BP_EnemyLoopFX exists (delete it to rebuild)')
fx = bb.recreate(FXP, u.Actor)
ev = bb.remove_default_events(fx)
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SD = u.SubobjectDataBlueprintFunctionLibrary
hs = sub.k2_gather_subobject_data_for_blueprint(fx)
root = None
for h in hs:
    o = SD.get_object(SD.get_data(h))
    if o and o.get_class().get_name() == 'SceneComponent':
        root = h
if root is None:   # no DefaultSceneRoot yet: add one under the actor
    root, fail = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=hs[0], new_class=u.SceneComponent, blueprint_context=fx))
    need(not str(fail), 'root ' + str(fail))
h, fail = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root, new_class=u.PaperFlipbookComponent, blueprint_context=fx))
need(not str(fail), 'FX comp ' + str(fail))
sub.rename_subobject(h, u.Text('FX'))
comp = SD.get_object(SD.get_data(h))
comp.set_editor_property('relative_rotation', u.Rotator(pitch=0.0, yaw=90.0, roll=-90.0))
comp.set_collision_profile_name('NoCollision')
for n, t, d in (('StartFB', FB_T, ''), ('LoopFB', FB_T, ''), ('EndFB', FB_T, ''), ('Life', REAL, 0.0), ('FXScale', REAL, 1.0),
                ('StretchY', REAL, 1.0), ('Direction', VEC, '0,0,0')):
    bb.add_var(fx, ev, n, t, d, 'FX', editable=True, expose=True)
bb.add_var(fx, ev, 'bEnding', BOOL, 'false', 'FX', editable=False)
bp_ev = B.add_event_override(fx, 'ReceiveBeginPlay', u.IntPoint(0, 0))
need(bp_ev, 'BeginPlay')
B.compile_blueprint(fx)
ev = G.get_graph_editor(B.find_event_graph(fx))
bp_ev = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event'][0]
g = GB(ev, 0, 0)
g._place(bp_ev, True)


def fxc(n, pin='self'):
    g.getv('FX', n, pin)


def is_valid(var):
    v = g.pure(KSL + 'IsValid')
    g.getv(var, v, 'Object')
    return v


# scale (stretch image-up = component local Z)
sz = g.pure(KML + 'Multiply_DoubleDouble')
g.getv('FXScale', sz, 'A')
g.getv('StretchY', sz, 'B')
mv = g.pure(KML + 'MakeVector')
g.getv('FXScale', mv, 'X')
g.getv('FXScale', mv, 'Y')
link(sz, 'ReturnValue', mv, 'Z')
ss = g.call(SC + 'SetRelativeScale3D')
chain(bp_ev, ss)
fxc(ss)
link(mv, 'ReturnValue', ss, 'NewScale3D')
# turn toward Direction
vs = g.pure(KML + 'VSize')
g.getv('Direction', vs, 'A')
gt = g.pure(KML + 'Greater_DoubleDouble', B=0.1)
link(vs, 'ReturnValue', gt, 'A')
bd = g.branch()
chain(ss, bd)
link(gt, 'ReturnValue', bd, 'Condition')
base = g.pure(KML + 'MakeRotator', Roll=-90.0, Pitch=0.0, Yaw=90.0)
fw = g.pure(KML + 'GetForwardVector')
link(base, 'ReturnValue', fw, 'InRot')
up = g.pure(KML + 'GetUpVector')
link(base, 'ReturnValue', up, 'InRot')
dx = g.pure(KML + 'Dot_VectorVector')
g.getv('Direction', dx, 'A')
link(fw, 'ReturnValue', dx, 'B')
dy = g.pure(KML + 'Dot_VectorVector')
g.getv('Direction', dy, 'A')
link(up, 'ReturnValue', dy, 'B')
at = g.pure(KML + 'DegAtan2')
link(dy, 'ReturnValue', at, 'Y')
link(dx, 'ReturnValue', at, 'X')
mk = g.pure(KML + 'MakeRotator', Roll=0.0, Yaw=0.0)
link(at, 'ReturnValue', mk, 'Pitch')
cr = g.pure(KML + 'ComposeRotators')
link(mk, 'ReturnValue', cr, 'A')
link(base, 'ReturnValue', cr, 'B')
sr = g.call(SC + 'K2_SetRelativeRotation')
link(bd, 'then', sr, 'execute')
fxc(sr)
link(cr, 'ReturnValue', sr, 'NewRotation')
_names = [str(s) for s in ev.list_available_nodes([])]
_seq = [s for s in _names if s.replace(' ', '').lower().endswith('flowcontrol|sequence')] or \
       [s for s in _names if s.replace(' ', '').lower().endswith('|sequence')]
need(_seq, 'sequence action: ' + str([s for s in _names if 'equence' in s][:10]))
seq = g.node(_seq[0])
link(sr, 'then', seq, 'execute')
link(bd, 'else', seq, 'execute')
outs = bb.output_pins(seq)
need(len(outs) >= 2, 'sequence pins ' + str(outs))


def play(prev, prev_pin, var, loop):
    sf = g.call(PFC + 'SetFlipbook')
    link(prev, prev_pin, sf, 'execute')
    fxc(sf)
    g.getv(var, sf, 'NewFlipbook')
    sl = g.call(PFC + 'SetLooping', bNewLooping=loop)
    chain(sf, sl)
    fxc(sl)
    pf = g.call(PFC + 'PlayFromStart')
    chain(sl, pf)
    fxc(pf)
    return pf


def wait_clip(prev):
    ln = g.pure(PFC + 'GetFlipbookLength')
    fxc(ln)
    dl = g.call(KSL + 'Delay')
    chain(prev, dl)
    link(ln, 'ReturnValue', dl, 'Duration')
    return dl


def destroy(prev, prev_pin='then'):
    d = g.call('/Script/Engine.Actor.K2_DestroyActor')
    link(prev, prev_pin, d, 'execute')
    return d


# 0: start -> loop
g.row(1400, 0)
b0 = g.branch()
link(seq, outs[0], b0, 'execute')
link(is_valid('StartFB'), 'ReturnValue', b0, 'Condition')
ps = play(b0, 'then', 'StartFB', False)
w0 = wait_clip(ps)
be = g.branch()
chain(w0, be)
g.getv('bEnding', be, 'Condition')
bl = g.branch()
link(be, 'else', bl, 'execute')
link(is_valid('LoopFB'), 'ReturnValue', bl, 'Condition')
loop_play = play(bl, 'then', 'LoopFB', True)
destroy(bl, 'else')
g.row(1700, 500)
bl2 = g.branch()
link(b0, 'else', bl2, 'execute')
link(is_valid('LoopFB'), 'ReturnValue', bl2, 'Condition')
loop2 = play(bl2, 'then', 'LoopFB', True)
# 1: life -> end
g.row(1400, 1000)
gl = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
g.getv('Life', gl, 'A')
b1 = g.branch()
link(seq, outs[1], b1, 'execute')
link(gl, 'ReturnValue', b1, 'Condition')
dl = g.call(KSL + 'Delay')
link(b1, 'then', dl, 'execute')
g.getv('Life', dl, 'Duration')
se = g.set('bEnding')
lit(se, 'bEnding', True)
chain(dl, se)
b2 = g.branch()
chain(se, b2)
link(is_valid('EndFB'), 'ReturnValue', b2, 'Condition')
pe = play(b2, 'then', 'EndFB', False)
destroy(wait_clip(pe))
destroy(b2, 'else')
bb.check_pending()
B.compile_blueprint(fx)
need(not bb.errors(fx), 'LoopFX errors ' + str(bb.errors(fx)))
need(A.save_loaded_asset(fx, False), 'save LoopFX')
FX_CLS = B.generated_class(fx)

# ================================================================ BP_EnemyBase helpers
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
ACTOR_T = B.get_object_reference_type(u.Actor)
COMMON = (('StartFB', FB_T), ('LoopFB', FB_T), ('EndFB', FB_T), ('Life', REAL), ('Scale', REAL))


def spawn_fx(g, prev, loc_src, stretch_src=None, dir_src=None):
    sp = g.spawn(FX_CLS)
    chain(prev, sp)
    mt = g.pure(KML + 'MakeTransform')
    link(loc_src[0], loc_src[1], mt, 'Location')
    link(mt, 'ReturnValue', sp, 'SpawnTransform')
    lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
    e = bb.entry_of(g.ed)
    for n in ('StartFB', 'LoopFB', 'EndFB', 'Life'):
        link(e, n, sp, n)
    link(e, 'Scale', sp, 'FXScale')
    if stretch_src:
        link(stretch_src[0], stretch_src[1], sp, 'StretchY')
    else:
        lit(sp, 'StretchY', 1.0)
    if dir_src:
        link(dir_src[0], dir_src[1], sp, 'Direction')
    return sp


def finish(g, sp):
    r = bb.result_of(g.ed)
    chain(sp, r)
    link(sp, 'ReturnValue', r, 'FX')


# SpawnBodyFX
ed = bb.new_function(base_bp, 'SpawnBodyFX', COMMON + (('OffsetX', REAL), ('OffsetY', REAL), ('Depth', REAL)), (('FX', ACTOR_T),))
B.compile_blueprint(base_bp)
ed = bb.graph(base_bp, 'SpawnBodyFX')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)


def sprite_call(fn):
    n = g.pure(SC + fn)
    g.getv('Sprite', n, 'self')
    return n


loc = sprite_call('K2_GetComponentLocation')
right = sprite_call('GetForwardVector')     # image right (Paper2D local X)
upv = sprite_call('GetUpVector')            # image up (local Z)
nrm = sprite_call('GetRightVector')         # sprite normal (local Y, + = in front, like PlayAttackFX Depth)
sgn = g.pure(KML + 'SelectFloat', A=1.0, B=-1.0)
g.getv('bFacingRight', sgn, 'bPickA')
ox = g.pure(KML + 'Multiply_DoubleDouble')
link(e, 'OffsetX', ox, 'A')
link(sgn, 'ReturnValue', ox, 'B')
v1 = g.pure(KML + 'Multiply_VectorFloat')
link(right, 'ReturnValue', v1, 'A')
link(ox, 'ReturnValue', v1, 'B')
v2 = g.pure(KML + 'Multiply_VectorFloat')
link(upv, 'ReturnValue', v2, 'A')
link(e, 'OffsetY', v2, 'B')
v3 = g.pure(KML + 'Multiply_VectorFloat')
link(nrm, 'ReturnValue', v3, 'A')
link(e, 'Depth', v3, 'B')
s1 = g.pure(KML + 'Add_VectorVector')
link(loc, 'ReturnValue', s1, 'A')
link(v1, 'ReturnValue', s1, 'B')
s2 = g.pure(KML + 'Add_VectorVector')
link(s1, 'ReturnValue', s2, 'A')
link(v2, 'ReturnValue', s2, 'B')
s3 = g.pure(KML + 'Add_VectorVector')
link(s2, 'ReturnValue', s3, 'A')
link(v3, 'ReturnValue', s3, 'B')
finish(g, spawn_fx(g, e, (s3, 'ReturnValue')))
bb.check_pending()

# SpawnGroundFX
ed = bb.new_function(base_bp, 'SpawnGroundFX', COMMON + (('StretchY', REAL), ('Location', VEC), ('Direction', VEC)), (('FX', ACTOR_T),))
B.compile_blueprint(base_bp)
ed = bb.graph(base_bp, 'SpawnGroundFX')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
h3 = g.pure(KML + 'Add_DoubleDouble', B=3.0)
g.getv('TelegraphHeight', h3, 'A')
fl = g.pure(bb.cls_path(base_bp) + '.GetFloorLocation')
fl_in = [p for p in bb.input_pins(fl) if p not in ('self',)]
need(len(fl_in) == 1, 'GetFloorLocation inputs ' + str(fl_in))
link(h3, 'ReturnValue', fl, fl_in[0])
fl_out = [p for p in bb.output_pins(fl)]
bf = g.pure(KML + 'BreakVector')
link(fl, fl_out[0], bf, 'InVec')
bl_ = g.pure(KML + 'BreakVector')
link(e, 'Location', bl_, 'InVec')
mv = g.pure(KML + 'MakeVector')
link(bl_, 'X', mv, 'X')
link(bl_, 'Y', mv, 'Y')
link(bf, 'Z', mv, 'Z')
finish(g, spawn_fx(g, e, (mv, 'ReturnValue'), (e, 'StretchY'), (e, 'Direction')))
bb.check_pending()
B.compile_blueprint(base_bp)
need(not bb.errors(base_bp), 'BP_EnemyBase errors ' + str(bb.errors(base_bp)))
need(A.save_loaded_asset(base_bp, False), 'save BP_EnemyBase')
u.log_warning('[LoopFX] BP_EnemyLoopFX + SpawnBodyFX/SpawnGroundFX done, backup ' + str(bk))
