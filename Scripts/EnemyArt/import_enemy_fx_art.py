"""Unreal Editor Python: import the remaining enemy FX art (2026-11-18, user '다른 이미지도 다 적용하고 전용 전조가 있으면 ...').
Per frame: Texture -> Sprite (32 px = 1 m, nearest, pivot from the manifest) -> one Flipbook per clip (100 fps, frame_run = ms/10).
  * Orc shaman / orc lord magic FX from Effects/FX_Catalog.json (projectiles were imported by import_enemy_projectiles.py).
    Ground clips that have a WorldPlane version (flat, real radius) use that version instead of the camera preview.
    Directional clips: only R (the FX actor turns it to the attack direction).
    Charge clips are split: FB_<Id>Start (00..ready-1, once) + FB_<Id>Ready (ready loop, repeated until release).
  * Orc lord totems Red/Blue/Purple x Inactive/Active/Destroyed, golem archer crossbow flash, green/purple slime DeathFall (x1.5 like the others).
Dest: /Game/Game/Art/Characters/Enemies/<Ch>/<Enemy>/FX (totems: .../OrcLord/Totems, deaths: .../<Enemy>/Death)
"""
import json
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
ART = P / 'ArtSource/Characters/Enemies'
ROOT = '/Game/Game/Art/Characters/Enemies'
E = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
import os as _os
MAT = u.load_asset(_os.environ.get('FX_MAT') or '/Paper2D/MaskedUnlitSpriteMaterial')   # 11-25: FX_MAT override
SKIP = {'Fireball', 'WaterOrb', 'LordEarth', 'LordFireball', 'LordWaterOrb'}
# 2026-11-21: FX_ONLY=id,id,... re-imports only those catalog clips (and skips totems / crossbow / slime deaths), so new
# not-yet-connected catalog entries are not dragged into the game when an existing clip is refreshed
import os  # noqa: E402
ONLY = {x for x in os.environ.get('FX_ONLY', '').split(',') if x}
made = []


