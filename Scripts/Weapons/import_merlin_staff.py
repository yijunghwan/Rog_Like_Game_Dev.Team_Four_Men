"""Import the approved Merlin pixel atlases and create weapon body profiles in Unreal."""

import hashlib
import json
from pathlib import Path
import struct
import sys
import traceback

import unreal


PROJECT = Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0, str(PROJECT / 'Scripts/Player'))
from blueprint_tools import A, B, need, save

SOURCE = PROJECT / 'ArtSource/Items/Weapons/MerlinStaff/Production/20261126'
FIXED = SOURCE / 'StaffAndPlayerActions/FixedScale'
ART = '/Game/Game/Art/Items/Weapons/MerlinStaff'
ITEMS = '/Game/Game/Objects/Items/Weapons'
PROFILE = '/Game/Game/Objects/Characters/Player/Animation/BP_BodyAnimationProfile'
REPORT = PROJECT / 'Saved/MerlinUnrealIntegration_20261126/Import.json'
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
MATERIAL_PATH = '/Paper2D/TranslucentUnlitSpriteMaterial'
TAG = 'MerlinStaffImport'
STAGES = ('Oak', 'CrystalCave', 'Merlin')
DIRECTIONS = ('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')
ASSETS = {}


def asset(folder, name, cls, factory):
    path = f'{folder}/{name}'
    if A.does_asset_exist(path):
        result = A.load_asset(path)
        need(isinstance(result, cls) and A.get_metadata_tag(result, TAG) == '1',
             'Unexpected existing asset ' + path)
        return result, False
    result = TOOLS.create_asset(name, folder, cls, factory)
    need(result, 'Create ' + path)
    return result, True


def finish(result, created):
    if created:
        A.set_metadata_tag(result, TAG, '1')
        save(result)
    kind = result.get_class().get_name()
    ASSETS[kind] = ASSETS.get(kind, 0) + 1
    return result


def prop(target, **properties):
    for name, value in properties.items():
        target.set_editor_property(name, value)


def png_size(path):
    with path.open('rb') as stream:
        header = stream.read(24)
    need(header.startswith(b'\x89PNG\r\n\x1a\n'), str(path))
    return struct.unpack('>II', header[16:24])


def texture(path, folder, name):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    destination = f'{folder}/{name}'
    created = not A.does_asset_exist(destination)
    if created:
        task = unreal.AssetImportTask()
        prop(task, filename=str(path), destination_path=folder,
             destination_name=name, automated=True, replace_existing=False, save=False)
        TOOLS.import_asset_tasks([task])
        result = A.load_asset(destination)
        need(isinstance(result, unreal.Texture2D), 'Import ' + destination)
        prop(result, filter=unreal.TextureFilter.TF_NEAREST,
             mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
             compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON,
             lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D, never_stream=True, srgb=True)
        A.set_metadata_tag(result, 'SourceAtlasSHA256', digest)
    else:
        result = A.load_asset(destination)
        need(isinstance(result, unreal.Texture2D) and A.get_metadata_tag(result, TAG) == '1'
             and A.get_metadata_tag(result, 'SourceAtlasSHA256') == digest,
             'Unexpected existing texture or changed source ' + destination)
    return finish(result, created)


def sprite(folder, name, tex, cell, uv, pivot, material):
    result, created = asset(folder, 'S_' + name, unreal.PaperSprite, unreal.PaperSpriteFactory())
    expected_pivot = unreal.Vector2D(uv[0] + pivot[0], uv[1] + pivot[1])
    if created:
        prop(result, source_texture=tex, source_uv=unreal.Vector2D(*uv),
             source_dimension=unreal.Vector2D(*cell), pixels_per_unreal_unit=.32,
             sprite_collision_domain=unreal.SpriteCollisionMode.NONE, default_material=material,
             pivot_mode=unreal.SpritePivotMode.CUSTOM, bSnapPivotToPixelGrid=False,
             custom_pivot_point=expected_pivot)
    else:
        current_pivot = result.get_editor_property('custom_pivot_point')
        if abs(current_pivot.x - expected_pivot.x) > .001 or abs(current_pivot.y - expected_pivot.y) > .001:
            prop(result, custom_pivot_point=expected_pivot)
            save(result)
    return finish(result, created)


