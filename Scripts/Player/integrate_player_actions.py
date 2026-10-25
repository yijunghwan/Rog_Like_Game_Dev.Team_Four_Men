"""Presentation-only player/weapon integration. Never rebuild the whole weapon."""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import *
import create_player_pixel as core
OUT=P/'Saved/PlayerActionIntegration_20261018';OUT.mkdir(parents=True,exist_ok=True)
PLAYER='/Game/Game/Objects/Characters/Player/BP_Player_Pixel'
INTERFACE='/Game/Game/Objects/Characters/Player/Animation/BPI_PlayerBodyAnimation'
PROFILE='/Game/Game/Objects/Characters/Player/Animation/BP_BodyAnimationProfile'
EXROOT='/Game/Game/Objects/Items/Weapons/Excalibur'
EXPROFILE=EXROOT+'/DA/DA_ExcaliburBodyAnimation'
ROLES={'Attack':EXROOT+'/Actors/BP_Excalibur_Attack','Visual':EXROOT+'/Actors/BP_Excalibur_Visual','Runtime':EXROOT+'/RunTime/BP_Excalibur_W'}
MOTIONS=['Slash','ReverseSlash','Thrust','Plant','Charge','Cast']

def snapshot():
 path=OUT/'before.json'
 if path.exists():return
 files={str(f.relative_to(P)).replace('\\','/'):hashlib.sha256(f.read_bytes()).hexdigest() for root in ['Content','Config','Source'] for f in(P/root).rglob('*')if f.is_file()}
 path.write_text(json.dumps(files,indent=2),encoding='utf-8')
 for asset in [PLAYER,INTERFACE,*ROLES.values()]:
  rel=Path('Content')/ (asset.removeprefix('/Game/')+'.uasset');dest=OUT/'Before'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(P/rel,dest)

def field(bp,name,typ,default='',editable=False):
 if name not in B.list_member_variable_names(bp,False):variable(bp,name,typ,default)
 B.set_blueprint_variable_instance_editable(bp,name,editable)

def function(bp,name,inputs=None,outputs=None):
 if not B.find_graph(bp,name):declare(bp,name,inputs,outputs)

def object_type(cls):return B.get_object_reference_type(cls)
def self_value(g):return V(g.action('Variables|셀프레퍼런스가져오기'),'self')
def reject(g,ok,**result):
 no=g.branch(ok);yes=g.cursor;g.at(no);g.result(**result);g.at(yes)

def insert_after(g,node,call):
 tail=pin(node,'then',True);links=list(tail.list_connected_pins());tail.break_pin_links();need(tail.try_create_connection(pin(call,'execute')),'Insert exec')
 for p in links:need(pin(call,'then',True).try_create_connection(p),'Reconnect exec')

def prepend(bp,name,helper,**args):
 ed=G.get_graph_editor(B.find_graph(bp,name));entries=[n for n in ed.list_all_nodes()if n.get_class().get_name()in['K2Node_FunctionEntry','K2Node_Event']]
 need(len(entries)==1,'Single entry '+name)
 # Don't duplicate integration hooks on a repeated run.
 for n in ed.list_all_nodes():
  if helper in str(n.get_node_title()):return
 g=object.__new__(Graph);g.bp=bp;g.name=name;g.ed=ed;g.entry=entries[0];g.cursor=None;g.used_result=False
 node=ed.add_call_function_node(B.generated_class(bp).get_path_name()+'.'+helper)
 for key,value in args.items():put(node,key,V(entries[0],value)if isinstance(value,str)and value.startswith('INPUT:')else value)
 insert_after(g,entries[0],node)

def interface_call(g,iface,name,target,**args):
 # The interface call node is created as a message by the action menu.
 path=B.generated_class(iface).get_path_name()+'.'+name
 n=g.ed.add_call_function_node(path)
 # add_call_function_node understands interface functions on this engine.
 return g.node(n,self=target,**args)

