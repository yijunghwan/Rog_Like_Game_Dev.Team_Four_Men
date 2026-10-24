"""Add narrowly-scoped body-animation calls to saved Excalibur BPs."""
import json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import *
import integrate_player_actions as integration
OUT=P/'Saved/PlayerActionIntegration_20261018'
inter=A.load_asset(integration.INTERFACE);definition=A.load_asset(integration.EXPROFILE)
assets={role:A.load_asset(path)for role,path in integration.ROLES.items()}

def iface(g,name,target,**args):
    node=unreal.ARPlayerPixelAuthoringLibrary.add_body_animation_message(g.bp,g.name,inter,name)
    need(node,'Interface message '+name)
    return g.node(node,self=target,**args)

def declare(bp,name,inputs=None,outputs=None):integration.function(bp,name,inputs,outputs)
def field(bp,name,typ,default=''):integration.field(bp,name,typ,default)
def equal(g,a,b):return g.math('EqualEqual_IntInt',A=a,B=b)

def build_attack():
    bp=assets['Attack'];profile_type=B.get_object_reference_type(B.generated_class(A.load_asset(integration.PROFILE)))
    for name,typ,default in [('BodyAnimationProfile',profile_type,'None'),('BodyRequestSerial','int64','0'),('BodyPhaseKey','name','None'),('BodyTailAllowed','bool','false')]:field(bp,name,typ,default)
    declare(bp,'EmitOwnerBodyPose',{'Motion':'name','Duration':'real','PhaseKey':'name','Loop':'bool'})
    declare(bp,'SyncOwnerBodyPose');declare(bp,'StopOwnerBodyPose',{'Cancelled':'bool'})
    compile_bp(bp)
    g=Graph(bp,'EmitOwnerBodyPose');other=g.branch(g.nameeq(g.input('PhaseKey'),g.get('BodyPhaseKey')));g.result();g.at(other)
    g.set('BodyPhaseKey',g.input('PhaseKey'))
    node=iface(g,'RequestWeaponBodyAnimation',g.get('Player'),SourceWeapon=g.get('Runtime'),Profile=g.get('BodyAnimationProfile'),Motion=g.input('Motion'),Direction=g.get('Aim'),Duration=g.input('Duration'),ActionHandle=g.get('ActionHandle'),Loop=g.input('Loop'))
    g.set('BodyRequestSerial',V(node,'RequestSerial'))
    tail=g.yes(V(node,'Accepted'),g.yes(g.nameeq(g.input('Motion'),'Cast'),g.yes(g.gt(g.input('Duration'),0),g.no(g.gt(g.input('Duration'),.4)))))
    g.set('BodyTailAllowed',tail);g.result()
    g=Graph(bp,'SyncOwnerBodyPose');skip=g.branch(g.either(g.get('Finished'),g.get('Committed')));g.result();g.at(skip)
    scale=g.math('FMax',A=g.get('TimeScale'),B=.001);elapsed=g.mul(g.sub(g.now(),g.get('StartTime')),scale);duration=g.div(g.get('EndTime'),scale)
    for kind,motion in [(1,'Slash'),(2,'ReverseSlash'),(3,'Thrust'),(11,'Thrust'),(13,'ReverseSlash'),(21,'Charge'),(31,'Cast'),(32,'Cast')]:
        other=g.branch(equal(g,g.get('Kind'),kind));g.own('EmitOwnerBodyPose',Motion=motion,Duration=duration,PhaseKey='Kind'+str(kind),Loop=False);g.result();g.at(other)
    other=g.branch(equal(g,g.get('Kind'),12));second=g.branch(g.ge(elapsed,.43));g.own('EmitOwnerBodyPose',Motion='ReverseSlash',Duration=g.div(g.sub(g.get('EndTime'),.43),scale),PhaseKey='A1S.Second',Loop=False);g.result();g.at(second);g.own('EmitOwnerBodyPose',Motion='Slash',Duration=g.div(.43,scale),PhaseKey='A1S.First',Loop=False);g.result();g.at(other)
    other=g.branch(equal(g,g.get('Kind'),14));second=g.branch(g.ge(elapsed,.7));g.own('EmitOwnerBodyPose',Motion='Cast',Duration=g.div(g.sub(g.get('EndTime'),.7),scale),PhaseKey='AAA1S.Cast',Loop=False);g.result();g.at(second);g.own('EmitOwnerBodyPose',Motion='Plant',Duration=g.div(.7,scale),PhaseKey='AAA1S.Plant',Loop=False);g.result();g.at(other);g.result()
    g=Graph(bp,'StopOwnerBodyPose');tail=g.branch(g.yes(g.no(g.input('Cancelled')),g.get('BodyTailAllowed')));g.result();g.at(tail)
    iface(g,'StopWeaponBodyAnimation',g.get('Player'),SourceWeapon=g.get('Runtime'),ActionHandle=g.get('ActionHandle'),RequestSerial=g.get('BodyRequestSerial'));g.result()
    # Preserve all original damage, movement, cost and timing graphs.
    integration.prepend(bp,'TickExecution','SyncOwnerBodyPose')
    integration.prepend(bp,'FinishExecution','StopOwnerBodyPose',Cancelled=False)
    integration.prepend(bp,'CancelExecution','StopOwnerBodyPose',Cancelled=True)
    for name in ['FireTorchNormal','CommitTorchFullAttack']:
        integration.prepend(bp,name,'EmitOwnerBodyPose',Motion='Cast',Duration=.25,PhaseKey='TorchRelease',Loop=False)
    compile_bp(bp);unreal.get_default_object(B.generated_class(bp)).set_editor_property('BodyAnimationProfile',definition)
    A.set_metadata_tag(bp,'BodyActionIntegration','v1-20261018');save(bp)

