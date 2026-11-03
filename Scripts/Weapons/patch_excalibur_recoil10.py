"""Inspect recoil literals, or apply the narrowly scoped seven-to-ten-second change."""
import sys,json,traceback,hashlib,shutil
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Recoil10_20261030';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
R={'success':False,'nodes':[]}
try:
    apply='-ApplyRecoil10' in unreal.SystemLibrary.get_command_line()
    if apply:
        targets=[(a.bp('OwnerEffects'),'EndInheritance','K2Node_CallFunction_8','Value'),(a.bp('OwnerEffects'),'EndInheritance','K2Node_MakeStruct_1','Duration'),(a.bp('Runtime'),'PublishUIState','K2Node_CallFunction_8','MaximumValue'),(unreal.load_asset(a.ROOT+'/UI/WBP_ExcaliburState'),'UpdateState','K2Node_CallFunction_17','Value')]
        assets={bp.get_path_name():bp for bp,_,_,_ in targets}
        paths={P/'Content'/str(bp.get_path_name()).split('.')[0].removeprefix('/Game/') for bp in assets.values()}
        files={q.with_suffix('.uasset') for q in paths}
        sha=lambda q:hashlib.sha256(q.read_bytes()).hexdigest()
        protected={str(q.relative_to(P)):sha(q) for root in ['Content','Source','Config','ArtSource'] for q in (P/root).rglob('*') if q.is_file() and q not in files}
        (OUT/'protected.json').write_text(json.dumps(protected),encoding='utf8')
        backup=P.parent/'_Backups/ExcaliburRecoil10_20261030'
        for q in files:
            dest=backup/q.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
            a.need(not dest.exists(),'Backup already exists '+str(dest));shutil.copy2(q,dest);a.need(sha(dest)==sha(q),'Backup hash')
        def graphs(bp):
            return {g.get_name():{n.get_name():{str(p.get_pin_name()):(str(p.get_pin_value()),tuple(sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()))) for p in n.list_all_pins()} for n in a.G.get_graph_editor(g).list_all_nodes()} for g in a.B.list_graphs(bp)}
        before={k:graphs(bp) for k,bp in assets.items()}
        for bp,gr,node,pin in targets:
            n=next(n for n in a.G.get_graph_editor_by_name(bp,gr).list_all_nodes() if n.get_name()==node)
            a.need(float(n.find_input_pin(pin).get_pin_value())==7 and not n.find_input_pin(pin).list_connected_pins(),'Original recoil literal '+gr+'/'+node+'/'+pin)
            a.put(n,pin,10)
        for bp in assets.values():a.compile_bp(bp)
        differences=[]
        for k,bp in assets.items():
            after=graphs(bp)
            a.need(before[k].keys()==after.keys(),'Graph set preserved')
            for gr,nodes in before[k].items():
                a.need(nodes.keys()==after[gr].keys(),'Node set preserved '+gr)
                for name,pins in nodes.items():
                    for pin,v in pins.items():
                        if v!=after[gr][name][pin]:differences.append((k,gr,name,pin))
        a.need(set(differences)=={(bp.get_path_name(),gr,node,pin) for bp,gr,node,pin in targets},'Only four recoil duration pins change '+str(differences))
        for bp in assets.values():a.save(bp)
        a.need(all(sha(P/q)==h for q,h in protected.items()),'Other files preserved')
        R.update(changed_pins=differences,protected_files=len(protected),backup=str(backup),recoil_seconds=10)
    for role,asset,gr in [('OwnerEffects',a.bp('OwnerEffects'),'EndInheritance'),('Runtime',a.bp('Runtime'),'PublishUIState'),('UI',unreal.load_asset(a.ROOT+'/UI/WBP_ExcaliburState'),'UpdateState')]:
        for n in a.G.get_graph_editor_by_name(asset,gr).list_all_nodes():
            pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]) for p in n.list_all_pins()]
            if any(p['value'] in ['7','7.0','7.000000'] or 'Recoil' in p['name'] or '반동' in p['value'] for p in pins):R['nodes'].append(dict(role=role,graph=gr,node=n.get_name(),pins=pins))
    da=unreal.load_asset(a.ROOT+'/DA/DA_Excalibur');R['description']=str(da.get_editor_property('detailed_description'));R['ui_definitions']=str(da.get_editor_property('ui_state_display_definitions'));R['success']=True
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
(OUT/('patch.json' if '-ApplyRecoil10' in unreal.SystemLibrary.get_command_line() else 'inspect.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
