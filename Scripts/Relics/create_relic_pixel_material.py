"""유물 픽셀 그림판 층 머티리얼 M_RelicPixelLayer를 만든다(재설계 v6 구현 1단계).
무조명·반투명·양면. 텍스처 매개변수 Tex(런타임에 층 액터가 최근접 필터 텍스처를 넣는다)의 RGB → 발광, A → 불투명도.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>. 이미 있으면 다시 만들지 않는다."""
import unreal as u

FOLDER = '/Game/Game/Objects/Items/Relics/Presentation/PixelCanvas'
NAME = 'M_RelicPixelLayer'
PATH = f'{FOLDER}/{NAME}'

if u.EditorAssetLibrary.does_asset_exist(PATH):
    u.log(f'[relic pixel] 이미 있음: {PATH}')
else:
    u.EditorAssetLibrary.make_directory(FOLDER)
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, FOLDER, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property('shading_model', u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('two_sided', True)
    MEL = u.MaterialEditingLibrary
    tex = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -400, 0)
    tex.set_editor_property('parameter_name', 'Tex')
    tex.set_editor_property('texture', u.load_asset('/Engine/EngineResources/WhiteSquareTexture'))
    tex.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    MEL.connect_material_property(tex, 'RGB', u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(tex, 'A', u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    u.EditorAssetLibrary.save_asset(PATH)
    u.log(f'[relic pixel] 만듦: {PATH}')
