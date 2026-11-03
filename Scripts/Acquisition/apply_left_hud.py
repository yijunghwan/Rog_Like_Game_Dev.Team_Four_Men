"""Approved HUD-only migration; preserves weapon definitions and menu layout."""
from pathlib import Path
import json,os,shutil,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/AcquisitionUI_20261102';O.mkdir(exist_ok=True)
R={'success':False,'saved':[],'weapons':[],'graphs':[]}
try:
    backup=P.parent/'_Backups/HUD_Left_20261103'
    for relative in ['Content/Game/UI/Widgets/WBP_RunHUD.uasset','Content/Game/UI/Styles/DA_RunUIStyle.uasset']:
        target=backup/relative;target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():shutil.copy2(P/relative,target)
    theme=unreal.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle');assert theme
    theme.set_editor_property('skill_frame_size',20.)
    assert unreal.EditorAssetLibrary.save_loaded_asset(theme,False)
    assert unreal.ARRunUIAuthoringLibrary.apply_left_hud_layout()
    R['saved']=['/Game/Game/UI/Styles/DA_RunUIStyle','/Game/Game/UI/Widgets/WBP_RunHUD']
    for family in ('SealedCaliburn','Caliburn','Excalibur'):
        da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family);assert da
        R['weapons'].append({'family':family,'snapshot':unreal.ARRunUIAuthoringLibrary.definition_gameplay_snapshot(da),
          'states':[str(x) for x in da.get_editor_property('ui_state_display_definitions')]})
    for role in ('Runtime','OwnerEffects','Attack'):
        bp=unreal.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/'+('Core/BP_Excalibur_Runtime' if role=='Runtime' else 'Actors/BP_Excalibur_'+role))
        if not bp:continue
        for graph in unreal.BlueprintEditorLibrary.list_graphs(bp):
            if any(t in graph.get_name().lower() for t in ('ui','charge','liberation')):
                R['graphs'].append({'role':role,'name':graph.get_name(),'nodes':[str(unreal.BlueprintEditorLibrary.get_node_title(n)) for n in unreal.BlueprintGraphEditor.get_graph_editor(graph).list_all_nodes()]})
    R['success']=True
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    (O/(os.environ.get('AR_UI_RUN_NAME','LeftHUDApply')+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
