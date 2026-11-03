"""Read-only inventory before introducing the two Caliburn stages."""
import hashlib,json,sys,traceback,shutil
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
OUT=P/'Saved/CaliburnFamily_20261029';OUT.mkdir(parents=True,exist_ok=True)
report={}
try:
    backup=P.parent/'_Backups/CaliburnFamily_20261029'
    backup.mkdir(parents=True,exist_ok=True)
    for q in (P/'Content/Game/Objects/Items/Weapons/Excalibur').rglob('*.uasset'):
        dest=backup/q.relative_to(P)
        if not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(q,dest)
    for role in a.PATHS:
        bp=a.bp(role);cdo=unreal.get_default_object(a.cls(role))
        row={'variables':{},'graphs':{}}
        for n in a.B.list_member_variable_names(bp,False):
            try:row['variables'][str(n)]=str(cdo.get_editor_property(str(n)))
            except Exception:pass
        for gr in a.B.list_graphs(bp):
            nodes=[]
            for n in a.G.get_graph_editor(gr).list_all_nodes():
                nodes.append(dict(name=n.get_name(),type=n.get_class().get_name(),pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]) for p in n.list_all_pins()]))
            row['graphs'][gr.get_name()]=nodes
        report[role]=row
    da=unreal.load_asset(a.ROOT+'/DA/DA_Excalibur')
    report['DA']={}
    for key in ['item_id','display_name','item_type_tag','runtime_behavior_class','skill_definitions','ui_state_display_definitions','icon','short_description','stat_modifiers','base_stats','item_type','rarity']:
        try:report['DA'][key]=str(da.get_editor_property(key))
        except Exception:pass
    report['protected']={str(q.relative_to(P)):hashlib.sha256(q.read_bytes()).hexdigest() for root in ['Content','Source','Config'] for q in (P/root).rglob('*') if q.is_file()}
except Exception:report['error']=traceback.format_exc();unreal.log_error(report['error'])
(OUT/'inspect.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
unreal.SystemLibrary.quit_editor()
