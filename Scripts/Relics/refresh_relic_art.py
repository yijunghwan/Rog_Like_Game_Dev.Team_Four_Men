"""Reimport selected relic art at existing paths; --check only reads saved assets."""
import argparse,hashlib,json,shutil,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import create_relic_batch as base
import create_relic_vfx as art


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--icons',nargs='*',default=[])
    parser.add_argument('--vfx',nargs='*',default=[])
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args();out=base.PROJECT/'Saved/Relics/art_quality_fix_20261024'
    out.mkdir(parents=True,exist_ok=True);changed=set();records=[]
    rows={r['id']:r for r in base.ROWS}
    base.require(bool(args.icons or args.vfx),'Select art explicitly')
    base.require(set(args.icons)<=rows.keys() and set(args.vfx)<=art.VFX.keys(),'Unknown art selection')
    def backup(path):
        rel='Content/'+path.split('.')[0].removeprefix('/Game/')+'.uasset'
        source=base.PROJECT/rel;dest=out/'before'/rel
        base.require(source.exists(),'Only existing art may be refreshed: '+path)
        if not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
        changed.add(rel)
    def refresh(path,source,sha,size,settings,tag):
        base.require(hashlib.sha256(source.read_bytes()).hexdigest()==sha,'Source hash '+path)
        t=base.load(path,unreal.Texture2D)
        base.require((t.blueprint_get_size_x(),t.blueprint_get_size_y())==size,'No texture resize '+path)
        if not args.check:
            backup(path);folder,_,name=path.rpartition('/')
            task=unreal.AssetImportTask();task.filename=str(source);task.destination_path=folder;task.destination_name=name
            task.automated=True;task.replace_existing=True;task.replace_existing_settings=False;task.save=False
            base.TOOLS.import_asset_tasks([task]);t=base.load(path,unreal.Texture2D)
            for k,value in settings.items():t.set_editor_property(k,value)
            base.ASSETS.set_metadata_tag(t,tag,sha);base.save(t)
        base.require(base.ASSETS.get_metadata_tag(t,tag)==sha,'Saved source hash '+path)
        base.require((t.blueprint_get_size_x(),t.blueprint_get_size_y())==size,'Saved texture size '+path)
        for k,value in settings.items():base.require(t.get_editor_property(k)==value,'Pixel setting '+path+' '+k)
        records.append(dict(texture=path,source_sha256=sha,size=size));return t
    common=dict(filter=unreal.TextureFilter.TF_NEAREST,mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON,srgb=True)
    def full_canvas(s):
        if not args.check:
            geometry=s.get_editor_property('render_geometry')
            geometry.set_editor_property('geometry_type',unreal.SpritePolygonMode.SOURCE_BOUNDING_BOX)
            s.set_editor_property('render_geometry',geometry)
        base.require(s.get_editor_property('render_geometry').get_editor_property('geometry_type')==unreal.SpritePolygonMode.SOURCE_BOUNDING_BOX,'Full art canvas '+s.get_name())
    for key in args.icons:
        row=rows[key];t=refresh(row['icon_asset'],base.PROJECT/row['source_png'],row['sha256'],(32,32),{**common,'lod_group':unreal.TextureGroup.TEXTUREGROUP_UI,'never_stream':True},'RelicIconSHA256')
        base.icon(row)
        s=base.load(row['sprite_asset'],unreal.PaperSprite)
        base.require(s.get_editor_property('source_texture')==t,'Icon sprite texture '+key)
        base.require(abs(s.get_editor_property('pixels_per_unreal_unit')-.32)<1e-6,'Icon density '+key)
        if not args.check:
            backup(s.get_path_name());s.set_editor_property('source_dimension',unreal.Vector2D(32,32));full_canvas(s);base.save(s)
        else:full_canvas(s)
        definition=base.load(row['definition_asset'],unreal.ARItemDefinition)
        base.require(definition.get_editor_property('icon')==t and definition.get_editor_property('item_id')==row['item_id'],'Definition reference '+key)
    for name in args.vfx:
        a=art.VFX[name];folder=art.folder(a);tag='RelicDensitySourceSHA' if name in art.DENSITY else 'RelicVFXSourceSHA'
        t=refresh(folder+'/T_'+name,art.ROOT/a['sheet_path'],a['sheet_sha256'],(a['width']*a['frames'],a['height']),{**common,'lod_group':unreal.TextureGroup.TEXTUREGROUP_PIXELS2D},tag)
        if not args.check:
            # Texture changes require saved PaperSprite render geometry to be rebuilt.
            for i in range(a['frames']):
                s=base.load(folder+'/SPR_'+name+'_'+str(i+1).zfill(2),unreal.PaperSprite);backup(s.get_path_name())
                s.set_editor_property('source_uv',unreal.Vector2D(i*a['width'],0));s.set_editor_property('source_dimension',unreal.Vector2D(a['width'],a['height']));full_canvas(s);base.save(s)
        sprites=art.frames(a,t)
        if args.check:
            for s in sprites:full_canvas(s)
        art.flipbook(a,sprites)
    if not args.check:(out/'allowed_changes.json').write_text(json.dumps(sorted(changed),indent=2),encoding='utf8')
    report=dict(success=True,mode='check' if args.check else 'apply',icons=len(args.icons),vfx=len(args.vfx),textures=records,changed=sorted(changed))
    (out/('reload.json' if args.check else 'apply.json')).write_text(json.dumps(report,indent=2),encoding='utf8')
    unreal.log('RELIC_ART_REFRESH '+str(dict(success=True,icons=len(args.icons),vfx=len(args.vfx),changed=len(changed))))


if __name__=='__main__':main()
