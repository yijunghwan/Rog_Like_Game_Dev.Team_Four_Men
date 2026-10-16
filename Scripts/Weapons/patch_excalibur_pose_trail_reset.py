"""Clear only outgoing pose trails before starting the next weapon action."""
import sys,json,shutil,hashlib,traceback,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
from bp_authoring import *
OUT=P/'Saved/ExcaliburTrailDeath_20261016';OUT.mkdir(parents=True,exist_ok=True)
TARGET=P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def signature(gr):
 return sorted(json.dumps({'name':n.get_name(),'class':n.get_class().get_name(),'pins':sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(l.get_owning_node().get_name()+'.'+str(l.get_pin_name()) for l in p.list_connected_pins())) for p in n.list_all_pins())},sort_keys=True) for n in G.get_graph_editor(gr).list_all_nodes())
try:
 need(not (OUT/'trail_patch.json').exists(),'Completed patch receipt exists')
 protected={str(p):sha(p) for base in ['Source','Config','Content'] for p in (P/base).rglob('*') if p.is_file() and p!=TARGET}
 for p in [P/'VERSION',P/'유물_작업검증.md']:protected[str(p)]=sha(p)
 backup=OUT/'Before'/TARGET.name;backup.parent.mkdir(parents=True,exist_ok=True)
 if backup.exists():need(sha(backup)==sha(TARGET),'Preserve existing backup')
 else:shutil.copy2(TARGET,backup)
 asset=bp('Visual');before={gr.get_name():signature(gr) for gr in B.list_graphs(asset)}
 need('ClearPoseTrails' not in before,'Unexpected preexisting clear function')
 declare(asset,'ClearPoseTrails');compile_bp(asset)
 g=Graph(asset,'ClearPoseTrails')
 for name in ['Trail','SecondTrail','ThrustWind']:
  g.engine('SceneComponent.SetVisibility',self=g.get(name),bNewVisibility=False,bPropagateToChildren=False)
 ed=G.get_graph_editor_by_name(asset,'BeginPose');entry=ed.find_graph_entry_pin();old=list(entry.list_connected_pins());need(len(old)==1,'Single existing pose entry continuation')
 entry.break_pin_links();call=ed.add_call_function_node(function_path('Visual','ClearPoseTrails'))
 need(entry.try_create_connection(call.find_input_pin('execute')),'New pose clear entry')
 for pin in old:need(call.find_output_pin('then').try_create_connection(pin),'Preserve original pose capture and giant cleanup')
 compile_bp(asset)
 unexpected=[gr.get_name() for gr in B.list_graphs(asset) if gr.get_name() in before and gr.get_name()!='BeginPose' and signature(gr)!=before[gr.get_name()]]
 need(not unexpected,'Unrelated graph changes '+str(unexpected));save(asset)
 need(all(sha(Path(p))==h for p,h in protected.items()),'Protected file changes')
 (OUT/'trail_patch.json').write_text(json.dumps({'success':True,'changed_asset':str(TARGET.relative_to(P)),'hash':sha(TARGET),'changed_graphs':['BeginPose','ClearPoseTrails'],'unchanged_graphs':len(before)-1,'protected_files':protected,'cleared':['Trail','SecondTrail','ThrustWind'],'independent_effect_actors_untouched':True,'gameplay_unchanged':True},ensure_ascii=False,indent=2),encoding='utf8')
 unreal.log('EXCALIBUR_POSE_TRAIL_PATCH_OK')
except Exception:
 (OUT/'trail_patch_error.txt').write_text(traceback.format_exc(),encoding='utf8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
