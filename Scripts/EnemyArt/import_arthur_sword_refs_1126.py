"""Unreal Editor Python (editor closed), 2026-11-26 user '검의비랑 검 소환해서 날리는 스킬 검 이미지 바뀌었으니 그거로 교체'.
Source: ArtSource/Characters/Enemies/Final/Arthur/Weapons/SwordSkillReferences/Sword_Skill_Asset_Map.json (Excalibur magic sword
style, P1 blue-violet / P2 red, 3 designs each; single frames). Each PNG -> T_/SPR_/FB_ (one-frame flipbook, 32 px = 1 m, nearest,
masked unlit, pivot from the map) in Final/Arthur/FX/P1|P2.
 BP_ArthurSword SwordFlight / SwordFlightP2 (6 slots, picked at random) = Straight, Swept, Needle, Straight, Swept, Needle.
 BP_ArthurRainSword RainHover = RainFall = <design>_HoverFall, RainEmbedded = <design>_Embedded (same 6-slot order, P1 and P2).
 RainBreak / RainBreakP2 (break pieces) keep the old pictures: no new break art in the drop.
"""
import json
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
SRC = P / 'ArtSource/Characters/Enemies/Final/Arthur/Weapons/SwordSkillReferences'
M = json.loads((SRC / 'Sword_Skill_Asset_Map.json').read_text(encoding='utf-8'))
E = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
MAT = u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial')
FX = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
BPS = '/Game/Game/Objects/Characters/Enemies/Blueprints/Final/'
made = []


def asset(folder, name, cls, factory):
    path = f'{folder}/{name}'
    return u.load_asset(path) if E.does_asset_exist(path) else T.create_asset(name, folder, cls, factory)


def one(ph, st):
    png = SRC / st['png']
    base = png.stem[2:] if png.stem.startswith('T_') else png.stem
    folder = FX + 'P' + ph
    task = u.AssetImportTask()
    for k, v in (('filename', str(png)), ('destination_path', folder), ('destination_name', 'T_' + base), ('automated', True),
                 ('replace_existing', True), ('save', False)):
        task.set_editor_property(k, v)
    T.import_asset_tasks([task])
    tex = u.load_asset(f'{folder}/T_{base}')
    for k, v in (('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                 ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D), ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON),
                 ('srgb', True)):
        tex.set_editor_property(k, v)
    assert E.save_loaded_asset(tex, False)
    w, h = st['canvas_px']
    px, py = st['pivot_px']
    spr = asset(folder, 'SPR_' + base, u.PaperSprite, u.PaperSpriteFactory())
    for k, v in (('source_texture', tex), ('source_uv', u.Vector2D(0, 0)), ('source_dimension', u.Vector2D(w, h)),
                 ('pixels_per_unreal_unit', 0.32), ('sprite_collision_domain', u.SpriteCollisionMode.NONE), ('default_material', MAT),
                 ('pivot_mode', u.SpritePivotMode.CUSTOM), ('custom_pivot_point', u.Vector2D(px, py))):
        spr.set_editor_property(k, v)
    assert E.save_loaded_asset(spr, False)
    fb = asset(folder, 'FB_' + base, u.PaperFlipbook, u.PaperFlipbookFactory())
    k = u.PaperFlipbookKeyFrame()
    k.set_editor_property('sprite', spr)
    k.set_editor_property('frame_run', 1)
    fb.set_editor_property('key_frames', [k])
    fb.set_editor_property('frames_per_second', 10.0)
    fb.set_editor_property('default_material', MAT)
    assert E.save_loaded_asset(fb, False)
    made.append('FB_' + base)
    return fb


flight, hover, embed = {}, {}, {}
for ph in ('1', '2'):
    flight[ph] = [one(ph, d['states']['Flight']) for d in M['Summon']['phases'][ph]]
    hover[ph] = [one(ph, d['states']['HoverFall']) for d in M['Rain']['phases'][ph]]
    embed[ph] = [one(ph, d['states']['Embedded']) for d in M['Rain']['phases'][ph]]
B = u.BlueprintEditorLibrary


def six(lst):
    return [lst[i % len(lst)] for i in range(6)]


sw = u.load_asset(BPS + 'BP_ArthurSword')
c = u.get_default_object(B.generated_class(sw))
assert len(c.get_editor_property('SwordFlight')) == 6
c.set_editor_property('SwordFlight', six(flight['1']))
c.set_editor_property('SwordFlightP2', six(flight['2']))
B.compile_blueprint(sw)
assert E.save_loaded_asset(sw, False)
rs = u.load_asset(BPS + 'BP_ArthurRainSword')
c = u.get_default_object(B.generated_class(rs))
for var, src in (('RainHover', hover['1']), ('RainFall', hover['1']), ('RainEmbedded', embed['1']),
                 ('RainHoverP2', hover['2']), ('RainFallP2', hover['2']), ('RainEmbeddedP2', embed['2'])):
    assert len(c.get_editor_property(var)) == 6, var
    c.set_editor_property(var, six(src))
B.compile_blueprint(rs)
assert E.save_loaded_asset(rs, False)
u.log_warning('[SwordRefs] ' + ' '.join(made) + ' | BP_ArthurSword + BP_ArthurRainSword arrays set')