def flipbook(folder, name, frames, fps):
    result, created = asset(folder, 'FB_' + name, unreal.PaperFlipbook, unreal.PaperFlipbookFactory())
    if created:
        keys = []
        for frame in frames:
            key = unreal.PaperFlipbookKeyFrame()
            prop(key, sprite=frame, frame_run=1)
            keys.append(key)
        prop(result, key_frames=keys, frames_per_second=float(fps))
    return finish(result, created)


def body_atlas(folder, motion, path, count, fps, material):
    cell = 96
    need(png_size(path) == (cell * count, cell * len(DIRECTIONS)), str(path))
    tex = texture(path, folder + '/Textures', 'T_' + motion)
    clips = []
    for row, direction in enumerate(DIRECTIONS):
        name = f'{motion}_{direction}'
        frames = [sprite(folder + '/Sprites/' + motion, f'{name}_{frame:02d}', tex,
                         (cell, cell), (frame * cell, row * cell), (48, 48), material)
                  for frame in range(count)]
        clips.append(flipbook(folder + '/Flipbooks', name, frames, fps))
    return clips


def create_profile(stage, clips):
    folder = f'{ITEMS}/{stage}Staff/DA'
    profile_class = B.generated_class(A.load_asset(PROFILE))
    need(profile_class, 'Existing player animation profile class')
    factory = unreal.DataAssetFactory()
    prop(factory, data_asset_class=profile_class)
    profile, created = asset(folder, f'DA_{stage}StaffBodyAnimation', unreal.DataAsset, factory)
    if created:
        profile.set_editor_property('ProfileId', stage + 'Staff')
        for motion, frames in clips.items():
            profile.set_editor_property('Frames_' + motion, frames)
    return finish(profile, created).get_path_name()


def stage_art(stage, equipment, manifests, material):
    folder = f'{ART}/{stage}'
    staff = FIXED / 'Weapons' / equipment['Sprite']
    staff_tex = texture(staff, folder + '/Textures', 'T_Staff')
    staff_sprite = sprite(folder + '/Sprites', 'Staff', staff_tex, png_size(staff),
                          (0, 0), equipment['Grip'], material)
    icon = texture(FIXED / 'Weapons' / f'{stage}_Icon.png', folder + '/Textures', 'T_Icon')
    inventory = texture(FIXED / 'Weapons' / f'{stage}_Inventory.png', folder + '/Textures', 'T_Inventory')

    bolts = {}
    bolt_source = SOURCE / 'BasicMagicBolts/Sprites'
    tips = {}
    for attack in ('A', 'AA', 'AAA'):
        path = bolt_source / f'{stage}_{attack}_8dir_40.png'
        name = 'Bolt_' + attack
        width, height = png_size(path)
        need((width, height) in [(320, 40), (40, 320)], str(path))
        tex = texture(path, folder + '/Textures', 'T_' + name)
        bolts[attack] = [
            sprite(folder + '/Sprites/Bolts', f'{name}_{direction}', tex, (40, 40),
                   (index * 40, 0) if width == 320 else (0, index * 40), (20, 20), material)
            for index, direction in enumerate(DIRECTIONS)]
        clip = manifests[attack]
        tips[attack] = [clip['Directions'][direction][clip['ReleaseFrame']]['Tip'][stage] for direction in DIRECTIONS]

    clips = {}
    for source_motion, motion in (('A', 'Slash'), ('AA', 'ReverseSlash'),
                                  ('AAA', 'Thrust'), ('SkillCast', 'Cast')):
        spec = manifests[source_motion]
        path = FIXED / f'Equipped/{stage}/{source_motion}_8dir.png'
        clips[motion] = body_atlas(folder, motion, path, spec['FramesPerDirection'], spec['Fps'], material)
    if stage == 'Merlin':
        comet_cast = SOURCE / 'PendragonComet_Cast8Dir/Sprites'
        for motion, filename, count in (('Charge', 'Caster_Lift_8dir_8f_96.png', 8),
                                         ('Plant', 'Caster_Slam_8dir_5f_96.png', 5)):
            clips[motion] = body_atlas(folder, motion, comet_cast / filename, count, 20, material)

    return dict(body_profile=create_profile(stage, clips), staff=staff_sprite.get_path_name(), tips=tips,
                icon=icon.get_path_name(), inventory=inventory.get_path_name(),
                bolts={attack: [frame.get_path_name() for frame in frames] for attack, frames in bolts.items()})


