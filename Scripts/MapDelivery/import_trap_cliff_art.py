"""Import only new map art, or verify it in a fresh editor process with -VerifyArt.

No existing room, trap, character or common-system assets are written here.
"""
from pathlib import Path
import json
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
R = P / 'ArtSource/Production/20261107/TrapCliff_32ppm_v1'
OUT = P / 'Saved/TrapCliffArt_20261107'
DEST = '/Game/Game/Maps/Variants/Art/TrapCliff'
E = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
VERIFY = '-VerifyArt' in u.SystemLibrary.get_command_line()
checks = []
saved = []


def ck(value, message):
    assert value, message
    checks.append(message)


def save(asset):
    ck(asset.get_path_name().startswith(DEST+'/'), 'New art folder only: '+asset.get_name())
    ck(E.save_loaded_asset(asset, False), 'Saved '+asset.get_name())
    saved.append(asset.get_path_name())


def asset(name, cls, factory):
    path = DEST+'/'+name
    result = u.load_asset(path) if E.does_asset_exist(path) else T.create_asset(name,DEST,cls,factory)
    ck(isinstance(result,cls), name+' class')
    return result


def texture(name, source):
    task = u.AssetImportTask()
    for key,value in [('filename',str(source)),('destination_path',DEST),('destination_name',name),
                       ('automated',True),('replace_existing',True),('save',False)]:
        task.set_editor_property(key,value)
    T.import_asset_tasks([task])
    result = u.load_asset(DEST+'/'+name)
    for key,value in [('filter',u.TextureFilter.TF_NEAREST),
            ('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
            ('lod_group',u.TextureGroup.TEXTUREGROUP_PIXELS2D),
            ('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON),('srgb',True)]:
        result.set_editor_property(key,value)
    save(result)
    return result


def sprite(name, texture, uv, size):
    result = asset(name,u.PaperSprite,u.PaperSpriteFactory())
    for key,value in [('source_texture',texture),('source_uv',u.Vector2D(*uv)),
            ('source_dimension',u.Vector2D(*size)),('pixels_per_unreal_unit',.32),
            ('sprite_collision_domain',u.SpriteCollisionMode.NONE),
            ('default_material',u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial')),
            ('pivot_mode',u.SpritePivotMode.CUSTOM),
            ('custom_pivot_point',u.Vector2D(uv[0]+size[0]/2,uv[1]+size[1]/2))]:
        result.set_editor_property(key,value)
    save(result)
    return result


if not VERIFY:
    sheet = texture('T_FloorSpikes32',R/'Sprites/Spikes_Strip_256x32.png')
    cliff = texture('T_Cliff32',R/'Sprites/Cliff_288x96.png')
    frames = [sprite(f'SPR_FloorSpikes_{i:02}',sheet,(i*32,0),(32,32)) for i in range(8)]
    sprite('SPR_Cliff_9x3m',cliff,(0,0),(288,96))
    definitions = dict(Rest=(1,[(0,1)]),Warning=(10,[(1,1),(2,1)]),
        Active=(20,[(3,1),(4,1),(5,4),(6,1),(7,1)]),
        Cycle=(20,[(1,2),(2,2)]*4+[(3,1),(4,1),(5,4),(6,1),(7,1),(0,36)]))
    for phase,(fps,order) in definitions.items():
        flipbook = asset('FB_FloorSpikes_'+phase,u.PaperFlipbook,u.PaperFlipbookFactory())
        keys = []
        for index,run in order:
            frame = u.PaperFlipbookKeyFrame()
            frame.set_editor_property('sprite',frames[index])
            frame.set_editor_property('frame_run',run)
            keys.append(frame)
        flipbook.set_editor_property('key_frames',keys)
        flipbook.set_editor_property('frames_per_second',fps)
        flipbook.set_editor_property('default_material',u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial'))
        save(flipbook)
    path = DEST+'/TS_Cliff32'
    tile_set = u.load_asset(path) if E.does_asset_exist(path) else E.duplicate_asset('/Game/PixelArt/Tiles/dungeon_tileset_32px_TileSet',path)
    tile_set.set_editor_property('tile_sheet',cliff)
    tile_set.set_editor_property('tile_size',u.IntPoint(32,32))
    # Preserve the source atlas's no-padding layout. UE 5.8 protects its
    # margin/spacing properties from Python; do not try to rewrite them.
    metadata = []
    for i in range(27):
        item = u.PaperTileMetadata()
        item.set_editor_property('user_data_name',f'Cliff_R{i//9}_C{i%9}')
        geometry = u.SpriteGeometryCollection()
        geometry.set_editor_property('geometry_type',u.SpritePolygonMode.FULLY_CUSTOM)
        shape = u.SpriteGeometryShape()
        assert shape.import_text('(ShapeType=Box,BoxSize=(X=32,Y=32),BoxPosition=(X=0,Y=0))')
        geometry.set_editor_property('shapes',[shape])
        item.set_editor_property('collision_data',geometry)
        metadata.append(item)
    tile_set.set_editor_property('per_tile_data',metadata)
    save(tile_set)

paths = list(E.list_assets(DEST,True,False))
ck(len(paths)==16,'Exactly 16 art assets')
for path in paths:
    item = u.load_asset(path)
    ck(item is not None,'Reload '+path)
    if isinstance(item,u.Texture2D):
        ck(item.get_editor_property('filter')==u.TextureFilter.TF_NEAREST,'Nearest: '+item.get_name())
        ck(item.get_editor_property('mip_gen_settings')==u.TextureMipGenSettings.TMGS_NO_MIPMAPS,'No mipmaps: '+item.get_name())
    if isinstance(item,u.PaperSprite):
        ck(abs(item.get_editor_property('pixels_per_unreal_unit')-.32)<1e-6,'32px/m: '+item.get_name())
        size = item.get_editor_property('source_dimension')
        uv = item.get_editor_property('source_uv')
        pivot = item.get_editor_property('custom_pivot_point')
        ck(abs(pivot.x-uv.x-size.x/2)<.001 and abs(pivot.y-uv.y-size.y/2)<.001,'Fixed centre pivot: '+item.get_name())
        ck(item.get_editor_property('sprite_collision_domain')==u.SpriteCollisionMode.NONE,'No new sprite collision: '+item.get_name())
        ck((size.x,size.y)==((288,96) if 'Cliff' in item.get_name() else (32,32)),'Exact native dimensions: '+item.get_name())
for name,duration in [('Warning',.2),('Active',.4),('Cycle',3.),('Rest',1.)]:
    item = u.load_asset(DEST+'/FB_FloorSpikes_'+name)
    ck(abs(item.get_total_duration()-duration)<1e-5,name+' duration '+str(duration))
tile_set = u.load_asset(DEST+'/TS_Cliff32')
ck(len(tile_set.get_editor_property('per_tile_data'))==27,'27 cliff tiles')
ck(tile_set.get_editor_property('tile_size')==u.IntPoint(32,32),'Cliff tile32')
ck(len(u.EditorLoadingAndSavingUtils.get_dirty_content_packages())==0,'No unsaved content')
OUT.mkdir(exist_ok=True)
result = dict(success=True,mode='reload' if VERIFY else 'import',assets=paths,saved=saved,checks=checks)
(OUT/('reload.json' if VERIFY else 'import.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('TRAP_CLIFF_ART_OK',len(checks))
