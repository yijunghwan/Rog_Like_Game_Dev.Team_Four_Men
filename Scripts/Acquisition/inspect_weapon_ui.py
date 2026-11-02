from pathlib import Path
import json,os,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/AcquisitionUI_20261102'
R={'definitions':[],'graphs':[]}
try:
    for family in ('SealedCaliburn','Caliburn','Excalibur'):
        path='/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family
        da=unreal.load_asset(path);assert da
        skills=[]
        for s in da.get_editor_property('skill_definitions'):
            skills.append({'id':str(s.skill_id),'name':str(s.skill_display_name),'input':str(unreal.GameplayTagLibrary.get_tag_name(s.input_tag)),
                           'show':s.show_on_hud,'priority':s.input_priority,'order':s.hud_sort_order})
        R['definitions'].append({'path':path,'skills':skills})
    for role,path in [('UI','/Game/Game/Objects/Items/Weapons/Excalibur/UI/WBP_ExcaliburState'),('Owner','/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_OwnerEffects')]:
        bp=unreal.load_asset(path);assert bp
        for graph in unreal.BlueprintEditorLibrary.list_graphs(bp):
            if role=='UI' or 'UI' in graph.get_name():
                nodes=[]
                for n in unreal.BlueprintGraphEditor.get_graph_editor(graph).list_all_nodes():
                    nodes.append({'id':n.get_name(),'title':str(unreal.BlueprintEditorLibrary.get_node_title(n))})
                R['graphs'].append({'role':role,'name':graph.get_name(),'nodes':nodes})
    R['success']=True
finally:
    (O/'weapon_ui_inspect.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    (O/(os.environ.get('AR_UI_RUN_NAME','WeaponUIAudit')+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