def profile_assets(player):
 profile=A.load_asset(PROFILE)
 if profile and A.load_asset(EXPROFILE):return profile,A.load_asset(EXPROFILE)
 if not profile:profile=B.create_blueprint_asset_with_parent(PROFILE,unreal.PrimaryDataAsset)
 need(profile,'Body animation profile class');compile_bp(profile)
 field(profile,'ProfileId','name','None',True)
 for name in MOTIONS:field(profile,'Frames_'+name,'array:flipbook','',True)
 function(profile,'GetMotionFlipbook',{'Motion':'name','DirectionIndex':'int'},{'Flipbook':'flipbook'})
 compile_bp(profile)
 g=Graph(profile,'GetMotionFlipbook')
 for name in MOTIONS:
  other=g.branch(g.nameeq(g.input('Motion'),name));array=g.get('Frames_'+name);length=V(g.engine('KismetArrayLibrary.Array_Length',TargetArray=array))
  valid=g.yes(g.ge(g.input('DirectionIndex'),0),g.lt(g.input('DirectionIndex'),length));reject(g,valid,Flipbook='None');g.result(Flipbook=g.arrayget(array,g.input('DirectionIndex')));g.at(other)
 g.result(Flipbook='None');compile_bp(profile);save(profile)
 definition=A.load_asset(EXPROFILE)
 if not definition:
  factory=unreal.DataAssetFactory();factory.set_editor_property('data_asset_class',B.generated_class(profile))
  definition=unreal.AssetToolsHelpers.get_asset_tools().create_asset('DA_ExcaliburBodyAnimation',EXROOT+'/DA',unreal.DataAsset,factory)
 need(definition,'Excalibur animation profile data')
 definition.set_editor_property('ProfileId','Excalibur')
 cdo=unreal.get_default_object(B.generated_class(player))
 for name in MOTIONS:definition.set_editor_property('Frames_'+name,cdo.get_editor_property('Frames_'+name))
 save(definition);return profile,definition

