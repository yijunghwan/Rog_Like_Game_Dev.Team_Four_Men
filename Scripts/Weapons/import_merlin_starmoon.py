"""Import the Merlin staff 'stars and moon' art (2026-11-27, plan v2 + VFX plan v1 + v3 changes).

Source: ArtSource/Items/Weapons/MerlinStaff/Production/20261127_StarMoon (manifest.json lists each sheet's frame layout,
fps, pivot and whether it is a light sprite). Same importer helpers and texture settings as import_merlin_staff.py:
nearest filter, no mips, 32 px per metre, translucent unlit sprite material (every Merlin effect uses it since v10).
Writes Saved/MerlinUnrealIntegration_20261126/StarMoon.json with sprite lists and flipbook paths per sheet."""

import json
import traceback

import unreal

import import_merlin_staff as base
from import_merlin_staff import ART, PROJECT, need, sprite, texture, flipbook

SOURCE = PROJECT / 'ArtSource/Items/Weapons/MerlinStaff/Production/20261127_StarMoon'
FOLDER = ART + '/Effects/StarMoon'
REPORT = PROJECT / 'Saved/MerlinUnrealIntegration_20261126/StarMoon.json'


def main():
    manifest = json.loads((SOURCE / 'manifest.json').read_text(encoding='utf-8'))
    material = unreal.EditorAssetLibrary.load_asset(base.MATERIAL_PATH)
    need(material, base.MATERIAL_PATH)
    out = {}
    for name, spec in manifest.items():
        path = SOURCE / spec['file']
        width, height = base.png_size(path)
        if spec.get('icon'):
            out[name] = dict(texture=texture(path, ART + '/HUD', 'T_' + name + '_32').get_path_name())
            continue
        fw, fh, n, cols = spec['fw'], spec['fh'], spec['frames'], spec['cols']
        need(width == fw * cols and height % fh == 0 and (height // fh) * cols >= n, f'{name} layout {width}x{height}')
        tex = texture(path, FOLDER + '/Textures', 'T_' + name)
        frames = [sprite(FOLDER + '/Sprites/' + name, f'{name}_{i:02d}', tex, (fw, fh), (i % cols * fw, i // cols * fh),
                         tuple(spec['pivot']), material) for i in range(n)]
        entry = dict(sprites=[f.get_path_name() for f in frames], fps=spec['fps'], light=spec['light'], size=[fw, fh])
        if n > 1 and spec['fps'] > 1:
            entry['flipbook'] = flipbook(FOLDER + '/Flipbooks', name, frames, spec['fps']).get_path_name()
        out[name] = entry
    return dict(success=True, art=out, assets=base.ASSETS)


if __name__ == '__main__':
    try:
        result = main()
    except Exception:
        result = dict(success=False, assets=base.ASSETS, error=traceback.format_exc())
        unreal.log_error(result['error'])
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
