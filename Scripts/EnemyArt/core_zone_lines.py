"""Core ZoneBlast: lines of chained circles (2026-11-15, user: '원형을 연결해서 직선을 만들어 검의 비처럼',
'순환이 아니고 가로·세로가 한 번에 소환, 모양 여러 개 중 랜덤', '시간 다르게 해서 몰아내기', reference image of a tile X
marching outward).

Every circle is a BP_CoreBlast (Ch3, new Actor): it waits its own Delay, then calls Core.DamageCircleAt at its location
and destroys itself, so each circle can fire at its own time. The circle telegraph (ShowBossTele, Duration = Delay)
disappears at that moment.

ZoneLineEx(Orient, Line, Delay0, Step, bReverse): ZoneDots circles along a line of the square around the core (ZoneHalf).
  Orient 0 = row (along X, Line = which row), 1 = column, 2 = diagonal '\\', 3 = diagonal '/' (Line ignored).
  circle k fires at Delay0 + order * Step (order = k, or reversed) -> Step > 0 = the line runs from one end.
Patterns (ZonePattern random per cast):
  every wave picks a random pattern (ZoneWaves waves, ZoneWaveInterval apart):
  0 shapes : random shape (ZoneShapeRows / ZoneShapeCols / ZoneShapeDiag) all at once
  1 sweep / 2 safe / 3 pinch : 4 variants each, random per wave (lane_patterns.py)
  4 march  : X (both diagonals) or + (middle row and column) running from one end (ZoneMarchStep per circle)
"""
import bpbuild as bb
import boss_shapes
import lane_patterns
from bpbuild import B, G, A, KML, KSL, ARR, BPS, need, link, lit, chain, GB
import unreal as u

BLAST_PATH = BPS + 'Ch3/BP_CoreBlast'


def build_blast(BASE, ATTACK_T):
    """BP_CoreBlast (Actor): Core, BlastAttack, Radius, Delay (exposed) -> after Delay Core.DamageCircleAt -> destroy."""
    if A.does_asset_exist(BLAST_PATH):
        return bb.load(BLAST_PATH)
    bl = bb.recreate(BLAST_PATH, u.Actor)
    ev = bb.remove_default_events(bl)
    ENEMY_T = B.get_object_reference_type(B.generated_class(bb.load(BPS + 'Base/BP_EnemyBase')))
    for name, t, d in (('Core', ENEMY_T, ''), ('BlastAttack', ATTACK_T, ''), ('Radius', bb.T('real'), 110),
                       ('Delay', bb.T('real'), 1.0)):
        bb.add_var(bl, ev, name, t, d, 'CoreBlast', editable=True, expose=True)
    ev.add_custom_event_node('Evt_Blast')
    bp_ev = B.add_event_override(bl, 'ReceiveBeginPlay', u.IntPoint(0, 0))
    B.compile_blueprint(bl)
    ev = G.get_graph_editor(B.find_event_graph(bl))
    bp_ev = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event'][0]
    blast = [n for n in ev.list_all_nodes() if bb.title(n).startswith('Evt_Blast')][0]
    g = GB(ev, 0, 0)
    g._place(bp_ev, True)
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    chain(bp_ev, tm)
    link(blast, 'OutputDelegate', tm, 'Delegate')
    g.getv('Delay', tm, 'Time')
    g.row(0, 400)
    g._place(blast, True)
    iv = g.macro('IsValid')
    chain(blast, iv, 'then', 'exec')
    g.getv('Core', iv, 'InputObject')
    dc = g.call(BASE + '.DamageCircleAt')
    link(iv, 'Is Valid', dc, 'execute')
    g.getv('Core', dc, 'self')
    g.getv('BlastAttack', dc, 'Attack')
    al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    link(al, 'ReturnValue', dc, 'Location')
    g.getv('Radius', dc, 'Radius')
    de = g.call('/Script/Engine.Actor.K2_DestroyActor')
    chain(dc, de)
    de2 = g.call('/Script/Engine.Actor.K2_DestroyActor')
    link(iv, 'Is Not Valid', de2, 'execute')
    bb.check_pending()
    B.compile_blueprint(bl)
    need(not bb.errors(bl), 'CoreBlast errors: ' + str(bb.errors(bl)))
    need(u.EditorAssetLibrary.save_loaded_asset(bl, False), 'save CoreBlast')
    return bl


def shapes_diag(n):
    """third shape array for the core: '1' at [0] = diagonal '\\', [1] = '/' (same order as boss_shapes.shapes_for)."""
    base = ['00'] * len(boss_shapes.shapes_for(n))
    return base + ['11', '10', '01', '11']