def player_integration():
 bp=A.load_asset(PLAYER);inter=A.load_asset(INTERFACE);need(A.get_metadata_tag(bp,'PlayerPixelRevision')==core.REV,'Expected v04 player')
 profile,definition=profile_assets(bp);profile_type=object_type(B.generated_class(profile));source_type=object_type(unreal.ARLoadoutItemInstance.static_class())
 specs=[
  ('GetBodyFacingDirection',{}, {'Direction':'vector'}),
  ('RequestWeaponBodyAnimation',{'SourceWeapon':source_type,'Profile':profile_type,'Motion':'name','Direction':'vector','Duration':'real','ActionHandle':'ARActionHandle','Loop':'bool'},{'Accepted':'bool','RequestSerial':'int64'}),
  ('StopWeaponBodyAnimation',{'SourceWeapon':source_type,'ActionHandle':'ARActionHandle','RequestSerial':'int64'},{'Stopped':'bool'})]
 for name,ins,outs in specs:function(inter,name,ins,outs)
 compile_bp(inter)
 compile_bp(bp)
 for name,ins,outs in specs:
  if not B.find_graph(bp,name):need(B.add_function_override(bp,name),'Implement interface override '+name)
 for name,typ,default in [('MovementFacing','vector','(X=-1,Y=0,Z=0)'),('RequestProfile',profile_type,'None'),('RequestSourceWeapon',source_type,'None'),('WeaponRequestSerial','int64','0'),('RequestFinishAfterEnd','bool','false')]:field(bp,name,typ,default)
 function(bp,'UpdateMovementFacing');function(bp,'ValidateWeaponBodyRequest');compile_bp(bp)
 if A.get_metadata_tag(bp,'BodyInterfaceStage')!='v1':
  A.set_metadata_tag(bp,'BodyInterfaceStage','v1');save(inter);save(bp)
  (OUT/'interface_stage.json').write_text(json.dumps({'saved':True,'requiresFreshProcess':True}),encoding='utf-8')
  return None
 core.build_functions(bp);core.build_state(bp);core.build_events(bp)
 # A detached visual tail must not survive unequip, owner loss or profile loss.
 g=Graph(bp,'ValidateWeaponBodyRequest');other=g.branch(g.yes(g.get('RequestActive'),g.valid(g.get('RequestProfile'))));source=g.get('RequestSourceWeapon')
 invalid=g.branch(g.valid(source));registered=V(g.api('ARLoadoutItemInstance.IsRegistered',self=source));owner=V(g.api('ARLoadoutItemInstance.GetItemOwner',self=source));ok=g.yes(registered,g.math('EqualEqual_ObjectObject',A=owner,B=self_value(g)));bad=g.branch(ok);g.result();g.at(bad);g.set('RequestActive',False);g.result();g.at(invalid);g.set('RequestActive',False);g.result();g.at(other);g.result()
 prepend(bp,'ResolveBodyPresentation','ValidateWeaponBodyRequest')
 # Base request clears prior source/profile only after its checks passed.
 ed=G.get_graph_editor(B.find_graph(bp,'RequestBodyAnimation'));set_active=next(n for n in ed.list_all_nodes()if n.get_class().get_name()=='K2Node_VariableSet'and n.find_input_pin('RequestActive').is_valid())
 g=object.__new__(Graph);g.bp=bp;g.name='ResetBodyRequestSource';g.ed=ed;g.cursor=None;g.used_result=False
 incoming=list(pin(set_active,'execute').list_connected_pins());pin(set_active,'execute').break_pin_links()
 first=g.set('RequestProfile','None');g.cursor=V(first,'then');g.set('RequestSourceWeapon','None');last=g.set('RequestFinishAfterEnd',False)
 for p in incoming:need(p.try_create_connection(pin(first,'execute')),'Source reset before accepted request')
 need(pin(last,'then',True).try_create_connection(pin(set_active,'execute')),'Resume accepted request')
 # Profile data is only consulted for the current weapon request.
 g=Graph(bp,'FindBodyFlipbook');other=g.branch(g.yes(g.yes(g.get('RequestActive'),g.valid(g.get('RequestProfile'))),g.nameeq(g.input('Motion'),g.get('RequestedMotion'))))
 clip=V(g.call(B.generated_class(profile).get_path_name()+'.GetMotionFlipbook',self=g.get('RequestProfile'),Motion=g.input('Motion'),DirectionIndex=g.input('DirectionIndex')),'Flipbook');g.result(Flipbook=clip);g.at(other)
 for name in ['Idle','Run','Roll','Death',*MOTIONS,'Stagger','HitCape']:
  other=g.branch(g.nameeq(g.input('Motion'),name));index=0 if name=='Death'else g.math('Clamp',Value=g.input('DirectionIndex'),Min=0,Max=7);g.result(Flipbook=g.arrayget(g.get('Frames_'+name),index));g.at(other)
 g.result(Flipbook=g.arrayget(g.get('Frames_Idle'),4))
 g=Graph(bp,'GetBodyFacingDirection');other=g.branch(g.get('RollVisualActive'));g.result(Direction=g.get('RollDirection'));g.at(other);other=g.branch(g.get('RequestActive'));g.result(Direction=g.get('RequestDirection'));g.at(other);g.result(Direction=g.get('MovementFacing'))
 g=Graph(bp,'RequestWeaponBodyAnimation');reject(g,g.yes(g.valid(g.input('SourceWeapon')),g.valid(g.input('Profile'))),Accepted=False,RequestSerial=0)
 source_owner=V(g.api('ARLoadoutItemInstance.GetItemOwner',self=g.input('SourceWeapon')));registered=V(g.api('ARLoadoutItemInstance.IsRegistered',self=g.input('SourceWeapon')));reject(g,g.yes(registered,g.math('EqualEqual_ObjectObject',A=source_owner,B=self_value(g))),Accepted=False,RequestSerial=0)
 clip=V(g.call(B.generated_class(profile).get_path_name()+'.GetMotionFlipbook',self=g.input('Profile'),Motion=g.input('Motion'),DirectionIndex=g.direction(g.input('Direction'))),'Flipbook');reject(g,g.valid(clip),Accepted=False,RequestSerial=0)
 accepted=V(g.own('RequestBodyAnimation',Motion=g.input('Motion'),Direction=g.input('Direction'),Duration=g.input('Duration'),ActionHandle=g.input('ActionHandle'),Loop=g.input('Loop')),'Accepted');reject(g,accepted,Accepted=False,RequestSerial=0)
 g.set('RequestProfile',g.input('Profile'));g.set('RequestSourceWeapon',g.input('SourceWeapon'));g.set('WeaponRequestSerial',g.math('Add_Int64Int64',A=g.get('WeaponRequestSerial'),B=1))
 # Short casting finish is visual only; cancellation still clears it immediately.
 tail=g.yes(g.nameeq(g.input('Motion'),'Cast'),g.yes(g.gt(g.input('Duration'),0),g.yes(g.le(g.input('Duration'),.4)if hasattr(g,'le')else g.no(g.gt(g.input('Duration'),.4)),g.no(g.input('Loop')))))
 g.set('RequestFinishAfterEnd',tail)
 # Duration zero uses this weapon's selected clip, not the base body's clip.
 explicit=g.branch(g.gt(g.input('Duration'),0));g.own('UpdateBodyPresentation');g.result(Accepted=True,RequestSerial=g.get('WeaponRequestSerial'));g.at(explicit);g.set('RequestDuration',V(g.engine('PaperFlipbook.GetTotalDuration',self=clip)));g.own('UpdateBodyPresentation');g.result(Accepted=True,RequestSerial=g.get('WeaponRequestSerial'))
 g=Graph(bp,'StopWeaponBodyAnimation');same=g.yes(g.math('EqualEqual_ObjectObject',A=g.input('SourceWeapon'),B=g.get('RequestSourceWeapon')),g.yes(g.samehandle(g.input('ActionHandle'),g.get('RequestHandle')),g.math('EqualEqual_Int64Int64',A=g.input('RequestSerial'),B=g.get('WeaponRequestSerial'))));reject(g,g.yes(g.get('RequestActive'),same),Stopped=False);stopped=V(g.own('StopBodyAnimation',ActionHandle=g.input('ActionHandle')),'Stopped');g.result(Stopped=stopped)
 compile_bp(bp);A.set_metadata_tag(bp,'BodyActionIntegration','v1-20261018');save(inter);save(bp)
 return bp,inter,profile,definition

