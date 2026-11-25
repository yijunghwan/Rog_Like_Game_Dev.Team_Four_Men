"""Unreal Editor Python (editor closed): second half of wire_arthur_phase_fx.py (2026-11-25). The spawned Arthur actors
cannot cast to BP_Boss_Arthur from Python, so the phase is asked through their enemy reference:
  BP_EnemyBase IsPhase2Art() -> false, BP_BossBase override -> bPhase2.
  rain sword: BeginPlay start: Arthur.IsPhase2Art -> use the *P2 arrays / ImpactFBP2 (P1 art = defaults).
  crescent: construction script after the parent: Source.IsPhase2Art -> FlightVis = P2 flight; EndPlay -> CrescentEnd.
  flying sword: EndPlay -> FlyingSwordBreak; Arthur Evt_FeatherAim / Evt_VolleySpawn -> Materialize, Evt_FeatherFire /
  Evt_VolleyFire -> Launch at the spawned sword (PhaseFB).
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

bb.TAG[0] = '[ArthurPhaseFX2]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
ART = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
REL = ['Final/BP_Boss_Arthur', 'Final/BP_ArthurRainSword', 'Final/BP_ArthurCrescent', 'Final/BP_ArthurSword', 'Base/BP_EnemyBase', 'Base/BP_BossBase']
bk = P / ('Saved/ArthurPhaseFX2Backup_' + time.strftime('%Y%m%d_%H%M%S'))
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



# ================================================================= IsPhase2Art
eb = bb.load(BPS + 'Base/BP_EnemyBase')
if not G.get_graph_editor_by_name(eb, 'IsPhase2Art'):
    bb.new_function(eb, 'IsPhase2Art', (), (('bP2', BOOL),))
    B.compile_blueprint(eb)
    ed = bb.graph(eb, 'IsPhase2Art')
    chain(bb.entry_of(ed), bb.result_of(ed))
    lit(bb.result_of(ed), 'bP2', False)
    finish(eb, 'enemy base')
boss = bb.load(BPS + 'Base/BP_BossBase')
if not G.get_graph_editor_by_name(boss, 'IsPhase2Art'):
    need(B.add_function_override(boss, 'IsPhase2Art'), 'override IsPhase2Art')
    B.compile_blueprint(boss)
    ed = bb.graph(boss, 'IsPhase2Art')
    ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction'])
    res = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionResult']
    if not res:
        g = GB(ed, 400, 0)
        res = [ed.add_function_result_node() if hasattr(ed, 'add_function_result_node') else None]
    need(res and res[0], 'IsPhase2Art result')
    en = bb.entry_of(ed)
    bb.pin(en, 'then', True).break_pin_links()
    chain(en, res[0])
    g = GB(ed, 0, 200)
    g.getv('bPhase2', res[0], 'bP2')
    finish(boss, 'boss base')
EB = bb.cls_path(eb)


def phase_branch(g, prev, prev_pin, owner):
    """prev -> owner.IsPhase2Art -> Branch (then = phase 2). owner = (node, pin) or 'Var'."""
    c = g.call(EB + '.IsPhase2Art')
    if isinstance(owner, str):
        g.getv(owner, c, 'self')
    else:
        link(owner[0], owner[1], c, 'self')
    link(prev, prev_pin, c, 'execute')
    br = g.branch()
    chain(c, br)
    link(c, 'bP2', br, 'Condition')
    return br, c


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
br, cast = phase_branch(g, bp_ev, 'then', 'Arthur')
prev = (br, 'then')
for nm in ('RainHover', 'RainFall', 'RainEmbedded', 'RainBreak', 'ImpactFB'):
    s_ = g.set(nm)
    link(prev[0], prev[1], s_, 'execute')
    g.getv(nm + 'P2' if nm != 'ImpactFB' else 'ImpactFBP2', s_, nm)
    prev = (s_, 'then')
for tn, tp in old_next:
    for src in (prev, (br, 'else')):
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
    br, cast = phase_branch(g, j, 'then', 'Source')
    sf = g.call(PFC + 'SetFlipbook', NewFlipbook=p2('CrescentFlight'))
    g.getv('FlightVis', sf, 'self')
    link(br, 'then', sf, 'execute')
    j2 = g.branch()
    lit(j2, 'Condition', True)
    for src in ((sf, 'then'), (br, 'else')):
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
    br, cast = phase_branch(g, ep, 'then', 'Source')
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
u.log_warning('[ArthurPhaseFX2] ' + ' | '.join(done) + f' backup {bk}')