def build_runtime():
    bp=assets['Runtime'];profile_type=B.get_object_reference_type(B.generated_class(A.load_asset(integration.PROFILE)))
    for name,typ,default in [('BodyAnimationProfile',profile_type,'None'),('ThrowBodySerial','int64','0'),('ThrowBodyHandle','ARActionHandle','')]:field(bp,name,typ,default)
    declare(bp,'EmitThrowBodyPose',{'ActionHandle':'ARActionHandle'});declare(bp,'StopThrowBodyPose')
    compile_bp(bp)
    g=Graph(bp,'EmitThrowBodyPose');g.set('ThrowBodyHandle',g.input('ActionHandle'))
    direction=V(g.api('ARBaseCharacter.GetAimDirection',self=g.get('Player')))
    node=iface(g,'RequestWeaponBodyAnimation',g.get('Player'),SourceWeapon=integration.self_value(g),Profile=g.get('BodyAnimationProfile'),Motion='Cast',Direction=direction,Duration=.3,ActionHandle=g.input('ActionHandle'),Loop=False)
    g.set('ThrowBodySerial',V(node,'RequestSerial'));g.result()
    g=Graph(bp,'StopThrowBodyPose');iface(g,'StopWeaponBodyAnimation',g.get('Player'),SourceWeapon=integration.self_value(g),ActionHandle=g.get('ThrowBodyHandle'),RequestSerial=g.get('ThrowBodySerial'));g.result()
    # Immediate Q ends its gameplay action, but its validated short Cast may finish.
    ed=G.get_graph_editor(B.find_graph(bp,'ExecuteSwordThrow'))
    if not any('EmitThrowBodyPose'in str(n.get_node_title())for n in ed.list_all_nodes()):
        entry=next(n for n in ed.list_all_nodes()if n.get_class().get_name()=='K2Node_FunctionEntry')
        node=ed.add_call_function_node(B.generated_class(bp).get_path_name()+'.EmitThrowBodyPose')
        need(pin(entry,'ActionHandle',True).try_create_connection(pin(node,'ActionHandle')),'Q handle')
        integration.insert_after(None,entry,node)
    integration.prepend(bp,'UnregisterWeapon','StopThrowBodyPose')
    # Start body on the same accepted execution, immediately after initialization.
    ed=G.get_graph_editor(B.find_graph(bp,'StartExecution'))
    if not any('SyncOwnerBodyPose'in str(n.get_node_title())for n in ed.list_all_nodes()):
        original=next(n for n in ed.list_all_nodes()if 'InitializeExecution'in str(n.get_node_title()))
        node=ed.add_call_function_node(B.generated_class(assets['Attack']).get_path_name()+'.SyncOwnerBodyPose')
        target=pin(original,'self').list_connected_pins()[0];need(target.try_create_connection(pin(node,'self')),'Same execution target')
        integration.insert_after(None,original,node)
    compile_bp(bp);unreal.get_default_object(B.generated_class(bp)).set_editor_property('BodyAnimationProfile',definition)
    A.set_metadata_tag(bp,'BodyActionIntegration','v1-20261018');save(bp)

def build_visual():
    bp=assets['Visual'];field(bp,'BodyIdleFacing','vector','(X=-1,Y=0,Z=0)');declare(bp,'RefreshBodyIdleFacing');compile_bp(bp)
    g=Graph(bp,'RefreshBodyIdleFacing');g.set('BodyIdleFacing',V(g.api('ARBaseCharacter.GetAimDirection',self=g.get('Player'))))
    other=g.branch(V(g.engine('KismetSystemLibrary.DoesImplementInterface',TestObject=g.get('Player'),Interface=B.generated_class(inter))))
    queried=iface(g,'GetBodyFacingDirection',g.get('Player'));g.set('BodyIdleFacing',V(queried,'Direction'));g.result();g.at(other);g.result()
    integration.prepend(bp,'UpdateBlade','RefreshBodyIdleFacing')
    ed=G.get_graph_editor(B.find_graph(bp,'UpdateBlade'))
    for original in list(ed.list_all_nodes()):
        if str(original.get_node_title()).replace(' ','')not in ['GetAimDirection']:continue
        node=ed.add_get_member_variable_node('BodyIdleFacing');links=list(pin(original,'ReturnValue',True).list_connected_pins())
        for p in links:p.break_pin_links();need(pin(node,'BodyIdleFacing',True).try_create_connection(p),'Idle facing output')
        ed.remove_nodes([original])
    compile_bp(bp);A.set_metadata_tag(bp,'BodyActionIntegration','v1-20261018');save(bp)

try:
    build_attack();build_runtime();build_visual()
    (OUT/'weapon_build.json').write_text(json.dumps({'success':True,'modified':integration.ROLES,'damageRulesChanged':False},indent=2),encoding='utf-8')
except Exception:
    (OUT/'weapon_failed.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