def main():
 inter=A.load_asset(INTERFACE);probe_asset=A.load_asset(ROLES['Attack']);probe_graph=G.create_and_edit_function_graph(probe_asset,'TransientBodyMessageProbe')
 probe_node=probe_graph.add_call_function_node(B.generated_class(inter).get_path_name()+'.GetBodyFacingDirection')
 (OUT/'message_api.txt').write_text(str(probe_node.get_class().get_name())+'\n'+str([str(p.get_pin_name())for p in probe_node.list_all_pins()])+'\n'+str(probe_graph.add_call_function_node.__doc__)+'\n'+str(probe_graph.retarget_node_class.__doc__),encoding='utf-8')
 B.remove_graph(probe_asset,B.find_graph(probe_asset,'TransientBodyMessageProbe'))
 snapshot();result=player_integration()
 if result is None:return
 bp,inter,profile,definition=result
 (OUT/'player_build.json').write_text(json.dumps({'success':True,'player':PLAYER,'profileClass':PROFILE,'excaliburProfile':EXPROFILE,'weaponPatched':False},indent=2),encoding='utf-8')
 # Reflection details for safe interface messages in the weapon patch phase.
 probe=G.get_graph_editor(B.find_graph(bp,'GetBodyFacingDirection'))
 (OUT/'message_api.txt').write_text(str(probe.add_call_function_node.__doc__)+'\n'+str(probe.retarget_node_class.__doc__),encoding='utf-8')

if __name__=='__main__':
 try:main()
 except Exception:
  (OUT/'integration_failed.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
