"""Unreal Editor Python (editor closed): enemies flash white for a moment when hit (2026-11-17, user '피격당했을 때 현재 이미지가
아주 잠깐 흰색으로 바뀌었다 돌아가게, 던전 코어는 무적이니 빼고').

New material Enemies/Data/M_EnemySpriteFlash = the Paper2D masked unlit sprite look (SpriteTexture x vertex colour, opacity
mask = alpha) with Emissive = Lerp(that, white, Flash). Flash 0 looks exactly like before.
BP_EnemyBase (enemy common BP, backup): vars bHitFlash (true), HitFlashTime (0.08), HitFlashMaterial (= the material),
FlashMID (runtime). New function HitFlash(): Branch(bHitFlash) -> if FlashMID not valid: Sprite.CreateDynamicMaterialInstance(0,
HitFlashMaterial) -> FlashMID.SetScalarParameterValue(Flash, 1) -> timer HitFlashTime -> Evt_HitFlashEnd (Flash 0).
Event On Damage Applied: HitFlash first, then the existing chain (unchanged).
BP_Boss_DungeonCore CDO bHitFlash = false.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[HitFlash]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
bk = P / ('Saved/HitFlashBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Base/BP_EnemyBase', 'Ch3/BP_Boss_DungeonCore'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
MAT_DIR, MAT_NAME = '/Game/Game/Objects/Characters/Enemies/Data', 'M_EnemySpriteFlash'

# ================================================================ material
if A.does_asset_exist(f'{MAT_DIR}/{MAT_NAME}'):
    mat = u.load_asset(f'{MAT_DIR}/{MAT_NAME}')
else:
    src = u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial').get_base_material()   # MIC -> its base material has the settings
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(MAT_NAME, MAT_DIR, u.Material, u.MaterialFactoryNew())
    need(mat, 'create material')
    for k in ('blend_mode', 'shading_model', 'two_sided', 'opacity_mask_clip_value'):
        try:
            mat.set_editor_property(k, src.get_editor_property(k))
        except Exception:
            pass
    tex = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -800, 0)
    tex.set_editor_property('parameter_name', 'SpriteTexture')
    try:
        tex.set_editor_property('texture', u.load_asset('/Paper2D/DummySpriteTexture'))
    except Exception:
        pass
    vc = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor, -800, 300)
    mul = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -500, 0)
    MEL.connect_material_expressions(tex, 'RGB', mul, 'A')
    MEL.connect_material_expressions(vc, '', mul, 'B')
    white = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -500, 150)
    white.set_editor_property('constant', u.LinearColor(1, 1, 1, 1))
    flash = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -500, 300)
    flash.set_editor_property('parameter_name', 'Flash')
    flash.set_editor_property('default_value', 0.0)
    lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -250, 0)
    MEL.connect_material_expressions(mul, '', lerp, 'A')
    MEL.connect_material_expressions(white, '', lerp, 'B')
    MEL.connect_material_expressions(flash, '', lerp, 'Alpha')
    MEL.connect_material_property(lerp, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
    am = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -500, 450)
    MEL.connect_material_expressions(tex, 'A', am, 'A')
    MEL.connect_material_expressions(vc, 'A', am, 'B')
    MEL.connect_material_property(am, '', u.MaterialProperty.MP_OPACITY_MASK)
    MEL.recompile_material(mat)
    need(A.save_loaded_asset(mat, False), 'save material')

# ================================================================ BP_EnemyBase
base = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base)
need(not G.get_graph_editor_by_name(base, 'HitFlash'), 'already built')
ev = G.get_graph_editor(B.find_event_graph(base))
mid_t = B.get_object_reference_type(u.MaterialInstanceDynamic)
mat_t = B.get_object_reference_type(u.MaterialInterface)
for n, t, d, e_ in (('bHitFlash', bb.T('bool'), 'true', True), ('HitFlashTime', bb.T('real'), 0.08, True),
                    ('HitFlashMaterial', mat_t, '', True), ('FlashMID', mid_t, '', False)):
    bb.add_var(base, ev, n, t, d, 'HitFlash', editable=e_)
ev.add_custom_event_node('Evt_HitFlashEnd')
bb.new_function(base, 'HitFlash', (), ())
B.compile_blueprint(base)
ed = bb.graph(base, 'HitFlash')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
b0 = g.branch()
chain(e, b0)
g.getv('bHitFlash', b0, 'Condition')
iv = g.macro('IsValid')
link(b0, 'then', iv, 'exec')
g.getv('FlashMID', iv, 'InputObject')
cr = g.call('/Script/Engine.PrimitiveComponent.CreateDynamicMaterialInstance', ElementIndex=0)
link(iv, 'Is Not Valid', cr, 'execute')
g.getv('Sprite', cr, 'self')
g.getv('HitFlashMaterial', cr, 'SourceMaterial')
sm = g.set('FlashMID')
chain(cr, sm)
link(cr, 'ReturnValue', sm, 'FlashMID')
sp = g.call('/Script/Engine.MaterialInstanceDynamic.SetScalarParameterValue', ParameterName='Flash', Value=1.0)
link(sm, 'then', sp, 'execute')
link(iv, 'Is Valid', sp, 'execute')
g.getv('FlashMID', sp, 'self')
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(sp, tm)
cd = g.node(g.find_action('createevent'), False)
B.set_create_delegate_function(cd, 'Evt_HitFlashEnd')
link(cd, 'OutputDelegate', tm, 'Delegate')
g.getv('HitFlashTime', tm, 'Time')
ev = G.get_graph_editor(B.find_event_graph(base))
ee = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_HitFlashEnd'][0]
g = GB(ev, 0, -4000)
ee.set_node_pos(u.IntPoint(g.x, g.y))
iv2 = g.macro('IsValid')
chain(ee, iv2, 'then', 'exec')
g.getv('FlashMID', iv2, 'InputObject')
sp0 = g.call('/Script/Engine.MaterialInstanceDynamic.SetScalarParameterValue', ParameterName='Flash', Value=0.0)
link(iv2, 'Is Valid', sp0, 'execute')
g.getv('FlashMID', sp0, 'self')
# On Damage Applied -> HitFlash first
dmg = [x for x in ev.list_all_nodes() if 'OnDamageApplied' in bb.title(x).replace(' ', '') and x.get_class().get_name() in ('K2Node_Event', 'K2Node_ComponentBoundEvent')]
need(len(dmg) == 1, 'Event On Damage Applied: ' + str([bb.title(x) for x in ev.list_all_nodes() if 'Damage' in bb.title(x)][:6]))
dmg = dmg[0]
nxt = list(bb.pin(dmg, 'then', True).list_connected_pins())
p = dmg.get_node_pos()
g = GB(ev, p.x + 40, p.y - 260)
hf = g.call(BASE + '.HitFlash')
bb.pin(dmg, 'then', True).break_pin_links()
link(dmg, 'then', hf, 'execute')
for q in nxt:
    link(hf, 'then', q.get_owning_node(), str(q.get_pin_name()))
bb.check_pending()
B.compile_blueprint(base)
need(not bb.errors(base), 'base errors ' + str(bb.errors(base)))
u.get_default_object(B.generated_class(base)).set_editor_property('HitFlashMaterial', mat)
B.compile_blueprint(base)
need(A.save_loaded_asset(base, False), 'save base')
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
B.compile_blueprint(core)
u.get_default_object(B.generated_class(core)).set_editor_property('bHitFlash', False)
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors')
need(A.save_loaded_asset(core, False), 'save core')
u.log_warning(f'[HitFlash] done material={mat.get_path_name()} next={len(nxt)} backup {bk}')