def J(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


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


def clip(folder, name, files, canvas, pivot, ms, splits=None, speed=1.0):
    """files: list of PNG paths. splits: {suffix: (first, last_exclusive)} -> several flipbooks from one frame set."""
    w, h = canvas
    sprites = []
    for i, f in enumerate(files):
        assert f.exists(), f
        tex = texture(folder, f'T_{name}_{i:02}', f)
        spr = get_or_create(folder, f'SPR_{name}_{i:02}', u.PaperSprite, u.PaperSpriteFactory())
        for k, v in (('source_texture', tex), ('source_uv', u.Vector2D(0, 0)), ('source_dimension', u.Vector2D(w, h)),
                     ('pixels_per_unreal_unit', 0.32), ('sprite_collision_domain', u.SpriteCollisionMode.NONE), ('default_material', MAT),
                     ('pivot_mode', u.SpritePivotMode.CUSTOM), ('custom_pivot_point', u.Vector2D(*pivot))):
            spr.set_editor_property(k, v)
        assert E.save_loaded_asset(spr, False)
        sprites.append(spr)
    ms = ms if isinstance(ms, list) else [ms] * len(files)
    for sfx, (a, b) in (splits or {'': (0, len(files))}).items():
        fb = get_or_create(folder, f'FB_{name}{sfx}', u.PaperFlipbook, u.PaperFlipbookFactory())
        keys = []
        for i in range(a, b):
            k = u.PaperFlipbookKeyFrame()
            k.set_editor_property('sprite', sprites[i])
            k.set_editor_property('frame_run', max(1, round(ms[i] / speed / 10)))
            keys.append(k)
        fb.set_editor_property('key_frames', keys)
        fb.set_editor_property('frames_per_second', 100.0)
        fb.set_editor_property('default_material', MAT)
        assert E.save_loaded_asset(fb, False)
        made.append(f'FB_{name}{sfx}({b - a})')


# ---------------------------------------------------------------- shaman / lord magic
for owner, ch in (('OrcShaman', 'Ch2'), ('OrcLord', 'Ch2')):
    base = ART / ch / owner / 'Effects'
    folder = f'{ROOT}/{ch}/{owner}/FX'
    for a in J(base / 'FX_Catalog.json')['assets']:
        if a['id'] in SKIP or (ONLY and a['id'] not in ONLY):
            continue
        d = base / a['folder']
        dirs = a.get('directions')
        tag = '_R' if isinstance(dirs, list) else ''
        n = a['frames']
        canvas, pivot, ms = a['canvas'], a['pivot'], a['frame_ms']
        if isinstance(dirs, list) and a.get('pivot_by_direction'):
            pivot = a['pivot_by_direction']['R']
        files = [d / f"{a['file_prefix']}{tag}_{i:02}.png" for i in range(n)]
        name = a['id']
        wp = d / 'WorldPlane' / 'Asset_Manifest.json'
        if wp.exists():   # flat ground version with the real radius
            m = J(wp)
            canvas = m['canvas']
            pivot = m.get('pivot') or m.get('pivot_R')
            if owner == 'OrcShaman':   # OrcShaman_LightningWorldPlane_R_00
                files = [d / 'WorldPlane' / f'OrcShaman_LightningWorldPlane_R_{i:02}.png' for i in range(n)]
            else:                      # OrcLord_LordCurseLoopWorld_00
                files = [d / 'WorldPlane' / f"{a['file_prefix']}World_{i:02}.png" for i in range(m.get('frames', n))]
                ms = m.get('frame_ms', ms)
            name += 'World'
        splits = None
        if a.get('ready_loop'):
            r = a['ready_loop']
            splits = {'Start': (0, r['start']), 'Ready': (r['start'], r['end'] + 1)}
        clip(folder, name, files, canvas, pivot, ms, splits)

if ONLY:
    u.log_warning(f'[FXImport] FX_ONLY {len(made)} flipbooks: ' + ' '.join(made))
    raise SystemExit(0)
# ---------------------------------------------------------------- totems
tb = ART / 'Ch2/OrcLord/Totems'
for color in ('Red', 'Blue', 'Purple'):
    for state in ('Inactive', 'Active', 'Destroyed'):
        d = tb / color / state
        m = J(d / 'Current_Manifest.json')
        ms = m['frame_ms']
        files = [d / f'OrcLord_Totem{color}{state}_{i:02}.png' for i in range(len(ms))]
        clip(f'{ROOT}/Ch2/OrcLord/Totems', f'Totem{color}{state}', files, m['canvas'], m['pivot'], ms)

# ---------------------------------------------------------------- golem crossbow flash (E only, 8x8 centre)
d = ART / 'Ch3/GolemArcher/Effects/CrossbowFlash'
m = J(d / 'CrossbowFlash_Manifest.json')
clip(f'{ROOT}/Ch3/GolemArcher/FX', 'CrossbowFlash', [d / f'CrossbowFlash_E_{i:02}.png' for i in range(m['frames'])], m['canvas'],
     m.get('pivot', [m['canvas'][0] / 2, m['canvas'][1] / 2]), m['frame_ms'])

# ---------------------------------------------------------------- slime deaths (DeathFall, 1.5x like the other deaths)
for enemy, ch in (('GreenSlime', 'Ch2'), ('PurpleSlime', 'Ch3')):
    d = ART / ch / enemy / 'DeathFall'
    m = J(d / 'Current_Manifest.json')
    ms = m['frame_ms']
    clip(f'{ROOT}/{ch}/{enemy}/Death', f'{enemy}_Death', [d / f'{enemy}_DeathFall_{i:02}.png' for i in range(len(ms))],
         m['canvas'], m['pivot'], ms, speed=1.5)
u.log_warning(f'[FXImport] {len(made)} flipbooks: ' + ' '.join(made))
