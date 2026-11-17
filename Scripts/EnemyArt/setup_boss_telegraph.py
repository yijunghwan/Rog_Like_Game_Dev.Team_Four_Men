"""Unreal Editor Python (editor closed): boss-only telegraph materials + BP_BossTelegraph.

Materials (Enemies/Data, duplicated from M_EnemyTelegraph_Line for the same translucent/unlit settings, graph rebuilt):
  M_BossTele_Circle / M_BossTele_Ring / M_BossTele_Box : one Custom HLSL node -> Opacity, Color param -> Emissive.
  Look: faint fill + bright outline while charging, area fills with Progress, fully filled at Progress 1 (= hit moment).
BP_BossTelegraph (Blueprints/Base, child of BP_EnemyTelegraph: Plane, MID, Elapsed/Duration -> Progress kept):
  vars Shape (0 circle, 1 ring, 2 box), InnerRadius, Length, Width, Hold, TeleColor (all Expose on Spawn)
  BeginPlay (after Parent): MID = CreateDynamicMaterialInstance(Plane, shape material) -> Color, Inner ratio
    -> box: plane scale (Length/100, Width/100), plane offset Length/2, actor rotation from Facing
    -> SetLifeSpan(Duration + Hold)  (fills over Duration, stays full for Hold, then disappears by itself)
  FaceTo(Dir): actor rotation from Dir (rotating lasers).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, A, KML, KSL, BPS, log, need, link, lit, chain, pin, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BossTele]'
M = u.MaterialEditingLibrary
DATA = '/Game/Game/Objects/Characters/Enemies/Data/'
SRC = DATA + 'M_EnemyTelegraph_Line'
# blink: on/off phase = frac(Progress^2 * 6) -> 6 blinks that get faster toward the hit, full color at Progress 1
COMMON = '''float full = Progress >= 0.999 ? 1.0 : 0.0;
float blink = frac(Progress * Progress * 6.0) < 0.5 ? 1.0 : 0.0;
return saturate(0.08 + edge * 0.55 + blink * 0.32 + full * 0.6) * inside;'''
SHAPES = {
    'M_BossTele_Circle': ('float2 p = (UV - 0.5) * 2.0; float d = length(p);\n'
                          'float inside = d <= 1.0 ? 1.0 : 0.0;\n'
                          'float edge = d > 0.92 ? 1.0 : 0.0;\n' + COMMON),
    'M_BossTele_Ring': ('float2 p = (UV - 0.5) * 2.0; float d = length(p);\n'
                        'float inside = (d <= 1.0 && d >= Inner) ? 1.0 : 0.0;\n'
                        'float edge = (d > 0.94 || d < Inner + 0.06) ? 1.0 : 0.0;\n' + COMMON),
    'M_BossTele_Box': ('float inside = 1.0;\n'
                       'float edge = (UV.y < 0.1 || UV.y > 0.9) ? 1.0 : 0.0;\n' + COMMON),
}
MATERIALS_ONLY = 'materials-only' in sys.argv
mats = {}
for name, code in SHAPES.items():
    path = DATA + name
    if A.does_asset_exist(path):
        mat = u.load_asset(path)
    else:
        mat = A.duplicate_asset(SRC, path)
    need(mat, 'material ' + name)
    M.delete_all_material_expressions(mat)
    uv = M.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -800, 0)
    prog = M.create_material_expression(mat, u.MaterialExpressionScalarParameter, -800, 150)
    prog.set_editor_property('parameter_name', 'Progress')
    inner = M.create_material_expression(mat, u.MaterialExpressionScalarParameter, -800, 300)
    inner.set_editor_property('parameter_name', 'Inner')
    inner.set_editor_property('default_value', 0.5)
    col = M.create_material_expression(mat, u.MaterialExpressionVectorParameter, -400, -250)
    col.set_editor_property('parameter_name', 'Color')
    col.set_editor_property('default_value', u.LinearColor(1.0, 0.15, 0.1, 1.0))
    cus = M.create_material_expression(mat, u.MaterialExpressionCustom, -400, 100)
    cus.set_editor_property('code', code)
    cus.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT1)
    ins = []
    for n in ('UV', 'Progress', 'Inner'):
        ci = u.CustomInput()
        ci.set_editor_property('input_name', n)
        ins.append(ci)
    cus.set_editor_property('inputs', ins)
    need(M.connect_material_expressions(uv, '', cus, 'UV'), name + ' UV')
    need(M.connect_material_expressions(prog, '', cus, 'Progress'), name + ' Progress')
    need(M.connect_material_expressions(inner, '', cus, 'Inner'), name + ' Inner')
    need(M.connect_material_property(col, '', u.MaterialProperty.MP_EMISSIVE_COLOR), name + ' emissive')
    need(M.connect_material_property(cus, '', u.MaterialProperty.MP_OPACITY), name + ' opacity')
    mat.set_editor_property('two_sided', True)
    M.recompile_material(mat)
    need(A.save_loaded_asset(mat, False), 'save ' + name)
    mats[name] = mat
    log(f'{name}: params {[str(x) for x in M.get_scalar_parameter_names(mat)]} {[str(x) for x in M.get_vector_parameter_names(mat)]}')

if MATERIALS_ONLY:
    log('materials only: BP_BossTelegraph untouched')
    raise SystemExit(0)

# ---------------------------------------------------------------- BP_BossTelegraph
TELE_PATH = BPS + 'Base/BP_BossTelegraph'
parent_bp = bb.load(BPS + 'Base/BP_EnemyTelegraph')
tele = bb.recreate(TELE_PATH, B.generated_class(parent_bp))
ev = G.get_graph_editor(B.find_event_graph(tele))
REAL, INT = bb.T('real'), bb.T('int')
COLOR_T = bb.struct_t(u.LinearColor.static_struct())
for name, t, d in (('Shape', INT, 0), ('InnerRadius', REAL, 0), ('Length', REAL, 0), ('Width', REAL, 0),
                   ('Hold', REAL, 0.12), ('TeleColor', COLOR_T, '(R=1.0,G=0.15,B=0.1,A=1.0)')):
    bb.add_var(tele, ev, name, t, d, 'BossTelegraph', expose=True)
B.compile_blueprint(tele)
fn = bb.new_function(tele, 'FaceTo', (('Dir', bb.types()),))
B.compile_blueprint(tele)
ed = bb.graph(tele, 'FaceTo')
g = GB(ed, 0, 0)
en = g._place(bb.entry_of(ed), True)
sr = g.call('/Script/Engine.Actor.K2_SetActorRotation')
chain(en, sr)
rx = g.pure(KML + 'Conv_VectorToRotator')
link(en, 'Dir', rx, 'InVec')
link(rx, 'ReturnValue', sr, 'NewRotation')

ev = G.get_graph_editor(B.find_event_graph(tele))
par = [x for x in ev.list_all_nodes() if bb.title(x) == 'Parent: BeginPlay']
if not par:
    B.add_event_override(tele, 'ReceiveBeginPlay', u.IntPoint(0, 0))
    par = [x for x in ev.list_all_nodes() if bb.title(x) == 'Parent: BeginPlay']
need(par, 'Parent: BeginPlay')
par = par[0]
pin(par, 'then', True).break_pin_links()
g = GB(ev, par.get_node_pos().x + 320, par.get_node_pos().y)
CDMI = '/Script/Engine.PrimitiveComponent.CreateDynamicMaterialInstance'
sets = []


def make_mid(br, out, mat):
    c = g.call(CDMI, ElementIndex=0, SourceMaterial=mat)
    link(br, out, c, 'execute')
    g.getv('Plane', c, 'self')
    s = g.set('MID')
    chain(c, s)
    link(c, 'ReturnValue', s, 'MID')
    sets.append(s)


head, tail = bb.int_dispatch(g, lambda: g.get('Shape'), 'Shape', [
    lambda br, out: make_mid(br, out, mats['M_BossTele_Circle']),
    lambda br, out: make_mid(br, out, mats['M_BossTele_Ring']),
    lambda br, out: make_mid(br, out, mats['M_BossTele_Box'])])
chain(par, head)
make_mid(tail, 'else', mats['M_BossTele_Circle'])
g.row(g.x + 320, par.get_node_pos().y)
sc = g.call('/Script/Engine.MaterialInstanceDynamic.SetVectorParameterValue', ParameterName='Color')
for s in sets:
    chain(s, sc)
g.getv('MID', sc, 'self')
g.getv('TeleColor', sc, 'Value')
si = g.call('/Script/Engine.MaterialInstanceDynamic.SetScalarParameterValue', ParameterName='Inner')
chain(sc, si)
g.getv('MID', si, 'self')
dv = g.pure(KML + 'SafeDivide')
g.getv('InnerRadius', dv, 'A')
g.getv('Radius', dv, 'B')
link(dv, 'ReturnValue', si, 'Value')
isbox = g.pure(KML + 'EqualEqual_IntInt', B=2)
g.getv('Shape', isbox, 'A')
bb_ = g.branch()
chain(si, bb_)
link(isbox, 'ReturnValue', bb_, 'Condition')
ss = g.call('/Script/Engine.SceneComponent.SetRelativeScale3D')
link(bb_, 'then', ss, 'execute')
g.getv('Plane', ss, 'self')
mv = g.pure(KML + 'MakeVector', Z=1.0)
lx = g.pure(KML + 'Multiply_DoubleDouble', B=0.01)
g.getv('Length', lx, 'A')
wy = g.pure(KML + 'Multiply_DoubleDouble', B=0.01)
g.getv('Width', wy, 'A')
link(lx, 'ReturnValue', mv, 'X')
link(wy, 'ReturnValue', mv, 'Y')
link(mv, 'ReturnValue', ss, 'NewScale3D')
sl = g.call('/Script/Engine.SceneComponent.K2_SetRelativeLocation')
chain(ss, sl)
g.getv('Plane', sl, 'self')
ov = g.pure(KML + 'MakeVector', Y=0.0, Z=0.0)
hl = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
g.getv('Length', hl, 'A')
link(hl, 'ReturnValue', ov, 'X')
link(ov, 'ReturnValue', sl, 'NewLocation')
ft = g.call(bb.cls_path(tele) + '.FaceTo')
chain(sl, ft)
g.getv('Facing', ft, 'Dir')
life = g.call('/Script/Engine.Actor.SetLifeSpan')
chain(ft, life)
link(bb_, 'else', life, 'execute')
tot = g.pure(KML + 'Add_DoubleDouble')
g.getv('Duration', tot, 'A')
g.getv('Hold', tot, 'B')
link(tot, 'ReturnValue', life, 'InLifespan')
bb.check_pending()
B.compile_blueprint(tele)
need(not bb.errors(tele), 'tele errors ' + str(bb.errors(tele)))
need(A.save_loaded_asset(tele, False), 'save tele')
log('BP_BossTelegraph saved')
