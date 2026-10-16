"""Presentation-only hand contact finalizer; preserve approved idle and skill graphs."""
import json, sys, shutil, hashlib, traceback, unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
from bp_authoring import *
OUT=P/'Saved/ExcaliburHands_20261016';OUT.mkdir(parents=True,exist_ok=True)
TARGET=P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def signature(gr):
 return sorted(json.dumps({'id':n.get_name(),'class':n.get_class().get_name(),'pins':sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(l.get_owning_node().get_name()+'.'+str(l.get_pin_name()) for l in p.list_connected_pins())) for p in n.list_all_pins())},sort_keys=True) for n in G.get_graph_editor(gr).list_all_nodes())
def finalizer(asset,name,extra):
 ed=G.get_graph_editor_by_name(asset,name)
 if any(str(n.get_node_title()).replace(' ','')==extra for n in ed.list_all_nodes()):return
 entry=ed.find_graph_entry_pin();old=list(entry.list_connected_pins());entry.break_pin_links()
 seq=ed.create_node_from_name('Utilities|FlowControl|Sequence',unreal.Vector2D(),[]) or ed.create_node_from_name('Utilities|FlowControl|시퀀스',unreal.Vector2D(),[])
 need(seq,'Sequence');need(entry.try_create_connection(seq.find_input_pin('execute')),'Entry')
 for pin in old:need(seq.find_output_pin('then_0').try_create_connection(pin),'Preserve execution')
 call=ed.add_call_function_node(function_path('Visual',extra));need(seq.find_output_pin('then_1').try_create_connection(call.find_input_pin('execute')),'Finalizer')
def main():
 need((OUT/'audit.json').exists(),'Read-only audit first')
 backup=OUT/'Before';backup.mkdir(exist_ok=True)
 need(not (OUT/'patch.json').exists(),'Completed patch exists; do not overwrite baseline')
 if not (backup/TARGET.name).exists():shutil.copy2(TARGET,backup/TARGET.name)
 protected={str(p):sha(p) for d in ['Source','Config','Content'] for p in (P/d).rglob('*') if p.is_file() and p!=TARGET}
 for p in [P/'유물_작업검증.md',P/'VERSION']:protected[str(p)]=sha(p)
 asset=bp('Visual');before={g.get_name():signature(g) for g in B.list_graphs(asset)}
 for name in ['UpdateActionGripHand','ClearGripHand']:
  if name not in before:G.create_and_edit_function_graph(asset,name)
 compile_bp(asset)
 g=Graph(asset,'ClearGripHand');g.engine('SceneComponent.SetVisibility',self=g.get('IdleGripHand'),bNewVisibility=False,bPropagateToChildren=False)
 # The existing idle finalizer hides first and restores normal attack priorities.
 # New finalizer runs strictly after it, after all original VFX/pose work.
 g=Graph(asset,'UpdateActionGripHand');kind=g.get('MotionKind');t=g.get('MotionTime')
 g.branch(g.no(g.eq(kind,0)))
 g.method('Visual','ClearGripHand')
 g.branch(g.no(g.get('EffectOnly')));g.branch(g.valid(g.owner()));g.branch(g.no(g.get('Returning')))
 ex=g.get('Execution');g.branch(g.valid(ex));g.branch(g.no(g.get('Finished',ex,'Attack')))
 held=g.eq(kind,1)
 for code in [2,3,11,12,13,21,31]:held=g.math('BooleanOR',A=held,B=g.eq(kind,code))
 held=g.math('BooleanOR',A=held,B=g.yes(g.eq(kind,14),g.lt(t,.6)))
 held=g.math('BooleanOR',A=held,B=g.yes(g.eq(kind,32),g.lt(t,3.25)))
 g.branch(g.yes(g.ge(t,0),held))
 blade=g.get('Blade');hand=g.get('IdleGripHand');g.branch(V(g.engine('SceneComponent.IsVisible',self=blade)))
 g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=hand,NewTranslucentSortPriority=11)
 g.engine('SceneComponent.K2_SetWorldLocation',self=hand,NewLocation=g.vadd(V(g.engine('SceneComponent.K2_GetComponentLocation',self=blade)),g.math('MakeVector',Z=.05)),bSweep=False,bTeleport=True)
 g.engine('SceneComponent.K2_SetWorldRotation',self=hand,NewRotation=V(g.engine('SceneComponent.K2_GetComponentRotation',self=blade)),bSweep=False,bTeleport=True)
 g.engine('SceneComponent.SetWorldScale3D',self=hand,NewScale=V(g.engine('SceneComponent.K2_GetComponentScale',self=blade)))
 g.engine('SceneComponent.SetVisibility',self=hand,bNewVisibility=True,bPropagateToChildren=False)
 finalizer(asset,'UpdateBlade','UpdateActionGripHand');finalizer(asset,'BeginReturn','ClearGripHand')
 compile_bp(asset)
 allowed=['UpdateBlade','BeginReturn','UpdateActionGripHand','ClearGripHand']
 changed=[g.get_name() for g in B.list_graphs(asset) if g.get_name() in before and g.get_name() not in allowed and signature(g)!=before[g.get_name()]]
 need(not changed,'Unrelated graph changes '+str(changed));save(asset)
 changed_files=[p for p,h in protected.items() if sha(Path(p))!=h];need(not changed_files,'Protected file changes '+str(changed_files))
 (OUT/'patch.json').write_text(json.dumps({'success':True,'changed_asset':str(TARGET.relative_to(P)),'changed_graphs':allowed,'unchanged_old_graphs':sum(g not in allowed for g in before),'protected_files':protected,'unexpected_graph_changes':changed,'held_kinds':[1,2,3,11,12,13,21,31],'released_windows':{'14':'hide from .6; return blend hidden','32':'hide from 3.25; remote return hidden'},'new_assets':0,'player_gameplay_idle_unchanged':True},ensure_ascii=False,indent=2),encoding='utf-8')
 unreal.log('EXCALIBUR_ACTION_HANDS_PATCH_OK')
 # Clear transient editor map/tool state before normal shutdown; no map save.
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
try:main()
except Exception:
 (OUT/'patch_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
