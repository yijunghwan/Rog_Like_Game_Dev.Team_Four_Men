"""Lane pattern families with variants, shared by Arthur's sword rain and the core's zone blast (2026-11-15, user:
'4종(모양 / 밀어붙이기 / 안전지대 / 좁혀오기) 내부에서도 모양 다양화').

Each family picks a random variant (<variant var>, 0..3) every wave. A lane = one line across the arena
(orientation 0 rows / 1 columns, index 0..N-1); 'lane' callback spawns it with its own warn time, so lanes shown
together can fire at different times (warn + order * step).

Sweep (one wave; every lane is shown at once and fires in order from the start edge)
  0 one direction            : lanes 0..N-2 of the random orientation, last lane safe
  1 corner                   : rows and columns together from the same corner, far corner safe
  2 double                   : like 0 but two lanes fire together per step (faster, wider)
  3 escape gap               : every lane of the orientation fires in order except one random gap lane (stand there)
Safe (repeats safe_waves times, new spot each wave)
  0 one cell                 : every row but i + every column but j
  1 corridor                 : every lane of one random orientation but one
  2 2x2 room                 : every row but i, i+1 + every column but j, j+1
  3 lattice                  : every other row and column (parity flips each wave), the gaps are safe
Pinch (one wave, staggered)
  0 two sides                : outer pair of one orientation first, then inward; middle lane safe when N is odd
  1 four sides               : rows and columns from all four edges inward; center square safe
  2 outward                  : middle lane first, then outward (one orientation); the two edge lanes stay safe
  3 outward cross            : like 2 with rows and columns together; the four corners stay safe
"""
import bpbuild as bb
from bpbuild import KML, link, lit, chain


class Ctx:
    def __init__(self, g, cfg):
        self.g, self.c = g, cfg

    # small graph helpers -------------------------------------------------
    def minus(self, k):
        n = self.g.pure(KML + 'Subtract_IntInt', B=k)
        self.g.getv(self.c['count'], n, 'A')
        return (n, 'ReturnValue')

    def int_op(self, op, a, b):
        n = self.g.pure(KML + op)
        for pin_name, v in (('A', a), ('B', b)):
            if isinstance(v, tuple):
                link(v[0], v[1], n, pin_name)
            elif isinstance(v, str):
                self.g.getv(v, n, pin_name)
            else:
                lit(n, pin_name, v)
        return (n, 'ReturnValue')

    def select(self, a, b, pick):
        n = self.g.pure(KML + 'SelectInt')
        for pin_name, v in (('A', a), ('B', b)):
            if isinstance(v, tuple):
                link(v[0], v[1], n, pin_name)
            else:
                self.g.getv(v, n, pin_name)
        if isinstance(pick, tuple):
            link(pick[0], pick[1], n, 'bPickA')
        else:
            self.g.getv(pick, n, 'bPickA')
        return (n, 'ReturnValue')

    def warn_at(self, order):
        """warn + order * step (order = (node, pin) int)."""
        g = self.g
        ci = g.pure(KML + 'Conv_IntToDouble')
        link(order[0], order[1], ci, 'InInt')
        m = g.pure(KML + 'Multiply_DoubleDouble')
        link(ci, 'ReturnValue', m, 'A')
        g.getv(self.c['step'], m, 'B')
        ad = g.pure(KML + 'Add_DoubleDouble')
        g.getv(self.c['warn'], ad, 'A')
        link(m, 'ReturnValue', ad, 'B')
        return (ad, 'ReturnValue')

    def from_edge(self, idx):
        """idx, or N-1-idx when reverse is set (start edge)."""
        return self.select(self.int_op('Subtract_IntInt', self.minus(1), idx), idx, self.c['reverse'])

    def lane(self, prev, orient, index, warn):
        return self.c['lane'](self.g, prev[0], prev[1], orient, index, warn)

    def loop(self, prev, last):
        """ForLoop 0..last (last = (node, pin))."""
        lp = self.g.macro('ForLoop')
        link(prev[0], prev[1], lp, 'execute')
        lit(lp, 'FirstIndex', 0)
        link(last[0], last[1], lp, 'LastIndex')
        return lp

    def branch(self, prev, cond):
        b = self.g.branch()
        link(prev[0], prev[1], b, 'execute')
        link(cond[0], cond[1], b, 'Condition')
        return b

    def pick_variant(self, prev):
        g = self.g
        sv = g.set(self.c['variant'])
        link(prev[0], prev[1], sv, 'execute')
        link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=3), 'ReturnValue', sv, self.c['variant'])
        return sv

    def dispatch(self, prev, builders):
        sv = self.pick_variant(prev)
        head, _ = bb.int_dispatch(self.g, lambda: self.g.get(self.c['variant']), self.c['variant'], builders)
        chain(sv, head)


