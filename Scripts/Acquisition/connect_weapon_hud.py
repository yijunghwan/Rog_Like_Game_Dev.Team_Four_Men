"""Presentation-only migration. Gameplay graphs and legacy-player UI are preserved."""
from pathlib import Path
import json,os,shutil,sys,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/AcquisitionUI_20261102';R={'success':False,'saved':[]}
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a

def backup(asset):
    relative=asset.get_path_name().split('.')[0].replace('/Game/','Content/')+'.uasset'
    target=O/'BeforeWeaponHUD'/relative;target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():shutil.copy2(P/relative,target)

def prepend(asset,name,path):
    ed=a.G.get_graph_editor_by_name(asset,name)
    entry=ed.find_graph_entry_pin();old=list(entry.list_connected_pins());a.need(len(old)==1,'Single existing UI entry')
    call=ed.add_call_function_node(path);entry.break_pin_links()
    a.need(entry.try_create_connection(call.find_input_pin('execute')),'New UI call')
    a.need(call.find_output_pin('then').try_create_connection(old[0]),'Original UI chain')

try:
    rt=a.bp('Runtime');fx=a.bp('OwnerEffects');backup(rt);backup(fx)
    a.declare(rt,'PublishRunHUDState');a.compile_bp(rt)
    g=a.Graph(rt,'PublishRunHUDState')
    g.api('ARLoadoutItemInstance.SetItemUIState',StateId='(TagName="Item.State.Excalibur.Lightning")',
          CurrentValue=g.get('Lightning'),MaximumValue=g.get('MaximumLightning'))
    g.branch(g.get('HasMagicSwords'))
    g.api('ARLoadoutItemInstance.SetItemUIState',StateId='(TagName="Item.State.Excalibur.MagicSwords")',
          CurrentValue=g.array_length(g.get('HeldSwords')),MaximumValue=4)
    g.result();a.compile_bp(rt)
    # Resolve the engine's current title from an actual call node for idempotent migration.
    ed=a.G.get_graph_editor_by_name(rt,'PublishUIState')
    marker=ed.add_call_function_node(a.function_path('Runtime','PublishRunHUDState'))
    signature=str(a.B.get_node_title(marker))
    ed.remove_nodes([marker])
    if not any(n.get_class().get_name()=='K2Node_CallFunction' and str(a.B.get_node_title(n))==signature for n in ed.list_all_nodes()):
        prepend(rt,'PublishUIState',a.function_path('Runtime','PublishRunHUDState'))
    ed=a.G.get_graph_editor_by_name(fx,'UpdateStateUI')
    # The branch only prevents the old viewport widget on players using the new host.
    marker=ed.add_call_function_node('/Script/Action_RogueLike.ARRunUIComponent.UsesRunHUD')
    signature=str(a.B.get_node_title(marker));ed.remove_nodes([marker])
    if not any(n.get_class().get_name()=='K2Node_CallFunction' and str(a.B.get_node_title(n))==signature for n in ed.list_all_nodes()):
        entry=ed.find_graph_entry_pin();old=list(entry.list_connected_pins());a.need(len(old)==1,'Legacy UI entry')
        getter=ed.add_get_member_variable_node('Player')
        check=ed.add_call_function_node('/Script/Action_RogueLike.ARRunUIComponent.UsesRunHUD');a.put(check,'Actor',a.V(getter,'Player'))
        branch=ed.add_branch_node();a.put(branch,'Condition',a.V(check))
        entry.break_pin_links();a.need(entry.try_create_connection(branch.find_input_pin('execute')),'Legacy UI guard')
        a.need(branch.find_output_pin('else').try_create_connection(old[0]),'Legacy player unchanged')
    for asset in (rt,fx):a.compile_bp(asset);a.save(asset);R['saved'].append(asset.get_path_name())
    for family in ('SealedCaliburn','Caliburn','Excalibur'):
        da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family);assert da;backup(da)
        da.set_editor_property('run_hud_hidden_skills',{'BasicAttack'})
        da.set_editor_property('run_hud_resource_skills',{'SwordThrow'})
        defs=list(da.get_editor_property('ui_state_display_definitions'))
        for suffix,label,icon,maxslots in [('Lightning','격렬한 벼락',a.ART+'/Textures/T_lightning_icon_v02_32x32',6),
                                          ('MagicSwords','보유 마법검',a.ART+'/Textures/T_throw_icon_v02_32x32',4)]:
            if suffix=='MagicSwords' and family=='SealedCaliburn':continue
            tag=unreal.GameplayTag();assert tag.import_text('(TagName="Item.State.Excalibur.'+suffix+'")')
            existing=next((d for d in defs if unreal.GameplayTagLibrary.get_tag_name(d.state_id)==unreal.GameplayTagLibrary.get_tag_name(tag)),None)
            if existing is not None:
                if 'T_service_stat' in str(existing.icon):existing.set_editor_property('icon',unreal.load_asset(icon))
                continue
            d=unreal.ARUIStateDisplayDefinition()
            for key,value in [('state_id',tag),('display_name',label),('icon',unreal.load_asset(icon)),
                              ('display_type',unreal.ARItemUIStateDisplayType.SMALL_STACK),('max_display_slots',maxslots)]:d.set_editor_property(key,value)
            defs.append(d)
        da.set_editor_property('ui_state_display_definitions',defs);a.save(da);R['saved'].append(da.get_path_name())
    R['success']=True
except Exception:
    R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    (O/'weapon_hud_connect.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    (O/(os.environ.get('AR_UI_RUN_NAME','WeaponHUD')+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
