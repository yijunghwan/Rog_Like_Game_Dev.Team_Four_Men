"""Lane 'shapes' for Arthur's sword rain and the core's zone blast (2026-11-15, user: '순환이 아니고 가로랑 세로가 한 번에
소환되는 느낌, 모양을 여러 개 만들고 그중 랜덤'). A shape = which rows (orientation 0) and which columns (orientation 1)
fire together, written as '1'/'0' strings per lane (index 0 = first lane). Stored on the boss as two String arrays
(<prefix>ShapeRows / <prefix>ShapeCols, same index = same shape) so they can be edited in the Details panel; the strings
must be as long as the lane count (shorter = missing lanes stay off).
"""
import bpbuild as bb
from bpbuild import B, G, KML, ARR, link, lit, chain, GB

STR = '/Script/Engine.KismetStringLibrary.'


def shapes_for(n):
    """(name, rows, cols) for n lanes."""
    def m(idx):
        return ''.join('1' if i in idx else '0' for i in range(n))
    last, mid = n - 1, n // 2
    return [
        ('테두리', m({0, last}), m({0, last})),
        ('ㄷ자 블록(이미지)', m({0, 1, last}), m({0, 1, 2, last})),
        ('십자', m({mid}), m({mid})),
        ('우물 정(#)', m({1, last - 1} if n > 4 else {1, 3}), m({1, last - 1} if n > 4 else {1, 3})),
        ('왼쪽 위 L', m({0, 1}), m({0, 1})),
        ('오른쪽 아래 L', m({last - 1, last}), m({last - 1, last})),
        ('왼쪽 위 막기', m(set(range(0, mid))), m(set(range(0, mid)))),
        ('세로 줄무늬', m(set()), m(set(range(0, n, 2)))),
        ('가로 줄무늬', m(set(range(0, n, 2))), m(set())),
        ('바둑판 성김', m(set(range(1, n, 3))), m(set(range(0, n, 3)))),
        ('불규칙 1', m({0, mid + 1, last}), m({1, 2, mid, last - 1})),
        ('불규칙 2', m({1, mid - 1, mid}), m({0, mid + 1, last - 1, last})),
        ('불규칙 3', m({0, 2, last - 1}), m({1, mid, mid + 1})),
    ]


def add_shape_vars(bp, ev, prefix, category):
    names = [str(v) for v in B.list_member_variable_names(bp)]
    for suffix in ('ShapeRows', 'ShapeCols'):
        if prefix + suffix not in names:
            bb.add_var(bp, ev, prefix + suffix, B.get_array_type(bb.T('string')), '', category, editable=True)


def set_shapes(bp, prefix, n):
    import unreal as u
    cdo = u.get_default_object(B.generated_class(bp))
    sh = shapes_for(n)
    cdo.set_editor_property(prefix + 'ShapeRows', [r for _, r, _ in sh])
    cdo.set_editor_property(prefix + 'ShapeCols', [c for _, _, c in sh])


def build_shape_fn(bp, owner_cls, fn, prefix, count_var, lane_fn, orient_pin, index_pin):
    """fn(): random shape k -> for every lane i: rows[k][i] == '1' -> lane_fn(0, i); cols[k][i] == '1' -> lane_fn(1, i)."""
    if not G.get_graph_editor_by_name(bp, fn):
        bb.new_function(bp, fn)
        B.compile_blueprint(bp)
    ed = bb.graph(bp, fn)
    ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
    g = GB(ed, 0, 0)
    e = g._place(bb.entry_of(ed), True)
    ln = g.pure(ARR + 'Array_Length')
    g.getv(prefix + 'ShapeRows', ln, 'TargetArray')
    mx = g.pure(KML + 'Subtract_IntInt', B=1)
    link(ln, 'ReturnValue', mx, 'A')
    rk = g.pure(KML + 'RandomIntegerInRange', Min=0)
    link(mx, 'ReturnValue', rk, 'Max')
    lp = bb.counted_loop(g, count_var, e)
    branches = []
    for orient, arr in ((0, 'ShapeRows'), (1, 'ShapeCols')):
        gs = g.pure(ARR + 'Array_Get')
        g.getv(prefix + arr, gs, 'TargetArray')
        link(rk, 'ReturnValue', gs, 'Index')
        sub = g.pure(STR + 'GetSubstring', Length=1)
        link(gs, bb.output_pins(gs)[0], sub, 'SourceString')
        link(lp, 'Index', sub, 'StartIndex')
        eq = g.pure(STR + 'EqualEqual_StrStr', B='1')
        link(sub, 'ReturnValue', eq, 'A')
        br = g.branch()
        link(eq, 'ReturnValue', br, 'Condition')
        c = g.call(owner_cls + '.' + lane_fn)
        link(br, 'then', c, 'execute')
        lit(c, orient_pin, orient)
        link(lp, 'Index', c, index_pin)
        branches.append((br, c))
    (b0, c0), (b1, c1) = branches
    link(lp, 'LoopBody', b0, 'execute')
    link(c0, 'then', b1, 'execute')
    link(b0, 'else', b1, 'execute')
    bb.check_pending()
