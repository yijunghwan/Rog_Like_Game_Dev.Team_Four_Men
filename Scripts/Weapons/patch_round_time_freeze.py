"""Weapon-only World near-stop during the round recast; preserve all old rules."""
import sys,json,shutil,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir());sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
from bp_authoring import *
dest=P/'Saved/Excalibur032_20261014';backup=dest/'Backup';backup.mkdir(parents=True,exist_ok=True)
effects=bp('OwnerEffects');attack=bp('Attack')
for a in [effects,attack]:
 f=P/'Content'/Path(a.get_path_name().split('.')[0].removeprefix('/Game/')).with_suffix('.uasset')
 if not (backup/f.name).exists():shutil.copy2(f,backup/f.name)
def prefix(asset,fn,role,extra):
 ed=G.get_graph_editor_by_name(asset,fn)
 need(ed,'Existing '+fn)
 if any(str(n.get_node_title()).replace(' ','').lower()==extra.lower() for n in ed.list_all_nodes()):return
 pin=ed.find_graph_entry_pin();links=list(pin.list_connected_pins());pin.break_pin_links()
 call=ed.add_call_function_node(function_path(role,extra));need(pin.try_create_connection(call.find_input_pin('execute')),'Entry '+fn)
 for p in links:need(call.find_output_pin('then').try_create_connection(p),'Preserve '+fn)
variable(effects,'RoundTimeFrozen','bool');variable(effects,'RoundPreviousWorldRate','real','1')
for a,name in [(effects,'BeginRoundTimeFreeze'),(effects,'EndRoundTimeFreeze'),(attack,'ApplyRoundTimeFreeze')]:
 if not any(gr.get_name()==name for gr in B.list_graphs(a)):G.create_and_edit_function_graph(a,name)
compile_bp(effects);compile_bp(attack)
g=Graph(effects,'BeginRoundTimeFreeze');g.branch(g.get('Inherited'));g.branch(g.no(g.get('RoundTimeFrozen')))
g.set('RoundPreviousWorldRate',V(g.api('ARTimeBlueprintLibrary.GetTimeGroupRate',TimeGroup='World')))
change=g.api('ARTimeBlueprintLibrary.SetTimeGroupRate',TimeGroup='World',Rate=.001);g.set('RoundTimeFrozen',V(change))
g=Graph(effects,'EndRoundTimeFreeze');g.branch(g.get('RoundTimeFrozen'));g.set('RoundTimeFrozen',False)
g.api('ARTimeBlueprintLibrary.SetTimeGroupRate',TimeGroup='World',Rate=g.get('RoundPreviousWorldRate'))
g=Graph(attack,'ApplyRoundTimeFreeze');g.branch(g.valid(g.get('Effects')));g.method('OwnerEffects','BeginRoundTimeFreeze',target=g.get('Effects'))
prefix(attack,'InitializeRound','Attack','ApplyRoundTimeFreeze')
# The existing completion, cancellation, death, unregister and EndPlay paths all
# end inheritance. Unfreeze even before its inherited-state guard, then let its
# original restoration return from inheritance speed to the pre-buff world rate.
prefix(effects,'EndInheritance','OwnerEffects','EndRoundTimeFreeze')
for a in [effects,attack]:compile_bp(a);save(a)
(dest/'freeze_patch.json').write_text(json.dumps({'success':True,'rate':.001,'changed':[effects.get_path_name(),attack.get_path_name()],'player_rate_changed':False,'original_inheritance_rate_preserved':True,'restoration':'EndRoundTimeFreeze then existing EndInheritance restoration'},indent=2),encoding='utf-8')
unreal.log('ROUND_TIME_FREEZE_PATCH_OK')
