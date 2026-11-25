"""Unreal Editor Python (editor closed): connect the remaining imported enemy FX art (2026-11-24, user '그거 다 하면 이펙트 다 적용시키고').
Art imported by import_enemy_fx_folder.py (WolfLeader / GreenSlime / PurpleSlime / DungeonCore FX + core Collapse / Rubble /
WaveDamageTransitions). 32 px = 1 m (3.125 cm per px); camera-view floor drawings (2:1 canvas) use StretchY 2.

Wolf boss: Evt_GroundSlam hit -> SlamImpact (SlamHitRadius). Slam shockwave rings -> SlamRing at the same radius as each ring
  telegraph. Evt_LeapRing hit -> LeapTileRing (ring radius).
Green / purple slime: trail zone (SpawnGroundZone in Tick) -> zone decal hidden, Acid / Poison Start-Loop-End world clip for the
  zone lifetime and radius.
Dungeon core: BeginPlay barrier (Start -> Loop, kept in CoreBarrier). Each wave clear (after the wave damage): CoreWavesHit + 1 ->
  plays FB_DungeonCore_WaveNN (that wave's 10 transition frames) and holds FB_DungeonCore_HoldNN as the idle body, barrier ripple.
  Evt_CoreDepleted: barrier removed, Collapse -> Rubble left in place. Wave spawn: summon circle at the new enemy.
  BP_CoreBlast: ZoneImpactRingWorld + ZoneEruption at the blast. BP_CoreLaser: BeamVis flipbook (Warning while warning, Beam while
  active) laid along Dir every tick, Contact at the player on each hit. Bullets: new Ch3/BP_CoreManaBullet (copy of the shaman
  fireball with the mana bullet loop / impact art) as the core's ProjectileClass.
Arthur: BP_ArthurCrescent FlightVis (CrescentFlight turned to Facing in the construction script, old mesh hidden). Sword spike: per
  plus-circle SpikeImpactWorld + SpikeEmerge at the hit. ShadowHand pull: Grab at the player.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[RestFX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
AS = P / 'ArtSource/Characters/Enemies'
ART = '/Game/Game/Art/Characters/Enemies/'
PX = 3.125
REL = ['Ch1/BP_Boss_Wolf', 'Ch2/BP_Green_Slime', 'Ch3/BP_purple_Slime', 'Ch3/BP_Boss_DungeonCore', 'Ch3/BP_CoreBlast', 'Ch3/BP_CoreLaser',
       'Final/BP_Boss_Arthur', 'Final/BP_ArthurCrescent']
bk = P / ('Saved/RestFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
FXC = B.generated_class(bb.load(BPS + 'Base/BP_EnemyLoopFX'))
ACT = '/Script/Engine.Actor.'
SC = '/Script/Engine.SceneComponent.'
PFC = '/Script/Paper2D.PaperFlipbookComponent.'
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SDL = u.SubobjectDataBlueprintFunctionLibrary
done = []


def fb(path):
    a = u.load_asset(ART + path)
    need(a, 'flipbook ' + path)
    return a


def title(n):
    return bb.title(n).splitlines()[0].strip()


def find(ed, name, cls=None):
    return [n for n in ed.list_all_nodes() if title(n).replace(' ', '') == name.replace(' ', '') and (cls is None or n.get_class().get_name() == cls)]


def src(node, pin):
    c = bb.pin(node, pin).list_connected_pins()
    return (c[0].get_owning_node(), str(c[0].get_pin_name())) if c else None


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
    g = GB(ed, p.x - 200, p.y + dy)
    first, last = build(g)
    for n, pn in ins:
        link(n, pn, first, 'execute')
    link(last, 'then', node, 'execute')


def ground(g, loc, start=None, loop=None, end=None, life=0.0, scale=1.0, stretch=1.0, owner=None):
    """BP_EnemyBase.SpawnGroundFX (floor height + flat layer). loc / scale / life: literal, (node, pin) or 'Var'."""
    n = g.call(BASE + '.SpawnGroundFX', StretchY=stretch)
    if owner:
        link(owner[0], owner[1], n, 'self')
    for k, v in (('StartFB', start), ('LoopFB', loop), ('EndFB', end)):
        if v is not None:
            lit(n, k, v)
    for k, v in (('Location', loc), ('Life', life), ('Scale', scale)):
        if isinstance(v, tuple):
            link(v[0], v[1], n, k)
        elif isinstance(v, str):
            g.getv(v, n, k)
        else:
            lit(n, k, v)
    return n


def mul(g, a, k):
    m = g.pure(KML + 'Multiply_DoubleDouble', B=k)
    if isinstance(a, tuple):
        link(a[0], a[1], m, 'A')
    else:
        g.getv(a, m, 'A')
    return (m, 'ReturnValue')


def loopfx(g, loc, start=None, loop=None, end=None, life=0.0, scale=1.0, stretch=1.0):
    """Spawn BP_EnemyLoopFX directly (for actors that are not enemies)."""
    sp = g.spawn(FXC)
    mt = g.pure(KML + 'MakeTransform')
    link(loc[0], loc[1], mt, 'Location')
    link(mt, 'ReturnValue', sp, 'SpawnTransform')
    lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
    for k, v in (('StartFB', start), ('LoopFB', loop), ('EndFB', end)):
        if v is not None:
            lit(sp, k, v)
    for k, v in (('Life', life), ('FXScale', scale), ('StretchY', stretch)):
        if isinstance(v, tuple):
            link(v[0], v[1], sp, k)
        else:
            lit(sp, k, v)
    return sp


def self_loc(g):
    al = g.pure(ACT + 'K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    return (al, 'ReturnValue')


def finish(bp, rel):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)


# ================================================================ wolf boss
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
ev = G.get_graph_editor(B.find_event_graph(wolf))
WL = 'Ch1/WolfLeader/FX/FB_WolfLeader_'
n_w = 0
for dc in find(ev, 'DamageCircleAt'):
    loc = src(dc, 'Location')
    rad = src(dc, 'Radius')
    lt = title(loc[0]) if loc else ''
    if 'SlamCenter' in lt.replace(' ', '') and rad and 'SlamHitRadius' in title(rad[0]).replace(' ', ''):
        insert_after(ev, dc, 'then', lambda g, loc=loc: (lambda n: (n, n))(
            ground(g, loc, start=fb(WL + 'SlamImpact'), scale=mul(g, 'SlamHitRadius', 2.0 / (192 * PX)), stretch=2.0)))
        n_w += 1
    elif 'RingCenter' in lt.replace(' ', '') and rad:
        insert_after(ev, dc, 'then', lambda g, loc=loc, rad=rad: (lambda n: (n, n))(
            ground(g, loc, start=fb(WL + 'LeapTileRing'), scale=mul(g, rad, 2.0 / (512 * PX)), stretch=2.0)))
        n_w += 1
# slam shockwave rings: the ring telegraph shown at SlamCenter with a computed radius (not SlamHitRadius)
for te in find(ev, 'ShowBossTele'):
    loc, rad = src(te, 'Location'), src(te, 'Radius')
    if loc and rad and 'SlamCenter' in title(loc[0]).replace(' ', '') and 'SlamHitRadius' not in title(rad[0]).replace(' ', '') \
            and rad[0].get_class().get_name() != 'K2Node_VariableGet':
        insert_after(ev, te, 'then', lambda g, loc=loc, rad=rad: (lambda n: (n, n))(
            ground(g, loc, start=fb(WL + 'SlamRing'), scale=mul(g, rad, 2.0 / (256 * PX)), stretch=2.0)))
        n_w += 1
finish(wolf, 'wolf')
done.append(f'wolf hooks {n_w}')

# ================================================================ slimes
for rel, kind, word in (('Ch2/BP_Green_Slime', 'Ch2/GreenSlime/FX/FB_GreenSlime_', 'Acid'), ('Ch3/BP_purple_Slime', 'Ch3/PurpleSlime/FX/FB_PurpleSlime_', 'Poison')):
    bp = bb.load(BPS + rel)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    zs = find(ev, 'SpawnGroundZone')
    need(len(zs) == 1, rel + ' zone')
    z = zs[0]
    radius = float(str(z.find_input_pin('Radius').get_pin_value()) or 100)
    life = float(str(z.find_input_pin('Lifetime').get_pin_value()) or 4)
    loc = src(z, 'Location')

    def build(g, z=z, loc=loc, radius=radius, life=life, kind=kind, word=word):
        hd = g.call(BPS + 'Base/BP_GroundZone.BP_GroundZone_C.HideDecal')
        link(z, 'Zone', hd, 'self')
        f = ground(g, loc, start=fb(kind + word + 'StartWorld'), loop=fb(kind + word + 'LoopWorld'), end=fb(kind + word + 'EndWorld'),
                   life=life, scale=radius * 2.0 / (38 * PX))
        chain(hd, f)
        return hd, f
    insert_after(ev, z, 'then', build)
    finish(bp, rel)
    done.append(f'{rel} pool r{radius} {life}s')

# ================================================================ dungeon core
CORE = 'Ch3/DungeonCore/'
tr = fb(CORE + 'Body/FB_DungeonCore_WaveDamageTransitions')
keys = list(tr.get_editor_property('key_frames'))
need(len(keys) == 100, 'core transitions 100 frames')
FBF = u.PaperFlipbookFactory()
T = u.AssetToolsHelpers.get_asset_tools()
waves, holds = [], []
for w in range(10):
    for kind, ks in (('Wave', keys[w * 10:(w + 1) * 10]), ('Hold', [keys[w * 10 + 9]])):
        name = f'FB_DungeonCore_{kind}{w + 1:02}'
        path = ART + CORE + 'Body/' + name
        f = u.load_asset(path) if A.does_asset_exist(path) else T.create_asset(name, ART + CORE + 'Body', u.PaperFlipbook, FBF)
        nk = []
        for k in ks:
            k2 = u.PaperFlipbookKeyFrame()
            k2.set_editor_property('sprite', k.get_editor_property('sprite'))
            k2.set_editor_property('frame_run', k.get_editor_property('frame_run'))
            nk.append(k2)
        f.set_editor_property('key_frames', nk)
        f.set_editor_property('frames_per_second', 100.0)
        f.set_editor_property('default_material', tr.get_editor_property('default_material'))
        need(A.save_loaded_asset(f, False), 'save ' + name)
        (waves if kind == 'Wave' else holds).append(f)

# mana bullet projectile (copy of the shaman fireball)
MB = BPS + 'Ch3/BP_CoreManaBullet'
if not A.does_asset_exist(MB):
    need(A.duplicate_asset(BPS + 'Ch2/BP_ShamanFireball', MB), 'duplicate fireball')
mb = bb.load(MB)
mcdo = u.get_default_object(B.generated_class(mb))
set_fb = []
for v in [str(x) for x in B.list_member_variable_names(mb)]:
    try:
        cur = mcdo.get_editor_property(v)
    except Exception:
        continue
    if isinstance(cur, u.PaperFlipbook) or (cur is None and ('FB' in v or 'Flipbook' in v or 'Impact' in v)):
        new = fb(CORE + 'FX/FB_DungeonCore_ManaBullet' + ('Impact' if 'Impact' in v or 'Hit' in v else 'Loop'))
        try:
            mcdo.set_editor_property(v, new)
            set_fb.append(v)
        except Exception:
            pass
for h in S.k2_gather_subobject_data_for_blueprint(mb):
    o = SDL.get_object(SDL.get_data(h))
    if isinstance(o, u.PaperFlipbookComponent):
        o.set_editor_property('source_flipbook', fb(CORE + 'FX/FB_DungeonCore_ManaBulletLoop'))
        set_fb.append('comp ' + str(SDL.get_variable_name(SDL.get_data(h))))
finish(mb, 'mana bullet')
done.append('mana bullet ' + str(set_fb))

core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
FB_ARR = B.get_array_type(B.get_object_reference_type(u.PaperFlipbook))
bb.add_var(core, ev, 'CoreWaveFBs', FB_ARR, '', 'CoreArt', editable=True)
bb.add_var(core, ev, 'CoreHoldFBs', FB_ARR, '', 'CoreArt', editable=True)
bb.add_var(core, ev, 'CoreWavesHit', bb.T('int'), 0, 'CoreArt', editable=False)
bb.add_var(core, ev, 'CoreBarrier', B.get_object_reference_type(u.Actor), '', 'CoreArt', editable=False)
B.compile_blueprint(core)
ev = G.get_graph_editor(B.find_event_graph(core))
# barrier at BeginPlay
bpe = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'BeginPlay' in title(n).replace(' ', '')]
need(len(bpe) == 1, 'core BeginPlay')


def barrier(g):
    n = g.call(BASE + '.SpawnBodyFX', StartFB=fb(CORE + 'FX/FB_DungeonCore_BarrierStart'), LoopFB=fb(CORE + 'FX/FB_DungeonCore_BarrierLoop'),
               Life=0.0, Scale=1.0, OffsetX=0.0, OffsetY=0.0, Depth=2.0)
    s = g.set('CoreBarrier')
    chain(n, s)
    link(n, 'FX', s, 'CoreBarrier')
    return n, s


insert_after(ev, bpe[0], 'then', barrier)
# wave clear art: after the wave-clear ApplyCombatDamage in Evt_CheckWave
dmg = [n for n in find(ev, 'ApplyCombatDamage')]
wave_dmg = []
for d in dmg:
    cur = d
    for _ in range(80):
        ins = [q.get_owning_node() for q in bb.pin(cur, 'execute').list_connected_pins()] if bb.has_pin(cur, 'execute') else \
              [q.get_owning_node() for p in cur.list_all_pins() if str(p.get_pin_name()) in ('exec', 'Exec') for q in p.list_connected_pins()]
        if not ins:
            break
        cur = ins[0]
    if title(cur).startswith('Evt_CheckWave'):
        wave_dmg.append(d)
need(len(wave_dmg) == 1, 'wave clear damage node: ' + str(len(wave_dmg)))


def wave_art(g):
    inc = g.set('CoreWavesHit')
    ai = g.pure(KML + 'Add_IntInt', B=1)
    g.getv('CoreWavesHit', ai, 'A')
    link(ai, 'ReturnValue', inc, 'CoreWavesHit')
    idx = g.pure(KML + 'Clamp', Min=0, Max=9)
    sb = g.pure(KML + 'Subtract_IntInt', B=1)
    g.getv('CoreWavesHit', sb, 'A')
    link(sb, 'ReturnValue', idx, 'Value')
    wv = g.pure(ARR + 'Array_Get')
    g.getv('CoreWaveFBs', wv, 'TargetArray')
    link(idx, 'ReturnValue', wv, 'Index')
    hv = g.pure(ARR + 'Array_Get')
    g.getv('CoreHoldFBs', hv, 'TargetArray')
    link(idx, 'ReturnValue', hv, 'Index')
    w_out, h_out = bb.output_pins(wv)[0], bb.output_pins(hv)[0]
    s1 = g.set('AnimIdleR')
    chain(inc, s1)
    link(hv, h_out, s1, 'AnimIdleR')
    s2 = g.set('AnimIdleL')
    chain(s1, s2)
    link(hv, h_out, s2, 'AnimIdleL')
    pa = g.call(BASE + '.PlayAnim', Loop=False, Restart=True)
    chain(s2, pa)
    link(wv, w_out, pa, 'Right')
    link(wv, w_out, pa, 'Left')
    lk = g.set('AnimLockUntil')
    chain(pa, lk)
    ad = g.pure(KML + 'Add_DoubleDouble', B=0.6)
    link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', ad, 'A')
    link(ad, 'ReturnValue', lk, 'AnimLockUntil')
    rp = g.call(BASE + '.SpawnBodyFX', StartFB=fb(CORE + 'FX/FB_DungeonCore_BarrierRipple'), Life=0.0, Scale=1.0, OffsetX=0.0,
                OffsetY=0.0, Depth=3.0)
    chain(lk, rp)
    return inc, rp


insert_after(ev, wave_dmg[0], 'then', wave_art)
# collapse on depletion (before the destroy)
dep_ok = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and title(n) == 'Evt_CoreDepleted']
need(len(dep_ok) == 1, 'Evt_CoreDepleted')   # collapse starts when the core is depleted (its chain has two destroy paths)


def collapse(g):
    iv = g.macro('IsValid')
    g.getv('CoreBarrier', iv, 'InputObject')
    db = g.call(ACT + 'K2_DestroyActor')
    link(iv, 'Is Valid', db, 'execute')
    g.getv('CoreBarrier', db, 'self')
    sp = loopfx(g, self_loc(g), start=fb(CORE + 'Body/FB_DungeonCore_Collapse'), loop=fb(CORE + 'Body/FB_DungeonCore_Rubble'))
    link(db, 'then', sp, 'execute')
    link(iv, 'Is Not Valid', sp, 'execute')
    # iv has no 'execute' pin: wrap the macro behind a Sequence-free start node
    return iv, sp


outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(dep_ok[0], 'then', True).list_connected_pins()]
bb.pin(dep_ok[0], 'then', True).break_pin_links()
p = dep_ok[0].get_node_pos()
g = GB(ev, p.x + 100, p.y - 450)
iv, sp = collapse(g)
link(dep_ok[0], 'then', iv, 'exec')
for n, pn in outs:
    link(sp, 'then', n, pn)
# summon circle at each wave enemy
ed = bb.graph(core, 'SpawnWaveKind')
sas = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass']
need(len(sas) == 1, 'wave spawn')
sa = sas[0]


def summon(g):
    al = g.pure(ACT + 'K2_GetActorLocation')
    link(sa, 'ReturnValue', al, 'self')
    n = ground(g, (al, 'ReturnValue'), start=fb(CORE + 'FX/FB_DungeonCore_SummonStartWorld'), loop=fb(CORE + 'FX/FB_DungeonCore_SummonLoopWorld'),
               end=fb(CORE + 'FX/FB_DungeonCore_SummonEndWorld'), life=0.4, scale=0.7)
    return n, n


insert_after(ed, sa, 'then', summon)
B.compile_blueprint(core)
ccdo = u.get_default_object(B.generated_class(core))
ccdo.set_editor_property('CoreWaveFBs', waves)
ccdo.set_editor_property('CoreHoldFBs', holds)
ccdo.set_editor_property('ProjectileClass', B.generated_class(mb))
finish(core, 'core')
done.append('core barrier/wave art/collapse/summon/bullet class')

# BP_CoreBlast: impact ring + eruption at the blast
blast = bb.load(BPS + 'Ch3/BP_CoreBlast')
ev = G.get_graph_editor(B.find_event_graph(blast))
dcs = find(ev, 'DamageCircleAt')
need(len(dcs) == 1, 'blast damage')


def blast_fx(g):
    a = loopfx(g, self_loc(g), start=fb(CORE + 'FX/FB_DungeonCore_ZoneImpactRingWorld'), scale=mul(g, 'Radius', 2.0 / (128 * PX)))
    b = loopfx(g, self_loc(g), start=fb(CORE + 'FX/FB_DungeonCore_ZoneEruption'), scale=mul(g, 'Radius', 2.0 / (96 * PX)))
    chain(a, b)
    return a, b


insert_before(ev, dcs[0], blast_fx)
finish(blast, 'core blast')

# BP_CoreLaser: beam flipbook along Dir + contact on hit
laser = bb.load(BPS + 'Ch3/BP_CoreLaser')
hs = S.k2_gather_subobject_data_for_blueprint(laser)
root = [h for h in hs if isinstance(SDL.get_object(SDL.get_data(h)), u.SceneComponent)]
need(root, 'laser root')
if not any(str(SDL.get_variable_name(SDL.get_data(h))) == 'BeamVis' for h in hs):
    h, why = S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root[0], new_class=u.PaperFlipbookComponent, blueprint_context=laser))
    need(not str(why), 'BeamVis ' + str(why))
    S.rename_subobject(h, u.Text('BeamVis'))
    bv = SDL.get_object(SDL.get_data(h))
    bv.set_collision_profile_name('NoCollision')
    bv.set_editor_property('source_flipbook', fb(CORE + 'FX/FB_DungeonCore_LaserWarning'))
B.compile_blueprint(laser)
ev = G.get_graph_editor(B.find_event_graph(laser))
tick = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Tick' in title(n)]
need(len(tick) == 1, 'laser tick')
se = [q.get_owning_node() for q in bb.pin(tick[0], 'then', True).list_connected_pins()]
need(len(se) == 1 and title(se[0]).startswith('Set Elapsed'), 'tick -> Set Elapsed')


def beam_vis(g):
    act = g.pure(KML + 'GreaterEqual_DoubleDouble')
    g.getv('Elapsed', act, 'A')
    g.getv('WarnTime', act, 'B')
    br = g.branch()
    link(act, 'ReturnValue', br, 'Condition')
    out = []
    for pin_, flip, px_len, px_w in (('then', 'FB_DungeonCore_LaserBeam', 64, 16), ('else', 'FB_DungeonCore_LaserWarning', 128, 8)):
        sf = g.call(PFC + 'SetFlipbook', NewFlipbook=fb(CORE + 'FX/' + flip))
        g.getv('BeamVis', sf, 'self')
        link(br, pin_, sf, 'execute')
        ms = g.pure(KML + 'MakeVector', Y=1.0)
        link(*mul(g, 'Length', 1.0 / (px_len * PX)), ms, 'X')
        link(*mul(g, 'Width', 1.0 / (px_w * PX)), ms, 'Z')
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
    up = g.pure(KML + 'Add_VectorVector', B='0,0,4')
    g.getv('Origin', up, 'A')
    wl = g.call(SC + 'K2_SetWorldLocation', bSweep=False, bTeleport=True)
    g.getv('BeamVis', wl, 'self')
    link(up, 'ReturnValue', wl, 'NewLocation')
    chain(wr, wl)
    return br, wl


insert_after(ev, se[0], 'then', beam_vis, dy=-700)
dms = find(ev, 'ApplyCombatDamage')
need(len(dms) == 1, 'laser damage')


def contact(g):
    pl = g.pure(ACT + 'K2_GetActorLocation')
    g.getv('Player', pl, 'self')
    n = loopfx(g, (pl, 'ReturnValue'), start=fb(CORE + 'FX/FB_DungeonCore_LaserContact'))
    return n, n


insert_after(ev, dms[0], 'then', contact)
finish(laser, 'core laser')
done.append('core blast + laser beam/contact')

# ================================================================ Arthur crescent flight
cr = bb.load(BPS + 'Final/BP_ArthurCrescent')
hs = S.k2_gather_subobject_data_for_blueprint(cr)
if not any(str(SDL.get_variable_name(SDL.get_data(h))) == 'FlightVis' for h in hs):
    coll = [h for h in hs if isinstance(SDL.get_object(SDL.get_data(h)), u.SphereComponent)]
    need(coll, 'crescent root sphere')
    h, why = S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=coll[0], new_class=u.PaperFlipbookComponent, blueprint_context=cr))
    need(not str(why), 'FlightVis ' + str(why))
    S.rename_subobject(h, u.Text('FlightVis'))
    o = SDL.get_object(SDL.get_data(h))
    o.set_collision_profile_name('NoCollision')
    o.set_editor_property('source_flipbook', fb('Final/Arthur/FX/FB_Arthur_CrescentFlight'))
B.compile_blueprint(cr)
ucs = G.get_graph_editor(B.find_graph(cr, 'UserConstructionScript')) if hasattr(B, 'find_graph') else bb.graph(cr, 'UserConstructionScript')
ent = bb.entry_of(ucs)
tail = ent
while True:
    t = tail.find_output_pin('then')
    nx = t.list_connected_pins() if t.is_valid() else []
    if not nx:
        break
    tail = nx[0].get_owning_node()
p = tail.get_node_pos()
g = GB(ucs, p.x + 300, p.y)
fdb = g.pure(KML + 'BreakVector')
g.getv('Facing', fdb, 'InVec')
yaw = g.pure(KML + 'DegAtan2')
link(fdb, 'Y', yaw, 'Y')
link(fdb, 'X', yaw, 'X')
rot = g.pure(KML + 'MakeRotator', Roll=-90.0, Pitch=0.0)
link(yaw, 'ReturnValue', rot, 'Yaw')
wr = g.call(SC + 'K2_SetWorldRotation', bSweep=False, bTeleport=True)
g.getv('FlightVis', wr, 'self')
link(rot, 'ReturnValue', wr, 'NewRotation')
link(tail, 'then', wr, 'execute')
hv = g.call(SC + 'SetVisibility', bNewVisibility=False, bPropagateToChildren=False)
g.getv('Visual', hv, 'self')
chain(wr, hv)
finish(cr, 'crescent')

# ================================================================ Arthur sword spike + shadow hand grab
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
loops = []
for fe in [n for n in ev.list_all_nodes() if 'ForEachLoop' in title(n).replace(' ', '')]:
    lb = [q.get_owning_node() for q in bb.pin(fe, 'LoopBody', True).list_connected_pins()]
    cp = [q.get_owning_node() for q in bb.pin(fe, 'Completed', True).list_connected_pins()]
    arr = src(fe, 'Array')
    if arr and 'SpikePlus' in title(arr[0]).replace(' ', '') and lb and 'IsValid' in title(lb[0]).replace(' ', '') and cp \
            and cp[0].get_class().get_name() == 'K2Node_IfThenElse':
        loops.append(fe)
need(len(loops) == 1, 'spike hit loop: ' + str(len(loops)))
fe = loops[0]


def spike_fx(g):
    el = (fe, 'Array Element')
    a = ground(g, el, start=fb('Final/Arthur/FX/FB_Arthur_SpikeImpactWorld'), scale=mul(g, 'SpikeRadius', 2.0 / (104 * PX)))
    b = ground(g, el, start=fb('Final/Arthur/FX/FB_Arthur_SpikeEmerge'), scale=1.0)
    chain(a, b)
    return a, b


old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(fe, 'LoopBody', True).list_connected_pins()]
bb.pin(fe, 'LoopBody', True).break_pin_links()
p = fe.get_node_pos()
g = GB(ev, p.x + 150, p.y + 500)
a, b = spike_fx(g)
link(fe, 'LoopBody', a, 'execute')
for n, pn in old:
    link(b, 'then', n, pn)
pd = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and title(n) == 'Evt_PullDo']
need(len(pd) == 1, 'Evt_PullDo')


def grab(g):
    pl = g.pure(ACT + 'K2_GetActorLocation')
    g.getv('TargetActor', pl, 'self')
    n = ground(g, (pl, 'ReturnValue'), start=fb('Final/Arthur/FX/FB_Arthur_ShadowHandGrab'), scale=1.0)
    return n, n


insert_after(ev, pd[0], 'then', grab)
finish(art, 'Arthur')
done.append('arthur crescent flight / spike / grab')
u.log_warning('[RestFX] done ' + ' | '.join(done) + f' backup {bk}')