# ---------------------------------------------------------------- families
def sweep(ctx, br, out):
    c = ctx.c

    def v0(b, o):  # one direction, last lane safe
        lp = ctx.loop((b, o), ctx.minus(2))
        idx = ctx.from_edge((lp, 'Index'))
        ctx.lane((lp, 'LoopBody'), c['orient'], idx, ctx.warn_at((lp, 'Index')))

    def v1(b, o):  # corner: rows + columns together
        lp = ctx.loop((b, o), ctx.minus(2))
        idx = ctx.from_edge((lp, 'Index'))
        w = ctx.warn_at((lp, 'Index'))
        l0 = ctx.lane((lp, 'LoopBody'), 0, idx, w)
        ctx.lane((l0, 'then'), 1, idx, w)

    def v2(b, o):  # two lanes per step
        lp = ctx.loop((b, o), ctx.minus(2))
        idx = ctx.from_edge((lp, 'Index'))
        half = ctx.int_op('Divide_IntInt', (lp, 'Index'), 2)
        ctx.lane((lp, 'LoopBody'), c['orient'], idx, ctx.warn_at(half))

    def v3(b, o):  # escape gap: every lane but one random gap
        g = ctx.g
        sg = g.set(c['safe_i'])
        link(b, o, sg, 'execute')
        rg = g.pure(KML + 'RandomIntegerInRange', Min=1)
        link(*ctx.minus(2), rg, 'Max')
        link(rg, 'ReturnValue', sg, c['safe_i'])
        lp = ctx.loop((sg, 'then'), ctx.minus(1))
        idx = ctx.from_edge((lp, 'Index'))
        ne = ctx.int_op('NotEqual_IntInt', idx, c['safe_i'])
        bb_ = ctx.branch((lp, 'LoopBody'), ne)
        ctx.lane((bb_, 'then'), c['orient'], idx, ctx.warn_at((lp, 'Index')))

    ctx.dispatch((br, out), [v0, v1, v2, v3])


def safe(ctx, br, out):
    c = ctx.c
    g = ctx.g

    def rand_into(prev, var, max_minus):
        s_ = g.set(var)
        link(prev[0], prev[1], s_, 'execute')
        r = g.pure(KML + 'RandomIntegerInRange', Min=0)
        link(*ctx.minus(max_minus), r, 'Max')
        link(r, 'ReturnValue', s_, var)
        return (s_, 'then')

    def all_lanes(prev, orient, keep_cond):
        """for i in 0..N-1: keep_cond(i) -> lane(orient, i, warn). Returns (loop, 'Completed')."""
        lp = ctx.loop(prev, ctx.minus(1))
        b = ctx.branch((lp, 'LoopBody'), keep_cond((lp, 'Index')))
        ctx.lane((b, 'then'), orient, (lp, 'Index'), c['warn'])
        return (lp, 'Completed')

    def finish(prev):
        if c.get('single'):   # the caller repeats waves itself (core zone blast)
            return
        c['repeat_timer'](g, prev[0], c['wave'], c['safe_waves'], c['ev'], c['interval'], prev[1])

    def v0(b, o):  # one cell
        p = rand_into((b, o), c['safe_i'], 1)
        p = rand_into(p, c['safe_j'], 1)
        p = all_lanes(p, 0, lambda i: ctx.int_op('NotEqual_IntInt', i, c['safe_i']))
        p = all_lanes(p, 1, lambda i: ctx.int_op('NotEqual_IntInt', i, c['safe_j']))
        finish(p)

    def v1(b, o):  # corridor in one random orientation
        p = rand_into((b, o), c['safe_i'], 1)
        so = g.set(c['orient'])
        link(p[0], p[1], so, 'execute')
        link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=1), 'ReturnValue', so, c['orient'])
        p = all_lanes((so, 'then'), c['orient'], lambda i: ctx.int_op('NotEqual_IntInt', i, c['safe_i']))
        finish(p)

    def outside_pair(i, var):
        a_ = ctx.int_op('NotEqual_IntInt', i, var)
        nxt = ctx.int_op('Add_IntInt', var, 1)
        b_ = ctx.int_op('NotEqual_IntInt', i, nxt)
        n = g.pure(KML + 'BooleanAND')
        link(*a_, n, 'A')
        link(*b_, n, 'B')
        return (n, 'ReturnValue')

    def v2(b, o):  # 2x2 room
        p = rand_into((b, o), c['safe_i'], 2)
        p = rand_into(p, c['safe_j'], 2)
        p = all_lanes(p, 0, lambda i: outside_pair(i, c['safe_i']))
        p = all_lanes(p, 1, lambda i: outside_pair(i, c['safe_j']))
        finish(p)

    def v3(b, o):  # lattice, parity flips each wave
        def even(i):
            s_ = ctx.int_op('Add_IntInt', i, c['wave'])
            m = ctx.int_op('Percent_IntInt', s_, 2)
            return ctx.int_op('EqualEqual_IntInt', m, 0)
        p = all_lanes((b, o), 0, even)
        p = all_lanes(p, 1, even)
        finish(p)

    ctx.dispatch((br, out), [v0, v1, v2, v3])


