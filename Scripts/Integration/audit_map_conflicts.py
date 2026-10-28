"""Read-only property and graph comparison for three overlapping map assets."""
import unreal,json,re
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/Integration034';O.mkdir(parents=True,exist_ok=True)
variant=re.search(r'IntegrationVariant=(\w+)',unreal.SystemLibrary.get_command_line()).group(1)
B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor
def value(v):
    if v is None or isinstance(v,(str,int,float,bool)):return v
    if isinstance(v,unreal.Object):return v.get_path_name()
    if isinstance(v,(unreal.Array,list,tuple)):return [value(x) for x in v]
    if isinstance(v,unreal.Map):return {str(k):value(x) for k,x in v.items()}
    return str(v)
def props(obj):
    result={}
    for n in dir(obj):
        if n.startswith('_'):continue
        try:
            v=obj.get_editor_property(n)
            result[n]=value(v)
        except Exception:pass
    return result
report={};sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
for path in ['/Game/Map/Debug_Player_Circle','/Game/PixelArt/Tiles/dungeon_tileset_32px','/Game/PixelArt/Tiles/Doors/dungeon_door_closedref_wallblend_v20_split_open_8frames_all_directions_32px']:
    asset=unreal.load_asset(path);assert asset,path
    data={'class':asset.get_class().get_path_name(),'properties':props(asset)}
    if isinstance(asset,unreal.Texture2D):
        task=unreal.AssetExportTask();task.object=asset;task.filename=str(O/(variant+'_'+asset.get_name()+'.png'));task.automated=True;task.prompt=False;task.replace_identical=True;task.exporter=unreal.TextureExporterPNG()
        assert unreal.Exporter.run_asset_export_task(task),'Export source pixels '+path
    if isinstance(asset,unreal.Blueprint):
        cdo=unreal.get_default_object(B.generated_class(asset));data['defaults']=props(cdo);data['components']={};data['graphs']={}
        for h in sub.k2_gather_subobject_data_for_blueprint(asset):
            d=lib.get_data(h);obj=lib.get_associated_object(d)
            data['components'][str(lib.get_variable_name(d))]={'class':obj.get_class().get_name(),'properties':props(obj)}
        for graph in B.list_graphs(asset):
            nodes=[]
            for n in G.get_graph_editor(graph).list_all_nodes():
                pins=[{'name':str(p.get_pin_name()),'value':str(p.get_pin_value()),'links':sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())} for p in n.list_all_pins()]
                nodes.append({'id':n.get_name(),'type':n.get_class().get_name(),'title':str(n.get_node_title()),'pins':pins})
            data['graphs'][graph.get_name()]=nodes
    report[path]=data
(O/('map-audit-'+variant+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('Integration map audit '+variant+' saved')
