"""Apply/check native 32px/m relic VFX rasters without changing gameplay pins."""
import hashlib,json,shutil,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import bind_relic_vfx as v
import create_relic_vfx as art
from migrate_relic_pixel_scale import vector,signatures

OUT=v.base.PROJECT/'Saved/Relics/density32_20261016'
STANDARD='32px/m-v1'
CHANGED=set()
UV_CODE='''float2 n=max(float2(1,1),floor(Size*float2(0.125,1)*abs(Scale.xz)+0.5));
float2 cell=float2(UV.x*8,UV.y);
float frame=clamp(floor(cell.x),0,7);
float2 q=(floor(float2(cell.x-frame,cell.y)*n)+0.5)/n;
q=clamp(q,0.5/n,1-0.5/n);
return float2((frame+q.x)/8,q.y);'''

def backup(path):
    rel='Content/'+path.split('.')[0].removeprefix('/Game/')+'.uasset'
    source=v.base.PROJECT/rel;dest=OUT/'before'/rel
    if source.exists() and not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
    CHANGED.add(rel)

def density_material(apply):
    path=art.DENSITY_MATERIAL;E=unreal.MaterialEditingLibrary
    if not v.base.ASSETS.does_asset_exist(path):
        v.base.require(apply,'Missing density material');backup(path)
        mat=v.base.create(path,unreal.Material,unreal.MaterialFactoryNew())
        mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
        mat.set_editor_property('two_sided',True)
        def node(cls):return E.create_material_expression(mat,cls)
        def link(a,output,b,input):
            inputs=list(map(str,E.get_material_expression_input_names(b)))
            outputs=list(map(str,E.get_material_expression_output_names(a)))
            if input not in inputs and len(inputs)==1:input=inputs[0]
            if output=='RGB' and output not in outputs:output=outputs[0]
            if output=='A' and output not in outputs and 'Alpha' in outputs:output='Alpha'
            v.base.require(E.connect_material_expressions(a,output,b,input),'Material '+a.get_class().get_name()+'.'+output+' -> '+input+' available '+str((outputs,inputs)))
        tex=node(unreal.MaterialExpressionTextureObjectParameter);tex.set_editor_property('parameter_name','SpriteTexture');tex.set_editor_property('texture',unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture'))
        size=node(unreal.MaterialExpressionTextureProperty);link(tex,'',size,'TextureObject')
        uv=node(unreal.MaterialExpressionTextureCoordinate)
        scale=node(unreal.MaterialExpressionMaterialFunctionCall)
        scale.set_editor_property('material_function',unreal.load_asset('/Engine/Functions/Engine_MaterialFunctions02/WorldPositionOffset/ObjectScale'))
        interpolation=node(unreal.MaterialExpressionVertexInterpolator);link(scale,'',interpolation,'Input')
        quant=node(unreal.MaterialExpressionCustom);quant.set_editor_property('code',UV_CODE);quant.set_editor_property('output_type',unreal.CustomMaterialOutputType.CMOT_FLOAT2)
        inputs=[]
        for name in ['UV','Size','Scale']:
            item=unreal.CustomInput();item.set_editor_property('input_name',name);inputs.append(item)
        quant.set_editor_property('inputs',inputs)
        link(uv,'',quant,'UV');link(size,'',quant,'Size');link(interpolation,'',quant,'Scale')
        sample=node(unreal.MaterialExpressionSpriteTextureSampler);sample.set_editor_property('texture',unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture'));link(quant,'',sample,'UVs')
        vertex=node(unreal.MaterialExpressionVertexColor)
        rgb=node(unreal.MaterialExpressionMultiply);link(sample,'RGB',rgb,'A');link(vertex,'RGB',rgb,'B')
        alpha=node(unreal.MaterialExpressionMultiply);link(sample,'A',alpha,'A');link(vertex,'A',alpha,'B')
        v.base.require(E.connect_material_property(rgb,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR),'Unlit colour')
        v.base.require(E.connect_material_property(alpha,'',unreal.MaterialProperty.MP_OPACITY),'Transparent alpha')
        E.layout_material_expressions(mat);E.recompile_material(mat)
        v.base.ASSETS.set_metadata_tag(mat,'RelicRasterDensity',STANDARD);v.base.save(mat)
    mat=v.base.load(path,unreal.Material)
    customs=[x for x in E.get_material_expressions(mat) if isinstance(x,unreal.MaterialExpressionCustom)]
    v.base.require(len(customs)==1 and customs[0].get_editor_property('code')==UV_CODE,'Saved pixel quantizer')
    return mat

def main():
    apply='--apply' in sys.argv;OUT.mkdir(parents=True,exist_ok=True);density_material(apply)
    registry=unreal.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(synchronous_search=True)
    checked=0;calls=0;edits=[];preserved=[]
    for name,plan in art.DENSITY.items():
        asset=art.VFX[name];path=art.folder(asset);source=art.ROOT/plan['sheet_path']
        v.base.require(hashlib.sha256(source.read_bytes()).hexdigest()==plan['sheet_sha256'],'Prepared source '+name)
        t=v.base.load(path+'/T_'+name,unreal.Texture2D);reimported=False
        if apply and v.base.ASSETS.get_metadata_tag(t,'RelicDensitySourceSHA')!=plan['sheet_sha256']:
            backup(t.get_path_name())
            task=unreal.AssetImportTask();task.filename=str(source);task.destination_path=path;task.destination_name='T_'+name
            task.automated=True;task.replace_existing=True;task.replace_existing_settings=False;task.save=False
            v.base.TOOLS.import_asset_tasks([task]);t=v.base.load(path+'/T_'+name,unreal.Texture2D)
            reimported=True
            v.base.ASSETS.set_metadata_tag(t,'RelicDensitySourceSHA',plan['sheet_sha256']);v.base.save(t)
        texture_settings={'filter':unreal.TextureFilter.TF_NEAREST,'mip_gen_settings':unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                          'lod_group':unreal.TextureGroup.TEXTUREGROUP_PIXELS2D,'compression_settings':unreal.TextureCompressionSettings.TC_EDITOR_ICON,'srgb':True}
        if apply and any(t.get_editor_property(k)!=value for k,value in texture_settings.items()):
            backup(t.get_path_name())
            for k,value in texture_settings.items():t.set_editor_property(k,value)
            v.base.save(t)
        for k,value in texture_settings.items():v.base.require(t.get_editor_property(k)==value,'Pixel texture '+name+' '+k)
        v.base.require(t.blueprint_get_size_x()==plan['width']*asset['frames'] and t.blueprint_get_size_y()==plan['height'],'Texture dimensions '+name)
        mat=art.material(asset)
        for i in range(asset['frames']):
            s=v.base.load(path+'/SPR_'+name+'_'+str(i+1).zfill(2),unreal.PaperSprite)
            updates={'source_uv':unreal.Vector2D(i*plan['width'],0),'source_dimension':unreal.Vector2D(plan['width'],plan['height']),'default_material':mat}
            # Texture reimport adjusts square sprites in memory; persist their rebuilt geometry too.
            if apply and (reimported or v.base.ASSETS.get_metadata_tag(s,'RelicRasterDensity')!=STANDARD or any(s.get_editor_property(k)!=value for k,value in updates.items())):
                backup(s.get_path_name())
                for k,value in updates.items():s.set_editor_property(k,value)
                v.base.ASSETS.set_metadata_tag(s,'RelicRasterDensity',STANDARD)
                v.base.save(s)
            for k,value in updates.items():v.base.require(s.get_editor_property(k)==value,'Saved frame '+name+' '+k)
            v.base.require(v.base.ASSETS.get_metadata_tag(s,'RelicRasterDensity')==STANDARD,'Persisted frame geometry '+name)
            checked+=1
        fb=v.base.load(path+'/FB_'+name,unreal.PaperFlipbook)
        if apply and fb.get_editor_property('default_material')!=mat:
            backup(fb.get_path_name());fb.set_editor_property('default_material',mat);v.base.save(fb)
        v.base.require(fb.get_editor_property('default_material')==mat,'Saved flipbook material '+name)
    for data in registry.get_assets_by_path('/Game/Game/Objects/Items/Relics',recursive=True):
        if str(data.asset_class_path.asset_name)!='Blueprint':continue
        bp=data.get_asset();pending=[]
        done=v.base.ASSETS.get_metadata_tag(bp,'RelicRasterDensity')==STANDARD
        for graph in v.B.list_graphs(bp):
            for node in v.G.get_graph_editor(graph).list_all_nodes():
                if not v.has(node,'Id') or not v.has(node,'Scale'):continue
                name=v.pin(node,'Id').get_pin_value()
                if name not in art.DENSITY:continue
                calls+=1
                old=v.ASSETS[name];plan=art.DENSITY[name]
                if done and all(old[k]==plan[k] for k in ['width','height']):continue
                if not v.pin(node,'Scale').list_connected_pins():
                    scale=vector(v.pin(node,'Scale').get_pin_value())
                    pending.append((graph,node,'Scale',f'(X={scale["X"]*old["width"]/plan["width"]},Y={scale["Y"]},Z={scale["Z"]*old["height"]/plan["height"]})'))
                else:
                    make,_=v.input_ref(node,'Scale')
                    for axis,dimension in [('X','width'),('Z','height')]:
                        if v.pin(make,axis).list_connected_pins():
                            divide,_=v.input_ref(make,axis)
                            pending.append((graph,divide,'B',str(float(v.pin(divide,'B').get_pin_value())*plan[dimension]/old[dimension])))
                        else:pending.append((graph,make,axis,str(float(v.pin(make,axis).get_pin_value())*old[dimension]/plan[dimension])))
        if pending:
            v.base.require(apply,'Unmigrated density '+bp.get_name())
            exempt={(g.get_name(),n.get_name(),key) for g,n,key,_ in pending};before=signatures(bp,exempt);backup(bp.get_path_name())
            for g,n,key,text in pending:
                edits.append(dict(asset=bp.get_path_name(),graph=g.get_name(),node=n.get_name(),pin=key,before=v.pin(n,key).get_pin_value(),after=text));v.value(n,key,text)
            v.base.require(signatures(bp,exempt)==before,'Gameplay changed '+bp.get_name());v.base.require(v.B.compile_blueprint(bp),'Density compile '+bp.get_name())
            v.base.ASSETS.set_metadata_tag(bp,'RelicRasterDensity',STANDARD);v.base.save(bp);preserved.append(bp.get_path_name())
        for graph in v.B.list_graphs(bp):
            for node in v.G.get_graph_editor(graph).list_all_nodes():
                if not v.has(node,'Id') or not v.has(node,'Scale'):continue
                name=v.pin(node,'Id').get_pin_value()
                if name not in art.DENSITY:continue
                plan=art.DENSITY[name]
                if not v.pin(node,'Scale').list_connected_pins():
                    scale=vector(v.pin(node,'Scale').get_pin_value())
                    v.base.require(abs(scale['X']*plan['width']/.32-plan['world_cm'][0])<.001 and abs(scale['Z']*plan['height']/.32-plan['world_cm'][1])<.001,'Fixed visual size '+name)
                else:
                    make,_=v.input_ref(node,'Scale');divide,_=v.input_ref(make,'X')
                    v.base.require(abs(float(v.pin(divide,'B').get_pin_value())-plan['width']/.32)<.001,'Dynamic length density '+name)
                    v.base.require(abs(float(v.pin(make,'Z').get_pin_value())*plan['height']/.32-plan['world_cm'][1])<.001,'Dynamic strip height '+name)
    v.base.require(checked==284 and calls==36,'Density coverage')
    if apply:
        art.main()
        CHANGED.update(p.relative_to(OUT/'before').as_posix() for p in (OUT/'before').rglob('*.uasset'))
        CHANGED.add('Content/'+art.DENSITY_MATERIAL.removeprefix('/Game/')+'.uasset')
        (OUT/'allowed.json').write_text(json.dumps(sorted(CHANGED),indent=2),encoding='utf8')
    report=dict(success=True,mode='apply' if apply else 'check',assets=31,frames=checked,calls=calls,changed=sorted(CHANGED),edits=edits,gameplay_preserved=preserved)
    (OUT/('apply.json' if apply else 'reload.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    unreal.log('RELIC_DENSITY '+str(dict(frames=checked,calls=calls,changed=len(CHANGED))))

if __name__=='__main__':main()
