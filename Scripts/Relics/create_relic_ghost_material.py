"""유물 잔상 머티리얼 M_RelicGhostTint를 만든다(재설계 v6 구현 10단계, 시연 vfx_v11 shade).
무조명·반투명·양면. 플립북 SpriteTexture의 원래 색을 TintColor 쪽으로 TintAmount만큼 섞고(시연 shade의 tintA), 불투명도 = 알파 × TintAlpha.
연출 실행기가 플레이어 몸 그림 그 순간 프레임을 그 자리에 복사해 잔상으로 쓴다(루네드의 반지 등).
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>. 이미 있으면 다시 만들지 않는다."""
import unreal as u

FOLDER = '/Game/Game/Objects/Items/Relics/Presentation/PixelCanvas'
NAME = 'M_RelicGhostTint'
PATH = f'{FOLDER}/{NAME}'

if u.EditorAssetLibrary.does_asset_exist(PATH):
    u.log(f'[relic ghost] 이미 있음: {PATH}')
else:
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, FOLDER, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property('shading_model', u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('two_sided', True)
    MEL = u.MaterialEditingLibrary
    tex = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -900, 0)
    tex.set_editor_property('parameter_name', 'SpriteTexture')
    tex.set_editor_property('texture', u.load_asset('/Engine/EngineResources/WhiteSquareTexture'))
    tex.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    col = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -700, -200)
    col.set_editor_property('parameter_name', 'TintColor')
    col.set_editor_property('default_value', u.LinearColor(.16, .35, .8, 1))
    amt = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -700, -60)
    amt.set_editor_property('parameter_name', 'TintAmount')
    amt.set_editor_property('default_value', .6)
    lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -400, -100)
    MEL.connect_material_expressions(tex, 'RGB', lerp, 'A')
    MEL.connect_material_expressions(col, 'RGB', lerp, 'B')
    MEL.connect_material_expressions(amt, '', lerp, 'Alpha')
    alpha = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -900, 220)
    alpha.set_editor_property('parameter_name', 'TintAlpha')
    alpha.set_editor_property('default_value', .8)
    mask_x = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -900, 360)
    mask_x.set_editor_property('parameter_name', 'MaskX')
    mask_x.set_editor_property('default_value', 1.0e7)
    wp = MEL.create_material_expression(mat, u.MaterialExpressionWorldPosition, -900, 480)
    wx = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, -700, 480)
    for c, on in (('r', True), ('g', False), ('b', False), ('a', False)):
        wx.set_editor_property(c, on)
    MEL.connect_material_expressions(wp, '', wx, '')
    sub = MEL.create_material_expression(mat, u.MaterialExpressionSubtract, -550, 400)
    MEL.connect_material_expressions(mask_x, '', sub, 'A')
    MEL.connect_material_expressions(wx, '', sub, 'B')
    big = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -420, 400)
    big.set_editor_property('const_b', 1000.0)
    MEL.connect_material_expressions(sub, '', big, 'A')
    sat = MEL.create_material_expression(mat, u.MaterialExpressionSaturate, -300, 400)
    MEL.connect_material_expressions(big, '', sat, '')
    m1 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -420, 120)
    MEL.connect_material_expressions(tex, 'A', m1, 'A')
    MEL.connect_material_expressions(alpha, '', m1, 'B')
    m2 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -200, 200)
    MEL.connect_material_expressions(m1, '', m2, 'A')
    MEL.connect_material_expressions(sat, '', m2, 'B')
    MEL.connect_material_property(lerp, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(m2, '', u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    u.EditorAssetLibrary.save_asset(PATH)
    u.log(f'[relic ghost] 만듦: {PATH}')
