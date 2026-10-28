"""Use 32px=100cm for relic art, keeping gameplay and range-sized VFX unchanged."""
import hashlib,json,re,shutil,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import bind_relic_vfx as v
OUT=v.base.PROJECT/'Saved/Relics/pixel_scale_20261016'
FIXED={'광역 파동','지속 장판 루프','직선 광선','연쇄 연결광','발동 예고 표식'}
STANDARD='32px=100cm'

def file(path):return v.base.PROJECT/('Content/'+path.removeprefix('/Game/')+'.uasset')
def backup(path):
    source=file(path);dest=OUT/'before'/source.relative_to(v.base.PROJECT)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():shutil.copy2(source,dest)

def vector(text):
    result={a:float(b) for a,b in re.findall(r'([XYZ])=([-+0-9.eE]+)',text)}
    v.base.require(set(result)=={'X','Y','Z'},'Unexpected vector '+text)
    return result

def signatures(bp,exempt):
    rows=[]
    for graph in v.B.list_graphs(bp):
        if bp.get_name()=='BP_RelicVisual' and graph.get_name()=='UpdateVisual':continue
        for node in v.G.get_graph_editor(graph).list_all_nodes():
            for pin in node.list_all_pins():
                key=(graph.get_name(),node.get_name(),str(pin.get_pin_name()))
                if key in exempt:continue
                links=sorted((p.get_owning_node().get_name(),str(p.get_pin_name())) for p in pin.list_connected_pins())
                rows.append((key,pin.get_pin_value(),links))
    return hashlib.sha256(json.dumps(sorted(rows),ensure_ascii=False).encode()).hexdigest()

