"""Retain heated ground beneath original flames, at the full gameplay radius."""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SEarthRework_20261021'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
try:
 a.need((OUT/'visual.json').exists()and not(OUT/'field_surface.json').exists(),'Surface prerequisite/receipt')
 file=P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_GroundField.uasset'
 protected={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()and f!=file}
 dest=OUT/'BeforeSurface'/file.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(file,dest)
 mi=a.TOOLS.create_asset('MI_AAAHeatedField',a.ART+'/Materials',unreal.MaterialInstanceConstant,unreal.MaterialInstanceConstantFactoryNew());a.need(mi,'Field material instance')
 M=unreal.MaterialEditingLibrary;mat=unreal.load_asset(a.ART+'/Materials/M_AAAEarth');M.set_material_instance_parent(mi,mat);a.need(mi.get_editor_property('parent')==mat,'Field parent')
 values=[]
 for name,value in [('Progress',1),('Burst',0)]:
  info=unreal.MaterialParameterInfo();info.set_editor_property('name',name)
  item=unreal.ScalarParameterValue();item.set_editor_property('parameter_info',info);item.set_editor_property('parameter_value',value);values.append(item)
 mi.set_editor_property('scalar_parameter_values',values);M.update_material_instance(mi)
 field=a.bp('GroundField');sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
 handles=sub.k2_gather_subobject_data_for_blueprint(field);root=next(h for h in handles if lib.is_root_component(lib.get_data(h)))
 handle,error=sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root,new_class=unreal.PaperSpriteComponent,blueprint_context=field));a.need(lib.is_handle_valid(handle),'Ground surface '+str(error));a.need(sub.rename_subobject(handle,unreal.Text('AAAGroundSurface')),'Ground surface name')
 part=lib.get_associated_object(lib.get_data(handle));part.set_sprite(unreal.load_asset(a.ART+'/Sprites/S_AAAEarthSurface'));part.set_material(0,mi);part.set_mobility(unreal.ComponentMobility.MOVABLE);part.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION);part.set_editor_property('cast_shadow',False);part.set_editor_property('translucency_sort_priority',-2);part.set_visibility(True);part.set_hidden_in_game(False)
 a.declare(field,'UpdateAAAGroundSurface');a.compile_bp(field)
 g=a.Graph(field,'UpdateAAAGroundSurface');sprite=g.get('AAAGroundSurface');size=g.div(g.get('Radius'),80)
 g.engine('SceneComponent.SetRelativeScale3D',self=sprite,NewScale3D=g.math('MakeVector',X=size,Y=size,Z=size));g.engine('SceneComponent.K2_SetWorldRotation',self=sprite,NewRotation=g.math('MakeRotator',Roll=-90),bSweep=False,bTeleport=True)
 ed=a.G.get_graph_editor_by_name(field,'UpdateFieldVisuals');entry=ed.find_graph_entry_pin();old=list(entry.list_connected_pins());entry.break_pin_links();call=ed.add_call_function_node(a.function_path('GroundField','UpdateAAAGroundSurface'));a.need(entry.try_create_connection(call.find_input_pin('execute')),'Ground surface update')
 for p in old:a.need(call.find_output_pin('then').try_create_connection(p),'Original flame update retained')
 a.compile_bp(field);a.save(mi);a.save(field)
 a.need(all(sha(P/k)==v for k,v in protected.items()),'Surface protected file changed')
 (OUT/'field_surface.json').write_text(json.dumps(dict(success=True,hash=sha(file),newAsset=mi.get_path_name(),protectedFiles=len(protected),protected=protected),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'field_surface_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
