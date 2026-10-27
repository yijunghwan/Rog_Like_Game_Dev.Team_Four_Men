"""Add one guaranteed existing Excalibur pickup to the example start room only."""
import hashlib,json,traceback
from pathlib import Path
import unreal

ROOT='/Game/Game/Maps'
PICKUP='/Game/Game/Objects/Items/Weapons/Excalibur/BP_Excalibur_Pickup'
E,B,A=unreal.EditorAssetLibrary,unreal.BlueprintEditorLibrary,unreal.ARMapAuthoringLibrary
OUT=Path(unreal.Paths.project_saved_dir())/'MapMovement_20261027'

def install_start_weapon_reward():
    pickup=unreal.load_class(None,PICKUP+'.BP_Excalibur_Pickup_C')
    assert pickup and unreal.get_default_object(pickup).get_editor_property('ItemDefinition'),'Original Excalibur pickup must have an item definition'
    original=Path(unreal.Paths.project_content_dir())/'Game/Objects/Items/Weapons/Excalibur/BP_Excalibur_Pickup.uasset'
    original_hash=hashlib.sha256(original.read_bytes()).hexdigest()
    path=ROOT+'/Layouts/BP_Layout_Start'
    layout=unreal.load_asset(path) if E.does_asset_exist(path) else E.duplicate_asset(ROOT+'/Layouts/BP_Layout_Common',path)
    assert layout
    placement=A.ensure_map_component(layout,unreal.ARMapPlacementComponent,'StartWeaponReward');assert placement
    placement.set_editor_property('PlacementId','StartExcalibur')
    placement.set_editor_property('ActorClass',pickup)
    placement.set_editor_property('Role',unreal.ARMapActorRole.REWARD)
    placement.set_editor_property('bPersistentState',False)
    placement.set_editor_property('relative_location',unreal.Vector(150,0,40))
    assert A.attach_layout_markers_to_origin(layout)
    B.compile_blueprint(layout)
    assert layout.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE
    assert E.save_loaded_asset(layout,False)
    room=unreal.load_asset(ROOT+'/Data/Rooms/DA_Room_Start_01');assert room and not room.get_editor_property('bUseCombat')
    room.set_editor_property('LayoutClass',B.generated_class(layout))
    assert E.save_loaded_asset(room,False)
    assert hashlib.sha256(original.read_bytes()).hexdigest()==original_hash,'Original weapon pickup changed'
    return {'success':True,'room':room.get_path_name(),'layout':path,'pickup':PICKUP,'position':[150,0,40],'guaranteed':True,'mode':'direct temporary placement; respawns on room revisit','original_pickup_unchanged':True}

if __name__=='__main__':
    try:result=install_start_weapon_reward();unreal.log('START_WEAPON_REWARD_OK')
    except Exception:result={'success':False,'error':traceback.format_exc()};unreal.log_error(result['error'])
    (OUT/'start_reward_creation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    unreal.SystemLibrary.quit_editor()