def main():
    apply='--apply' in sys.argv;OUT.mkdir(parents=True,exist_ok=True)
    registry=unreal.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(synchronous_search=True)
    changed=[];sprites=0;calls=0;edits=[];graphs=[]
    for data in registry.get_assets_by_path('/Game/Game/Art/Items/Relics',recursive=True):
        if str(data.asset_class_path.asset_name)!='PaperSprite':continue
        sprite=data.get_asset();path=str(data.package_name);old=sprite.get_editor_property('pixels_per_unreal_unit')
        if apply and abs(old-v.base.PIXELS_PER_UNREAL_UNIT)>1e-6:
            v.base.require(abs(old-1)<1e-6,'Unexpected existing pixel scale '+path)
            backup(path)
            fields=['source_texture','source_uv','source_dimension','sprite_collision_domain','default_material']
            before={k:sprite.get_editor_property(k) for k in fields}
            sprite.set_editor_property('pixels_per_unreal_unit',v.base.PIXELS_PER_UNREAL_UNIT)
            v.base.require(all(sprite.get_editor_property(k)==val for k,val in before.items()),'Non-scale sprite fields changed '+path)
            v.base.save(sprite);changed.append(path)
        v.base.require(abs(sprite.get_editor_property('pixels_per_unreal_unit')-v.base.PIXELS_PER_UNREAL_UNIT)<1e-6,'Sprite pixel scale '+path);sprites+=1
    for data in registry.get_assets_by_path('/Game/Game/Objects/Items/Relics',recursive=True):
        if str(data.asset_class_path.asset_name)!='Blueprint':continue
        bp=data.get_asset();path=str(data.package_name)
        if not bp.get_name().startswith('BP_Relic_'):continue
        pending=[];exempt=set();count=0
        scaled=v.base.ASSETS.get_metadata_tag(bp,'RelicPixelScale')==STANDARD
        for graph in v.B.list_graphs(bp):
            g=v.G.get_graph_editor(graph)
            for node in list(g.list_all_nodes()):
                if not all(v.has(node,k) for k in ['Flipbook','Id','Scale','Rotation','Target']):continue
                uid=v.pin(node,'Id').get_pin_value()
                if uid not in v.ASSETS:continue
                calls+=1;count+=1;scale=v.pin(node,'Scale')
                if not scaled:
                    if v.ASSETS[uid]['kind'] not in FIXED:
                        v.base.require(not scale.list_connected_pins(),'Unexpected dynamic natural-size visual '+uid)
                        old=vector(scale.get_pin_value());v.base.require(old==dict(X=2.0,Y=1.0,Z=2.0),'Unexpected natural-size scale '+uid)
                        pending.append((graph,node,'Scale','(X=1,Y=1,Z=1)'))
                    elif not scale.list_connected_pins():
                        old=vector(scale.get_pin_value());new={k:(val*v.base.PIXELS_PER_UNREAL_UNIT if k!='Y' else val) for k,val in old.items()}
                        pending.append((graph,node,'Scale',f"(X={new['X']},Y={new['Y']},Z={new['Z']})"))
                    else:
                        make,_=v.input_ref(node,'Scale')
                        for axis,canvas in [('X',v.ASSETS[uid]['width']),('Z',v.ASSETS[uid]['height'])]:
                            target=v.pin(make,axis)
                            if target.list_connected_pins():
                                divide,_=v.input_ref(make,axis)
                                v.base.require(v.has(divide,'B') and not v.pin(divide,'B').list_connected_pins(),'Unexpected dynamic scale divisor '+uid)
                                v.base.require(abs(float(v.pin(divide,'B').get_pin_value())-canvas)<1e-6,'Unexpected old canvas divisor '+uid)
                                pending.append((graph,divide,'B',str(canvas/v.base.PIXELS_PER_UNREAL_UNIT)))
                            else:pending.append((graph,make,axis,str(float(target.get_pin_value())*v.base.PIXELS_PER_UNREAL_UNIT)))
        if count:v.base.require(apply or scaled,'Unmigrated visual BP '+path)
        for graph,node,key,text in pending:exempt.add((graph.get_name(),node.get_name(),key))
        before=signatures(bp,exempt) if pending else None
        if apply and pending:
            backup(path)
            for graph,node,key,text in pending:
                old=v.pin(node,key).get_pin_value();v.value(node,key,text)
                edits.append(dict(asset=path,graph=graph.get_name(),node=node.get_name(),pin=key,before=old,after=text))
            v.base.require(before==signatures(bp,exempt),'Gameplay pins changed '+path)
            v.base.require(v.B.compile_blueprint(bp),'Pixel scale compile '+path)
            v.base.ASSETS.set_metadata_tag(bp,'RelicPixelScale',STANDARD);v.base.save(bp);changed.append(path);graphs.append(dict(asset=path,nonvisual_pins_preserved=True))
        if count:
            for graph in v.B.list_graphs(bp):
                for node in v.G.get_graph_editor(graph).list_all_nodes():
                    if v.has(node,'Id') and v.has(node,'Scale') and v.pin(node,'Id').get_pin_value() in v.ASSETS:
                        uid=v.pin(node,'Id').get_pin_value()
                        if v.ASSETS[uid]['kind'] not in FIXED:v.base.require(vector(v.pin(node,'Scale').get_pin_value())==dict(X=1.0,Y=1.0,Z=1.0),'Natural visual size '+uid)
    visual=v.base.load(v.VISUAL_PATH,unreal.Blueprint)
    if apply and v.base.ASSETS.get_metadata_tag(visual,'RelicShieldScreenAligned')!='1':
        backup(v.VISUAL_PATH);v.align_shields_to_camera(visual);v.base.require(v.B.compile_blueprint(visual),'Shield screen alignment compile');v.base.save(visual);changed.append(v.VISUAL_PATH)
    v.base.require(v.base.ASSETS.get_metadata_tag(visual,'RelicShieldScreenAligned')=='1','Shield camera alignment missing')
    v.base.require(sprites==1097 and calls==258,'Unexpected relic art/binding coverage')
    report=dict(success=True,sprites=sprites,calls=calls,ppu=v.base.PIXELS_PER_UNREAL_UNIT,changed=changed,pin_edits=edits,preserved=graphs,shield_screen_aligned=True)
    (OUT/('apply.json' if apply else 'reload.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    if apply:(OUT/'allowed.json').write_text(json.dumps([str(file(x).relative_to(v.base.PROJECT).as_posix()) for x in changed],ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('RELIC_PIXEL_SCALE '+str(dict(sprites=sprites,calls=calls,changed=len(changed),pin_edits=len(edits))))

if __name__=='__main__':main()
