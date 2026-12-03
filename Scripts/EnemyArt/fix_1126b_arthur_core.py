"""Unreal Editor Python (editor closed), 2026-11-26 second batch.
 A Arthur slash storm picture broken into pieces (user '난도질에 이미지가 구간마다 끊기는데 그거 하나로'): GridActiveWorld is a
   128 px strip of 4 repeated slashes (X period 32 px) that BP_ArthurBeam stretches over the whole line -> 4 big chunks.
   New sprites SPR_Arthur_P{1,2}_GridActiveWorldOne_NN = the same textures, one period (x 32..64, 32x64, centre pivot) +
   FB_Arthur_P{1,2}_GridActiveWorldOne (same frame timing). BP_ArthurBeam: new function SetBeamArtPx (copy of SetBeamArt with
   the active picture width in px as input; SetBeamArt untouched for the other beams). Evt_SlashLine: SetBeamArt ->
   SetBeamArtPx(ActivePx 32), active art = the One flipbooks. The warning art (continuous lines) stays.
 B Phase-2 transform knockback left the player in a broken state / outside the room (user '튕겨낸 후에 플레이어가 맵 밖에 나간
   판정'): Evt_P2Knock LaunchCharacter: Z override on with Z = 0 (flat push only), then after 0.4 s Evt_P2KnockClamp: player
   position -> ClampToRoom(margin 80) -> if it was outside: SetActorLocation(clamped, teleport) + StopMovementImmediately.
 C Dungeon core laser purple line (user '코어쪽 레이저에 보라색 전조가 남아있는데 그거도 지우고'): BP_CoreLaser spawned
   BP_BossTelegraph -> SetActorHiddenInGame(true) right after the spawn (the laser warning picture stays).
 D Arthur speeds +10 % (user '아서 속도 관련된거 조금씩만 늘려'): WhirlLungeSpeed 2400 -> 2640 (BP value; the Excel ones -
   move 500 -> 550, CrescentSpeed 1120 -> 1230, FeatherSpeed 1372 -> 1510, VolleySpeed 1120 -> 1230 - go through the balance apply).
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

bb.TAG[0] = '[Fix1126b]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
bk = P / ('Saved/Fix1126bBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_ArthurBeam', 'Final/BP_Boss_Arthur', 'Ch3/BP_CoreLaser'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
FX = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


# ------------------------------------------------------------------ A1 one-period flipbooks
one_fb = {}
for ph in ('P1', 'P2'):
    src = u.load_asset(f'{FX}{ph}/FB_Arthur_{ph}_GridActiveWorld')
    need(src, ph + ' grid active')
    keys = []
    for i, k in enumerate(src.get_editor_property('key_frames')):
        s0 = k.get_editor_property('sprite')
        name = f'SPR_Arthur_{ph}_GridActiveWorldOne_{i:02}'
        path = f'{FX}{ph}/{name}'
        s1 = u.load_asset(path) if A.does_asset_exist(path) else T.create_asset(name, f'{FX}{ph}', u.PaperSprite, u.PaperSpriteFactory())
        need(s1, name)
        dim = s0.get_editor_property('source_dimension')
        need(int(dim.x) == 128 and int(dim.y) == 64, f'{name} source {dim}')
        for kk, v in (('source_texture', s0.get_editor_property('source_texture')), ('source_uv', u.Vector2D(32, 0)),
                      ('source_dimension', u.Vector2D(32, 64)), ('pixels_per_unreal_unit', s0.get_editor_property('pixels_per_unreal_unit')),
                      ('sprite_collision_domain', u.SpriteCollisionMode.NONE), ('default_material', s0.get_editor_property('default_material')),
                      ('pivot_mode', u.SpritePivotMode.CUSTOM), ('custom_pivot_point', u.Vector2D(16, 32))):
            s1.set_editor_property(kk, v)
        need(A.save_loaded_asset(s1, False), 'save ' + name)
        nk = u.PaperFlipbookKeyFrame()
        nk.set_editor_property('sprite', s1)
        nk.set_editor_property('frame_run', k.get_editor_property('frame_run'))
        keys.append(nk)
    fname = f'FB_Arthur_{ph}_GridActiveWorldOne'
    fpath = f'{FX}{ph}/{fname}'
    fb = u.load_asset(fpath) if A.does_asset_exist(fpath) else T.create_asset(fname, f'{FX}{ph}', u.PaperFlipbook, u.PaperFlipbookFactory())
    fb.set_editor_property('key_frames', keys)
    fb.set_editor_property('frames_per_second', src.get_editor_property('frames_per_second'))
    fb.set_editor_property('default_material', src.get_editor_property('default_material'))
    need(A.save_loaded_asset(fb, False), 'save ' + fname)
    one_fb[ph] = fb
done.append('one-period grid flipbooks P1/P2')

# ------------------------------------------------------------------ A2 BP_ArthurBeam SetBeamArtPx
bm = bb.load(BPS + 'Final/BP_ArthurBeam')
if not G.get_graph_editor_by_name(bm, 'SetBeamArtPx'):
    FB_T = B.get_object_reference_type(u.PaperFlipbook)
    ed = bb.new_function(bm, 'SetBeamArtPx', inputs=(('Warn', FB_T), ('Active', FB_T), ('bCentered', bb.T('bool')), ('ActivePxX', bb.T('real'))))
    en = bb.entry_of(ed)
    g = GB(ed, en.get_node_pos().x + 300, en.get_node_pos().y)
    prev = en
    for var, pin_ in (('WarnFB', 'Warn'), ('ActiveFB', 'Active'), ('bArtCentered', 'bCentered')):
        s_ = g.set(var)
        link(en, pin_, s_, var)
        chain(prev, s_)
        prev = s_
    wv = g.pure(KML + 'MakeVector', X=128.0, Y=64.0, Z=0.0)
    sw = g.set('WarnPx')
    link(wv, 'ReturnValue', sw, 'WarnPx')
    chain(prev, sw)
    av = g.pure(KML + 'MakeVector', Y=64.0, Z=0.0)
    link(en, 'ActivePxX', av, 'X')
    sa = g.set('ActivePx')
    link(av, 'ReturnValue', sa, 'ActivePx')
    chain(sw, sa)
    res = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionResult']
    if res:
        chain(sa, res[0])
    bb.check_pending()
    save(bm)
    done.append('BP_ArthurBeam SetBeamArtPx')

# ------------------------------------------------------------------ A3 Evt_SlashLine
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
sba = [n for n in ev.list_all_nodes() if t(n) == 'SetBeamArt' and any('GridActiveWorld' in str(bb.pin(q.get_owning_node(), 'P1').get_pin_value())
       for q in bb.pin(n, 'Active').list_connected_pins() if bb.has_pin(q.get_owning_node(), 'P1'))]
need(len(sba) == 1, f'slash storm SetBeamArt {len(sba)}')
sba = sba[0]
act = bb.pin(sba, 'Active').list_connected_pins()[0].get_owning_node()
lit(act, 'P1', one_fb['P1'])
lit(act, 'P2', one_fb['P2'])
ins = {pn: [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sba, pn).list_connected_pins()] for pn in ('execute', 'self', 'Warn', 'Active', 'bCentered')}
outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sba, 'then', True).list_connected_pins()]
centered = str(bb.pin(sba, 'bCentered').get_pin_value())
g = GB(ev, sba.get_node_pos().x, sba.get_node_pos().y + 260)
nf = g.call(bb.cls_path(bm) + '.SetBeamArtPx', ActivePxX=32.0)
for pn, srcs in ins.items():
    for o, op in srcs:
        link(o, op, nf, pn)
if not ins['bCentered']:
    lit(nf, 'bCentered', centered.lower() == 'true')
for o, op in outs:
    link(nf, 'then', o, op)
ev.remove_nodes([sba])
done.append('slash storm uses the one-period picture')

# ------------------------------------------------------------------ B phase-2 knock
kn = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_P2Knock']
need(len(kn) == 1, 'Evt_P2Knock')
lc = [q.get_owning_node() for q in bb.pin([q.get_owning_node() for q in bb.pin(kn[0], 'then', True).list_connected_pins()][0], 'Is Valid', True).list_connected_pins()]
need(len(lc) == 1 and t(lc[0]) == 'LaunchCharacter', 'LaunchCharacter')
lc = lc[0]
vsrc = bb.pin(lc, 'LaunchVelocity').list_connected_pins()[0]
bb.pin(lc, 'LaunchVelocity').break_pin_links()
g = GB(ev, lc.get_node_pos().x - 200, lc.get_node_pos().y + 400)
bv = g.pure(KML + 'BreakVector')
link(vsrc.get_owning_node(), str(vsrc.get_pin_name()), bv, 'InVec')
mv = g.pure(KML + 'MakeVector', Z=0.0)
link(bv, 'X', mv, 'X')
link(bv, 'Y', mv, 'Y')
link(mv, 'ReturnValue', lc, 'LaunchVelocity')
lit(lc, 'bZOverride', True)
ev.add_custom_event_node('Evt_P2KnockClamp')
B.compile_blueprint(ar)
ev = G.get_graph_editor(B.find_event_graph(ar))
kc = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_P2KnockClamp'][0]
fxn = [n for n in ev.list_all_nodes() if t(n) == 'SpawnGroundFX' and 'SafeImpactWorld' in str(bb.pin(n, 'StartFB').get_pin_value())
       and any(t(q.get_owning_node()) == 'LaunchCharacter' for q in bb.pin(n, 'execute').list_connected_pins())]
need(len(fxn) == 1, 'knock fx')
fxn = fxn[0]
need(not bb.pin(fxn, 'then', True).list_connected_pins(), 'knock fx end')
g = GB(ev, fxn.get_node_pos().x + 400, fxn.get_node_pos().y)
tm = g.call(KSL + 'K2_SetTimerDelegate', Time=0.4, bLooping=False)
chain(fxn, tm)
link(kc, 'OutputDelegate', tm, 'Delegate')
g = GB(ev, 0, 52000)
g._place(kc, True)
pc = g.pure('/Script/Engine.GameplayStatics.GetPlayerCharacter', PlayerIndex=0)
iv = g.macro('IsValid')
link(pc, 'ReturnValue', iv, 'InputObject')
chain(kc, iv, 'then', 'exec')
pl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(pc, 'ReturnValue', pl, 'self')
cl = g.call(bb.cls_path(bb.load(BPS + 'Base/BP_BossBase')) + '.ClampToRoom', Margin=80.0)
link(g.self_(), 'self', cl, 'self') if bb.has_pin(cl, 'self') else None
link(iv, 'Is Valid', cl, 'execute')
link(pl, 'ReturnValue', cl, 'Point')
link(pl, 'ReturnValue', cl, 'Fallback')
cr = [p for p in bb.output_pins(cl) if p not in ('then',)]
need(cr, 'ClampToRoom out')
cpin = 'Clamped' if 'Clamped' in cr else cr[0]
d = g.pure(KML + 'Vector_Distance2D')
link(pl, 'ReturnValue', d, 'V1')
link(cl, cpin, d, 'V2')
gt = g.pure(KML + 'Greater_DoubleDouble', B=1.0)
link(d, 'ReturnValue', gt, 'A')
br = g.branch()
link(gt, 'ReturnValue', br, 'Condition')
chain(cl, br)
b1 = g.pure(KML + 'BreakVector')
link(cl, cpin, b1, 'InVec')
b2 = g.pure(KML + 'BreakVector')
link(pl, 'ReturnValue', b2, 'InVec')
mk = g.pure(KML + 'MakeVector')
link(b1, 'X', mk, 'X')
link(b1, 'Y', mk, 'Y')
link(b2, 'Z', mk, 'Z')
sl = g.call('/Script/Engine.Actor.K2_SetActorLocation', bSweep=False, bTeleport=True)
link(pc, 'ReturnValue', sl, 'self')
link(mk, 'ReturnValue', sl, 'NewLocation')
link(br, 'then', sl, 'execute')
mc = g.pure('/Script/Engine.Pawn.GetMovementComponent')
link(pc, 'ReturnValue', mc, 'self')
st = g.call('/Script/Engine.MovementComponent.StopMovementImmediately')
link(mc, 'ReturnValue', st, 'self')
chain(sl, st)
bb.check_pending()
B.compile_blueprint(ar)
u.get_default_object(B.generated_class(ar)).set_editor_property('WhirlLungeSpeed', 2640.0)
save(ar)
done.append('P2 knock flat + clamp into the room; WhirlLungeSpeed 2640')

# ------------------------------------------------------------------ C core laser purple line
cl_bp = bb.load(BPS + 'Ch3/BP_CoreLaser')
ev = G.get_graph_editor(B.find_event_graph(cl_bp))
sp = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass' and 'BossTelegraph' in str(bb.pin(n, 'Class').get_pin_value())]
need(len(sp) == 1, f'core laser telegraph spawn {len(sp)}')
sp = sp[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sp, 'then', True).list_connected_pins()]
need(not any('SetActorHiddenInGame' in t(o) for o, _ in nxt), 'already hidden')
bb.pin(sp, 'then', True).break_pin_links()
g = GB(ev, sp.get_node_pos().x + 80, sp.get_node_pos().y + 420)
hd = g.call('/Script/Engine.Actor.SetActorHiddenInGame', bNewHidden=True)
link(sp, 'ReturnValue', hd, 'self')
link(sp, 'then', hd, 'execute')
for o, op in nxt:
    link(hd, 'then', o, op)
bb.check_pending()
save(cl_bp)
done.append('core laser purple telegraph hidden')
u.log_warning('[Fix1126b] ' + ' | '.join(done) + f' backup {bk}')
