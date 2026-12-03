"""Unreal Editor Python: import enemy projectile art as Texture -> Sprite (-> Flipbook for animated ones) (2026-11-18,
user '투사체·마법 이펙트 그림 연결'). Only the E / R (right-facing) frames: the projectile BP turns them to the flight direction.
32 px = 1 m (pixels_per_unreal_unit 0.32), nearest filter, centre pivot from the manifest.
Dest: /Game/Game/Art/Characters/Enemies/<Ch>/<Enemy>/Projectiles/{T_,SPR_,FB_}<Name>
"""
import json
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
ART = P / 'ArtSource/Characters/Enemies'
ROOT = '/Game/Game/Art/Characters/Enemies'
E = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
MAT = u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial')
# name, art dir (Ch/Enemy), source folder, file pattern ({i} frame), frames (None = single), manifest
ITEMS = [
    ('GoblinArrow', 'Ch1/GoblinArcher', 'Projectiles/GoblinArrow', 'GoblinArrow_Flight_E.png', None, 'Asset_Manifest.json'),  # 11-26 outline
    ('OrcArrow', 'Ch2/OrcArcher', 'Projectiles/OrcArrow', 'OrcArrow_Flight_E.png', None, 'OrcArrow_Manifest.json'),
    ('GolemBolt', 'Ch3/GolemArcher', 'Projectiles/GolemBolt', 'GolemBolt_Flight_E.png', None, 'GolemBolt_Manifest.json'),
    ('ShamanFireball', 'Ch2/OrcShaman', 'Effects/Fire/Projectile', 'OrcShaman_Fireball_R_{i:02}.png', 8, 'Current_Manifest.json'),
    ('ShamanWaterOrb', 'Ch2/OrcShaman', 'Effects/Water/Projectile', 'OrcShaman_WaterOrb_{i:02}.png', 8, 'Current_Manifest.json'),
    ('LordFireball', 'Ch2/OrcLord', 'Effects/Fire/Projectile', 'OrcLord_LordFireball_R_{i:02}.png', 8, 'Current_Manifest.json'),
    ('LordWaterOrb', 'Ch2/OrcLord', 'Effects/Water/Projectile', 'OrcLord_LordWaterOrb_{i:02}.png', 8, 'Current_Manifest.json'),
    ('LordEarth', 'Ch2/OrcLord', 'Effects/Earth/Projectile', 'OrcLord_LordEarth_R_{i:02}.png', 8, 'Current_Manifest.json'),
]
made = []
_fit = P / 'Saved/EnemyAnimRun/projectile_bbox.json'
FIT = json.loads(_fit.read_text(encoding='utf-8')) if _fit.exists() else {}


def get_or_create(folder, name, cls, factory):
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


import os as _os
_ONLY = {x for x in _os.environ.get('PROJ_ONLY', '').split(',') if x}   # 11-25: re-import only these names
ITEMS = [it for it in ITEMS if not _ONLY or it[0] in _ONLY]
for name, art_dir, sub, pattern, frames, mf in ITEMS:
    src_dir = ART / art_dir / sub
    m = json.loads((src_dir / mf).read_text(encoding='utf-8'))
    w, h = m['canvas']
    px, py = m.get('pivot', [w / 2, h / 2])
    if name in FIT:   # centre of the visible pixels = hit sphere centre (setup_enemy_projectile_visuals.py)
        px, py = FIT[name]['center']
    ms = m.get('frame_ms', 100)
    folder = f'{ROOT}/{art_dir}/Projectiles'
    sprites = []
    for i in range(frames or 1):
        fname = pattern.format(i=i)
        sfx = f'_{i:02}' if frames else ''
        tex = texture(folder, f'T_{name}{sfx}', src_dir / fname)
        spr = get_or_create(folder, f'SPR_{name}{sfx}', u.PaperSprite, u.PaperSpriteFactory())
        for k, v in (('source_texture', tex), ('source_uv', u.Vector2D(0, 0)), ('source_dimension', u.Vector2D(w, h)),
                     ('pixels_per_unreal_unit', 0.32), ('sprite_collision_domain', u.SpriteCollisionMode.NONE), ('default_material', MAT),
                     ('pivot_mode', u.SpritePivotMode.CUSTOM), ('custom_pivot_point', u.Vector2D(px, py))):
            spr.set_editor_property(k, v)
        assert E.save_loaded_asset(spr, False)
        sprites.append(spr)
    if frames:
        fb = get_or_create(folder, f'FB_{name}', u.PaperFlipbook, u.PaperFlipbookFactory())
        keys = []
        for i, spr in enumerate(sprites):
            k = u.PaperFlipbookKeyFrame()
            k.set_editor_property('sprite', spr)
            k.set_editor_property('frame_run', max(1, int((ms[i] if isinstance(ms, list) else ms) // 10)))
            keys.append(k)
        fb.set_editor_property('key_frames', keys)
        fb.set_editor_property('frames_per_second', 100.0)
        fb.set_editor_property('default_material', MAT)
        assert E.save_loaded_asset(fb, False)
    made.append(f'{name} {w}x{h} frames={frames or 1}')
u.log_warning('[ProjImport] ' + ' | '.join(made))
