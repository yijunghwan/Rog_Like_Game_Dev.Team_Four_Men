"""Unreal Editor Python (editor closed): Arthur uses its warning art instead of the temporary telegraph shapes (2026-11-25, user
'전조용 그림이 따로 있는거는 임시 전조선 만든거는 쓰지말고', '아서 순간이동할 때 몸에 나오는 공간 갈라지는 연출은 그냥 쓰지말고',
'원기옥 ... 공격 끝나면 안전지대도 바로 사라지게 ... 안전지대도 3개'; reference Enemy_Animation_Review.html composites /
Production/Composite_Recipes.py).

Every ShowBossTele with matching art -> PhaseFB(P1, P2 World clip) -> SpawnGroundFX(LoopFB, Location, Direction = Facing,
Life = Duration + Hold, Scale from the radius / length; box art: StretchY = width / length ratio, centred art moved by half the
length). Removed telegraph node only when nothing reads its return value.
  PrepCrescent box -> CrescentWarningWorld | ShadowHand stun circles (Prep / Cast / PrepStunWave) -> ShadowStunWarningWorld
  CastSwordRain zones -> RainWarningWorld (the extra RainWarning FX added earlier removed) | whirl windup circle -> WhirlWarningWorld
  (Evt_WhirlStart one-shot warning removed) | Evt_SpikeMark circles -> SpikeWarningWorld | Evt_SafeRound safe circles ->
  SafeRingWorld, room box -> SafeRoomWarningWorld | Evt_SafeBlast after-blast boxes / circles + safe ring loop -> removed (safe zones
  end with the blast) | Evt_WhirlHit circles -> removed (WhirlActive art per hit) | Evt_TeleportShow ShowSectorTelegraph -> removed,
  its BasicWarning art now loops for ArthurSlashTele.
Pull line (no art) stays. CastSlash: TeleportDepart / TeleportArrive FX removed. SafeZoneCount 3 is set in Excel.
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

bb.TAG[0] = '[ArthurWarnArt]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ArthurWarnArtBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ARTC = bb.cls_path(art)
EB = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
FX = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
PX = 3.125
done = []


def fb(phase, name):
    a = u.load_asset(f'{FX}P{phase}/FB_Arthur_P{phase}_{name}')
    need(a, name)
    return a


def info(f):
    s = f.get_editor_property('key_frames')[0].get_editor_property('sprite')
    d = s.get_editor_property('source_dimension')
    pv = s.get_editor_property('custom_pivot_point')
    return d.x, d.y, pv.x


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def owner(n, d=0, seen=None):
    seen = seen if seen is not None else set()
    if n.get_path_name() in seen or d > 150:
        return '?'
    seen.add(n.get_path_name())
    if n.get_class().get_name() in ('K2Node_CustomEvent', 'K2Node_Event', 'K2Node_FunctionEntry'):
        return bb.title(n).splitlines()[0].split(' ')[0]
    for pn in ('execute', 'exec'):
        p = n.find_input_pin(pn)
        if p.is_valid():
            for q in p.list_connected_pins():
                r = owner(q.get_owning_node(), d + 1, seen)
                if r != '?':
                    return r
    return '?'


def src(n, pn):
    c = bb.pin(n, pn).list_connected_pins()
    return (c[0].get_owning_node(), str(c[0].get_pin_name())) if c else None


def unlink_node(ed, n):
    """exec in -> exec out, then remove n."""
    ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'execute').list_connected_pins()]
    outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'then', True).list_connected_pins()]
    ed.remove_nodes([n])
    for a, ap in ins:
        for b, bp_ in outs:
            link(a, ap, b, bp_)


def feed(g, n, pn, node, dst):
    """copy n.pn (link or literal) into node.dst."""
    s = src(n, pn)
    if s:
        link(s[0], s[1], node, dst)
        return s
    v = str(bb.pin(n, pn).get_pin_value())
    lit(node, dst, v)
    return None


def value(g, n, pn):
    """(node, pin) for a float input of n (literal -> MakeLiteralDouble-free: multiply by 1)."""
    s = src(n, pn)
    if s:
        return s
    m = g.pure(KML + 'Add_DoubleDouble', A=float(str(bb.pin(n, pn).get_pin_value()) or 0), B=0.0)
    return (m, 'ReturnValue')


def replace(ed, n, name, p2_only=False):
    """ShowBossTele n -> warning art."""
    shape = int(str(bb.pin(n, 'Shape').get_pin_value()) or 0) if bb.has_pin(n, 'Shape') else 0
    a1 = fb(2, name) if p2_only else fb(1, name)
    a2 = fb(2, name)
    w, h, pvx = info(a2)
    p0 = n.get_node_pos()
    g = GB(ed, p0.x, p0.y + 380)
    pc = g.call(ARTC + '.PhaseFB', P1=a1, P2=a2)
    gf = g.call(EB + '.SpawnGroundFX')
    chain(pc, gf)
    link(pc, 'FB', gf, 'LoopFB')
    life = g.pure(KML + 'Add_DoubleDouble')
    d = value(g, n, 'Duration')
    link(d[0], d[1], life, 'A')
    hd = value(g, n, 'Hold')
    link(hd[0], hd[1], life, 'B')
    link(life, 'ReturnValue', gf, 'Life')
    fc = src(n, 'Facing')
    fv = str(bb.pin(n, 'Facing').get_pin_value()) if not fc else ''
    if fc:
        link(fc[0], fc[1], gf, 'Direction')
    else:
        lit(gf, 'Direction', fv if fv and fv.replace(' ', '') not in ('0,0,0', '0.0,0.0,0.0') else '1,0,0')
    if shape == 2:   # box: Length along Facing, Width across
        ln, wd = value(g, n, 'Length'), value(g, n, 'Width')
        sc = g.pure(KML + 'Multiply_DoubleDouble', B=1.0 / (w * PX))
        link(ln[0], ln[1], sc, 'A')
        link(sc, 'ReturnValue', gf, 'Scale')
        wn = g.pure(KML + 'Multiply_DoubleDouble', B=1.0 / (h * PX))
        link(wd[0], wd[1], wn, 'A')
        st = g.pure(KML + 'SafeDivide')
        link(wn, 'ReturnValue', st, 'A')
        link(sc, 'ReturnValue', st, 'B')
        link(st, 'ReturnValue', gf, 'StretchY')
        loc = src(n, 'Location')
        if pvx > w * 0.25 and loc and fc:   # centred art: move by half the length
            half = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
            link(ln[0], ln[1], half, 'A')
            off = g.pure(KML + 'Multiply_VectorFloat')
            link(fc[0], fc[1], off, 'A')
            link(half, 'ReturnValue', off, 'B')
            ad = g.pure(KML + 'Add_VectorVector')
            link(loc[0], loc[1], ad, 'A')
            link(off, 'ReturnValue', ad, 'B')
            link(ad, 'ReturnValue', gf, 'Location')
        else:
            feed(g, n, 'Location', gf, 'Location')
    else:
        r = value(g, n, 'Radius')
        sc = g.pure(KML + 'Multiply_DoubleDouble', B=1.0 / (w * 0.5 * PX))
        link(r[0], r[1], sc, 'A')
        link(sc, 'ReturnValue', gf, 'Scale')
        lit(gf, 'StretchY', 1.0)
        feed(g, n, 'Location', gf, 'Location')
    ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'execute').list_connected_pins()]
    outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'then', True).list_connected_pins()]
    ed.remove_nodes([n])
    for a, ap in ins:
        link(a, ap, pc, 'execute')
    for b, bp_ in outs:
        link(gf, 'then', b, bp_)


RULES = {   # (owner, shape) -> clip or None (= remove)
    ('PrepCrescent', 2): 'CrescentWarningWorld', ('PrepShadowHand', 0): 'ShadowStunWarningWorld',
    ('CastShadowHand', 0): 'ShadowStunWarningWorld', ('PrepStunWave', 0): 'ShadowStunWarningWorld',
    ('CastSwordRain', 0): 'RainWarningWorld', ('OnAttackWindupStart', 0): 'WhirlWarningWorld', ('?', 0): 'WhirlWarningWorld',
    ('Evt_SpikeMark', 0): 'SpikeWarningWorld', ('Evt_SafeRound', 0): 'SafeRingWorld', ('Evt_SafeRound', 2): 'SafeRoomWarningWorld',
    ('Evt_SafeBlast', 0): None, ('Evt_SafeBlast', 2): None, ('Evt_WhirlHit', 0): None}
P2ONLY = {'SafeRingWorld', 'SafeRoomWarningWorld'}
for gr in B.list_graphs(art):
    if gr.get_name() == 'ShowBossTele':
        continue
    ed = G.get_graph_editor(gr)
    for n in list(ed.list_all_nodes()):
        if t(n) != 'ShowBossTele':
            continue
        own = owner(n)
        shape = int(str(bb.pin(n, 'Shape').get_pin_value()) or 0)
        key = (own if gr.get_name() == 'EventGraph' else gr.get_name(), shape)
        if gr.get_name() == 'OnAttackWindupStart':
            key = ('OnAttackWindupStart', shape)
        if key not in RULES:
            done.append(f'kept {key}')
            continue
        rv = n.find_output_pin('ReturnValue')
        need(not (rv.is_valid() and rv.list_connected_pins()), f'{key} return used')
        clip = RULES[key]
        if clip is None:
            unlink_node(ed, n)
            done.append(f'removed {key}')
        else:
            replace(ed, n, clip, clip in P2ONLY)
            done.append(f'{key} -> {clip}')
B.compile_blueprint(art)

# extra warning FX added earlier (rain zones, whirl start) + after-blast safe ring loop
for gr in B.list_graphs(art):
    ed = G.get_graph_editor(gr)
    for n in list(ed.list_all_nodes()):
        if 'SpawnGroundFX' not in t(n):
            continue
        sfb = src(n, 'StartFB')
        own = owner(n)
        key = None
        if sfb and 'PhaseFB' in t(sfb[0]):
            p1v = str(bb.pin(sfb[0], 'P1').get_pin_value())
            if ('RainWarningWorld' in p1v and gr.get_name() == 'CastSwordRain') or ('WhirlWarningWorld' in p1v and own == 'Evt_WhirlStart'):
                key = sfb[0]
        if 'SafeRingWorld' in str(bb.pin(n, 'LoopFB').get_pin_value()) and own == 'Evt_SafeBlast':
            key = 'ring'
        if key is None:
            continue
        if key != 'ring':
            unlink_node(ed, n)
            unlink_node(ed, key)
            done.append(f'removed old warning FX in {gr.get_name()}/{own}')
        else:   # ForEach -> ring: drop the ring, the loop body ends
            ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'execute').list_connected_pins()]
            ed.remove_nodes([n])
            done.append('removed after-blast safe ring')
B.compile_blueprint(art)

# Evt_TeleportShow: sector telegraph out, BasicWarning loops for ArthurSlashTele
ev = G.get_graph_editor(B.find_event_graph(art))
for n in list(ev.list_all_nodes()):
    if t(n) == 'ShowSectorTelegraph' and owner(n) == 'Evt_TeleportShow':
        unlink_node(ev, n)
        done.append('removed slash sector telegraph')
for n in list(ev.list_all_nodes()):
    if 'SpawnGroundFX' in t(n) and owner(n) == 'Evt_TeleportShow':
        s = src(n, 'StartFB')
        if s:
            bb.pin(n, 'StartFB').break_pin_links()
            link(s[0], s[1], n, 'LoopFB')
            g = GB(ev, n.get_node_pos().x, n.get_node_pos().y + 300)
            g.getv('ArthurSlashTele', n, 'Life')
            done.append('basic warning loops for the telegraph time')
# CastSlash: teleport rift FX out
ed = bb.graph(art, 'CastSlash')
for n in list(ed.list_all_nodes()):
    if 'SpawnBodyFX' in t(n):
        s = src(n, 'StartFB')
        if s and 'PhaseFB' in t(s[0]) and 'Teleport' in str(bb.pin(s[0], 'P1').get_pin_value()):
            unlink_node(ed, n)
            unlink_node(ed, s[0])
            done.append('removed teleport rift FX')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save')
u.log_warning('[ArthurWarnArt] ' + ' | '.join(done) + f' backup {bk}')
