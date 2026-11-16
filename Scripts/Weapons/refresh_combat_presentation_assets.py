from pathlib import Path
P=Path(__file__).resolve().parents[2]
for name in ['import_v22_wind.py','setup_combat_presentation_test.py']:
 f=P/'Scripts/Weapons'/name
 exec(compile(f.read_text(encoding='utf-8'),str(f),'exec'),{'__file__':str(f)})
import unreal as u
bp=u.load_asset('/Game/Game/Tests/Blueprints/BP_CombatTestDummy');c=u.get_default_object(u.BlueprintEditorLibrary.generated_class(bp));c.get_component_by_class(u.ARDamageNumberComponent).set_editor_property('profile',u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation'));u.EditorAssetLibrary.save_loaded_asset(bp,False)