def pinch(ctx, br, out):
    c = ctx.c
    half_m1 = lambda: ctx.int_op('Subtract_IntInt', ctx.int_op('Divide_IntInt', c['count'], 2), 1)  # noqa: E731

    def pair(prev, orients, a, b_, w):
        """lanes a and b_ (skip b_ when equal) for each orientation."""
        p = prev
        for o_ in orients:
            la = ctx.lane(p, o_, a, w)
            ne = ctx.int_op('NotEqual_IntInt', a, b_)
            br_ = ctx.branch((la, 'then'), ne)
            lb = ctx.lane((br_, 'then'), o_, b_, w)
            # join: both paths continue to the next orientation through a Sequence-free merge (two links into one pin)
            p = [(lb, 'then'), (br_, 'else')]
            p = _merge(ctx, p)
        return p

    def inward(b, o, orients):
        lp = ctx.loop((b, o), half_m1())
        other = ctx.int_op('Subtract_IntInt', ctx.minus(1), (lp, 'Index'))
        pair((lp, 'LoopBody'), orients, (lp, 'Index'), other, ctx.warn_at((lp, 'Index')))

    def outward(b, o, orients):
        # k = 0..half-1: lanes mid-k and mid+k (odd: mid = N/2; even: mid-1-k and mid+k); outermost pair stays safe
        mid = ctx.int_op('Divide_IntInt', c['count'], 2)
        odd = ctx.int_op('EqualEqual_IntInt', ctx.int_op('Percent_IntInt', c['count'], 2), 1)
        lp = ctx.loop((b, o), ctx.int_op('Subtract_IntInt', half_m1(), 0))
        lo_odd = ctx.int_op('Subtract_IntInt', mid, (lp, 'Index'))
        lo_even = ctx.int_op('Subtract_IntInt', ctx.int_op('Subtract_IntInt', mid, 1), (lp, 'Index'))
        lo = ctx.select(lo_odd, lo_even, odd)
        hi = ctx.int_op('Add_IntInt', mid, (lp, 'Index'))
        pair((lp, 'LoopBody'), orients, lo, hi, ctx.warn_at((lp, 'Index')))

    ctx.dispatch((br, out), [lambda b, o: inward(b, o, [c['orient']]), lambda b, o: inward(b, o, [0, 1]),
                             lambda b, o: outward(b, o, [c['orient']]), lambda b, o: outward(b, o, [0, 1])])


def _merge(ctx, ends):
    """Join several exec ends into one point: a Branch(true) node both ends link into."""
    b = ctx.g.branch()
    lit(b, 'Condition', True)
    for n, p in ends:
        link(n, p, b, 'execute')
    return (b, 'then')
