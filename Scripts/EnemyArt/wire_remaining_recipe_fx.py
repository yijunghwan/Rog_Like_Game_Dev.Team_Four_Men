"""Unreal Editor Python (editor closed): the last review-composite clips (2026-11-25, user '남은 것도 다 연결해줘';
Production/Composite_Recipes.py).
  BP_EnemyBase: ComboFXR / ComboFXL / ComboFXDepth; ComboHit start: IsValid(ComboFXR) -> PlayAttackFX (every combo hit).
     Wolf leader ComboFX = Melee/Bite (review: bite on every hit), its slot-3 first-bite FX cleared. Orc stays empty (one slash).
  Arthur Evt_WhirlHit last hit (Branch else, after the timer clear) -> PhaseFB(WhirlEndWorld) on the floor like the hits.
  Arthur Evt_PullDo -> ShadowLink behind the body for 0.48 s (review: centre +12 / +18 px).
  Arthur Evt_SafeOrb throw part (first tick after the charge): the orb is replaced by SafeOrbThrow (same place, SafeOrbEndScale);
     bOrbThrown reset where the orb is made (Evt_SafeRound).
  Arthur flying swords (FeatherFire / VolleyFire): after the launch FX -> PhaseFB(FlyingSwordTrail) loop FX attached to the sword
     (0.6 s).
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

bb.TAG[0] = '[RecipeRest]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/RecipeRestBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Base/BP_EnemyBase', 'Final/BP_Boss_Arthur', 'Ch1/BP_Boss_Wolf'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
FBT = B.get_object_reference_type(u.PaperFlipbook.static_class())
EBP = bb.load(BPS + 'Base/BP_EnemyBase')
EB = bb.cls_path(EBP)
FXC = B.generated_class(bb.load(BPS + 'Base/BP_EnemyLoopFX'))
ACT = '/Script/Engine.Actor.'
FX = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
done = []


def fb(p):
    a = u.load_asset('/Game/Game/Art/Characters/Enemies/' + p)
    need(a, p)
    return a


def afb(ph, name):
    return fb(f'Final/Arthur/FX/P{ph}/FB_Arthur_P{ph}_{name}')


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def outs(n, pin='then'):
    p = n.find_output_pin(pin)
    return [(q.get_owning_node(), str(q.get_pin_name())) for q in p.list_connected_pins()] if p.is_valid() else []


def insert_after(ed, node, pin, build, dy=-420):
    old = outs(node, pin)
    bb.pin(node, pin, True).break_pin_links()
    p = node.get_node_pos()
    g = GB(ed, p.x + 120, p.y + dy)
    first, last = build(g)
    link(node, pin, first, 'execute')
    for n, pn in old:
        link(last, 'then', n, pn)


def evx(bp, name):
    m = [n for n in G.get_graph_editor(B.find_event_graph(bp)).list_all_nodes()
         if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name]
    need(len(m) == 1, name)
    return m[0]


def finish(bp, rel):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)


def joined(g, br):
    j = g.branch()
    lit(j, 'Condition', True)
    return j


# ================================================================= combo FX (enemy base)
ev = G.get_graph_editor(B.find_event_graph(EBP))
if 'ComboFXR' not in [str(v) for v in B.list_member_variable_names(EBP)]:
    for nm, ty, d in (('ComboFXR', FBT, ''), ('ComboFXL', FBT, ''), ('ComboFXDepth', bb.T('real'), 0.4)):
        bb.add_var(EBP, ev, nm, ty, d, 'FX', editable=True)
    B.compile_blueprint(EBP)
    ed = bb.graph(EBP, 'ComboHit')
    en = bb.entry_of(ed)

    def combo(g):
        iv = g.pure('/Script/Engine.KismetSystemLibrary.IsValid')
        g.getv('ComboFXR', iv, 'Object')
        br = g.branch()
        link(iv, 'ReturnValue', br, 'Condition')
        pa = g.call(EB + '.PlayAttackFX', bAttach=True)
        g.getv('ComboFXR', pa, 'Right')
        g.getv('ComboFXL', pa, 'Left')
        g.getv('ComboFXDepth', pa, 'Depth')
        link(br, 'then', pa, 'execute')
        j = joined(g, br)
        link(pa, 'then', j, 'execute')
        link(br, 'else', j, 'execute')
        return br, j
    insert_after(ed, en, 'then', combo)
    finish(EBP, 'enemy base')
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
cdo = u.get_default_object(B.generated_class(wolf))
cdo.set_editor_property('ComboFXR', fb('Ch1/WolfLeader/FX/FB_WolfLeader_BossBite_R'))
cdo.set_editor_property('ComboFXL', fb('Ch1/WolfLeader/FX/FB_WolfLeader_BossBite_L'))
cdo.set_editor_property('ComboFXDepth', 0.4)
cdo.set_editor_property('AttackFX3R', None)
cdo.set_editor_property('AttackFX3L', None)
finish(wolf, 'wolf')
done.append('combo bite every hit')

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ARTC = bb.cls_path(art)
ev = G.get_graph_editor(B.find_event_graph(art))
names = [str(v) for v in B.list_member_variable_names(art)]

# ================================================================= whirl end
wh = evx(art, 'Evt_WhirlHit')
act = [n for n, _ in outs(wh)]
need(act and 'PhaseFB' in t(act[0]), 'whirl hit head')
gfx = [n for n, _ in outs(act[0])][0]
clr = [n for n in ev.list_all_nodes() if 'ClearandInvalidateTimerbyHandle' in t(n)
       and any(str(q.get_pin_name()) == 'else' for q in bb.pin(n, 'execute').list_connected_pins())
       and 'WhirlMoveTimer' in bb.title(bb.pin(n, 'Handle').list_connected_pins()[0].get_owning_node()).replace(' ', '')]
need(len(clr) == 1, 'whirl end clear')
if not outs(clr[0]):
    def wend(g):
        pc = g.call(ARTC + '.PhaseFB', P1=afb(1, 'WhirlEndWorld'), P2=afb(2, 'WhirlEndWorld'))
        gf = g.call(EB + '.SpawnGroundFX', StretchY=1.0, Life=0.0)
        chain(pc, gf)
        link(pc, 'FB', gf, 'StartFB')
        for pn in ('Scale', 'Location', 'Direction'):
            s = bb.pin(gfx, pn).list_connected_pins()
            if s:
                link(s[0].get_owning_node(), str(s[0].get_pin_name()), gf, pn)
        return pc, gf
    insert_after(ev, clr[0], 'then', wend)
    done.append('whirl end')

# ================================================================= shadow link
pd = evx(art, 'Evt_PullDo')


def link_fx(g):
    pc = g.call(ARTC + '.PhaseFB', P1=afb(1, 'ShadowLink'), P2=afb(2, 'ShadowLink'))
    bf = g.call(EB + '.SpawnBodyFX', Life=0.48, Scale=1.0, OffsetX=12 * 3.125, OffsetY=94.0, Depth=-0.5)
    chain(pc, bf)
    link(pc, 'FB', bf, 'LoopFB')
    return pc, bf


if not any('ShadowLink' in str(bb.pin(n, 'P1').get_pin_value()) for n in ev.list_all_nodes() if t(n) == 'PhaseFB'):
    insert_after(ev, pd, 'then', link_fx)
    done.append('shadow link')

# ================================================================= orb throw
if 'bOrbThrown' not in names:
    bb.add_var(art, ev, 'bOrbThrown', bb.T('bool'), False, 'Arthur', editable=False)
    B.compile_blueprint(art)
    ev = G.get_graph_editor(B.find_event_graph(art))
    so = evx(art, 'Evt_SafeOrb')
    iv = [n for n, _ in outs(so)][0]
    br = [n for n, _ in outs(iv, 'Is Valid')][0]
    need(br.get_class().get_name() == 'K2Node_IfThenElse', 'orb branch')
    mv = [n for n, _ in outs(br, 'else')]
    need(len(mv) == 1, 'orb throw move')

    def throw(g):
        b2 = g.branch()
        g.getv('bOrbThrown', b2, 'Condition')
        s1 = g.set('bOrbThrown')
        lit(s1, 'bOrbThrown', True)
        link(b2, 'else', s1, 'execute')
        old_loc = g.pure(ACT + 'K2_GetActorLocation')
        g.getv('SafeOrb', old_loc, 'self')
        sp = g.spawn(FXC)
        chain(s1, sp)
        mt = g.pure(KML + 'MakeTransform')
        link(old_loc, 'ReturnValue', mt, 'Location')
        link(mt, 'ReturnValue', sp, 'SpawnTransform')
        lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
        lit(sp, 'LoopFB', afb(2, 'SafeOrbThrow'))
        g.getv('SafeOrbEndScale', sp, 'FXScale')
        de = g.call(ACT + 'K2_DestroyActor')
        g.getv('SafeOrb', de, 'self')
        chain(sp, de)
        s2 = g.set('SafeOrb')
        link(sp, 'ReturnValue', s2, 'SafeOrb')
        chain(de, s2)
        j = joined(g, b2)
        link(s2, 'then', j, 'execute')
        link(b2, 'then', j, 'execute')
        return b2, j
    insert_after(ev, br, 'else', throw)
    sets = [n for n in ev.list_all_nodes() if t(n) == 'SetSafeOrb' and any('SpawnActor' in t(q.get_owning_node())
            for q in bb.pin(n, 'SafeOrb').list_connected_pins()) and 'SafeOrbCharge' in str(
            bb.pin(bb.pin(n, 'SafeOrb').list_connected_pins()[0].get_owning_node(), 'LoopFB').get_pin_value())]
    need(len(sets) == 1, 'orb create ' + str(len(sets)))

    def reset(g):
        s_ = g.set('bOrbThrown')
        lit(s_, 'bOrbThrown', False)
        return s_, s_
    insert_after(ev, sets[0], 'then', reset)
    done.append('orb throw art')

# ================================================================= sword trail
n_tr = 0
for n in list(ev.list_all_nodes()):
    if 'SpawnActor' not in t(n) or 'LoopFX' not in t(n):
        continue
    s = bb.pin(n, 'StartFB').list_connected_pins()
    if not s or 'FlyingSwordLaunch' not in str(bb.pin(s[0].get_owning_node(), 'P1').get_pin_value()):
        continue
    dirn = bb.pin(n, 'Direction').list_connected_pins()
    need(dirn, 'launch dir')
    vel = dirn[0].get_owning_node()   # GetVelocity(sword)
    sword = bb.pin(vel, 'self').list_connected_pins()[0]
    loc = bb.pin(bb.pin(n, 'SpawnTransform').list_connected_pins()[0].get_owning_node(), 'Location').list_connected_pins()[0]

    def trail(g, sword=sword, vel=vel, loc=loc):
        pc = g.call(ARTC + '.PhaseFB', P1=afb(1, 'FlyingSwordTrail'), P2=afb(2, 'FlyingSwordTrail'))
        sp = g.spawn(FXC)
        chain(pc, sp)
        mt = g.pure(KML + 'MakeTransform')
        link(loc.get_owning_node(), str(loc.get_pin_name()), mt, 'Location')
        link(mt, 'ReturnValue', sp, 'SpawnTransform')
        lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
        link(pc, 'FB', sp, 'LoopFB')
        lit(sp, 'Life', 0.6)
        link(vel, 'ReturnValue', sp, 'Direction')
        at = g.call(ACT + 'K2_AttachToActor', LocationRule='KeepWorld', RotationRule='KeepWorld', ScaleRule='KeepWorld',
                    bWeldSimulatedBodies=False)
        link(sp, 'ReturnValue', at, 'self')
        link(sword.get_owning_node(), str(sword.get_pin_name()), at, 'ParentActor')
        chain(sp, at)
        return pc, at
    insert_after(ev, n, 'then', trail)
    n_tr += 1
done.append(f'sword trail x{n_tr}')
finish(art, 'arthur')
u.log_warning('[RecipeRest] ' + ' | '.join(done) + f' backup {bk}')