def extra_shapes(n):
    mid = n // 2
    m = lambda idx: ''.join('1' if i in idx else '0' for i in range(n))  # noqa: E731
    return [('X', m(set()), m(set())), ('대각선 \\ + 가운데 가로', m({mid}), m(set())),
            ('대각선 / + 가운데 세로', m(set()), m({mid})), ('X + 테두리', m({0, n - 1}), m({0, n - 1}))]


def build_zone_lines(core, CORE, BASE, evg, event, body, repeat_timer, ATTACK_T):
    REAL, INT, BOOL = bb.T('real'), bb.T('int'), bb.T('bool')
    blast = build_blast(BASE, ATTACK_T)
    ev = evg(core)
    names = [str(v) for v in B.list_member_variable_names(core)]
    for name, t, d in (('ZoneDots', INT, 12), ('ZoneSweepStep', REAL, 0.35), ('ZoneMarchStep', REAL, 0.12),
                       ('ZoneVariant', INT, 0)):
        if name not in names:
            bb.add_var(core, ev, name, t, d, 'Core', editable=True)
    boss_shapes.add_shape_vars(core, ev, 'Zone', 'Core')
    if 'ZoneShapeDiag' not in names:
        bb.add_var(core, ev, 'ZoneShapeDiag', B.get_array_type(bb.T('string')), '', 'Core', editable=True)
    for fn, ins in (('ZoneLineEx', (('Orient', INT), ('Line', INT), ('Delay0', REAL), ('Step', REAL), ('bReverse', BOOL))),
                    ('ZoneShapeWave', ())):
        if not G.get_graph_editor_by_name(core, fn):
            bb.new_function(core, fn, ins)
    B.compile_blueprint(core)

    # ---------------------------------------------------------------- ZoneLineEx
    ed, g, e = body(core, 'ZoneLineEx')
    ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
    g = GB(ed, 0, 0)
    e = g._place(bb.entry_of(ed), True)

    def cell(count_var):
        full = g.pure(KML + 'Multiply_DoubleDouble', B=2.0)
        g.getv('ZoneHalf', full, 'A')
        cn = g.pure(KML + 'Conv_IntToDouble')
        g.getv(count_var, cn, 'InInt')
        c = g.pure(KML + 'SafeDivide')
        link(full, 'ReturnValue', c, 'A')
        link(cn, 'ReturnValue', c, 'B')
        return c

    def offset(idx_src, idx_pin, cell_node):
        ci = g.pure(KML + 'Conv_IntToDouble')
        link(idx_src, idx_pin, ci, 'InInt')
        h = g.pure(KML + 'Add_DoubleDouble', B=0.5)
        link(ci, 'ReturnValue', h, 'A')
        m = g.pure(KML + 'Multiply_DoubleDouble')
        link(h, 'ReturnValue', m, 'A')
        link(cell_node, 'ReturnValue', m, 'B')
        sb = g.pure(KML + 'Subtract_DoubleDouble')
        link(m, 'ReturnValue', sb, 'A')
        g.getv('ZoneHalf', sb, 'B')
        return sb

    lp = bb.counted_loop(g, 'ZoneDots', e)
    a = offset(e, 'Line', cell('ZoneGrid'))
    t = offset(lp, 'Index', cell('ZoneDots'))
    is_ = {}
    for k in (0, 1, 3):
        n_ = g.pure(KML + 'EqualEqual_IntInt', B=k)
        link(e, 'Orient', n_, 'A')
        is_[k] = n_
    x = g.pure(KML + 'SelectFloat')
    link(a, 'ReturnValue', x, 'A')
    link(t, 'ReturnValue', x, 'B')
    link(is_[1], 'ReturnValue', x, 'bPickA')
    y0 = g.pure(KML + 'SelectFloat')
    link(a, 'ReturnValue', y0, 'A')
    link(t, 'ReturnValue', y0, 'B')
    link(is_[0], 'ReturnValue', y0, 'bPickA')
    negt = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
    link(t, 'ReturnValue', negt, 'A')
    y = g.pure(KML + 'SelectFloat')
    link(negt, 'ReturnValue', y, 'A')
    link(y0, 'ReturnValue', y, 'B')
    link(is_[3], 'ReturnValue', y, 'bPickA')
    mv = g.pure(KML + 'MakeVector', Z=0.0)
    link(x, 'ReturnValue', mv, 'X')
    link(y, 'ReturnValue', mv, 'Y')
    pos = g.pure(KML + 'Add_VectorVector')
    g.getv('ZoneCenter', pos, 'A')
    link(mv, 'ReturnValue', pos, 'B')
    rv = g.pure(KML + 'Subtract_IntInt')
    sub1 = g.pure(KML + 'Subtract_IntInt', B=1)
    g.getv('ZoneDots', sub1, 'A')
    link(sub1, 'ReturnValue', rv, 'A')
    link(lp, 'Index', rv, 'B')
    order = g.pure(KML + 'SelectInt')
    link(rv, 'ReturnValue', order, 'A')
    link(lp, 'Index', order, 'B')
    link(e, 'bReverse', order, 'bPickA')
    of = g.pure(KML + 'Conv_IntToDouble')
    link(order, 'ReturnValue', of, 'InInt')
    st = g.pure(KML + 'Multiply_DoubleDouble')
    link(of, 'ReturnValue', st, 'A')
    link(e, 'Step', st, 'B')
    dl = g.pure(KML + 'Add_DoubleDouble')
    link(e, 'Delay0', dl, 'A')
    link(st, 'ReturnValue', dl, 'B')
    te = bb.show_tele(g, lp, 'LoopBody', CORE, 0, location=(pos, 'ReturnValue'), radius='ZoneRadius',
                      duration=(dl, 'ReturnValue'), color='orange')
    sp = g.spawn(B.generated_class(blast))
    chain(te, sp)
    mt = g.pure(KML + 'MakeTransform')
    link(pos, 'ReturnValue', mt, 'Location')
    link(mt, 'ReturnValue', sp, 'SpawnTransform')
    lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
    link(g.self_(), 'self', sp, 'Core')
    g.getv('ZoneAttack', sp, 'BlastAttack')
    g.getv('ZoneRadius', sp, 'Radius')
    link(dl, 'ReturnValue', sp, 'Delay')
    tr = g.call('/Script/Action_RogueLike.ARMapBlueprintLibrary.TrackEnemyEffect')
    chain(sp, tr)
    link(g.self_(), 'self', tr, 'Source')
    link(sp, 'ReturnValue', tr, 'Effect')

    def zline(gg, prev, prev_pin, orient=None, orient_var=None, line=None, delay=None, step=None, reverse=None):
        c = gg.call(CORE + '.ZoneLineEx')
        link(prev, prev_pin, c, 'execute')
        if orient is not None:
            lit(c, 'Orient', orient)
        else:
            gg.getv(orient_var, c, 'Orient')
        for pname, v in (('Line', line), ('Delay0', delay), ('Step', step), ('bReverse', reverse)):
            if v is None:
                continue
            if isinstance(v, tuple):
                link(v[0], v[1], c, pname)
            elif isinstance(v, str):
                gg.getv(v, c, pname)
            else:
                lit(c, pname, v)
        return c

    # ---------------------------------------------------------------- ZoneShapeWave (rows/cols via boss_shapes + diagonals)
    boss_shapes.build_shape_fn(core, CORE, 'ZoneShapeWave', 'Zone', 'ZoneGrid', 'ZoneLineEx', 'Orient', 'Line')
    sed = bb.graph(core, 'ZoneShapeWave')
    gs = GB(sed, 0, 900)
    for c in [n for n in sed.list_all_nodes() if 'ZoneLineEx' in bb.title(n).replace(' ', '')]:
        gs.getv('ZoneWarn', c, 'Delay0')
    loop = [n for n in sed.list_all_nodes() if 'ForLoop' in bb.title(n).replace(' ', '')][0]
    rk = [n for n in sed.list_all_nodes() if 'RandomInteger' in bb.title(n).replace(' ', '')][0]
    parts = []
    for di, orient in ((0, 2), (1, 3)):
        ga = gs.pure(ARR + 'Array_Get')
        gs.getv('ZoneShapeDiag', ga, 'TargetArray')
        link(rk, 'ReturnValue', ga, 'Index')
        sub = gs.pure(boss_shapes.STR + 'GetSubstring', StartIndex=di, Length=1)
        link(ga, bb.output_pins(ga)[0], sub, 'SourceString')
        eq = gs.pure(boss_shapes.STR + 'EqualEqual_StrStr', B='1')
        link(sub, 'ReturnValue', eq, 'A')
        br = gs.branch()
        link(eq, 'ReturnValue', br, 'Condition')
        c = zline(gs, br, 'then', orient=orient, line=0, delay='ZoneWarn', step=0.0, reverse=False)
        parts.append((br, c))
    (b0, c0), (b1, c1) = parts
    link(loop, 'Completed', b0, 'execute')
    link(c0, 'then', b1, 'execute')
    link(b0, 'else', b1, 'execute')
    bb.check_pending()

    # ---------------------------------------------------------------- Evt_ZoneWave
    g, ev_zw = event(core, 'Evt_ZoneWave', 13000)

    def grid_minus(k):
        n = g.pure(KML + 'Subtract_IntInt', B=k)
        g.getv('ZoneGrid', n, 'A')
        return n

    def staggered(idx_src, idx_pin):
        ci = g.pure(KML + 'Conv_IntToDouble')
        link(idx_src, idx_pin, ci, 'InInt')
        m = g.pure(KML + 'Multiply_DoubleDouble')
        link(ci, 'ReturnValue', m, 'A')
        g.getv('ZoneSweepStep', m, 'B')
        ad = g.pure(KML + 'Add_DoubleDouble')
        g.getv('ZoneWarn', ad, 'A')
        link(m, 'ReturnValue', ad, 'B')
        return ad

    def pat_shape(br, out):
        c = g.call(CORE + '.ZoneShapeWave')
        link(br, out, c, 'execute')

    def zone_lane(gg, prev, prev_pin, orient, index, warn):
        c = zline(gg, prev, prev_pin, orient=orient if isinstance(orient, int) else None,
                  orient_var=orient if isinstance(orient, str) else None, line=index, delay=warn, step=0.0,
                  reverse=False)
        if isinstance(orient, tuple):
            link(orient[0], orient[1], c, 'Orient')
        return c

    cfg = dict(count='ZoneGrid', orient='ZoneOrient', reverse='bZoneReverse', warn='ZoneWarn', step='ZoneSweepStep',
               safe_i='ZoneSafeI', safe_j='ZoneSafeJ', wave='ZoneWave', safe_waves='ZoneSafeWaves',
               interval='ZoneWaveInterval', variant='ZoneVariant', ev=ev_zw, lane=zone_lane, repeat_timer=repeat_timer,
               single=True)

    def pat_sweep(br, out):
        lane_patterns.sweep(lane_patterns.Ctx(g, cfg), br, out)

    def pat_safe(br, out):
        lane_patterns.safe(lane_patterns.Ctx(g, cfg), br, out)

    def pat_pinch(br, out):
        lane_patterns.pinch(lane_patterns.Ctx(g, cfg), br, out)

    def pat_march(br, out):
        # X (both diagonals) or + (middle row + column), running from one end, ZoneMarchStep per circle
        rb = g.pure(KML + 'RandomBool')
        b = g.branch()
        link(br, out, b, 'execute')
        link(rb, 'ReturnValue', b, 'Condition')
        mid = g.pure(KML + 'Divide_IntInt', B=2)
        g.getv('ZoneGrid', mid, 'A')
        c1 = zline(g, b, 'then', orient=2, line=0, delay='ZoneWarn', step='ZoneMarchStep', reverse='bZoneReverse')
        zline(g, c1, 'then', orient=3, line=0, delay='ZoneWarn', step='ZoneMarchStep', reverse='bZoneReverse')
        c3 = zline(g, b, 'else', orient=0, line=(mid, 'ReturnValue'), delay='ZoneWarn', step='ZoneMarchStep',
                   reverse='bZoneReverse')
        zline(g, c3, 'then', orient=1, line=(mid, 'ReturnValue'), delay='ZoneWarn', step='ZoneMarchStep',
              reverse='bZoneReverse')

    # every wave (user 2026-11-15 '코어 폭발도 5번 정도 반복, 정해진 모양에서 랜덤'): new random pattern / orientation /
    # side, ZoneWaves waves ZoneWaveInterval apart (the next wave is scheduled first, then this wave is drawn)
    sp = g.set('ZonePattern')
    chain(ev_zw, sp)
    link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=4), 'ReturnValue', sp, 'ZonePattern')
    so = g.set('ZoneOrient')
    chain(sp, so)
    link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=1), 'ReturnValue', so, 'ZoneOrient')
    sr = g.set('bZoneReverse')
    chain(so, sr)
    link(g.pure(KML + 'RandomBool'), 'ReturnValue', sr, 'bZoneReverse')
    rb = repeat_timer(g, sr, 'ZoneWave', 'ZoneWaves', ev_zw, 'ZoneWaveInterval')
    tm = [q.get_owning_node() for q in bb.pin(rb, 'then', True).list_connected_pins()][0]
    join = g.branch()
    lit(join, 'Condition', True)
    link(tm, 'then', join, 'execute')
    link(rb, 'else', join, 'execute')
    head, _ = bb.int_dispatch(g, lambda: g.get('ZonePattern'), 'ZonePattern',
                              [pat_shape, pat_sweep, pat_safe, pat_pinch, pat_march])
    link(join, 'then', head, 'execute')
    return blast


def set_zone_shapes(core):
    n = int(u.get_default_object(B.generated_class(core)).get_editor_property('ZoneGrid'))
    sh = boss_shapes.shapes_for(n) + extra_shapes(n)
    cdo = u.get_default_object(B.generated_class(core))
    cdo.set_editor_property('ZoneShapeRows', [r for _, r, _ in sh])
    cdo.set_editor_property('ZoneShapeCols', [c for _, _, c in sh])
    cdo.set_editor_property('ZoneShapeDiag', shapes_diag(n))
