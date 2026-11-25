"""Unreal Editor Python (editor closed): 2026-11-25 user requests (each section saves its own Blueprints, re-runnable):
 A  '2페이즈때 변신 애니메이션으로 계속 반복 ... 2페이즈 그림으로 아예 바꿔야지': the transform set AnimAttackR/L = TransformFlipbook and it
    was never put back, so every phase-2 attack without its own skill body replayed the transform. OnPhase2Start tail:
    AnimAttackR/L = SkillAnimP2SlashR/L, AnimHitR/L = AnimP2HoverR/L, GroggyEnter/Loop R/L = the phase-2 groggy art.
 B  '검기 ... 첫 발사에 거기로 발사하고 그 이후로는 플레이어 추적': Evt_CrescentVolley: CrescentIndex > 0 -> AimAtTarget before the fan.
 C  '순간이동 할 때 원래 위치에서 사라지고 다시 나타난 후 조준하고 전조선 만들고 없애면서 공격': CastSlash blink path =
    depart FX + hide at the old place -> Teleport -> arrive FX (still hidden TeleportHideTime); Evt_TeleportShow (bSlashArrive) ->
    AimAtTarget -> MeleeReachAttack(PendingSlashAttack) -> ShowSectorTelegraph -> BasicWarning FX -> timer ArthurSlashTele ->
    Evt_BlinkSlashHit (ClearAttackTelegraph -> strike). The slash FX moved from the arrival to the strike (after the hitbox).
 D  '공격 시작하면 전조선을 지워야지 계속 남아서': BP_EnemyTelegraph / Line / LineFan were only removed when the whole action
    ended (after recovery). Tick: Elapsed >= Duration -> DestroyActor (the attack fires at that moment).
 E  '검의 비 ... 아직도 깜빡': swords of one zone overlap at the same height -> BeginPlay raises each sword by
    |X mod 1000| x 0.008 cm (0-8 cm, different per position, still under the bodies).
 F  '그로기 연출 ... 이미지 변경 있으니까 교체': BP_BossBase GroggyEnterR/L, GroggyLoopR/L, GroggyEnterTime. Gauge groggy start ->
    PlayAnim(enter) + AnimLockUntil = now + GroggyStunTime -> after GroggyEnterTime Evt_GroggyLoop -> PlayAnim(loop, looping);
    Evt_EndGaugeGroggy -> AnimLockUntil = 0. Wolf / orc lord / Arthur P1 art in the CDOs (Arthur P2 via section A).
 G  '늑대 도약에서 도넛으로 퍼지는 스킬을 내리찍기 투사체로, 내리찍기는 넓은 범위에 3번': LandLeap phase-2 rings -> ShockwaveCount
    shockwaves (FireShockwave with LeapAttack, evenly around) + SlamImpact at the landing; Evt_GroundSlam no shockwaves any more
    (SlamHits / SlamHitRadius from Excel).
Env ONLY=A,B,... runs some sections.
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

bb.TAG[0] = '[Fix1125c]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
ONLY = set(os.environ.get('ONLY', 'A,B,C,D,E,F,G').split(','))
REL = ['Final/BP_Boss_Arthur', 'Base/BP_EnemyTelegraph', 'Base/BP_EnemyTelegraphLine', 'Base/BP_EnemyTelegraphLineFan',
       'Final/BP_ArthurRainSword', 'Base/BP_BossBase', 'Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord']
bk = P / ('Saved/Fix1125cBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
VEC = bb.types()
REAL, BOOL = bb.T('real'), bb.T('bool')
FBT = B.get_object_reference_type(u.PaperFlipbook.static_class())
EB = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
ACT = '/Script/Engine.Actor.'
FBDIR = '/Game/Game/Art/Characters/Enemies/'
done = []


def fb(p):
    a = u.load_asset(FBDIR + p)
    need(a, 'flipbook ' + p)
    return a


def title(n):
    return bb.title(n).splitlines()[0].strip()


def tnorm(n):
    return title(n).replace(' ', '')


def finish(bp, rel):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)


def outs_exec(n, pin='then'):
    return [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, pin, True).list_connected_pins()]


def insert_after(ed, node, pin, build, dy=-420):
    old = outs_exec(node, pin)
    bb.pin(node, pin, True).break_pin_links()
    p = node.get_node_pos()
    g = GB(ed, p.x + 120, p.y + dy)
    first, last = build(g)
    link(node, pin, first, 'execute')
    for n, pn in old:
        link(last, 'then', n, pn)


def evx(bp, name):
    m = [n for n in G.get_graph_editor(B.find_event_graph(bp)).list_all_nodes()
         if n.get_class().get_name() == 'K2Node_CustomEvent' and title(n) == name]
    need(len(m) == 1, name + ' ' + str(len(m)))
    return m[0]


def now(g):
    return g.pure(KSL + 'GetGameTimeInSeconds')


def pin_src(n, pn):
    c = bb.pin(n, pn).list_connected_pins()
    return c[0].get_owning_node() if c else None


def phasefb_with(n, key):
    """SpawnXFX node whose StartFB comes from a PhaseFB with `key` in its P1 literal."""
    if not bb.has_pin(n, 'StartFB'):
        return None
    s = pin_src(n, 'StartFB')
    if s is not None and 'PhaseFB' in tnorm(s) and key in str(bb.pin(s, 'P1').get_pin_value()):
        return s
    return None


# ================================================================= F (first: BossBase vars used by A)
boss = bb.load(BPS + 'Base/BP_BossBase')
BOSS = bb.cls_path(boss)
if 'F' in ONLY and 'GroggyEnterR' not in [str(v) for v in B.list_member_variable_names(boss)]:
    bev = G.get_graph_editor(B.find_event_graph(boss))
    for nm in ('GroggyEnterR', 'GroggyEnterL', 'GroggyLoopR', 'GroggyLoopL'):
        bb.add_var(boss, bev, nm, FBT, '', 'Boss', editable=True)
    bb.add_var(boss, bev, 'GroggyEnterTime', REAL, 0.5, 'Boss', editable=True)
    bev.add_custom_event_node('Evt_GroggyLoop')
    B.compile_blueprint(boss)
    bev = G.get_graph_editor(B.find_event_graph(boss))
    dep = [n for n in bev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'GroggyGaugeDepleted' in tnorm(n)]
    need(len(dep) == 1, 'groggy depleted event')
    sgt = [n for n in bev.list_all_nodes() if tnorm(n) == 'SetGaugeGroggyTimer']
    need(len(sgt) == 1, 'Set GaugeGroggyTimer')
    stime = [n for n in bev.list_all_nodes() if 'SetTimerbyEvent' in tnorm(n) and any('EndGaugeGroggy' in title(q.get_owning_node())
             for q in bb.pin(n, 'Delegate').list_connected_pins())]
    need(len(stime) == 1, 'groggy timer')

    def gro(g):
        iv = g.pure(KSL + 'IsValid')
        g.getv('GroggyEnterR', iv, 'Object')
        br = g.branch()
        link(iv, 'ReturnValue', br, 'Condition')
        pa = g.call(EB + '.PlayAnim', Loop=False, Restart=True)
        g.getv('GroggyEnterR', pa, 'Right')
        g.getv('GroggyEnterL', pa, 'Left')
        link(br, 'then', pa, 'execute')
        lk = g.set('AnimLockUntil')
        ad = g.pure(KML + 'Add_DoubleDouble')
        link(now(g), 'ReturnValue', ad, 'A')
        g.getv('GroggyStunTime', ad, 'B')
        link(ad, 'ReturnValue', lk, 'AnimLockUntil')
        chain(pa, lk)
        tm = g.call(KSL + 'K2_SetTimerDelegate')
        chain(lk, tm)
        link(evx(boss, 'Evt_GroggyLoop'), 'OutputDelegate', tm, 'Delegate')
        g.getv('GroggyEnterTime', tm, 'Time')
        j = g.branch()
        lit(j, 'Condition', True)
        link(tm, 'then', j, 'execute')
        link(br, 'else', j, 'execute')
        return br, j
    insert_after(bev, sgt[0], 'then', gro)
    lp = evx(boss, 'Evt_GroggyLoop')
    g = GB(bev, lp.get_node_pos().x, lp.get_node_pos().y)
    g._place(lp, True)
    lt = g.pure(KML + 'Less_DoubleDouble')
    link(now(g), 'ReturnValue', lt, 'A')
    g.getv('AnimLockUntil', lt, 'B')
    br = g.branch()
    link(lt, 'ReturnValue', br, 'Condition')
    chain(lp, br)
    pa = g.call(EB + '.PlayAnim', Loop=True, Restart=True)
    g.getv('GroggyLoopR', pa, 'Right')
    g.getv('GroggyLoopL', pa, 'Left')
    link(br, 'then', pa, 'execute')
    eg = evx(boss, 'Evt_EndGaugeGroggy')
    rg = [o for o, _ in outs_exec(eg)]
    need(len(rg) == 1, 'EndGaugeGroggy next')

    def unlock(g):
        s_ = g.set('AnimLockUntil')
        lit(s_, 'AnimLockUntil', 0.0)
        return s_, s_
    insert_after(bev, rg[0], 'then', unlock)
    finish(boss, 'boss base')
    for rel, art, enter in (('Ch1/BP_Boss_Wolf', 'Ch1/WolfLeader/Flipbooks/FB_WolfLeader_Groggy', 'Enter'),
                            ('Ch2/BP_Boss_OrkLord', 'Ch2/OrcLord/Flipbooks/FB_OrcLord_Groggy', 'Enter'),
                            ('Final/BP_Boss_Arthur', 'Final/Arthur/Flipbooks/FB_Arthur_P1Groggy', 'Enter')):
        bp = bb.load(BPS + rel)
        B.compile_blueprint(bp)
        cdo = u.get_default_object(B.generated_class(bp))
        er, el = fb(art + 'Enter_R'), fb(art + 'Enter_L')
        cdo.set_editor_property('GroggyEnterR', er)
        cdo.set_editor_property('GroggyEnterL', el)
        cdo.set_editor_property('GroggyLoopR', fb(art + 'Loop_R'))
        cdo.set_editor_property('GroggyLoopL', fb(art + 'Loop_L'))
        cdo.set_editor_property('GroggyEnterTime', round(er.get_total_duration(), 2))
        finish(bp, rel)
    done.append('F groggy art')

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ARTC = bb.cls_path(art)

# ================================================================= A
if 'A' in ONLY:
    ev = G.get_graph_editor(B.find_event_graph(art))
    names = [str(v) for v in B.list_member_variable_names(art)]
    if 'GroggyEnterP2R' not in names:
        for nm in ('GroggyEnterP2R', 'GroggyEnterP2L', 'GroggyLoopP2R', 'GroggyLoopP2L'):
            bb.add_var(art, ev, nm, FBT, '', 'Arthur', editable=True)
        B.compile_blueprint(art)
    cdo = u.get_default_object(B.generated_class(art))
    for nm, p in (('GroggyEnterP2R', 'Enter_R'), ('GroggyEnterP2L', 'Enter_L'), ('GroggyLoopP2R', 'Loop_R'), ('GroggyLoopP2L', 'Loop_L')):
        cdo.set_editor_property(nm, fb('Final/Arthur/Flipbooks/FB_Arthur_P2Groggy' + p))
    ed = bb.graph(art, 'OnPhase2Start')
    last = [n for n in ed.list_all_nodes() if tnorm(n) == 'SetSkillAnimEnergyBeamL']
    need(len(last) == 1, 'OnPhase2Start tail')
    need(not outs_exec(last[0]), 'OnPhase2Start tail already extended')

    def tail(g):
        first = prev = None
        for dst, srcv in (('AnimAttackR', 'SkillAnimP2SlashR'), ('AnimAttackL', 'SkillAnimP2SlashL'), ('AnimHitR', 'AnimP2HoverR'),
                          ('AnimHitL', 'AnimP2HoverL'), ('GroggyEnterR', 'GroggyEnterP2R'), ('GroggyEnterL', 'GroggyEnterP2L'),
                          ('GroggyLoopR', 'GroggyLoopP2R'), ('GroggyLoopL', 'GroggyLoopP2L')):
            s_ = g.set(dst)
            g.getv(srcv, s_, dst)
            if prev:
                chain(prev, s_)
            first = first or s_
            prev = s_
        return first, prev
    insert_after(ed, last[0], 'then', tail)
    finish(art, 'arthur A')
    done.append('A phase-2 attack / hit / groggy art')

# ================================================================= B
if 'B' in ONLY:
    art = bb.load(BPS + 'Final/BP_Boss_Arthur')
    ev = G.get_graph_editor(B.find_event_graph(art))
    cv = evx(art, 'Evt_CrescentVolley')
    nx = outs_exec(cv)
    need(len(nx) == 1 and 'ForLoop' in tnorm(nx[0][0]), 'crescent volley head')

    def reaim(g):
        gt = g.pure(KML + 'Greater_IntInt', B=0)
        g.getv('CrescentIndex', gt, 'A')
        br = g.branch()
        link(gt, 'ReturnValue', br, 'Condition')
        am = g.call(EB + '.AimAtTarget')
        link(br, 'then', am, 'execute')
        j = g.branch()
        lit(j, 'Condition', True)
        link(am, 'then', j, 'execute')
        link(br, 'else', j, 'execute')
        return br, j
    insert_after(ev, cv, 'then', reaim)
    finish(art, 'arthur B')
    done.append('B crescent re-aim')

# ================================================================= C
if 'C' in ONLY:
    art = bb.load(BPS + 'Final/BP_Boss_Arthur')
    ev = G.get_graph_editor(B.find_event_graph(art))
    if 'bSlashArrive' not in [str(v) for v in B.list_member_variable_names(art)]:
        bb.add_var(art, ev, 'bSlashArrive', BOOL, False, 'Arthur', editable=False)
        B.compile_blueprint(art)
    ed = bb.graph(art, 'CastSlash')
    nodes = ed.list_all_nodes()
    entry = bb.entry_of(ed)
    tp = [n for n in nodes if tnorm(n) == 'Teleport']
    need(len(tp) == 1, 'teleport')
    tp = tp[0]
    hides = [n for n in nodes if tnorm(n) == 'Evt_TeleportHide']
    need(len(hides) == 1, 'hide call')
    hide = hides[0]
    dep_fx = [n for n in nodes if phasefb_with(n, 'TeleportDepart')]
    arr_fx = [n for n in nodes if phasefb_with(n, 'TeleportArrive')]
    warn_fx = [n for n in nodes if phasefb_with(n, 'BasicWarningWorld')]
    slash_fx = [n for n in nodes if phasefb_with(n, 'BasicSlashWorld')]
    need(len(dep_fx) == len(arr_fx) == len(warn_fx) == len(slash_fx) == 1, 'fx nodes')
    dep_pc, arr_pc, warn_pc, slash_pc = [phasefb_with(x[0], k) for x, k in ((dep_fx, 'TeleportDepart'), (arr_fx, 'TeleportArrive'),
                                                                           (warn_fx, 'BasicWarningWorld'), (slash_fx, 'BasicSlashWorld'))]
    # 1) entry -> (depart) -> branch  ==>  entry -> branch
    after_dep = outs_exec(dep_fx[0])
    bb.pin(entry, 'then', True).break_pin_links()
    bb.pin(dep_fx[0], 'then', True).break_pin_links()
    for n, pn in after_dep:
        link(entry, 'then', n, pn)
    # 2) arrival chain: arrive -> warn_pc -> warn_fx -> hide -> slash_pc -> slash_fx -> X  ==>  arrive -> X
    x_after = outs_exec(slash_fx[0])
    for n in (arr_fx[0], warn_fx[0], hide, slash_fx[0]):
        bb.pin(n, 'then', True).break_pin_links()
    for n in (warn_pc, hide, slash_pc):
        bb.pin(n, 'execute').break_pin_links()
    for n, pn in x_after:
        link(arr_fx[0], 'then', n, pn)
    ed.remove_nodes([warn_pc, warn_fx[0]])
    # 3) IsValid -> depart FX -> hide -> Teleport
    tin = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tp, 'execute').list_connected_pins()]
    bb.pin(tp, 'execute').break_pin_links()
    for n, pn in tin:
        link(n, pn, dep_pc, 'execute')
    link(hide, 'then', tp, 'execute')
    link(dep_fx[0], 'then', hide, 'execute')
    # 4) slash FX at the strike: hitbox (followed by Set SlashAttack) -> slash_pc -> slash_fx -> Set SlashAttack
    hb = [n for n in nodes if 'SpawnMeleeHitbox' in tnorm(n) and any(tnorm(o) == 'SetSlashAttack' for o, _ in outs_exec(n))]
    need(len(hb) == 1, 'strike hitbox')
    hb_after = outs_exec(hb[0])
    bb.pin(hb[0], 'then', True).break_pin_links()
    link(hb[0], 'then', slash_pc, 'execute')
    for n, pn in hb_after:
        link(slash_fx[0], 'then', n, pn)
    # 5) cut after Set PendingSlashAttack -> Set bSlashArrive
    pend = [n for n in ed.list_all_nodes() if tnorm(n) == 'SetPendingSlashAttack']
    need(len(pend) == 1, 'pending set')
    kill, todo = [], [o for o, _ in outs_exec(pend[0])]
    while todo:
        x = todo.pop()
        if x in kill:
            continue
        kill.append(x)
        todo += [o for o, _ in outs_exec(x)]
        for p_ in x.list_all_pins():   # Create Event feeding the timer
            pn = str(p_.get_pin_name())
            if pn == 'Delegate' and x.find_input_pin(pn).is_valid():
                kill += [q.get_owning_node() for q in p_.list_connected_pins()]
    need(all(tnorm(x) in ('MeleeReachAttack', 'ShowSectorTelegraph', 'SetTimerbyEvent', 'CreateEvent') or 'CreateEvent' in tnorm(x)
             for x in kill), 'unexpected cut ' + str([title(x) for x in kill]))
    bb.pin(pend[0], 'then', True).break_pin_links()
    ed.remove_nodes(kill)
    g = GB(ed, pend[0].get_node_pos().x + 320, pend[0].get_node_pos().y)
    sa = g.set('bSlashArrive')
    lit(sa, 'bSlashArrive', True)
    chain(pend[0], sa)
    # 6) Evt_TeleportShow -> aim / telegraph / warning / strike timer
    ev = G.get_graph_editor(B.find_event_graph(art))
    show = evx(art, 'Evt_TeleportShow')
    vis = [o for o, _ in outs_exec(show)]
    need(len(vis) == 1 and not outs_exec(vis[0]), 'TeleportShow tail')
    p0 = vis[0].get_node_pos()
    g = GB(ev, p0.x + 360, p0.y)
    br = g.branch()
    g.getv('bSlashArrive', br, 'Condition')
    chain(vis[0], br)
    s0 = g.set('bSlashArrive')
    lit(s0, 'bSlashArrive', False)
    link(br, 'then', s0, 'execute')
    am = g.call(EB + '.AimAtTarget')
    chain(s0, am)
    mr = g.call(ARTC + '.MeleeReachAttack')
    g.getv('PendingSlashAttack', mr, 'Attack')
    chain(am, mr)
    st = g.call(EB + '.ShowSectorTelegraph')
    link(mr, 'Out', st, 'Attack')
    chain(mr, st)
    pc = g.call(ARTC + '.PhaseFB', P1=fb('Final/Arthur/FX/P1/FB_Arthur_P1_BasicWarningWorld'),
                P2=fb('Final/Arthur/FX/P2/FB_Arthur_P2_BasicWarningWorld'))
    chain(st, pc)
    gf = g.call(EB + '.SpawnGroundFX', StretchY=1.0, Life=0.0)
    chain(pc, gf)
    link(pc, 'FB', gf, 'StartFB')
    al = g.pure(ACT + 'K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    link(al, 'ReturnValue', gf, 'Location')
    g.getv('AttackDirection', gf, 'Direction')
    brk = g.node(g.find_action('break', 'enemyattack'), False)
    link(mr, 'Out', brk, bb.input_pins(brk)[0])
    mx = [x for x in bb.output_pins(brk) if x.startswith('MaxRange')][0]
    sc = g.pure(KML + 'Multiply_DoubleDouble', B=1.0 / 350.0)
    link(brk, mx, sc, 'A')
    link(sc, 'ReturnValue', gf, 'Scale')
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    chain(gf, tm)
    link(evx(art, 'Evt_BlinkSlashHit'), 'OutputDelegate', tm, 'Delegate')
    g.getv('ArthurSlashTele', tm, 'Time')
    finish(art, 'arthur C')
    done.append('C blink slash order')

# ================================================================= D
if 'D' in ONLY:
    for rel in ('Base/BP_EnemyTelegraph', 'Base/BP_EnemyTelegraphLine', 'Base/BP_EnemyTelegraphLineFan'):
        bp = bb.load(BPS + rel)
        names = [str(v) for v in B.list_member_variable_names(bp)]
        dur = [v for v in names if v.split('.')[-1] == 'Duration']
        ela = [v for v in names if v.split('.')[-1] == 'Elapsed']
        if not dur or not ela:
            done.append(f'D skip {rel} (vars {[v.split(".")[-1] for v in names if "." not in v]})')
            continue
        ev = G.get_graph_editor(B.find_event_graph(bp))
        if [n for n in ev.list_all_nodes() if tnorm(n) == 'DestroyActor']:
            done.append('D already ' + rel)
            continue
        tk = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Tick' in title(n)]
        need(len(tk) == 1, rel + ' tick')

        def kill(g):
            ge = g.pure(KML + 'GreaterEqual_DoubleDouble')
            g.getv('Elapsed', ge, 'A')
            g.getv('Duration', ge, 'B')
            pos = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
            g.getv('Duration', pos, 'A')
            an = g.pure(KML + 'BooleanAND')
            link(ge, 'ReturnValue', an, 'A')
            link(pos, 'ReturnValue', an, 'B')
            br = g.branch()
            link(an, 'ReturnValue', br, 'Condition')
            de = g.call(ACT + 'K2_DestroyActor')
            link(br, 'then', de, 'execute')
            j = g.branch()
            lit(j, 'Condition', True)
            link(br, 'else', j, 'execute')
            return br, j
        insert_after(ev, tk[0], 'then', kill)
        finish(bp, rel)
        done.append('D ' + rel)

# ================================================================= E
if 'E' in ONLY:
    rs = bb.load(BPS + 'Final/BP_ArthurRainSword')
    ev = G.get_graph_editor(B.find_event_graph(rs))
    if not [n for n in ev.list_all_nodes() if 'AddActorWorldOffset' in tnorm(n)]:
        bpv = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'BeginPlay' in tnorm(n)]
        need(len(bpv) == 1, 'sword BeginPlay')

        def lift(g):
            al = g.pure(ACT + 'K2_GetActorLocation')
            link(g.self_(), 'self', al, 'self')
            bv = g.pure(KML + 'BreakVector')
            link(al, 'ReturnValue', bv, 'InVec')
            md = g.pure(KML + 'Percent_FloatFloat', B=1000.0)
            link(bv, 'X', md, 'A')
            ab = g.pure(KML + 'Abs')
            link(md, 'ReturnValue', ab, 'A')
            mz = g.pure(KML + 'Multiply_DoubleDouble', B=0.008)
            link(ab, 'ReturnValue', mz, 'A')
            mv = g.pure(KML + 'MakeVector', X=0.0, Y=0.0)
            link(mz, 'ReturnValue', mv, 'Z')
            ao = g.call(ACT + 'K2_AddActorWorldOffset', bSweep=False, bTeleport=True)
            link(mv, 'ReturnValue', ao, 'DeltaLocation')
            return ao, ao
        insert_after(ev, bpv[0], 'then', lift)
        finish(rs, 'rain sword')
    done.append('E rain sword height spread')

# ================================================================= G
if 'G' in ONLY:
    wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
    WOLF = bb.cls_path(wolf)
    ev = G.get_graph_editor(B.find_event_graph(wolf))
    gs = evx(wolf, 'Evt_GroundSlam')
    lps = [n for n in ev.list_all_nodes() if 'ForLoop' in tnorm(n) and any('FireShockwave' in tnorm(o) for o, _ in outs_exec(n, 'LoopBody'))]
    if lps:
        lp = lps[0]
        pre = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(lp, 'execute').list_connected_pins()]
        post = outs_exec(lp, 'Completed')
        fsw = [o for o, _ in outs_exec(lp, 'LoopBody')]
        ev.remove_nodes([lp] + fsw)
        for n, pn in pre:
            for m, mp in post:
                link(n, pn, m, mp)
        done.append('G slam shockwaves removed')
    ed = bb.graph(wolf, 'LandLeap')
    rc = [n for n in ed.list_all_nodes() if tnorm(n) == 'SetRingCenter']
    if rc:
        br = [q.get_owning_node() for q in bb.pin(rc[0], 'execute').list_connected_pins()]
        need(len(br) == 1 and br[0].get_class().get_name() == 'K2Node_IfThenElse', 'phase-2 branch')
        br = br[0]
        chainn, x = [], rc[0]
        while x is not None and len(chainn) < 12:
            chainn.append(x)
            nx = outs_exec(x)
            x = nx[0][0] if nx and tnorm(nx[0][0]) in ('SetRingAttack', 'SetRingIndex', 'ShowBossTele', 'SetTimerbyEvent') else None
        tail = outs_exec(chainn[-1])
        kill = list(chainn)
        for c in chainn:
            if bb.has_pin(c, 'Delegate'):
                kill += [q.get_owning_node() for q in bb.pin(c, 'Delegate').list_connected_pins()]
        bb.pin(br, 'then', True).break_pin_links()
        ed.remove_nodes(kill)
        g = GB(ed, br.get_node_pos().x + 320, br.get_node_pos().y - 500)
        lp = bb.counted_loop(g, 'ShockwaveCount', br, 'then')
        fs = g.call(WOLF + '.FireShockwave')
        link(lp, 'LoopBody', fs, 'execute')
        g.getv('LeapAttack', fs, 'Attack')
        ang = bb.evenly(g, lp, 'Index', 'ShockwaveCount')
        link(ang, 'ReturnValue', fs, 'AngleOffset')
        fl = g.call(EB + '.GetFloorLocation') if False else None
        al = g.pure(ACT + 'K2_GetActorLocation')
        link(g.self_(), 'self', al, 'self')
        gf = g.call(EB + '.SpawnGroundFX', StartFB=fb('Ch1/WolfLeader/FX/FB_WolfLeader_SlamImpact'), Scale=2.0, StretchY=2.0, Life=0.0)
        link(lp, 'Completed', gf, 'execute')
        link(al, 'ReturnValue', gf, 'Location')
        for n, pn in tail:
            link(gf, 'then', n, pn)
        done.append(f'G leap rings -> shockwaves (removed {len(kill)} nodes)')
    finish(wolf, 'wolf')
u.log_warning('[Fix1125c] ' + ' | '.join(done) + f' backup {bk}')
