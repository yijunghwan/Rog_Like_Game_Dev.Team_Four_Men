"""Reload/compile integration assets and audit protected files/weapon nodes, no saves."""
import hashlib,json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import *
import integrate_player_actions as integration
OUT=P/'Saved/PlayerActionIntegration_20261018'
report={'success':False,'checks':[]}
def check(ok,label,detail=None):
 report['checks'].append(dict(name=label,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(label+' '+str(detail))
try:
 for path in [integration.PROFILE,integration.INTERFACE,integration.PLAYER,*integration.ROLES.values()]:
  bp=A.load_asset(path);compile_bp(bp);check(True,'Reload/compile '+path)
 player=unreal.get_default_object(B.generated_class(A.load_asset(integration.PLAYER)))
 check(abs(player.get_component_by_class(unreal.CharacterMovementComponent).get_editor_property('plane_constraint_origin').z-98)<.01,'Movement plane Z98 retained')
 for role,path in integration.ROLES.items():
  bp=A.load_asset(path);messages=[]
  for graph in B.list_graphs(bp):
   for node in G.get_graph_editor(graph).list_all_nodes():
    if node.get_class().get_name()=='K2Node_Message':messages.append(str(node.get_node_title()))
  check(bool(messages),'Real BPI messages in '+role,messages)
 check(unreal.get_default_object(B.generated_class(A.load_asset(integration.ROLES['Attack']))).get_editor_property('BodyAnimationProfile')==A.load_asset(integration.EXPROFILE),'Attack profile default saved')
 old=A.load_asset('/Game/Game/Tests/Player/BP_test_Player')
 check(not unreal.SystemLibrary.does_implement_interface(unreal.get_default_object(B.generated_class(old)),B.generated_class(A.load_asset(integration.INTERFACE))),'Old test pawn still has no new BPI dependency')
 # Original attack graph nodes, types, pin values are preserved. Only exec wiring
 # at narrow entry hooks changes; visual native aim getter is deliberately replaced.
 before_graphs=json.loads((OUT/'inspection.json').read_text(encoding='utf-8'))['blueprints']
 original_count=0
 for role,data in before_graphs.items():
  bp=A.load_asset(integration.ROLES[role])
  for name,nodes in data['graphs'].items():
   graph=B.find_graph(bp,name);check(bool(graph),'Original graph retained '+role+'.'+name)
   actual={n.get_name():n for n in G.get_graph_editor(graph).list_all_nodes()}
   for oldnode in nodes:
    if role=='Visual'and name=='UpdateBlade'and oldnode['title'].replace(' ','')=='GetAimDirection':continue
    node=actual.get(oldnode['id']);check(bool(node),'Original node retained '+role+'.'+name+'.'+oldnode['id'])
    check(node.get_class().get_name()==oldnode['type'],'Original node class retained '+role+'.'+name+'.'+oldnode['id'])
    pins={str(pp.get_pin_name()):pp for pp in node.list_all_pins()}
    for pp in oldnode['pins']:
     p=pins.get(pp['name'])
     check(p is not None and str(p.get_pin_value())==pp['value'],'Original pin value retained '+role+'.'+name+'.'+oldnode['id']+'.'+pp['name'])
    original_count+=1
 report['originalWeaponNodesRetained']=original_count
 before=json.loads((OUT/'before.json').read_text(encoding='utf-8'))
 current={str(f.relative_to(P)).replace('\\','/'):hashlib.sha256(f.read_bytes()).hexdigest()for root in ['Content','Config','Source']for f in(P/root).rglob('*')if f.is_file()}
 changed=[k for k,v in before.items()if current.get(k)!=v];added=[k for k in current if k not in before]
 allowed={str(Path('Content')/(path.removeprefix('/Game/')+'.uasset')).replace('\\','/')for path in [integration.PLAYER,integration.INTERFACE,*integration.ROLES.values(),integration.PROFILE,integration.EXPROFILE]}
 allowed.update(['Source/Action_RogueLikeEditor/Public/ARPlayerPixelAuthoringLibrary.h','Source/Action_RogueLikeEditor/Private/ARPlayerPixelAuthoringLibrary.cpp','Source/Action_RogueLikeEditor/Action_RogueLikeEditor.Build.cs'])
 check(not(set(changed+added)-allowed),'Only requested assets/editor authoring helper changed',sorted(set(changed+added)-allowed))
 report.update(success=True,changed=changed,added=added,protectedFilesUnchanged=len(before)-len(changed),assetsSaved=False)
except Exception:report['error']=traceback.format_exc()
(OUT/'integration_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
if not report['success']:raise RuntimeError(report.get('error'))
