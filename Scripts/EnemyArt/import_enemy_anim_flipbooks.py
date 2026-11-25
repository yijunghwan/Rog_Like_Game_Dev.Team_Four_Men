"""Unreal Editor Python: import enemy R/L animation sheets as Texture -> Sprites -> Flipbooks.

Run first:  python Scripts/EnemyArt/build_enemy_anim_sheets.py   (makes Saved/EnemyAnimImport)
Then in the editor Output Log (Python):  py "<project>/Scripts/EnemyArt/import_enemy_anim_flipbooks.py"

Writes only /Game/Game/Art/Characters/Enemies/Ch1/<Enemy>/{Textures,Sprites,Flipbooks}
(same Art tree as the player and relic graphics; enemy Blueprints stay under Objects).
Re-running updates the same assets. 32px/m (pixels_per_unreal_unit 0.32), nearest filter,
pivot from the manifest (feet), flipbook at 100 fps so each frame_run = frame_ms / 10.
"""
from pathlib import Path
import json
import os
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
SRC = P / 'Saved/EnemyAnimImport'
ROOT = '/Game/Game/Art/Characters/Enemies'   # + /<chapter>/<enemy> (chapter from the json, default Ch1)
E = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
MAT = u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial')
FPS = 100
ONLY = {a for a in os.environ.get('ENEMY_ANIM_ONLY', '').split(',') if a}   # e.g. Death -> import only those actions
made = []


def save(asset):
    assert asset.get_path_name().startswith(ROOT + '/'), asset.get_path_name()
    assert E.save_loaded_asset(asset, False), 'save failed: ' + asset.get_name()
    made.append(asset.get_path_name())


def asset(folder, name, cls, factory):
    path = folder + '/' + name
    result = u.load_asset(path) if E.does_asset_exist(path) else T.create_asset(name, folder, cls, factory)
    assert isinstance(result, cls), path
    return result


def texture(folder, name, source):
    task = u.AssetImportTask()
    for key, value in [('filename', str(source)), ('destination_path', folder), ('destination_name', name),
                       ('automated', True), ('replace_existing', True), ('save', False)]:
        task.set_editor_property(key, value)
    T.import_asset_tasks([task])
    result = u.load_asset(folder + '/' + name)
    for key, value in [('filter', u.TextureFilter.TF_NEAREST),
                       ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                       ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D),
                       ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON),
                       ('srgb', True)]:
        result.set_editor_property(key, value)
    save(result)
    return result


def sprite(folder, name, tex, uv, size, pivot):
    result = asset(folder, name, u.PaperSprite, u.PaperSpriteFactory())
    for key, value in [('source_texture', tex), ('source_uv', u.Vector2D(*uv)),
                       ('source_dimension', u.Vector2D(*size)), ('pixels_per_unreal_unit', .32),
                       ('sprite_collision_domain', u.SpriteCollisionMode.NONE),
                       ('default_material', MAT),
                       ('pivot_mode', u.SpritePivotMode.CUSTOM),
                       ('custom_pivot_point', u.Vector2D(uv[0] + pivot[0], uv[1] + pivot[1]))]:
        result.set_editor_property(key, value)
    save(result)
    return result


data = json.loads((SRC / 'EnemyAnimImport.json').read_text(encoding='utf-8'))
for enemy, actions in data.items():
    base = f"{ROOT}/{next(iter(actions.values())).get('chapter', 'Ch1')}/{enemy}"
    for action, info in actions.items():
        if ONLY and not ({action, enemy, f'{enemy}:{action}'} & ONLY):   # Action, Enemy or Enemy:Action
            continue
        fx = info.get('kind') == 'fx'   # attack FX: <Enemy>/FX/{T,SPR,FB}_<FxName>, per-frame pivots
        name = action if fx else f'{enemy}_{action}'
        sub = base + '/FX' if fx else base
        tex = texture(sub + ('' if fx else '/Textures'), f'T_{name}', SRC / enemy / info['sheet'])
        w, h = info['cell']
        for row, d in enumerate(info.get('rows', ['R', 'L'])):
            sfx = '_' + d if d else ''   # single-direction action: FB_<Enemy>_Death, SPR_<Enemy>_Death_00
            keys = []
            for i, ms in enumerate(info['frame_ms']):
                pivot = info['pivots'][row][i] if fx else info['pivot']
                spr = sprite(sub + ('' if fx else '/Sprites'), f'SPR_{name}{sfx}_{i:02}', tex,
                             (i * w, row * h), (w, h), pivot)
                key = u.PaperFlipbookKeyFrame()
                key.set_editor_property('sprite', spr)
                key.set_editor_property('frame_run', max(1, int(round(ms / 10.0))))   # 88 ms -> 9 (2026-11-21)
                keys.append(key)
            fb = asset(sub + ('' if fx else '/Flipbooks'), f'FB_{name}{sfx}', u.PaperFlipbook, u.PaperFlipbookFactory())
            fb.set_editor_property('key_frames', keys)
            fb.set_editor_property('frames_per_second', FPS * info.get('speed', 1.0))   # Death 1.5x = 150 fps
            fb.set_editor_property('default_material', MAT)
            save(fb)
        u.log(f'[EnemyAnim] {enemy} {action}: {len(info["frame_ms"])} frames x {info.get("rows", ["R", "L"])} speed {info.get("speed", 1.0)}')

u.log(f'[EnemyAnim] done, {len(made)} assets saved')
