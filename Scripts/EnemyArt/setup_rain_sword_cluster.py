"""Unreal Editor Python (editor closed), 2026-11-26 user '검의 비 할 때 각 개체가 하나의 BP로 하지 말고 5~6개 묶은거를 한번에
떨어뜨린다고 생각하고 서로간의 간격을 좀 좁히고', '검 5~6개가 근처에 있다고 보이게는 하되 그게 하나의 객체가 되야'.
One BP_ArthurRainSword = one bundle (one hit target / one block / one contact damage). It gets 5 extra sword pictures
Extra1..Extra5 (PaperFlipbookComponent attached to Sprite, sprite-local offsets in cm: X = picture right, Z = picture up,
Y = toward the camera for draw order) placed tightly around the main sword. Each extra has its own random design ExtraV1..5
(0..5). Function ExtraFB(V): the main Sprite's current flipbook -> the same state (Hover / Fall / Embedded / Break array at
RainVariant) of design V (other flipbooks pass through). Event Tick: per extra, ExtraFB != its flipbook -> SetFlipbook, looping
as the main sprite, PlayFromStart. Arthur: auto rain RainZoneSwords literal 6 -> 1 (one bundle object per zone); Excel
RainZoneSwords 6 -> 1, RainSwordBlockRadius 35 -> 70 (the bundle's wall).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[RainCluster]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/RainClusterBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_ArthurRainSword', 'Final/BP_Boss_Arthur'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
# (X right, Y toward camera, Z picture up) cm, relative to the main sword picture
OFFS = [(-34.0, -1.0, 16.0), (34.0, -1.0, 14.0), (-52.0, 1.0, -6.0), (52.0, 1.0, -8.0), (4.0, 2.0, -22.0)]
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SD = u.SubobjectDataBlueprintFunctionLibrary


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def comps(bp):
    m = {}
    for h in sub.k2_gather_subobject_data_for_blueprint(bp):
        o = SD.get_object(SD.get_data(h))
        if o:
            m.setdefault(o.get_name().replace('_GEN_VARIABLE', ''), (h, o))
    return m


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


rs = bb.load(BPS + 'Final/BP_ArthurRainSword')
m = comps(rs)
need('Extra1' not in m, 'already built')
spr_key = [k for k, (h, o) in m.items() if isinstance(o, u.PaperFlipbookComponent) and k.startswith('Sprite')]
need(spr_key, 'Sprite comp ' + str(sorted(m)))
parent_h = m[spr_key[0]][0]
for i, (x, y, z) in enumerate(OFFS, 1):
    h, fail = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent_h, new_class=u.PaperFlipbookComponent, blueprint_context=rs))
    need(not str(fail), f'Extra{i} {fail}')
    sub.rename_subobject(h, u.Text(f'Extra{i}'))
for i, (x, y, z) in enumerate(OFFS, 1):
    c = comps(rs)[f'Extra{i}'][1]
    c.set_editor_property('relative_location', u.Vector(x, y, z))
    c.set_editor_property('relative_rotation', u.Rotator(0, 0, 0))
    c.set_editor_property('relative_scale3d', u.Vector(1, 1, 1))
    try:
        c.set_collision_profile_name('NoCollision')
    except Exception:
        pass
ev = G.get_graph_editor(B.find_event_graph(rs))
for i in range(1, 6):
    bb.add_var(rs, ev, f'ExtraV{i}', bb.T('int'), 0, 'RainSword', editable=False)
bb.add_var(rs, ev, 'ExtraOut', B.get_object_reference_type(u.PaperFlipbook), '', 'RainSword', editable=False)
B.compile_blueprint(rs)

# ---- ExtraFB(V) -> FB
FB_T = B.get_object_reference_type(u.PaperFlipbook)
ed = bb.new_function(rs, 'ExtraFB', inputs=(('V', bb.T('int')),), outputs=(('FB', FB_T),))
en = bb.entry_of(ed)
res = bb.result_of(ed)
g = GB(ed, en.get_node_pos().x + 300, en.get_node_pos().y)
cur = g.pure('/Script/Paper2D.PaperFlipbookComponent.GetFlipbook')
g.getv('Sprite', cur, 'self')
prev, prev_pin = en, 'then'
for arr in ('RainHover', 'RainFall', 'RainEmbedded', 'RainBreak'):
    a0 = g.pure(ARR + 'Array_Get')
    g.getv(arr, a0, 'TargetArray')
    g.getv('RainVariant', a0, 'Index')
    eq = g.pure(KML + 'EqualEqual_ObjectObject')
    link(cur, 'ReturnValue', eq, 'A')
    link(a0, bb.output_pins(a0)[0], eq, 'B')
    br = g.branch()
    link(eq, 'ReturnValue', br, 'Condition')
    link(prev, prev_pin, br, 'execute')
    a1 = g.pure(ARR + 'Array_Get')
    g.getv(arr, a1, 'TargetArray')
    link(en, 'V', a1, 'Index')
    so = g.set('ExtraOut')
    link(a1, bb.output_pins(a1)[0], so, 'ExtraOut')
    link(br, 'then', so, 'execute')
    link(so, 'then', res, 'execute')
    prev, prev_pin = br, 'else'
sd = g.set('ExtraOut')
link(cur, 'ReturnValue', sd, 'ExtraOut')
link(prev, prev_pin, sd, 'execute')
link(sd, 'then', res, 'execute')
g.getv('ExtraOut', res, 'FB')
bb.check_pending()
B.compile_blueprint(rs)

# ---- BeginPlay: random designs for the extras (start of BeginPlay)
ev = G.get_graph_editor(B.find_event_graph(rs))
bp_ev = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'BeginPlay' in t(n)][0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(bp_ev, 'then', True).list_connected_pins()]
bb.pin(bp_ev, 'then', True).break_pin_links()
g = GB(ev, bp_ev.get_node_pos().x, bp_ev.get_node_pos().y - 1500)
prev = bp_ev
for i in range(1, 6):
    rnd = g.pure(KML + 'RandomIntegerInRange', Min=0, Max=5)
    s_ = g.set(f'ExtraV{i}')
    link(rnd, 'ReturnValue', s_, f'ExtraV{i}')
    chain(prev, s_)
    prev = s_
for o, op in nxt:
    link(prev, 'then', o, op)

# ---- Event Tick: mirror the main sword's state to the extras
tk = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Tick' in t(n)]
if tk:
    tk = tk[0]
    x = tk
    while True:
        nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if x.find_output_pin('then').is_valid() else []
        if not nx:
            break
        x = nx[0]
    tails = [(x, 'then')]
else:
    tk = B.add_event_override(rs, 'ReceiveTick', u.IntPoint(0, 60000))
    need(tk, 'tick')
    tails = [(tk, 'then')]
g = GB(ev, tk.get_node_pos().x + 400, tk.get_node_pos().y)
loopq = g.pure('/Script/Paper2D.PaperFlipbookComponent.IsLooping')
g.getv('Sprite', loopq, 'self')
for i in range(1, 6):
    call = g.call(bb.cls_path(rs) + '.ExtraFB')
    g.getv(f'ExtraV{i}', call, 'V')
    for o, op in tails:
        link(o, op, call, 'execute')
    gf = g.pure('/Script/Paper2D.PaperFlipbookComponent.GetFlipbook')
    g.getv(f'Extra{i}', gf, 'self')
    ne = g.pure(KML + 'NotEqual_ObjectObject')
    link(gf, 'ReturnValue', ne, 'A')
    link(call, 'FB', ne, 'B')
    br = g.branch()
    link(ne, 'ReturnValue', br, 'Condition')
    chain(call, br)
    sf = g.call('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook')
    g.getv(f'Extra{i}', sf, 'self')
    link(call, 'FB', sf, 'NewFlipbook')
    link(br, 'then', sf, 'execute')
    sl = g.call('/Script/Paper2D.PaperFlipbookComponent.SetLooping')
    g.getv(f'Extra{i}', sl, 'self')
    link(loopq, 'ReturnValue', sl, 'bNewLooping')
    chain(sf, sl)
    pl = g.call('/Script/Paper2D.PaperFlipbookComponent.PlayFromStart')
    g.getv(f'Extra{i}', pl, 'self')
    chain(sl, pl)
    tails = [(pl, 'then'), (br, 'else')]
bb.check_pending()
save(rs)

# ---- Arthur: one bundle object per zone
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
sz = [n for n in ev.list_all_nodes() if t(n) == 'SetRainZoneSwords']
need(len(sz) == 1, 'auto RainZoneSwords')
lit(sz[0], 'RainZoneSwords', 1)
save(ar)
u.log_warning(f'[RainCluster] 5 extra pictures per rain sword, 1 bundle per zone, backup {bk}')
