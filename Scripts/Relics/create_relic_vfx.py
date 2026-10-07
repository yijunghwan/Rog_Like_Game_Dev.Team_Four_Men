"""Import the approved VFX pack as pixel-perfect Paper2D assets; never edit Raw art.

Use --check for saved-asset verification. Gameplay and shared C++ are untouched.
"""
import hashlib,json,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import create_relic_batch as base

ROOT=base.PROJECT/'ArtSource/Items/Relics/VFX'
OUT=base.PROJECT/'Saved/Relics/vfx_link_20261007'
SOURCE=json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))
ROWS={r['id']:r for r in base.ROWS}
VFX={a['name']:a for a in SOURCE['assets']}
ASSETS=base.ASSETS


def folder(asset):
    name=asset['name']
    if asset['shared']:part='Shared'
    elif name.startswith('FX_S'):part='Sets/'+name.split('_')[1]
    else:
        key=name.split('_')[1];part=ROWS[key]['kind']+'/'+key
    return '/Game/Game/Art/Items/Relics/'+part+'/VFX/'+name


def texture(asset):
    path=folder(asset)+'/T_'+asset['name'];source=ROOT/asset['sheet_path']
    base.require(hashlib.sha256(source.read_bytes()).hexdigest()==asset['sheet_sha256'],'Approved sheet hash '+asset['name'])
    if not ASSETS.does_asset_exist(path):
        base.require(not base.CHECK_ONLY,'Missing '+path)
        task=unreal.AssetImportTask();task.filename=str(source);task.destination_path=folder(asset);task.destination_name='T_'+asset['name'];task.automated=True;task.replace_existing=False;task.save=False
        base.TOOLS.import_asset_tasks([task]);t=base.load(path,unreal.Texture2D)
        t.set_editor_property('filter',unreal.TextureFilter.TF_NEAREST)
        t.set_editor_property('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        t.set_editor_property('lod_group',unreal.TextureGroup.TEXTUREGROUP_PIXELS2D)
        t.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        t.set_editor_property('srgb',True);base.save(t)
    t=base.load(path,unreal.Texture2D)
    base.require(t.get_editor_property('filter')==unreal.TextureFilter.TF_NEAREST,'Nearest '+path)
    base.require(t.get_editor_property('mip_gen_settings')==unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,'No mipmaps '+path)
    return t


def frames(asset,t):
    sprites=[]
    material=unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial.TranslucentUnlitSpriteMaterial')
    base.require(material is not None,'Paper2D unlit transparent material')
    for i in range(asset['frames']):
        path=folder(asset)+'/SPR_'+asset['name']+'_'+str(i+1).zfill(2)
        if not ASSETS.does_asset_exist(path):
            base.require(not base.CHECK_ONLY,'Missing '+path)
            s=base.create(path,unreal.PaperSprite,unreal.PaperSpriteFactory())
            for key,val in [('source_texture',t),('source_uv',unreal.Vector2D(i*asset['width'],0)),
                            ('source_dimension',unreal.Vector2D(asset['width'],asset['height'])),
                            ('pixels_per_unreal_unit',1),('sprite_collision_domain',unreal.SpriteCollisionMode.NONE),('default_material',material)]:s.set_editor_property(key,val)
            base.save(s)
        s=base.load(path,unreal.PaperSprite)
        base.require(s.get_editor_property('source_texture')==t,'Frame texture '+path)
        base.require(s.get_editor_property('source_uv')==unreal.Vector2D(i*asset['width'],0),'Frame UV '+path)
        base.require(s.get_editor_property('source_dimension')==unreal.Vector2D(asset['width'],asset['height']),'Frame size '+path)
        base.require(s.get_editor_property('sprite_collision_domain')==unreal.SpriteCollisionMode.NONE,'No VFX collision '+path)
        sprites.append(s)
    return sprites


def flipbook(asset,sprites):
    path=folder(asset)+'/FB_'+asset['name']
    duration=asset['duration'] if asset['duration']>0 else 1
    if not ASSETS.does_asset_exist(path):
        base.require(not base.CHECK_ONLY,'Missing '+path)
        fb=base.create(path,unreal.PaperFlipbook,unreal.PaperFlipbookFactory())
        fb.set_editor_property('frames_per_second',asset['frames']/duration)
        keys=[]
        for s in sprites:
            key=unreal.PaperFlipbookKeyFrame();key.set_editor_property('sprite',s);key.set_editor_property('frame_run',1);keys.append(key)
        fb.set_editor_property('key_frames',keys)
        fb.set_editor_property('default_material',unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial.TranslucentUnlitSpriteMaterial'))
        ASSETS.set_metadata_tag(fb,'RelicVFXSource',asset['name']);ASSETS.set_metadata_tag(fb,'RelicVFXFrameCount',str(asset['frames']))
        base.save(fb)
    fb=base.load(path,unreal.PaperFlipbook)
    keys=fb.get_editor_property('key_frames')
    base.require(len(keys)==asset['frames'] and all(k.get_editor_property('sprite')==s and k.get_editor_property('frame_run')==1 for k,s in zip(keys,sprites)),'Flipbook frame order '+path)
    base.require(abs(fb.get_editor_property('frames_per_second')-asset['frames']/duration)<.001,'Flipbook playback '+path)
    return fb


def main():
    base.require(len(VFX)==121 and sum(a['frames'] for a in VFX.values())==965,'Approved pack totals')
    records=[]
    for asset in VFX.values():
        t=texture(asset);ss=frames(asset,t);fb=flipbook(asset,ss)
        records.append(dict(name=asset['name'],kind=asset['kind'],flipbook=fb.get_path_name(),texture=t.get_path_name(),
                            frames=asset['frames'],width=asset['width'],height=asset['height'],duration=asset['duration'],
                            looping=asset['playback']=='반복',anchor=asset['anchor'],shared=asset['shared'],uses=asset['uses']))
        unreal.log('RELIC_VFX_IMPORTED '+asset['name'])
    mode='check' if base.CHECK_ONLY else 'import'
    report=dict(success=True,mode=mode,assets=121,animated=120,static=1,frames=965,textures=121,sprites=965,flipbooks=121,new_assets_expected=1207,collision=False,gameplay_bound=False)
    (OUT/('art_'+mode+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
    if not base.CHECK_ONLY:
        (base.PROJECT/'Scripts/Relics/relic_vfx_manifest.json').write_text(json.dumps(dict(version='0.2.0-relics-vfx-1',source_pack='0.2.0-relics-vfx-art-1',assets=records),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    unreal.log('RELIC_VFX '+str(report))


if __name__=='__main__':main()
