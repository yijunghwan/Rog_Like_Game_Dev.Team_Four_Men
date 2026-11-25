"""Unreal Editor Python (editor closed): third part of the Arthur phase art (2026-11-25) - projectiles.
The crescent / flying sword cannot ask Arthur (no usable owner reference), so Arthur tells them:
  BP_EnemyProjectile: bP2Art + ApplyPhase2Art() (sets bP2Art); BP_ArthurCrescent override -> Parent + FlightVis = P2 flight.
  BP_EnemyBase.FireProjectile: LastProjectile = the spawned projectile (new var).
  Arthur Evt_CrescentVolley: after each FireAtAngle -> bPhase2 ? LastProjectile.ApplyPhase2Art.
  Arthur sword spawns: Evt_FeatherAim / Evt_VolleySpawn -> Materialize, Evt_FeatherFire / Evt_VolleyFire -> Launch (PhaseFB at the
  sword), and bPhase2 ? sword.ApplyPhase2Art.
  Crescent / sword EndPlay: bP2Art ? P2 : P1 CrescentEnd / FlyingSwordBreak at the actor. FlightVis default = P1 flight.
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

bb.TAG[0] = '[ArthurPhaseFX3]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
ART = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
REL = ['Final/BP_Boss_Arthur', 'Final/BP_ArthurCrescent', 'Final/BP_ArthurSword', 'Base/BP_EnemyBase', 'Base/BP_EnemyProjectile']
bk = P / ('Saved/ArthurPhaseFX3Backup_' + time.strftime('%Y%m%d_%H%M%S'))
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


art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ARTC = bb.cls_path(art)
S2 = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SDL = u.SubobjectDataBlueprintFunctionLibrary


def phase_call(g, a, b):
    return g.call(ARTC + '.PhaseFB', P1=a, P2=b)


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


EB_BP = bb.load(BPS + 'Base/BP_EnemyBase')
EB = bb.cls_path(EB_BP)
PR_BP = bb.load(BPS + 'Base/BP_EnemyProjectile')
PR = bb.cls_path(PR_BP)
PR_T = B.get_object_reference_type(B.generated_class(PR_BP))

# projectile flag + function
pev = G.get_graph_editor(B.find_event_graph(PR_BP))
need(not G.get_graph_editor_by_name(PR_BP, 'ApplyPhase2Art'), 'already built')
fp = G.get_graph_editor_by_name(EB_BP, 'FireProjectile')
need(fp, 'FireProjectile graph')
need(len([n for n in fp.list_all_nodes() if 'SpawnActor' in title(n).replace(' ', '')]) == 1, 'FireProjectile spawn')
bb.add_var(PR_BP, pev, 'bP2Art', BOOL, False, 'Projectile', editable=True)
bb.new_function(PR_BP, 'ApplyPhase2Art', ())
B.compile_blueprint(PR_BP)
ed = bb.graph(PR_BP, 'ApplyPhase2Art')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
s_ = g.set('bP2Art')
lit(s_, 'bP2Art', True)
chain(e, s_)
finish(PR_BP, 'enemy projectile')

# FireProjectile -> LastProjectile
eev = G.get_graph_editor(B.find_event_graph(EB_BP))
bb.add_var(EB_BP, eev, 'LastProjectile', PR_T, '', 'FX', editable=False)
B.compile_blueprint(EB_BP)
fp = bb.graph(EB_BP, 'FireProjectile')
sps = [n for n in fp.list_all_nodes() if 'SpawnActor' in title(n).replace(' ', '')]


def lp_build(g):
    s_ = g.set('LastProjectile')
    link(sps[0], 'ReturnValue', s_, 'LastProjectile')
    return s_, s_


insert_after(fp, sps[0], 'then', lp_build)
finish(EB_BP, 'enemy base')

# crescent override + FlightVis default
cr = bb.load(BPS + 'Final/BP_ArthurCrescent')
for h in S2.k2_gather_subobject_data_for_blueprint(cr):
    if str(SDL.get_variable_name(SDL.get_data(h))) == 'FlightVis':
        SDL.get_object(SDL.get_data(h)).set_editor_property('source_flipbook', p1('CrescentFlight'))
ed, en, par = bb.override(cr, 'ApplyPhase2Art')
if not bb.pin(par, 'execute').list_connected_pins():
    chain(en, par)
g = GB(ed, par.get_node_pos().x + 300, par.get_node_pos().y)
sf = g.call(PFC + 'SetFlipbook', NewFlipbook=p2('CrescentFlight'))
g.getv('FlightVis', sf, 'self')
chain(par, sf)


def end_fx(bp, rel, a1, a2, direction):
    evg = G.get_graph_editor(B.find_event_graph(bp))
    need(not [n for n in evg.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'EndPlay' in title(n).replace(' ', '')],
         rel + ' EndPlay exists')
    B.add_event_override(bp, 'ReceiveEndPlay', u.IntPoint(0, 7000))
    B.compile_blueprint(bp)
    evg = G.get_graph_editor(B.find_event_graph(bp))
    ep = [n for n in evg.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'EndPlay' in title(n).replace(' ', '')][0]
    g = GB(evg, ep.get_node_pos().x + 200, ep.get_node_pos().y)
    br = g.branch()
    g.getv('bP2Art', br, 'Condition')
    chain(ep, br)
    loop_fx_both(g, br, p1(a1), p2(a2), direction=direction)


end_fx(cr, 'crescent', 'CrescentEnd', 'CrescentEnd', False)
finish(cr, 'crescent')
sw = bb.load(BPS + 'Final/BP_ArthurSword')
end_fx(sw, 'flying sword', 'FlyingSwordBreak', 'FlyingSwordBreak', True)
finish(sw, 'flying sword')
done.append('projectile phase flag, crescent flight / end, sword break')

# Arthur
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))


def p2_apply(g, prev, target):
    br = g.branch()
    g.getv('bPhase2', br, 'Condition')
    chain(prev, br)
    c = g.call(PR + '.ApplyPhase2Art')
    link(target[0], target[1], c, 'self')
    link(br, 'then', c, 'execute')
    j = g.branch()
    lit(j, 'Condition', True)
    link(c, 'then', j, 'execute')
    link(br, 'else', j, 'execute')
    return j


n_cr = 0
for n in list(ev.list_all_nodes()):
    if title(n).replace(' ', '') == 'FireAtAngle' and owner_event(n) == 'Evt_CrescentVolley':
        def cr_build(g, n=n):
            gv = g.get('LastProjectile')
            j0 = g.branch()
            lit(j0, 'Condition', True)
            j = p2_apply(g, j0, (gv, 'LastProjectile'))
            return j0, j
        insert_after(ev, n, 'then', cr_build)
        n_cr += 1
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
        j = p2_apply(g, sp, (n, 'ReturnValue'))
        return c, j
    insert_after(ev, n, 'then', sw_build)
    n_sw += 1
finish(art, 'arthur')
done.append(f'crescent apply x{n_cr}, sword fx / apply x{n_sw}')
u.log_warning('[ArthurPhaseFX3] ' + ' | '.join(done) + f' backup {bk}')
