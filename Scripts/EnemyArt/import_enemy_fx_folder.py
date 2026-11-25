"""Unreal Editor Python: import every effect clip under one ArtSource folder (2026-11-21, user '추가된 거도 있어' - new art drop).

Env FX_SRC  = folder under ArtSource/Characters/Enemies (e.g. 'Final/Arthur/Effects')
    FX_DEST = game folder (e.g. '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX')
Every sub-folder with a Current_Manifest.json is one clip set. Frame files <Prefix>[_R|_L]_NN.png (review / sheet / preview /
alpha images skipped) -> T_/SPR_ per frame + FB_<Prefix>[_R|_L]. Canvas, pivot (pivot / pivot_R / pivot_L) and frame_ms come
from the manifest; ms rounded to the 10 ms flipbook grid. 32 px = 1 m, nearest, masked unlit. Re-running updates the same assets.
"""
import json
import os
import re
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
SRC = P / 'ArtSource/Characters/Enemies' / os.environ['FX_SRC']
DEST = os.environ['FX_DEST'].rstrip('/')
E = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
MAT = u.load_asset(os.environ.get('FX_MAT') or '/Paper2D/MaskedUnlitSpriteMaterial')   # 11-25: FX_MAT for translucent ground zones
SKIP = re.compile(r'(Review|Sheet|Preview|Alpha|Comparison|Readback|Drawing)', re.I)
FRAME = re.compile(r'^(?P<prefix>.+?)(?:_(?P<d>[RL]))?_(?P<i>\d{2})\.png$')
made, problems = [], []


def asset(folder, name, cls, factory):
    path = f'{folder}/{name}'
    return u.load_asset(path) if E.does_asset_exist(path) else T.create_asset(name, folder, cls, factory)


def texture(folder, name, src):
    task = u.AssetImportTask()
    for k, v in (('filename', str(src)), ('destination_path', folder), ('destination_name', name), ('automated', True),
                 ('replace_existing', True), ('save', False)):
        task.set_editor_property(k, v)
    T.import_asset_tasks([task])
    t = u.load_asset(f'{folder}/{name}')
    for k, v in (('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                 ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D), ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON),
                 ('srgb', True)):
        t.set_editor_property(k, v)
    assert E.save_loaded_asset(t, False)
    return t


MANIFESTS = sorted(SRC.rglob('Current_Manifest.json')) + sorted(p for p in SRC.rglob('Asset_Manifest.json') if p.parent.name == 'WorldPlane')
# 2026-11-25 wolf leader WorldPlane folders use WorldPlane_Manifest.json and the same file prefix as the camera clip -> 'World' added
MANIFESTS += sorted(p for p in SRC.rglob('WorldPlane_Manifest.json') if p.parent.name == 'WorldPlane')
for mf in MANIFESTS:   # WorldPlane = flat ground versions (their own Asset_Manifest.json, file prefix already ends in 'World')
    folder = mf.parent
    try:
        m = json.loads(mf.read_text(encoding='utf-8'))
    except Exception as ex:
        problems.append(f'{folder}: manifest {ex}')
        continue
    groups = {}
    for f in folder.glob('*.png'):
        if SKIP.search(f.name):
            continue
        mm = FRAME.match(f.name)
        if mm:
            groups.setdefault((mm['prefix'], mm['d'] or ''), []).append((int(mm['i']), f))
    if not groups:
        problems.append(f'{folder.relative_to(SRC)}: no frame files')
        continue
    w, h = m.get('canvas', [32, 32])
    ms_all = m.get('frame_ms', 100)
    for (prefix, d), frames in sorted(groups.items()):
        if folder.name == 'WorldPlane' and not prefix.endswith('World'):
            prefix += 'World'
        frames.sort()
        n = len(frames)
        ms = ms_all if isinstance(ms_all, list) and len(ms_all) == n else ([ms_all] * n if not isinstance(ms_all, list) else [ms_all[0]] * n)
        pv = (m.get(f'pivot_{d}') or (m.get('pivot_by_direction') or {}).get(d)) if d else None   # 11-25 art: pivot_by_direction
        pv = pv or m.get('pivot') or [w / 2, h / 2]
        sprites = []
        for i, f in frames:
            tex = texture(DEST, f'T_{prefix}{"_" + d if d else ""}_{i:02}', f)
            spr = asset(DEST, f'SPR_{prefix}{"_" + d if d else ""}_{i:02}', u.PaperSprite, u.PaperSpriteFactory())
            for k, v in (('source_texture', tex), ('source_uv', u.Vector2D(0, 0)), ('source_dimension', u.Vector2D(w, h)),
                         ('pixels_per_unreal_unit', 0.32), ('sprite_collision_domain', u.SpriteCollisionMode.NONE), ('default_material', MAT),
                         ('pivot_mode', u.SpritePivotMode.CUSTOM), ('custom_pivot_point', u.Vector2D(*pv))):
                spr.set_editor_property(k, v)
            assert E.save_loaded_asset(spr, False)
            sprites.append(spr)
        fb = asset(DEST, f'FB_{prefix}{"_" + d if d else ""}', u.PaperFlipbook, u.PaperFlipbookFactory())
        keys = []
        for spr, t in zip(sprites, ms):
            k = u.PaperFlipbookKeyFrame()
            k.set_editor_property('sprite', spr)
            k.set_editor_property('frame_run', max(1, int(round(float(t) / 10.0))))
            keys.append(k)
        fb.set_editor_property('key_frames', keys)
        fb.set_editor_property('frames_per_second', 100.0)
        fb.set_editor_property('default_material', MAT)
        assert E.save_loaded_asset(fb, False)
        made.append(f'FB_{prefix}{"_" + d if d else ""}({n})')
u.log_warning(f'[FXFolder] {SRC.name} -> {DEST}: {len(made)} flipbooks: ' + ' '.join(made) + ' || problems ' + str(problems))
