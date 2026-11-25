"""Unreal Editor Python (editor closed): Arthur phase 1 / phase 2 effect art (2026-11-25, user '다 해줘'; art
Final/Arthur/Phase1/Effects + Phase2/Effects -> import_enemy_fx_folder.py -> Final/Arthur/FX/P1, FX/P2).

1) BP_Boss_Arthur PhaseFB(P1, P2) -> FB (bPhase2 ? P2 : P1) and ArtPhase2() -> bP2 (for the spawned Arthur actors).
2) Every Arthur spawn node that used an old shared clip (Final/Arthur/FX/FB_Arthur_*) gets PhaseFB(new P1, new P2) in front;
   P2-only skills use the P2 clip directly (EnergyBeam windup = BeamCharge, SafeBlast orb = SafeOrbCharge). When the new clip
   canvas differs from the old one, the Scale / FXScale input is multiplied by old / new width (same size on the floor).
3) New hooks in Arthur: CastSlash arrival -> BasicWarningWorld (same place / turn / scale as the slash), Evt_WhirlStart ->
   WhirlWarningWorld, Evt_PullArm -> ShadowAppear at the player, CastEnergyBeam -> BeamEmitter on the body (BeamWarn + BeamActive),
   Evt_SafeBlast -> SafeImpactWorld at SafeCenter + SafeRingWorld on every SafePoints (radius SafeRadius, for the damage time),
   CastSwordRain zone telegraphs -> RainWarningWorld (same place, RainZoneRadius).
4) BP_ArthurBeam (slash lines + energy beam): BeamVis flipbook along Dir every tick (warning clip while Elapsed < WarnTime, then
   active clip), SetBeamArt(WarnFB, ActiveFB, bCentered) called right after each spawn: slash line = PhaseFB(GridWarningWorld,
   GridActiveWorld) centred, energy beam = P2 EnergyWarningWorld / EnergyBeamWorld from the start point.
5) BP_ArthurRainSword: arrays + ImpactFB -> P1 art, new *P2 arrays; BeginPlay: Arthur.ArtPhase2 -> use the P2 arrays.
   Impact scale x old / new canvas.
6) BP_ArthurCrescent: FlightVis -> P1 flight; BeginPlay phase 2 -> P2 flight; EndPlay -> CrescentEnd (phase art).
7) BP_ArthurSword (feathers / volley): BeginPlay -> FlyingSwordLaunch, EndPlay -> FlyingSwordBreak (phase art).
Not connected (no game event): PassiveGlint (evasion is C++), ShadowLink, SafeOrbThrow / SafeFlash (camera fade stays),
SafeDanger haze, WhirlEnd, Rain Warning per sword.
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

bb.TAG[0] = '[ArthurPhaseFX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
ART = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
REL = ['Final/BP_Boss_Arthur', 'Final/BP_ArthurBeam', 'Final/BP_ArthurRainSword', 'Final/BP_ArthurCrescent', 'Final/BP_ArthurSword']
bk = P / ('Saved/ArthurPhaseFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
VEC = bb.types()
REAL, BOOL = bb.T('real'), bb.T('bool')
FBT = B.get_object_reference_type(u.PaperFlipbook.static_class())
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
FXC = B.generated_class(bb.load(BPS + 'Base/BP_EnemyLoopFX'))
ACT = '/Script/Engine.Actor.'
PFC = '/Script/Paper2D.PaperFlipbookComponent.'
SC = '/Script/Engine.SceneComponent.'
PX = 3.125
done = []


def fb(name):
    a = u.load_asset(ART + name)
    need(a, 'flipbook ' + name)
    return a


def p1(x):
    return fb('P1/FB_Arthur_P1_' + x)


def p2(x):
    return fb('P2/FB_Arthur_P2_' + x)


def width(f):
    return f.get_editor_property('key_frames')[0].get_editor_property('sprite').get_editor_property('source_dimension').x


def title(n):
    return bb.title(n).splitlines()[0].strip()


def finish(bp, rel):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)


def insert_after(ed, node, pin, build, dy=-420):
    old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(node, pin, True).list_connected_pins()]
    bb.pin(node, pin, True).break_pin_links()
    p = node.get_node_pos()
    g = GB(ed, p.x + 120, p.y + dy)
    first, last = build(g)
    link(node, pin, first, 'execute')
    for n, pn in old:
        link(last, 'then', n, pn)


def insert_before(ed, node, build, dy=-420):
    ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(node, 'execute').list_connected_pins()]
    bb.pin(node, 'execute').break_pin_links()
    p = node.get_node_pos()
    g = GB(ed, p.x - 260, p.y + dy)
    first, last = build(g)
    for n, pn in ins:
        link(n, pn, first, 'execute')
    link(last, 'then', node, 'execute')


def evx(bp, name):
    m = [n for n in G.get_graph_editor(B.find_event_graph(bp)).list_all_nodes()
         if n.get_class().get_name() == 'K2Node_CustomEvent' and title(n) == name]
    need(len(m) == 1, name + ' ' + str(len(m)))
    return m[0]


def scale_by(g, node, pin_name, k):
    if abs(k - 1.0) < 1e-3 or not bb.has_pin(node, pin_name):
        return
    p = bb.pin(node, pin_name)
    src = p.list_connected_pins()
    if src:
        s = (src[0].get_owning_node(), str(src[0].get_pin_name()))
        p.break_pin_links()
        m = g.pure(KML + 'Multiply_DoubleDouble', B=k)
        link(s[0], s[1], m, 'A')
        link(m, 'ReturnValue', node, pin_name)
    else:
        lit(node, pin_name, float(str(p.get_pin_value()) or 1.0) * k)


def copy_inputs(src_node, dst_node, skip):
    """dst gets the same links / literals as src on every shared data input (not exec, not skip)."""
    for p in src_node.list_all_pins():
        n = str(p.get_pin_name())
        if not src_node.find_input_pin(n).is_valid() or n in skip or n in ('execute', 'self') or not bb.has_pin(dst_node, n):
            continue
        c = p.list_connected_pins()
        if c:
            link(c[0].get_owning_node(), str(c[0].get_pin_name()), dst_node, n)
        else:
            v = str(p.get_pin_value())
            if v:
                try:
                    lit(dst_node, n, v)
                except Exception:
                    pass


# ================================================================= 1. PhaseFB / ArtPhase2
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ARTC = bb.cls_path(art)
ev = G.get_graph_editor(B.find_event_graph(art))
need(not G.get_graph_editor_by_name(art, 'PhaseFB'), 'already built')
bb.add_var(art, ev, 'PhaseFBTmp', FBT, '', 'Arthur', editable=False)
bb.new_function(art, 'PhaseFB', (('P1', FBT), ('P2', FBT)), (('FB', FBT),))
bb.new_function(art, 'ArtPhase2', (), (('bP2', BOOL),))
B.compile_blueprint(art)
ed = bb.graph(art, 'PhaseFB')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
br = g.branch()
g.getv('bPhase2', br, 'Condition')
chain(e, br)
s2 = g.set('PhaseFBTmp')
link(e, 'P2', s2, 'PhaseFBTmp')
link(br, 'then', s2, 'execute')
s1 = g.set('PhaseFBTmp')
link(e, 'P1', s1, 'PhaseFBTmp')
link(br, 'else', s1, 'execute')
res = bb.result_of(ed)
link(s2, 'then', res, 'execute')
link(s1, 'then', res, 'execute')
g.getv('PhaseFBTmp', res, 'FB')
ed = bb.graph(art, 'ArtPhase2')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
res = bb.result_of(ed)
chain(e, res)
g.getv('bPhase2', res, 'bP2')
B.compile_blueprint(art)


def phase_call(g, a, b):
    c = g.call(ARTC + '.PhaseFB', P1=a, P2=b)
    return c


# ================================================================= 2. swap the old shared clips
MAP = {'TeleportArrive': 'TeleportArrive', 'TeleportDepart': 'TeleportDepart', 'BasicSlashWorld': 'BasicSlashWorld',
       'CrescentCharge': 'CrescentCharge', 'ShadowHandCharge': 'ShadowCharge', 'PullStunWaveWorld': 'ShadowStunWaveWorld',
       'BlinkSlashWorld': 'WhirlActiveWorld', 'ShadowHandRelease': 'ShadowRelease', 'SpikeImpactWorld': 'SpikeImpactWorld',
       'SpikeEmerge': 'SpikeEmerge', 'ShadowHandGrab': 'ShadowGrab'}
P2ONLY = {'OnAttackWindupStart': ('CrescentCharge', 'BeamCharge'), 'Evt_SafeRound': ('CrescentCharge', 'SafeOrbCharge')}


def owner_event(n, depth=0, seen=None):
    seen = seen if seen is not None else set()
    if n.get_path_name() in seen or depth > 120:
        return '?'
    seen.add(n.get_path_name())
    if n.get_class().get_name() in ('K2Node_CustomEvent', 'K2Node_Event', 'K2Node_FunctionEntry'):
        return title(n).split(' ')[0]
    for pn in ('execute', 'Exec', 'exec'):
        p = n.find_input_pin(pn)
        if p.is_valid():
            for q in p.list_connected_pins():
                r = owner_event(q.get_owning_node(), depth + 1, seen)
                if r != '?':
                    return r
    return '?'


swaps = []
for gr in B.list_graphs(art):
    ed = G.get_graph_editor(gr)
    for n in list(ed.list_all_nodes()):
        for pin_name in ('StartFB', 'LoopFB', 'EndFB'):
            if not bb.has_pin(n, pin_name):
                continue
            p = bb.pin(n, pin_name)
            v = str(p.get_pin_value())
            if p.list_connected_pins() or '/Final/Arthur/FX/FB_Arthur_' not in v:
                continue
            old_name = v.split('FB_Arthur_')[-1].split('.')[0].split("'")[0]
            ctx = owner_event(n)
            old_fb = fb('FB_Arthur_' + old_name)
            g = GB(ed, n.get_node_pos().x - 300, n.get_node_pos().y + 260)
            if ctx in P2ONLY and P2ONLY[ctx][0] == old_name:
                nf = p2(P2ONLY[ctx][1])
                lit(n, pin_name, nf)
                scale_by(g, n, 'FXScale' if bb.has_pin(n, 'FXScale') else 'Scale', width(old_fb) / width(nf))
                swaps.append(f'{ctx}:{old_name}->P2 {P2ONLY[ctx][1]}')
                continue
            if old_name not in MAP:
                swaps.append(f'{ctx}:{old_name} kept')
                continue
            a, b = p1(MAP[old_name]), p2(MAP[old_name])
            insert_before(ed, n, lambda g, a=a, b=b: (lambda c: (c, c))(phase_call(g, a, b)))
            pcs = [q.get_owning_node() for q in bb.pin(n, 'execute').list_connected_pins()]
            pc = [x for x in pcs if 'PhaseFB' in title(x).replace(' ', '')][0]
            link(pc, 'FB', n, pin_name)
            scale_by(g, n, 'FXScale' if bb.has_pin(n, 'FXScale') else 'Scale', width(old_fb) / width(a))
            swaps.append(f'{ctx}:{old_name}->{MAP[old_name]}')
B.compile_blueprint(art)
done.append('swaps ' + ', '.join(swaps))


# ================================================================= 3. new hooks in Arthur
def nodes_in(ed, pred):
    return [n for n in ed.list_all_nodes() if pred(n)]


# 3a CastSlash: warning fan at the arrival (copy of the slash ground FX inputs)
ed = bb.graph(art, 'CastSlash')
slash = nodes_in(ed, lambda n: 'SpawnGroundFX' in title(n).replace(' ', '') and bb.pin(n, 'StartFB').list_connected_pins()
                 and 'PhaseFB' in title(bb.pin(n, 'StartFB').list_connected_pins()[0].get_owning_node()).replace(' ', ''))
arrive = nodes_in(ed, lambda n: 'SpawnBodyFX' in title(n).replace(' ', '') and n.find_input_pin('Depth').is_valid()
                  and abs(float(str(n.find_input_pin('Depth').get_pin_value()) or 0) + 2.0) < 1e-3)
need(len(slash) >= 1 and len(arrive) == 1, f'CastSlash slash {len(slash)} arrive {len(arrive)}')


def warn_build(g):
    c = phase_call(g, p1('BasicWarningWorld'), p2('BasicWarningWorld'))
    gf = g.call(BASE + '.SpawnGroundFX')
    chain(c, gf)
    copy_inputs(slash[0], gf, ('StartFB', 'LoopFB', 'EndFB'))
    link(c, 'FB', gf, 'StartFB')
    return c, gf


insert_after(ed, arrive[0], 'then', warn_build)
done.append('basic warning')

# 3b Evt_WhirlStart: warning ring (scale like the whirl hits)
ev = G.get_graph_editor(B.find_event_graph(art))
whit = [n for n in ev.list_all_nodes() if 'SpawnGroundFX' in title(n).replace(' ', '') and owner_event(n) == 'Evt_WhirlHit']
need(len(whit) == 1, 'whirl hit fx')
ws = evx(art, 'Evt_WhirlStart')


def whirl_build(g):
    c = phase_call(g, p1('WhirlWarningWorld'), p2('WhirlWarningWorld'))
    gf = g.call(BASE + '.SpawnGroundFX')
    chain(c, gf)
    copy_inputs(whit[0], gf, ('StartFB', 'LoopFB', 'EndFB', 'Location'))
    al = g.pure(ACT + 'K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    link(al, 'ReturnValue', gf, 'Location')
    link(c, 'FB', gf, 'StartFB')
    return c, gf


insert_after(ev, ws, 'then', whirl_build)
done.append('whirl warning')

# 3c Evt_PullArm: shadow hand appears at the player
pa = evx(art, 'Evt_PullArm')


def appear_build(g):
    c = phase_call(g, p1('ShadowAppear'), p2('ShadowAppear'))
    pc = g.pure('/Script/Engine.GameplayStatics.GetPlayerCharacter', PlayerIndex=0)
    pl = g.pure(ACT + 'K2_GetActorLocation')
    link(pc, 'ReturnValue', pl, 'self')
    gf = g.call(BASE + '.SpawnGroundFX', Scale=1.0, StretchY=1.0, Life=0.0)
    chain(c, gf)
    link(pl, 'ReturnValue', gf, 'Location')
    link(c, 'FB', gf, 'StartFB')
    return c, gf


insert_after(ev, pa, 'then', appear_build)
done.append('shadow appear')

# 3d Evt_SafeBlast: impact at the centre + safe rings
sb = evx(art, 'Evt_SafeBlast')


def safe_build(g):
    imp = g.call(BASE + '.SpawnGroundFX', StartFB=p2('SafeImpactWorld'), Scale=3.0, StretchY=1.0, Life=0.0)
    g.getv('SafeCenter', imp, 'Location')
    fe = g.macro('ForEachLoop')
    chain(imp, fe, 'then', 'Exec')
    g.getv('SafePoints', fe, 'Array')
    ring = g.call(BASE + '.SpawnGroundFX', LoopFB=p2('SafeRingWorld'), StretchY=1.0)
    link(fe, 'LoopBody', ring, 'execute')
    link(fe, 'Array Element', ring, 'Location')
    sc = g.pure(KML + 'Multiply_DoubleDouble', B=1.0 / (88 * PX))
    g.getv('SafeRadius', sc, 'A')
    link(sc, 'ReturnValue', ring, 'Scale')
    tk = g.pure(KML + 'Subtract_IntInt', B=1)
    g.getv('SafeTicks', tk, 'A')
    tkd = g.pure(KML + 'Conv_IntToDouble')
    link(tk, 'ReturnValue', tkd, 'InInt')
    life = g.pure(KML + 'Multiply_DoubleDouble')
    link(tkd, 'ReturnValue', life, 'A')
    g.getv('SafeTickInterval', life, 'B')
    link(life, 'ReturnValue', ring, 'Life')
    join = g.branch()
    lit(join, 'Condition', True)
    link(fe, 'Completed', join, 'execute')
    return imp, join


insert_after(ev, sb, 'then', safe_build)
done.append('safe blast impact / rings')

# 3e CastSwordRain: warning circle at every zone telegraph
ed = bb.graph(art, 'CastSwordRain')
teles = [n for n in ed.list_all_nodes() if 'ShowBossTele' in title(n).replace(' ', '')]
for t_ in teles:
    def rain_build(g, t_=t_):
        c = phase_call(g, p1('RainWarningWorld'), p2('RainWarningWorld'))
        gf = g.call(BASE + '.SpawnGroundFX', StretchY=1.0, Life=0.0)
        chain(c, gf)
        loc = bb.pin(t_, 'Location').list_connected_pins() if bb.has_pin(t_, 'Location') else []
        if loc:
            link(loc[0].get_owning_node(), str(loc[0].get_pin_name()), gf, 'Location')
        sc = g.pure(KML + 'Multiply_DoubleDouble', B=1.0 / (56 * PX))
        g.getv('RainZoneRadius', sc, 'A')
        link(sc, 'ReturnValue', gf, 'Scale')
        link(c, 'FB', gf, 'StartFB')
        return c, gf
    insert_after(ed, t_, 'then', rain_build)
done.append(f'rain warnings {len(teles)}')

# 3f CastEnergyBeam: emitter on the body + beam art; Evt_SlashLine: grid art
BEAM_BP = bb.load(BPS + 'Final/BP_ArthurBeam')
BEAM = bb.cls_path(BEAM_BP)

# ================================================================= 4. BP_ArthurBeam visual
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SDL = u.SubobjectDataBlueprintFunctionLibrary
hs = S.k2_gather_subobject_data_for_blueprint(BEAM_BP)
root = [h for h in hs if isinstance(SDL.get_object(SDL.get_data(h)), u.SceneComponent)]
need(root, 'beam root')
need(not any(str(SDL.get_variable_name(SDL.get_data(h))) == 'BeamVis' for h in hs), 'BeamVis exists')
h, why = S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root[0], new_class=u.PaperFlipbookComponent, blueprint_context=BEAM_BP))
need(not str(why), 'BeamVis ' + str(why))
S.rename_subobject(h, u.Text('BeamVis'))
bv = SDL.get_object(SDL.get_data(h))
bv.set_collision_profile_name('NoCollision')
bv.set_editor_property('source_flipbook', p1('GridWarningWorld'))
for h2 in hs:   # old laser look (meshes) hidden in game
    o = SDL.get_object(SDL.get_data(h2))
    if isinstance(o, u.StaticMeshComponent):
        o.set_editor_property('hidden_in_game', True)
bev = G.get_graph_editor(B.find_event_graph(BEAM_BP))
for nm, t, d in (('WarnFB', FBT, ''), ('ActiveFB', FBT, ''), ('bArtCentered', BOOL, True), ('WarnPx', VEC, '128,64,0'),
                 ('ActivePx', VEC, '128,64,0')):
    bb.add_var(BEAM_BP, bev, nm, t, d, 'Beam', editable=True)
bb.new_function(BEAM_BP, 'SetBeamArt', (('Warn', FBT), ('Active', FBT), ('bCentered', BOOL)))
B.compile_blueprint(BEAM_BP)
ed = bb.graph(BEAM_BP, 'SetBeamArt')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
prev = e
for var, pn in (('WarnFB', 'Warn'), ('ActiveFB', 'Active'), ('bArtCentered', 'bCentered')):
    s_ = g.set(var)
    link(e, pn, s_, var)
    chain(prev, s_)
    prev = s_
for var, pn in (('WarnPx', 'Warn'), ('ActivePx', 'Active')):   # canvas of the clip (first frame)
    s_ = g.set(var)
    chain(prev, s_)
    # fixed canvas sizes of the art (both clips are 128 x 64)
    mv = g.pure(KML + 'MakeVector', X=128.0, Y=64.0, Z=0.0)
    link(mv, 'ReturnValue', s_, var)
    prev = s_
B.compile_blueprint(BEAM_BP)
tick = [n for n in bev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Tick' in title(n)]
need(len(tick) == 1, 'beam tick')
se = [q.get_owning_node() for q in bb.pin(tick[0], 'then', True).list_connected_pins()]
need(len(se) == 1, 'beam tick next')


def beam_vis(g):
    act = g.pure(KML + 'GreaterEqual_DoubleDouble')
    g.getv('Elapsed', act, 'A')
    g.getv('WarnTime', act, 'B')
    br = g.branch()
    link(act, 'ReturnValue', br, 'Condition')
    out = []
    for pin_, fv, pxv in (('then', 'ActiveFB', 'ActivePx'), ('else', 'WarnFB', 'WarnPx')):
        sf = g.call(PFC + 'SetFlipbook')
        g.getv('BeamVis', sf, 'self')
        g.getv(fv, sf, 'NewFlipbook')
        link(br, pin_, sf, 'execute')
        bk_ = g.pure(KML + 'BreakVector')
        g.getv(pxv, bk_, 'InVec')
        lx = g.pure(KML + 'Multiply_DoubleDouble', B=PX)
        link(bk_, 'X', lx, 'A')
        wy = g.pure(KML + 'Multiply_DoubleDouble', B=PX)
        link(bk_, 'Y', wy, 'A')
        sx = g.pure(KML + 'SafeDivide')
        g.getv('Length', sx, 'A')
        link(lx, 'ReturnValue', sx, 'B')
        sz = g.pure(KML + 'SafeDivide')
        g.getv('Width', sz, 'A')
        link(wy, 'ReturnValue', sz, 'B')
        ms = g.pure(KML + 'MakeVector', Y=1.0)
        link(sx, 'ReturnValue', ms, 'X')
        link(sz, 'ReturnValue', ms, 'Z')
        rs = g.call(SC + 'SetRelativeScale3D')
        g.getv('BeamVis', rs, 'self')
        chain(sf, rs)
        link(ms, 'ReturnValue', rs, 'NewScale3D')
        out.append(rs)
    db = g.pure(KML + 'BreakVector')
    g.getv('Dir', db, 'InVec')
    yaw = g.pure(KML + 'DegAtan2')
    link(db, 'Y', yaw, 'Y')
    link(db, 'X', yaw, 'X')
    rot = g.pure(KML + 'MakeRotator', Roll=-90.0, Pitch=0.0)
    link(yaw, 'ReturnValue', rot, 'Yaw')
    wr = g.call(SC + 'K2_SetWorldRotation', bSweep=False, bTeleport=True)
    g.getv('BeamVis', wr, 'self')
    link(rot, 'ReturnValue', wr, 'NewRotation')
    for r in out:
        link(r, 'then', wr, 'execute')
    half = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
    g.getv('Length', half, 'A')
    cen = g.pure(KML + 'SelectFloat', B=0.0)
    link(half, 'ReturnValue', cen, 'A')
    g.getv('bArtCentered', cen, 'bPickA')
    off = g.pure(KML + 'Multiply_VectorFloat')
    g.getv('Dir', off, 'A')
    link(cen, 'ReturnValue', off, 'B')
    up = g.pure(KML + 'Add_VectorVector', B='0,0,4')
    g.getv('Origin', up, 'A')
    loc = g.pure(KML + 'Add_VectorVector')
    link(up, 'ReturnValue', loc, 'A')
    link(off, 'ReturnValue', loc, 'B')
    wl = g.call(SC + 'K2_SetWorldLocation', bSweep=False, bTeleport=True)
    g.getv('BeamVis', wl, 'self')
    link(loc, 'ReturnValue', wl, 'NewLocation')
    chain(wr, wl)
    return br, wl


insert_after(bev, se[0], 'then', beam_vis, dy=-700)
finish(BEAM_BP, 'arthur beam')
done.append('beam vis')

# Arthur: SetBeamArt after the two beam spawns + emitter
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
for gr in B.list_graphs(art):
    ed = G.get_graph_editor(gr)
    for n in list(ed.list_all_nodes()):
        if 'SpawnActor' not in title(n).replace(' ', '') or 'ArthurBeam' not in title(n).replace(' ', ''):
            continue
        ctx = owner_event(n)
        if ctx == 'CastEnergyBeam':
            def b_build(g, n=n):
                c = g.call(BEAM + '.SetBeamArt', Warn=p2('EnergyWarningWorld'), Active=p2('EnergyBeamWorld'), bCentered=False)
                link(n, 'ReturnValue', c, 'self')
                em = g.call(BASE + '.SpawnBodyFX', LoopFB=p2('BeamEmitter'), Scale=1.0, OffsetX=0.0, OffsetY=60.0, Depth=0.5)
                chain(c, em)
                lf = g.pure(KML + 'Add_DoubleDouble')
                g.getv('BeamWarn', lf, 'A')
                g.getv('BeamActive', lf, 'B')
                link(lf, 'ReturnValue', em, 'Life')
                return c, em
            insert_after(ed, n, 'then', b_build)
            done.append('energy beam art')
        else:
            def s_build(g, n=n):
                w_ = phase_call(g, p1('GridWarningWorld'), p2('GridWarningWorld'))
                a_ = phase_call(g, p1('GridActiveWorld'), p2('GridActiveWorld'))
                chain(w_, a_)
                c = g.call(BEAM + '.SetBeamArt', bCentered=True)
                chain(a_, c)
                link(n, 'ReturnValue', c, 'self')
                link(w_, 'FB', c, 'Warn')
                link(a_, 'FB', c, 'Active')
                return w_, c
            insert_after(ed, n, 'then', s_build)
            done.append('slash line art ' + ctx)
finish(art, 'arthur')


# ================================================================= 5-7 spawned actors: phase check helper
def phase_branch(g, prev, prev_pin):
    """prev -> GetActorOfClass(Arthur) -> Cast -> ArtPhase2 -> Branch. returns branch (then = phase 2)."""
    ga = g.call('/Script/Engine.GameplayStatics.GetActorOfClass', False, ActorClass=B.generated_class(art))
    cast = g.node(g.find_action('castto', 'bp_boss_arthur'))
    link(prev, prev_pin, cast, 'execute')
    link(ga, 'ReturnValue', cast, 'Object')
    obj = [x for x in bb.output_pins(cast) if x.startswith('As')][0]
    ap = g.call(ARTC + '.ArtPhase2')
    link(cast, 'then', ap, 'execute')
    link(cast, obj, ap, 'self')
    br = g.branch()
    chain(ap, br)
    link(ap, 'bP2', br, 'Condition')
    return br, cast


def begin_or_end(bp, kind):
    evg = G.get_graph_editor(B.find_event_graph(bp))
    fn = 'ReceiveBeginPlay' if kind == 'begin' else 'ReceiveEndPlay'
    key = 'BeginPlay' if kind == 'begin' else 'EndPlay'
    ex = [n for n in evg.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and key in title(n).replace(' ', '')]
    need(ex or kind != 'begin', 'no BeginPlay node (a new override would skip the parent BeginPlay)')
    if not ex:
        B.add_event_override(bp, fn, u.IntPoint(0, 6000 if kind == 'begin' else 7000))
        B.compile_blueprint(bp)
        evg = G.get_graph_editor(B.find_event_graph(bp))
        ex = [n for n in evg.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and key in title(n).replace(' ', '')]
    return evg, ex[0]


def at_self(g):
    al = g.pure(ACT + 'K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    return al


def loop_fx_both(g, br, flip1, flip2, direction=None):
    out = []
    for pin_, flip in (('else', flip1), ('then', flip2)):
        sp = g.spawn(FXC)
        link(br, pin_, sp, 'execute')
        mt = g.pure(KML + 'MakeTransform')
        link(at_self(g), 'ReturnValue', mt, 'Location')
        link(mt, 'ReturnValue', sp, 'SpawnTransform')
        lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
        lit(sp, 'StartFB', flip)
        if direction:
            v = g.pure(ACT + 'GetVelocity')
            link(g.self_(), 'self', v, 'self')
            link(v, 'ReturnValue', sp, 'Direction')
        out.append(sp)
    return out


# 5. rain sword
rs = bb.load(BPS + 'Final/BP_ArthurRainSword')
cdo = u.get_default_object(B.generated_class(rs))
rev = G.get_graph_editor(B.find_event_graph(rs))
ARR_T = B.get_array_type(FBT)
for nm in ('RainHover', 'RainFall', 'RainEmbedded', 'RainBreak'):
    bb.add_var(rs, rev, nm + 'P2', ARR_T, '', 'RainSword', editable=True)
bb.add_var(rs, rev, 'ImpactFBP2', FBT, '', 'RainSword', editable=True)
B.compile_blueprint(rs)
cdo = u.get_default_object(B.generated_class(rs))
old_imp = cdo.get_editor_property('ImpactFB')
for nm, key in (('RainHover', 'Hover'), ('RainFall', 'Fall'), ('RainEmbedded', 'Embedded'), ('RainBreak', 'Break')):
    cdo.set_editor_property(nm, [p1(f'Rain{c}{key}') for c in 'ABCDE'])
    cdo.set_editor_property(nm + 'P2', [p2(f'Rain{c}{key}') for c in 'ABCDE'])
cdo.set_editor_property('ImpactFB', p1('RainImpactWorld'))
cdo.set_editor_property('ImpactFBP2', p2('RainImpactWorld'))
k_imp = width(old_imp) / width(p1('RainImpactWorld')) if old_imp else 1.0
S2 = u.get_engine_subsystem(u.SubobjectDataSubsystem)
for h in S2.k2_gather_subobject_data_for_blueprint(rs):
    o = SDL.get_object(SDL.get_data(h))
    if str(SDL.get_variable_name(SDL.get_data(h))) == 'Sprite':
        o.set_editor_property('source_flipbook', p1('RainAHover'))
# impact scale
for gr in B.list_graphs(rs):
    ed = G.get_graph_editor(gr)
    for n in list(ed.list_all_nodes()):
        for pn in ('StartFB', 'LoopFB'):
            if bb.has_pin(n, pn) and any(title(q.get_owning_node()).replace(' ', '') == 'GetImpactFB' or title(q.get_owning_node()) == 'Impact FB'
                                         for q in bb.pin(n, pn).list_connected_pins()):
                g = GB(ed, n.get_node_pos().x - 300, n.get_node_pos().y + 260)
                scale_by(g, n, 'FXScale' if bb.has_pin(n, 'FXScale') else 'Scale', k_imp)
rev, bp_ev = begin_or_end(rs, 'begin')


old_next = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(bp_ev, 'then', True).list_connected_pins()]
bb.pin(bp_ev, 'then', True).break_pin_links()
g = GB(rev, bp_ev.get_node_pos().x + 200, bp_ev.get_node_pos().y - 700)
br, cast = phase_branch(g, bp_ev, 'then')
prev = (br, 'then')
for nm in ('RainHover', 'RainFall', 'RainEmbedded', 'RainBreak', 'ImpactFB'):
    s_ = g.set(nm)
    link(prev[0], prev[1], s_, 'execute')
    g.getv(nm + 'P2' if nm != 'ImpactFB' else 'ImpactFBP2', s_, nm)
    prev = (s_, 'then')
for tn, tp in old_next:
    for src in (prev, (br, 'else'), (cast, 'CastFailed')):
        link(src[0], src[1], tn, tp)
finish(rs, 'rain sword')
done.append(f'rain sword phase art (impact x{k_imp:.2f})')

# 6. crescent: flight art in the construction script (after the parent call), end art at EndPlay
cr = bb.load(BPS + 'Final/BP_ArthurCrescent')
for h in S2.k2_gather_subobject_data_for_blueprint(cr):
    if str(SDL.get_variable_name(SDL.get_data(h))) == 'FlightVis':
        SDL.get_object(SDL.get_data(h)).set_editor_property('source_flipbook', p1('CrescentFlight'))
ed = bb.graph(cr, 'UserConstructionScript')
par = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction']
need(len(par) == 1, 'crescent UCS parent')


def cr_build(g):
    j = g.branch()
    lit(j, 'Condition', True)
    br, cast = phase_branch(g, j, 'then')
    sf = g.call(PFC + 'SetFlipbook', NewFlipbook=p2('CrescentFlight'))
    g.getv('FlightVis', sf, 'self')
    link(br, 'then', sf, 'execute')
    j2 = g.branch()
    lit(j2, 'Condition', True)
    for src in ((sf, 'then'), (br, 'else'), (cast, 'CastFailed')):
        link(src[0], src[1], j2, 'execute')
    return j, j2


insert_after(ed, par[0], 'then', cr_build)


def end_fx(bp, rel, a1, a2, direction):
    evg = G.get_graph_editor(B.find_event_graph(bp))
    need(not [n for n in evg.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'EndPlay' in title(n).replace(' ', '')],
         rel + ' EndPlay exists')
    B.add_event_override(bp, 'ReceiveEndPlay', u.IntPoint(0, 7000))
    B.compile_blueprint(bp)
    evg = G.get_graph_editor(B.find_event_graph(bp))
    ep = [n for n in evg.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'EndPlay' in title(n).replace(' ', '')][0]
    g = GB(evg, ep.get_node_pos().x + 200, ep.get_node_pos().y)
    br, cast = phase_branch(g, ep, 'then')
    loop_fx_both(g, br, p1(a1), p2(a2), direction=direction)


end_fx(cr, 'crescent', 'CrescentEnd', 'CrescentEnd', False)
finish(cr, 'crescent')
done.append('crescent flight / end')

# 7. flying swords: materialize / launch from Arthur (spawn events), break at the sword EndPlay
sw = bb.load(BPS + 'Final/BP_ArthurSword')
end_fx(sw, 'flying sword', 'FlyingSwordBreak', 'FlyingSwordBreak', True)
finish(sw, 'flying sword')
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
n_sw = 0
for n in list(ev.list_all_nodes()):
    if 'SpawnActor' not in title(n).replace(' ', '') or 'ArthurSword' not in title(n).replace(' ', ''):
        continue
    ctx = owner_event(n)
    clip = {'Evt_FeatherAim': 'FlyingSwordMaterialize', 'Evt_VolleySpawn': 'FlyingSwordMaterialize',
            'Evt_FeatherFire': 'FlyingSwordLaunch', 'Evt_VolleyFire': 'FlyingSwordLaunch'}.get(ctx)
    if not clip:
        continue

    def sw_build(g, n=n, clip=clip):
        c = phase_call(g, p1(clip), p2(clip))
        sp = g.spawn(FXC)
        chain(c, sp)
        al = g.pure(ACT + 'K2_GetActorLocation')
        link(n, 'ReturnValue', al, 'self')
        mt = g.pure(KML + 'MakeTransform')
        link(al, 'ReturnValue', mt, 'Location')
        link(mt, 'ReturnValue', sp, 'SpawnTransform')
        lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
        link(c, 'FB', sp, 'StartFB')
        v = g.pure(ACT + 'GetVelocity')
        link(n, 'ReturnValue', v, 'self')
        link(v, 'ReturnValue', sp, 'Direction')
        return c, sp
    insert_after(ev, n, 'then', sw_build)
    n_sw += 1
finish(art, 'arthur swords')
done.append(f'flying sword materialize / launch x{n_sw}, break')
u.log_warning('[ArthurPhaseFX] ' + ' | '.join(done) + f' backup {bk}')