def effect_atlas(folder, name, path, cell, count, fps, pivot, material, offset=0):
    width, height = png_size(path)
    columns = width // cell[0]
    rows = height // cell[1]
    need(width % cell[0] == 0 and height % cell[1] == 0 and columns * rows >= offset + count, str(path))
    tex = texture(path, folder + '/Textures', 'T_' + path.stem)
    frames = [sprite(folder + '/Sprites/' + name, f'{name}_{index:02d}', tex, cell,
                     (index % columns * cell[0], index // columns * cell[1]), pivot, material)
              for index in range(offset, offset + count)]
    if count == 1:
        return frames[0].get_path_name()
    return flipbook(folder + '/Flipbooks', name, frames, fps).get_path_name()


def import_effects(material):
    specs = {
        'ArcaneBeam': ('ArcaneBeam_Charge_ExcaliburSwing/FullCast/ArcaneBeam_24f.png', (360, 128), 24, 30, (64, 64)),
        'EnhancedBeam': ('ArcaneBeam_Charge_ExcaliburSwing/FullCast/ProphecyBeam_24f.png', (360, 128), 24, 30, (64, 64)),
        'BeamImpact': ('ArcaneBeam_Charge_ExcaliburSwing/FullCast/ArcaneBeam_Impact_10f.png', (72, 72), 10, 30, (36, 36)),
        'DragonBreath': ('RedDragonBreath/V6_SteadyHead/RedDragonBreath_Basic_43f.png', (232, 160), 43, 30, (44, 80)),
        'EnhancedBreath': ('RedDragonBreath/V6_SteadyHead/RedDragonBreath_Enhanced_43f.png', (232, 160), 43, 30, (44, 80)),
        'RockfallCast': ('PropheticRockfall/Sprites/StaffSigil_9f.png', (64, 64), 9, 30, (32, 32)),
        'RockfallTarget': ('PropheticRockfall/Sprites/TargetEffect_71f.png', (208, 284), 71, 30, (104, 194)),
        'ProphecyImpact': ('ProphecyRealized/Sprites/Detonation_64_12f.png', (64, 64), 12, 30, (32, 32)),
        'EnhancedProphecyImpact': ('ProphecyRealized/Sprites/Detonation_96_12f.png', (96, 96), 12, 30, (48, 48)),
        'CometFall': ('PendragonComet_V2/Sprites/Comet_Fall_Open_Bite_3f_128.png', (128, 128), 3, 20, (64, 64)),
        'CometCrater': ('PendragonComet_V2/Sprites/Crater_Burn_4f_160.png', (160, 160), 4, 8, (80, 80)),
    }
    for stage, size in enumerate((16, 24, 32), start=1):
        specs[f'StarlightCircle{stage}'] = (f'PendragonComet_V2/Sprites/StarlightCircle_T{stage}_256.png', (256, 256), 1, 1, (128, 128))
        specs[f'StarlightStar{stage}'] = (f'PendragonComet_V2/Sprites/Star_T{stage}_{size}.png', (size, size), 1, 1, (size // 2, size // 2))
    bolt_effects = SOURCE / 'BasicMagicBolts/Sprites'
    for stage in STAGES:
        specs[stage + 'Muzzle'] = (bolt_effects / f'{stage}_Muzzle_5f_50x40.png', (50, 40), 5, 37, (11, 20))
        specs[stage + 'BoltHit'] = (bolt_effects / f'{stage}_EnemyHit_6f_54x48.png', (54, 48), 6, 40, (23, 24))
    specs['BoltWallHit'] = (bolt_effects / 'WallHit_6f_54x48.png', (54, 48), 6, 40, (50, 24))
    barrier = json.loads((SOURCE / 'CrystalBarrier/Timing.json').read_text(encoding='utf-8'))
    result = {}
    for name, (path, cell, count, fps, pivot) in specs.items():
        result[name] = effect_atlas(ART + '/Effects', name, SOURCE / path, cell, count, fps, pivot, material)
    for name, layer in barrier['layers'].items():
        files = [('' , layer['file'])]
        if '<Back|Front>' in layer['file']:
            files = [(side, layer['file'].replace('<Back|Front>', side)) for side in ('Back', 'Front')]
        for side, filename in files:
            path = SOURCE / 'CrystalBarrier/Sprites' / filename
            for index, variant in enumerate(layer.get('variantOrder', [''])):
                key = 'Barrier' + name[0].upper() + name[1:] + side + variant.capitalize()
                result[key] = effect_atlas(ART + '/Effects', key, path, tuple(layer['cell']), layer['frames'],
                                           layer['fps'], tuple(layer['anchor']), material, index * layer['frames'])
    return result


def import_spell_marks(material):
    result = {}
    for cap in (3, 4, 5):
        path = SOURCE / f'ProphecyRealized/Sprites/Mark_{cap}Cap_Hold_8f.png'
        for count in range(1, cap + 1):
            name = f'ProphecyMark{cap}_{count}'
            result[name] = effect_atlas(ART + '/Effects', name, path, (28, 12), 8, 8,
                                        (14, 12), material, (count - 1) * 8)
    return result


def import_prophecy_effects(material):
    sprites = SOURCE / 'ProphecyRealized/Sprites'
    specs = {
        'ProphecyEye': ('ProphecyEye_10f.png', (96, 64), 10, (48, 32)),
        'ProphecyPillar': ('LightPillar_8f.png', (32, 128), 8, (16, 128)),
        'ProphecyWave': ('Tier3_Shockwave_10f.png', (96, 96), 10, (48, 48)),
    }
    return {name: effect_atlas(ART + '/Effects', name, sprites / filename, cell, count, 30, pivot, material)
            for name, (filename, cell, count, pivot) in specs.items()}


def main():
    manifest = json.loads((FIXED / 'ActionFrames.json').read_text(encoding='utf-8'))
    need(tuple(manifest['Directions']) == DIRECTIONS and manifest['PixelsPerMeter'] == 32,
         'Player profile direction order / pixel density mismatch')
    gear = {item['Id']: item for item in json.loads((FIXED / 'Weapons/Equipment.json').read_text(encoding='utf-8'))}
    material = A.load_asset(MATERIAL_PATH)
    need(material, MATERIAL_PATH)
    report = {}
    for stage in STAGES:
        report[stage] = stage_art(stage, gear[stage], manifest['Clips'], material)
        unreal.log('MERLIN_ART_IMPORTED ' + stage)
    for path in sorted((SOURCE / 'CombatHUD/Sprites').glob('*_Icon_32.png')):
        texture(path, ART + '/HUD', 'T_' + path.stem)
    for path in sorted((SOURCE / 'CombatHUD/Sprites').glob('*_Next_18.png')):
        texture(path, ART + '/HUD', 'T_' + path.stem)
    effects = import_effects(material)
    effects.update(import_spell_marks(material))
    effects.update(import_prophecy_effects(material))
    return dict(success=True, stages=report, effects=effects, assets=ASSETS)


if __name__ == '__main__':
    try:
        result = main()
    except Exception:
        result = dict(success=False, assets=ASSETS, error=traceback.format_exc())
        unreal.log_error(result['error'])
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
