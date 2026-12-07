"""Unreal Editor Python (editor closed), 2026-12-04 user '거대 골렘기사 방어자세할 때 지금 방어중이라 표시할 만한 이펙트도 만들어주고
패링용 타격에 대한 이펙트도 만들어줘'. Art: ArtSource/Characters/Enemies/Production/GolemGuardFX_20261204 (Build_GolemGuardFX.py).
 1 Import GuardDomeStart / GuardDome / GuardDomeEnd / GuardRingWorld / ParryWaveWorld / ParryBurst ->
   /Game/Game/Art/Characters/Enemies/Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_<clip> (material = the existing ShieldShockWorld / BlockFlash).
 2 BP_GiantStoneGolem (backup):
   StartGuard end -> SpawnBodyFX(DomeStart -> Dome loop, Life 30, Scale 1.3 = body sprite scale, Depth +0.6) -> GuardDomeFX, attached
                  -> SpawnGroundFX(GuardRingWorld loop, Life 30, at the golem) -> GuardRingFX, attached.
   EndGuard start -> destroy GuardDomeFX / GuardRingFX if valid -> SpawnBodyFX(DomeEnd once, attached) -> original chain.
   Evt_ParryStrike end (after the parry hitbox + PlayAttackFX) -> SpawnGroundFX(ParryWaveWorld once, reach 2.88 m = parry radius)
                  -> SpawnBodyFX(ParryBurst, Scale 1.3, OffsetX 18 (facing side), OffsetY 45, Depth +0.8).
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, lit, chain, GB  # noqa: E402
import fximport as fi  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[GolemGuardFX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
SRC = P / 'ArtSource/Characters/Enemies/Production/GolemGuardFX_20261204'
DST = '/Game/Game/Art/Characters/Enemies/Ch3/GiantGolemKnight/FX'
bk = P / ('Saved/GolemGuardFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_GiantStoneGolem.uasset', bk)
MAT_W = fi.material_of(DST + '/FB_ShieldShockWorld_R')
MAT_B = fi.material_of(DST + '/FB_GiantGolemKnight_ShieldBlockFlash')
man = json.loads((SRC / 'GolemGuardFX_Manifest.json').read_text(encoding='utf-8'))
FB = {}
for name, m in man.items():
    pngs = [SRC / name / f'{name}_{i:02}.png' for i in range(m['frames'])]
    FB[name] = fi.import_flipbook(pngs, DST, 'GiantGolemKnight_' + name, m['size'], m['pivot'], m['frame_ms'],
                                  MAT_W if name.endswith('World') else MAT_B)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


gg = bb.load(BPS + 'Ch3/BP_GiantStoneGolem')
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
need('GuardDomeFX' not in [str(v) for v in B.list_member_variable_names(gg)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(gg))
ACT = B.get_object_reference_type(u.Actor.static_class())
bb.add_var(gg, ev, 'GuardDomeFX', ACT, '', 'Guard', editable=False)
bb.add_var(gg, ev, 'GuardRingFX', ACT, '', 'Guard', editable=False)
B.compile_blueprint(gg)


def body_fx(g, prev, pin, start=None, loop=None, life=0.0, scale=1.3, ox=0.0, oy=0.0, depth=0.6):
    n = g.call(BASE + '.SpawnBodyFX', Life=life, Scale=scale, OffsetX=ox, OffsetY=oy, Depth=depth)
    link(prev, pin, n, 'execute')
    if start:
        lit(n, 'StartFB', start)
    if loop:
        lit(n, 'LoopFB', loop)
    return n


def ground_fx(g, prev, pin, start=None, loop=None, life=0.0):
    n = g.call(BASE + '.SpawnGroundFX', Life=life, Scale=1.0, StretchY=1.0)
    link(prev, pin, n, 'execute')
    if start:
        lit(n, 'StartFB', start)
    if loop:
        lit(n, 'LoopFB', loop)
    loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', loc, 'self')
    link(loc, 'ReturnValue', n, 'Location')
    return n


def attach(g, prev, pin, fx_node):
    at = g.call('/Script/Engine.Actor.K2_AttachToActor', LocationRule='KeepWorld', RotationRule='KeepWorld', ScaleRule='KeepWorld',
                bWeldSimulatedBodies=False)
    link(prev, pin, at, 'execute')
    link(fx_node, 'FX', at, 'self')
    link(g.self_(), 'self', at, 'ParentActor')
    return at


def chain_end(ed, start):
    x = start
    while True:
        p = x.find_output_pin('then')
        nx = [q.get_owning_node() for q in p.list_connected_pins()] if p.is_valid() else []
        if not nx:
            return x
        x = nx[0]


# StartGuard
ed = bb.graph(gg, 'StartGuard')
end = chain_end(ed, bb.entry_of(ed))
g = GB(ed, end.get_node_pos().x + 300, end.get_node_pos().y)
d = body_fx(g, end, 'then', start=FB['GuardDomeStart'], loop=FB['GuardDome'], life=30.0)
sd = g.set('GuardDomeFX')
chain(d, sd)
link(d, 'FX', sd, 'GuardDomeFX')
a1 = attach(g, sd, 'then', d)
r = ground_fx(g, a1, 'then', loop=FB['GuardRingWorld'], life=30.0)
sr = g.set('GuardRingFX')
chain(r, sr)
link(r, 'FX', sr, 'GuardRingFX')
attach(g, sr, 'then', r)

# EndGuard
ed = bb.graph(gg, 'EndGuard')
e = bb.entry_of(ed)
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(e, 'then', True).list_connected_pins()]
bb.pin(e, 'then', True).break_pin_links()
g = GB(ed, 0, 900)
prev = (e, 'then')
for var in ('GuardDomeFX', 'GuardRingFX'):
    iv = g.macro('IsValid')
    link(prev[0], prev[1], iv, 'exec')
    g.getv(var, iv, 'InputObject')
    de = g.call('/Script/Engine.Actor.K2_DestroyActor')
    g.getv(var, de, 'self')
    link(iv, 'Is Valid', de, 'execute')
    cl = g.set(var)
    chain(de, cl)
    # both paths continue: valid -> destroyed + cleared, not valid -> straight on
    join = cl
    prev = None
    nx_iv = iv
    # next step hangs off both
    prev = ('JOIN', (cl, 'then'), (iv, 'Is Not Valid'))
    if var == 'GuardDomeFX':
        endfx = body_fx(g, cl, 'then', start=FB['GuardDomeEnd'])
        attach(g, endfx, 'then', endfx)
        tail = [n for n in ed.list_all_nodes() if t(n) == 'AttachActorToActor' or 'AttachToActor' in t(n)][-1]
        iv2 = g.macro('IsValid')
        link(tail, 'then', iv2, 'exec')
        link(iv, 'Is Not Valid', iv2, 'exec')
        g.getv('GuardRingFX', iv2, 'InputObject')
        de2 = g.call('/Script/Engine.Actor.K2_DestroyActor')
        g.getv('GuardRingFX', de2, 'self')
        link(iv2, 'Is Valid', de2, 'execute')
        cl2 = g.set('GuardRingFX')
        chain(de2, cl2)
        for o, op in nxt:
            link(cl2, 'then', o, op)
            link(iv2, 'Is Not Valid', o, op)
        break

# Evt_ParryStrike
ev = G.get_graph_editor(B.find_event_graph(gg))
ps = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_ParryStrike'][0]
hb = [n for n in ev.list_all_nodes() if t(n) == 'SpawnMeleeHitbox'][0]
end = chain_end(ev, hb)
g = GB(ev, end.get_node_pos().x + 300, end.get_node_pos().y)
w = ground_fx(g, end, 'then', start=FB['ParryWaveWorld'])
body_fx(g, w, 'then', start=FB['ParryBurst'], ox=18.0, oy=45.0, depth=0.8)
bb.check_pending()
B.compile_blueprint(gg)
errs = bb.errors(gg)
need(not errs, 'errors ' + str(errs))
need(A.save_loaded_asset(gg, False), 'save')
u.log_warning(f'[GolemGuardFX] imported {len(FB)} clips, guard dome + ring, parry wave + burst | backup {bk}')
