"""Bind approved Paper2D visuals to relic content without changing gameplay APIs."""
import json,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import create_relic_sets as s
import create_relic_projectile_batch as p
from create_effect_relic_batch import B,G,action,branch,call,event_graph,pin,tidy,value,wire
base=s.base
PACK=json.loads((base.PROJECT/'Scripts/Relics/relic_vfx_manifest.json').read_text(encoding='utf-8'))
ASSETS={a['name']:a for a in PACK['assets']}
USES={}
for a in PACK['assets']:
    for use in a['uses']:USES.setdefault(use['id'],{})[a['kind']]=a['name']
# These uses changed with the approved 0.1.5 groggy plan.
for key in ['N007','N017','N018','N058','N092','S07-2']:USES.setdefault(key,{})['그로기 증폭']='FX_Shared_stagger'
OUT=base.PROJECT/'Saved/Relics/vfx_link_20261007'
VISUAL_PATH='/Game/Game/Objects/Items/Relics/VFX/BP_RelicVisual'
VISUAL=None


def has(n,key):return any(str(q.get_pin_name())==key for q in n.list_all_pins())
def get(g,name):return g.add_get_member_variable_node(name)
def setvar(g,prev,name,data,output='then'):return s.store(g,prev,name,data,output)
def member(g,name,kind,default=None,exposed=False):
    s.member(g,name,kind,default)
    if exposed:
        bp=g.get_graph().get_outer()
        B.set_blueprint_variable_instance_editable(bp,name,True);B.set_blueprint_variable_expose_on_spawn(bp,name,True)
def compare(g,a,op,b):return s.compare(g,a,op,b)
def valid(g,node,field='ReturnValue'):
    n=call(g,'/Script/Engine.KismetSystemLibrary.IsValid');wire(node,field,n,'Object');return n
def finish(bp,g):
    g.set_function_is_private();tidy(g);base.require(B.compile_blueprint(bp),'VFX graph '+g.get_graph().get_name())
def component(g,target,cls):
    n=call(g,'/Script/Engine.Actor.GetComponentByClass');wire(target[0],target[1],n,'self');value(n,'ComponentClass','/Script/'+cls);return n
def destroy(g,prev,output='then'):
    n=call(g,'/Script/Engine.Actor.K2_DestroyActor');wire(prev,output,n,'execute');return n
def clock(g):
    n=call(g,'/Script/Action_RogueLike.ARTimeBlueprintLibrary.GetTimeGroupSeconds');wire(get(g,'TimeGroup'),'TimeGroup',n,'TimeGroup');return n
def render(g):return get(g,'RenderComponent')
def link_outputs(node,field,old):
    for q in old:base.require(pin(node,field,True).try_create_connection(q),'Preserve execution continuation')


def make_visual():
    global VISUAL
    if base.ASSETS.does_asset_exist(VISUAL_PATH):
        VISUAL=base.load(VISUAL_PATH,unreal.Blueprint)
        if base.ASSETS.get_metadata_tag(VISUAL,'RelicVisualLogic')=='1':return VISUAL
        base.require(not base.CHECK_ONLY,'Incomplete visual BP')
    else:
        base.require(not base.CHECK_ONLY,'Missing visual BP');VISUAL=B.create_blueprint_asset_with_parent(VISUAL_PATH,unreal.PaperFlipbookActor)
    bp=VISUAL;g=event_graph(bp);probe=call(g,'/Script/Action_RogueLike.ARTimeBlueprintLibrary.GetTimeGroupSeconds')
    time_type=pin(probe,'TimeGroup').get_pin_type();g.remove_nodes([probe])
    fields=[('OwningItem',s.obj(unreal.ARLoadoutItemInstance),None),('LifeActor',s.obj(unreal.Actor),None),
            ('FollowTarget',s.obj(unreal.Actor),None),('VisualFlipbook',s.obj(unreal.PaperFlipbook),None),
            ('BreakFlipbook',s.obj(unreal.PaperFlipbook),None),('VisualKey',s.basic('name'),'None'),
            ('VisualId',s.basic('name'),'None'),('Looping',s.basic('bool'),'false'),('LifeBound',s.basic('bool'),'false'),
            ('FaceMotion',s.basic('bool'),'false'),('Lifetime',s.basic('real'),'0'),('CycleSeconds',s.basic('real'),'1'),
            ('StartAt',s.basic('real'),'0'),('Offset',s.struct('CoreUObject.Vector'),'(X=0,Y=0,Z=2)'),
            ('LastPosition',s.struct('CoreUObject.Vector'),None),('Following',s.basic('bool'),'false'),
            ('TimeGroup',time_type,'World'),('StatTracked',s.basic('bool'),'false'),
            ('StatHandle',s.struct('Action_RogueLike.ARStatModifierHandle'),None),('StatusTracked',s.basic('bool'),'false'),
            ('StatusHandle',s.struct('Action_RogueLike.ARStatusEffectHandle'),None),('ShieldTracked',s.basic('bool'),'false'),
            ('ShieldHandle',s.struct('Action_RogueLike.ARShieldHandle'),None),('ShieldAmount',s.basic('real'),'0')]
    internal={'CycleSeconds','StartAt','LastPosition','Following'}
    for name,kind,default in fields:member(g,name,kind,default,name not in internal)
    base.require(render(g) is not None,'Inherited flipbook component getter')
    base.require(B.compile_blueprint(bp),'Visual fields')
    make_reset(bp);make_update(bp);make_visual_callbacks(bp)
    g=event_graph(bp);begin=B.add_event_override(bp,'ReceiveBeginPlay',unreal.IntPoint(0,0))
    previous=call(g,'/Script/Engine.Actor.SetActorEnableCollision');wire(begin,'then',previous,'execute');value(previous,'bNewActorEnableCollision','false')
    tick_off=call(g,'/Script/Engine.ActorComponent.SetComponentTickEnabled');wire(previous,'then',tick_off,'execute');wire(render(g),'RenderComponent',tick_off,'self');value(tick_off,'bEnabled','false')
    tags=call(g,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(tick_off,'then',tags,'execute');wire(get(g,'Tags'),'Tags',tags,'TargetArray');wire(get(g,'VisualKey'),'VisualKey',tags,'NewItem')
    previous=setvar(g,tags,'Following',(valid(g,get(g,'FollowTarget'),'FollowTarget'),'ReturnValue'))
    previous=setvar(g,previous,'LifeBound',(valid(g,get(g,'LifeActor'),'LifeActor'),'ReturnValue'))
    previous=setvar(g,previous,'LastPosition',(call(g,'/Script/Engine.Actor.K2_GetActorLocation'),'ReturnValue'))
    reset=call(g,B.generated_class(bp).get_path_name()+'.ResetVisual');wire(previous,'then',reset,'execute')
    unique=call(g,B.generated_class(bp).get_path_name()+'.ReplaceLoop');wire(reset,'then',unique,'execute')
    attach=branch(g,unique,'then',get(g,'Following'),'Following');attached=call(g,'/Script/Engine.Actor.K2_AttachToActor');wire(attach,'then',attached,'execute');wire(get(g,'FollowTarget'),'FollowTarget',attached,'ParentActor')
    for key in ['LocationRule','RotationRule','ScaleRule']:value(attached,key,'KeepWorld')
    value(attached,'bWeldSimulatedBodies','false')
    setup=call(g,B.generated_class(bp).get_path_name()+'.BindLifetime');wire(attached,'then',setup,'execute');wire(attach,'else',setup,'execute')
    update=call(g,B.generated_class(bp).get_path_name()+'.UpdateVisual');wire(setup,'then',update,'execute')
    tick=B.add_event_override(bp,'ReceiveTick',unreal.IntPoint(0,600));update=call(g,B.generated_class(bp).get_path_name()+'.UpdateVisual');wire(tick,'then',update,'execute')
    end=B.add_event_override(bp,'ReceiveEndPlay',unreal.IntPoint(0,900));unbind=call(g,B.generated_class(bp).get_path_name()+'.UnbindLifetime');wire(end,'then',unbind,'execute')
    tidy(g);base.require(B.compile_blueprint(bp),'Visual final compile');base.ASSETS.set_metadata_tag(bp,'RelicVisualLogic','1');base.save(bp);return bp


def make_reset(bp):
    g=G.create_and_edit_function_graph(bp,'ResetVisual');entry=g.list_all_nodes()[0]
    check=branch(g,entry,'then',valid(g,get(g,'VisualFlipbook'),'VisualFlipbook'));destroy(g,check,'else')
    setfb=call(g,'/Script/Paper2D.PaperFlipbookComponent.SetFlipbook');wire(check,'then',setfb,'execute');wire(render(g),'RenderComponent',setfb,'self');wire(get(g,'VisualFlipbook'),'VisualFlipbook',setfb,'NewFlipbook')
    looping=call(g,'/Script/Paper2D.PaperFlipbookComponent.SetLooping');wire(setfb,'then',looping,'execute');wire(render(g),'RenderComponent',looping,'self');wire(get(g,'Looping'),'Looping',looping,'bNewLooping')
    cycle=call(g,'/Script/Paper2D.PaperFlipbook.GetTotalDuration');wire(get(g,'VisualFlipbook'),'VisualFlipbook',cycle,'self')
    previous=setvar(g,looping,'CycleSeconds',(cycle,'ReturnValue'));previous=setvar(g,previous,'StartAt',(clock(g),'ReturnValue'))
    finish(bp,g)



def align_shields_to_camera(bp):
    g=G.get_graph_editor_by_name(bp,'UpdateVisual')
    entry=next(n for n in g.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
    old=pin(entry,'then',True).list_connected_pins();pin(entry,'then',True).break_pin_links()
    text=call(g,'/Script/Engine.KismetStringLibrary.Conv_NameToString');wire(get(g,'VisualId'),'VisualId',text,'InName')
    shield=call(g,'/Script/Engine.KismetStringLibrary.Contains');wire(text,'ReturnValue',shield,'SearchIn');value(shield,'Substring','shield')
    check=branch(g,entry,'then',shield);link_outputs(check,'else',old)
    own=call(g,'/Script/Engine.Actor.GetOwner');check=branch(g,check,'then',valid(g,own));link_outputs(check,'else',old)
    camera=component(g,(own,'ReturnValue'),'Engine.CameraComponent');check=branch(g,check,'then',valid(g,camera));link_outputs(check,'else',old)
    rotation=call(g,'/Script/Engine.SceneComponent.K2_GetComponentRotation');wire(camera,'ReturnValue',rotation,'self')
    right=call(g,'/Script/Engine.KismetMathLibrary.GetRightVector');wire(rotation,'ReturnValue',right,'InRot')
    up=call(g,'/Script/Engine.KismetMathLibrary.GetUpVector');wire(rotation,'ReturnValue',up,'InRot')
    # PaperSprite image right/up are local +X/+Z; use the camera's screen axes.
    aligned=call(g,'/Script/Engine.KismetMathLibrary.MakeRotFromXZ');wire(right,'ReturnValue',aligned,'X');wire(up,'ReturnValue',aligned,'Z')
    turn=call(g,'/Script/Engine.Actor.K2_SetActorRotation');wire(check,'then',turn,'execute');wire(aligned,'ReturnValue',turn,'NewRotation');value(turn,'bTeleportPhysics','true');link_outputs(turn,'then',old)
    tidy(g);base.ASSETS.set_metadata_tag(bp,'RelicShieldScreenAligned','1')

def make_update(bp):
    g=G.get_graph_editor_by_name(bp,'UpdateVisual') if 'UpdateVisual' in B.list_graph_names(bp) else G.create_and_edit_function_graph(bp,'UpdateVisual')
    entry=next(n for n in g.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
    unreal.log('VFX_UPDATE_REBUILD '+entry.get_name())
    g.remove_nodes([n for n in g.list_all_nodes() if n.get_name()!=entry.get_name()])
    aggregate=compare(g,(get(g,'VisualKey'),'VisualKey'),'EqualEqual_NameName','SharedShield')
    independent=branch(g,entry,'then',aggregate)
    check=branch(g,independent,'else',valid(g,get(g,'OwningItem'),'OwningItem'));destroy(g,check,'else')
    registered=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered');wire(get(g,'OwningItem'),'OwningItem',registered,'self');check=branch(g,check,'then',registered);destroy(g,check,'else')
    bound=branch(g,check,'then',get(g,'LifeBound'),'LifeBound');life=branch(g,bound,'then',valid(g,get(g,'LifeActor'),'LifeActor'));destroy(g,life,'else')
    hero=branch(g,independent,'then',valid(g,call(g,'/Script/Engine.Actor.GetOwner')));destroy(g,hero,'else');wire(hero,'then',bound,'execute')
    follow=branch(g,life,'then',get(g,'Following'),'Following');wire(bound,'else',follow,'execute')
    exists=branch(g,follow,'then',valid(g,get(g,'FollowTarget'),'FollowTarget'))
    expired=branch(g,exists,'else',get(g,'Looping'),'Looping');destroy(g,expired);stop=setvar(g,expired,'Following','false','else')
    loc=p.location(g,get(g,'FollowTarget'),'FollowTarget');where=compare(g,(loc,'ReturnValue'),'Add_VectorVector',(get(g,'Offset'),'Offset'))
    move=call(g,'/Script/Engine.Actor.K2_SetActorLocation');wire(exists,'then',move,'execute');wire(where,'ReturnValue',move,'NewLocation');value(move,'bSweep','false');value(move,'bTeleport','true')
    facing=branch(g,move,'then',get(g,'FaceMotion'),'FaceMotion');delta=compare(g,(loc,'ReturnValue'),'Subtract_VectorVector',(get(g,'LastPosition'),'LastPosition'))
    size=call(g,'/Script/Engine.KismetMathLibrary.VSizeXY');wire(delta,'ReturnValue',size,'A');enough=compare(g,(size,'ReturnValue'),'Greater_DoubleDouble',.001);motion=branch(g,facing,'then',enough)
    angle=call(g,'/Script/Engine.KismetMathLibrary.MakeRotFromX');wire(delta,'ReturnValue',angle,'X');broken=call(g,'/Script/Engine.KismetMathLibrary.BreakRotator');wire(angle,'ReturnValue',broken,'InRot')
    rotation=call(g,'/Script/Engine.KismetMathLibrary.MakeRotator');wire(broken,'Yaw',rotation,'Yaw');value(rotation,'Roll',-90)
    turn=call(g,'/Script/Engine.Actor.K2_SetActorRotation');wire(motion,'then',turn,'execute');wire(rotation,'ReturnValue',turn,'NewRotation');value(turn,'bTeleportPhysics','true')
    saved=setvar(g,turn,'LastPosition',(loc,'ReturnValue'));wire(facing,'else',saved,'execute');wire(motion,'else',saved,'execute')
    # Stat handles are checked against their actual component clock, including early removal.
    loop_health=branch(g,saved,'then',get(g,'Looping'),'Looping');wire(follow,'else',loop_health,'execute');wire(stop,'then',loop_health,'execute')
    target_health=branch(g,loop_health,'then',get(g,'Following'),'Following')
    health=component(g,(get(g,'FollowTarget'),'FollowTarget'),'Action_RogueLike.ARHealthComponent');has_health=branch(g,target_health,'then',valid(g,health))
    dead=call(g,'/Script/Action_RogueLike.ARHealthComponent.IsDead');wire(health,'ReturnValue',dead,'self');living=branch(g,has_health,'then',dead);destroy(g,living)
    tracking=branch(g,living,'else',get(g,'StatTracked'),'StatTracked');wire(loop_health,'else',tracking,'execute');wire(target_health,'else',tracking,'execute');wire(has_health,'else',tracking,'execute')
    stats=component(g,(get(g,'FollowTarget'),'FollowTarget'),'Action_RogueLike.ARStatsComponent')
    valid_stats=branch(g,tracking,'then',valid(g,stats));destroy(g,valid_stats,'else')
    remaining=call(g,'/Script/Action_RogueLike.ARStatsComponent.GetModifierRemainingTime');wire(stats,'ReturnValue',remaining,'self');wire(get(g,'StatHandle'),'StatHandle',remaining,'Handle')
    live=branch(g,valid_stats,'then',remaining);destroy(g,live,'else')
    elapsed=compare(g,(clock(g),'ReturnValue'),'Subtract_DoubleDouble',(get(g,'StartAt'),'StartAt'))
    finite=compare(g,(get(g,'Lifetime'),'Lifetime'),'Greater_DoubleDouble',0);limited=call(g,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(get(g,'Looping'),'Looping',limited,'A')
    active=compare(g,(finite,'ReturnValue'),'BooleanOR',(limited,'ReturnValue'));limit=call(g,'/Script/Engine.KismetMathLibrary.SelectFloat');wire(get(g,'Lifetime'),'Lifetime',limit,'A');wire(get(g,'CycleSeconds'),'CycleSeconds',limit,'B');wire(finite,'ReturnValue',limit,'bPickA')
    reached=compare(g,(elapsed,'ReturnValue'),'GreaterEqual_DoubleDouble',(limit,'ReturnValue'));done=compare(g,(active,'ReturnValue'),'BooleanAND',(reached,'ReturnValue'));check=branch(g,live,'then',done);wire(tracking,'else',check,'execute');destroy(g,check)
    pos=compare(g,(elapsed,'ReturnValue'),'Percent_FloatFloat',(get(g,'CycleSeconds'),'CycleSeconds'))
    scrub=call(g,'/Script/Paper2D.PaperFlipbookComponent.SetPlaybackPosition');wire(check,'else',scrub,'execute');wire(render(g),'RenderComponent',scrub,'self');wire(pos,'ReturnValue',scrub,'NewPosition');value(scrub,'bFireEvents','false')
    align_shields_to_camera(bp)
    finish(bp,g)


def make_visual_callbacks(bp):
    g=G.create_and_edit_function_graph(bp,'ReplaceLoop');entry=g.list_all_nodes()[0];check=branch(g,entry,'then',get(g,'Looping'),'Looping')
    # ponytail: scan only visual actors on loop refresh; index by owner if crowded rooms show spawn spikes.
    query=call(g,'/Script/Engine.GameplayStatics.GetAllActorsOfClass');wire(check,'then',query,'execute');value(query,'ActorClass',B.generated_class(bp).get_path_name())
    loop=g.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop');wire(query,'then',loop,'Exec');wire(query,'OutActors',loop,'Array')
    other=compare(g,(loop,'ArrayElement'),'NotEqual_ObjectObject',(p.self_ref(g),'self'));check=branch(g,loop,'LoopBody',other)
    key=call(g,'/Script/Engine.Actor.ActorHasTag');wire(loop,'ArrayElement',key,'self');wire(get(g,'VisualKey'),'VisualKey',key,'Tag');check=branch(g,check,'then',key)
    own=call(g,'/Script/Engine.Actor.GetOwner');old=call(g,'/Script/Engine.Actor.GetOwner');wire(loop,'ArrayElement',old,'self');same=compare(g,(old,'ReturnValue'),'EqualEqual_ObjectObject',(own,'ReturnValue'));check=branch(g,check,'then',same)
    parent=call(g,'/Script/Engine.Actor.GetAttachParentActor');wire(loop,'ArrayElement',parent,'self');same=compare(g,(parent,'ReturnValue'),'EqualEqual_ObjectObject',(get(g,'FollowTarget'),'FollowTarget'));check=branch(g,check,'then',same)
    remove=destroy(g,check);wire(loop,'ArrayElement',remove,'self');finish(bp,g)
    for name,category,event,handler,tracked,cls,bound in [
        ('Shield','Health','OnShieldChanged','VisualShieldChanged','ShieldTracked','Action_RogueLike.ARHealthComponent','BoundHealth'),
        ('Status','Status','OnStatusRemoved','VisualStatusRemoved','StatusTracked','Action_RogueLike.ARStatusEffectComponent','BoundStatus')]:
        g=G.create_and_edit_function_graph(bp,handler);g.add_graph_input_parameter('Target',s.obj(unreal.Actor));entry=g.list_all_nodes()[0]
        if name=='Shield':
            probe=call(g,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource');real_type=pin(probe,'Current').get_pin_type();g.remove_nodes([probe])
            for field in ['CurrentShield','Delta']:g.add_graph_input_parameter(field,real_type)
            g.add_graph_input_parameter('Handle',s.struct('Action_RogueLike.ARShieldHandle'))
            probe=call(g,'/Script/Action_RogueLike.ARBaseCharacter.ReceiveShieldBroken');g.add_graph_input_parameter('Reason',pin(probe,'Reason').get_pin_type());g.remove_nodes([probe])
        else:
            g.add_graph_input_parameter('Status',s.struct('Action_RogueLike.ARStatusEffectView'));view=action(g,'Utilities|Struct|BreakARStatusEffectView');wire(entry,'Status',view,'ARStatusEffectView')
            actual=action(g,'Utilities|Struct|BreakARStatusEffectHandle');wire(view,'Handle',actual,'ARStatusEffectHandle');expected=action(g,'Utilities|Struct|BreakARStatusEffectHandle');wire(get(g,'StatusHandle'),'StatusHandle',expected,'ARStatusEffectHandle')
        check=branch(g,entry,'then',get(g,tracked),tracked)
        if name=='Status':
            equal=call(g,'/Script/Engine.KismetGuidLibrary.EqualEqual_GuidGuid');wire(actual,'Id',equal,'A');wire(expected,'Id',equal,'B');check=branch(g,check,'then',equal)
        if name=='Shield':
            empty=compare(g,(entry,'CurrentShield'),'LessEqual_DoubleDouble',.001);check=branch(g,check,'then',empty)
            damage=compare(g,(entry,'Reason'),'EqualEqual_ByteByte',unreal.ARResourceChangeReason.DAMAGE.value);check=branch(g,check,'then',damage);destroy(g,check,'else')
            check=branch(g,check,'then',valid(g,get(g,'BreakFlipbook'),'BreakFlipbook'));destroy(g,check,'else')
            previous=setvar(g,check,'ShieldTracked','false');previous=setvar(g,previous,'Looping','false');previous=setvar(g,previous,'Lifetime',0);previous=setvar(g,previous,'VisualFlipbook',(get(g,'BreakFlipbook'),'BreakFlipbook'));previous=setvar(g,previous,'VisualId','FX_Shared_shieldBreak')
            reset=call(g,B.generated_class(bp).get_path_name()+'.ResetVisual');wire(previous,'then',reset,'execute')
        else:destroy(g,check)
        finish(bp,g)
        for function,bind in [('BindLifetime',True),('UnbindLifetime',False)]:
            g=G.get_graph_editor_by_name(bp,function) if function in B.list_graph_names(bp) else G.create_and_edit_function_graph(bp,function);entry=g.list_all_nodes()[0]
            # Each added lifetime chain wraps the preceding chain, never unbinds other observers.
            old=pin(entry,'then',True).list_connected_pins();pin(entry,'then',True).break_pin_links()
            tracked_gate=branch(g,entry,'then',get(g,tracked),tracked) if bind else None
            target=component(g,(get(g,'FollowTarget'),'FollowTarget'),cls) if bind else get(g,bound)
            target_field='ReturnValue' if bind else bound
            member(g,bound,pin(target,target_field,True).get_pin_type())
            check=branch(g,tracked_gate or entry,'then',valid(g,target,target_field))
            previous=check
            if bind:previous=setvar(g,check,bound,(target,target_field))
            n=action(g,'AR|'+category+'|'+('BindEventto' if bind else 'UnbindEventfrom')+event);wire(previous,'then',n,'execute');wire(target,target_field,n,'self');s.delegate(g,n,handler)
            link_outputs(n,'then',old);link_outputs(check,'else',old)
            if bind:link_outputs(tracked_gate,'else',old)
            finish(bp,g)


def upgrade_shield_visual():
    if base.ASSETS.get_metadata_tag(VISUAL,'RelicAggregateShield')=='2':return
    # Patch the existing called graph; creating another graph silently adds a suffix.
    g=G.get_graph_editor_by_name(VISUAL,'UpdateVisual');entry=next(n for n in g.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
    registered=matches(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered')[0]
    registered_gate=pin(registered,'ReturnValue',True).list_connected_pins()[0].get_owning_node()
    continuation=pin(registered_gate,'then',True).list_connected_pins()
    old=pin(entry,'then',True).list_connected_pins();pin(entry,'then',True).break_pin_links()
    shared=compare(g,(get(g,'VisualKey'),'VisualKey'),'EqualEqual_NameName','SharedShield');choose=branch(g,entry,'then',shared)
    link_outputs(choose,'else',old);link_outputs(choose,'then',continuation);finish(VISUAL,g)
    bind_status_lifetime(VISUAL)
    base.ASSETS.set_metadata_tag(VISUAL,'RelicAggregateShield','2');base.save(VISUAL)


def bind_status_lifetime(bp):
    for function,bind in [('BindLifetime',True),('UnbindLifetime',False)]:
        g=G.get_graph_editor_by_name(bp,function);entry=next(n for n in g.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
        if any(has(n,'StatusTracked' if bind else 'BoundStatus') for n in g.list_all_nodes()):continue
        old=pin(entry,'then',True).list_connected_pins();pin(entry,'then',True).break_pin_links()
        gate=branch(g,entry,'then',get(g,'StatusTracked'),'StatusTracked') if bind else None
        target=component(g,(get(g,'FollowTarget'),'FollowTarget'),'Action_RogueLike.ARStatusEffectComponent') if bind else get(g,'BoundStatus');field='ReturnValue' if bind else 'BoundStatus'
        check=branch(g,gate or entry,'then',valid(g,target,field));previous=setvar(g,check,'BoundStatus',(target,field)) if bind else check
        n=action(g,'AR|Status|'+('BindEventto' if bind else 'UnbindEventfrom')+'OnStatusRemoved');wire(previous,'then',n,'execute');wire(target,field,n,'self');s.delegate(g,n,'VisualStatusRemoved')
        link_outputs(n,'then',old);link_outputs(check,'else',old)
        if bind:link_outputs(gate,'else',old)
        finish(bp,g)


def upgrade_shield_emitter(bp):
    if base.ASSETS.get_metadata_tag(bp,'RelicAggregateEmitter')=='2':return
    g=G.get_graph_editor_by_name(bp,'EmitRelicVisual');entry=g.list_all_nodes()[0]
    if base.ASSETS.get_metadata_tag(bp,'RelicAggregateEmitter')=='1':
        choose=next(n for n in g.list_all_nodes() if has(n,'Condition') and pin(n,'Condition').list_connected_pins() and input_ref(n,'Condition')[1]=='ShieldTracked')
        pin(choose,'Condition').break_pin_links();shared=compare(g,(entry,'Key'),'EqualEqual_NameName','SharedShield');wire(shared,'ReturnValue',choose,'Condition')
        finish(bp,g);base.ASSETS.set_metadata_tag(bp,'RelicAggregateEmitter','2');return
    spawn=next(n for n in g.list_all_nodes() if has(n,'OwningItem') and has(n,'SpawnTransform'))
    old=pin(spawn,'then',True).list_connected_pins();pin(spawn,'then',True).break_pin_links()
    shared=compare(g,(entry,'Key'),'EqualEqual_NameName','SharedShield');choose=branch(g,spawn,'then',shared);link_outputs(choose,'else',old)
    returned=next(n for n in g.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionResult')
    wire(choose,'then',returned,'execute');finish(bp,g);base.ASSETS.set_metadata_tag(bp,'RelicAggregateEmitter','2')


def source_item(g,bp):
    if any(x in bp.get_name() for x in ['_Projectile','_Area','_Set']):return get(g,'OwningItem'),'OwningItem'
    return p.self_ref(g),'self'


def ensure_emitter(bp):
    if base.ASSETS.get_metadata_tag(bp,'RelicVisualEmitter')=='1':
        ensure_registry(bp);transfer_projectile_visuals(bp);return
    g=G.create_and_edit_function_graph(bp,'VisualDestroyed');g.add_graph_input_parameter('DestroyedActor',s.obj(unreal.Actor));entry=g.list_all_nodes()[0]
    member(g,'RelicVisuals',B.get_array_type(s.obj(unreal.Actor)))
    remove=call(g,'/Script/Engine.KismetArrayLibrary.Array_RemoveItem');wire(entry,'then',remove,'execute');wire(get(g,'RelicVisuals'),'RelicVisuals',remove,'TargetArray');wire(entry,'DestroyedActor',remove,'Item');finish(bp,g)
    g=G.create_and_edit_function_graph(bp,'ClearRelicVisuals');g.add_graph_input_parameter('Key',s.basic('name'));entry=g.list_all_nodes()[0]
    base.require(g.add_local_variable('Snapshot',B.get_array_type(s.obj(unreal.Actor))),'Visual cleanup snapshot')
    saved=g.add_set_local_variable_node('Snapshot');wire(entry,'then',saved,'execute');wire(get(g,'RelicVisuals'),'RelicVisuals',saved,'Snapshot')
    loop=g.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop');wire(saved,'then',loop,'Exec');wire(g.add_get_local_variable_node('Snapshot'),'Snapshot',loop,'Array');check=branch(g,loop,'LoopBody',valid(g,loop,'ArrayElement'))
    all_keys=compare(g,(entry,'Key'),'EqualEqual_NameName','None');match=call(g,'/Script/Engine.Actor.ActorHasTag');wire(loop,'ArrayElement',match,'self');wire(entry,'Key',match,'Tag');wanted=compare(g,(all_keys,'ReturnValue'),'BooleanOR',(match,'ReturnValue'));check=branch(g,check,'then',wanted);n=destroy(g,check);wire(loop,'ArrayElement',n,'self');finish(bp,g)
    g=G.create_and_edit_function_graph(bp,'EmitRelicVisual');probe=call(g,'/Script/Action_RogueLike.ARTimeBlueprintLibrary.GetTimeGroupSeconds');time_type=pin(probe,'TimeGroup').get_pin_type();g.remove_nodes([probe])
    args=[('Flipbook',s.obj(unreal.PaperFlipbook)),('Target',s.obj(unreal.Actor)),('Center',s.struct('CoreUObject.Vector')),
          ('Scale',s.struct('CoreUObject.Vector')),('Rotation',s.struct('CoreUObject.Rotator')),('Key',s.basic('name')),
          ('Id',s.basic('name')),('Loop',s.basic('bool')),('Lifetime',s.basic('real')),('LifeActor',s.obj(unreal.Actor)),
          ('Motion',s.basic('bool')),('TimeGroup',time_type),('StatTracked',s.basic('bool')),
          ('StatHandle',s.struct('Action_RogueLike.ARStatModifierHandle')),('StatusTracked',s.basic('bool')),
          ('StatusHandle',s.struct('Action_RogueLike.ARStatusEffectHandle')),('ShieldTracked',s.basic('bool')),
          ('ShieldHandle',s.struct('Action_RogueLike.ARShieldHandle')),('ShieldAmount',s.basic('real')),('Break',s.obj(unreal.PaperFlipbook))]
    for name,kind in args:g.add_graph_input_parameter(name,kind)
    entry=g.list_all_nodes()[0];returned=g.add_graph_output_parameter('ReturnValue',s.obj(unreal.Actor));item=source_item(g,bp)
    active=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered');wire(item[0],item[1],active,'self');check=branch(g,entry,'then',active);wire(check,'else',returned,'execute')
    spawn=action(g,'Game|SpawnActorfromClass');value(spawn,'Class',B.generated_class(VISUAL).get_path_name());wire(check,'then',spawn,'execute');value(spawn,'CollisionHandlingOverride','AlwaysSpawn')
    wire(item[0],item[1],spawn,'OwningItem');own=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.GetItemOwner');wire(item[0],item[1],own,'self');wire(own,'ReturnValue',spawn,'Owner')
    transform=call(g,'/Script/Engine.KismetMathLibrary.MakeTransform');wire(entry,'Center',transform,'Location');wire(entry,'Scale',transform,'Scale');wire(entry,'Rotation',transform,'Rotation');wire(transform,'ReturnValue',spawn,'SpawnTransform')
    for name,field in [('Flipbook','VisualFlipbook'),('Target','FollowTarget'),('Key','VisualKey'),('Id','VisualId'),('Loop','Looping'),('Lifetime','Lifetime'),('LifeActor','LifeActor'),('Motion','FaceMotion'),('StatTracked','StatTracked'),('StatHandle','StatHandle'),('StatusTracked','StatusTracked'),('StatusHandle','StatusHandle'),('ShieldTracked','ShieldTracked'),('ShieldHandle','ShieldHandle'),('ShieldAmount','ShieldAmount'),('Break','BreakFlipbook')]:wire(entry,name,spawn,field)
    wire(entry,'TimeGroup',spawn,'TimeGroup')
    check=branch(g,spawn,'then',valid(g,spawn));wire(check,'else',returned,'execute')
    added=call(g,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(check,'then',added,'execute');wire(get(g,'RelicVisuals'),'RelicVisuals',added,'TargetArray');wire(spawn,'ReturnValue',added,'NewItem')
    names=[name for name in g.list_available_nodes([pin(spawn,'ReturnValue',True)]) if name.endswith('|BindEventtoOnDestroyed')]
    base.require(len(names)==1,'Actor destruction binding '+str(names));bound=action(g,names[0],[pin(spawn,'ReturnValue',True)]);wire(added,'then',bound,'execute');wire(spawn,'ReturnValue',bound,'self');s.delegate(g,bound,'VisualDestroyed')
    wire(bound,'then',returned,'execute');wire(spawn,'ReturnValue',returned,'ReturnValue');finish(bp,g)
    # Preserve existing callbacks while adding explicit owner teardown, including pause.
    g=event_graph(bp)
    if any(x in bp.get_name() for x in ['_Projectile','_Area','_Set']):events=['ReceiveEndPlay']
    else:events=['ReceiveItemUnregistered','ReceiveItemSkillCancelled']
    for name in events:
        event=g.find_event_node(name) or B.add_event_override(bp,name,unreal.IntPoint(0,0));cleanup=call(g,B.generated_class(bp).get_path_name()+'.ClearRelicVisuals');value(cleanup,'Key','None');s.prepend(g,event,cleanup)
    tidy(g);base.require(B.compile_blueprint(bp),'Emitter lifetime '+bp.get_name());base.ASSETS.set_metadata_tag(bp,'RelicVisualEmitter','1');ensure_registry(bp);transfer_projectile_visuals(bp)


def ensure_registry(bp):
    if base.ASSETS.get_metadata_tag(bp,'RelicVisualRegistry')=='1':return
    g=G.create_and_edit_function_graph(bp,'RegisterRelicVisual');g.add_graph_input_parameter('Visual',s.obj(unreal.Actor));entry=g.list_all_nodes()[0]
    check=branch(g,entry,'then',valid(g,entry,'Visual'))
    added=call(g,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(check,'then',added,'execute');wire(get(g,'RelicVisuals'),'RelicVisuals',added,'TargetArray');wire(entry,'Visual',added,'NewItem')
    names=[name for name in g.list_available_nodes([pin(entry,'Visual',True)]) if name.endswith('|BindEventtoOnDestroyed')]
    base.require(len(names)==1,'Public visual registry destruction bind');bound=action(g,names[0],[pin(entry,'Visual',True)]);wire(added,'then',bound,'execute');wire(entry,'Visual',bound,'self');s.delegate(g,bound,'VisualDestroyed')
    g.set_function_is_public();tidy(g);base.require(B.compile_blueprint(bp),'Visual registry');base.ASSETS.set_metadata_tag(bp,'RelicVisualRegistry','1')


def transfer_projectile_visuals(bp):
    if not bp.get_name().endswith('_Projectile') or base.ASSETS.get_metadata_tag(bp,'RelicVisualTransfer')=='1':return
    # Impact/status/DOT visuals remain owned by the item after the projectile is consumed.
    owner_path=bp.get_path_name().split('.')[0].removesuffix('_Projectile');owner_bp=base.load(owner_path,unreal.Blueprint);ensure_emitter(owner_bp);base.save(owner_bp)
    g=G.get_graph_editor_by_name(bp,'EmitRelicVisual')
    added=next(n for n in g.list_all_nodes() if has(n,'TargetArray') and has(n,'NewItem') and pin(n,'TargetArray').list_connected_pins())
    incoming=pin(added,'execute').list_connected_pins();bound=pin(added,'then',True).list_connected_pins()[0].get_owning_node();outgoing=pin(bound,'then',True).list_connected_pins();visual=input_ref(added,'NewItem')
    register=call(g,B.generated_class(owner_bp).get_path_name()+'.RegisterRelicVisual')
    owner_field='OwningSet' if owner_path.endswith('_Set') else 'OwningItem';wire(get(g,owner_field),owner_field,register,'self');wire(visual[0],visual[1],register,'Visual')
    for q in incoming:base.require(q.try_create_connection(pin(register,'execute')),'Transfer visual registration')
    link_outputs(register,'then',outgoing);g.remove_nodes([added,bound]);finish(bp,g);base.ASSETS.set_metadata_tag(bp,'RelicVisualTransfer','1')


def emit(g,bp,previous,uid,asset_name,target=None,center=None,width=None,height=None,loop=False,lifetime=0,life_actor=None,motion=False,player_clock=False,stat_handle=None,status_handle=None,shield=None):
    base.ASSETS.remove_metadata_tag(bp,'RelicRenderSafety')
    base.ASSETS.set_metadata_tag(bp,'RelicPixelScale','32px=100cm')
    a=ASSETS[asset_name];n=call(g,B.generated_class(bp).get_path_name()+'.EmitRelicVisual')
    wire(previous,'then',n,'execute');value(n,'Flipbook',a['flipbook']);value(n,'Key',uid+':'+asset_name);value(n,'Id',asset_name)
    for key,val in [('Loop',str(loop).lower()),('Lifetime',lifetime),('Motion',str(motion).lower()),('TimeGroup','Player' if player_clock else 'World')]:value(n,key,val)
    if target:wire(target[0],target[1],n,'Target')
    if center:wire(center[0],center[1],n,'Center')
    elif target:wire(p.location(g,target[0],target[1]),'ReturnValue',n,'Center')
    else:wire(call(g,'/Script/Engine.Actor.K2_GetActorLocation'),'ReturnValue',n,'Center')
    rotation=call(g,'/Script/Engine.KismetMathLibrary.MakeRotator');value(rotation,'Roll',-90);wire(rotation,'ReturnValue',n,'Rotation')
    width=width or a['width']/base.PIXELS_PER_UNREAL_UNIT;height=height or a['height']/base.PIXELS_PER_UNREAL_UNIT
    if isinstance(width,tuple) or isinstance(height,tuple):
        scale=call(g,'/Script/Engine.KismetMathLibrary.MakeVector');value(scale,'Y',1)
        for field,amount,canvas in [('X',width,a['width']/base.PIXELS_PER_UNREAL_UNIT),('Z',height,a['height']/base.PIXELS_PER_UNREAL_UNIT)]:
            if isinstance(amount,tuple):wire(compare(g,amount,'Divide_DoubleDouble',canvas),'ReturnValue',scale,field)
            else:value(scale,field,amount/canvas)
        wire(scale,'ReturnValue',n,'Scale')
    else:value(n,'Scale',f'(X={width*base.PIXELS_PER_UNREAL_UNIT/a["width"]},Y=1,Z={height*base.PIXELS_PER_UNREAL_UNIT/a["height"]})')
    if life_actor:wire(life_actor[0],life_actor[1],n,'LifeActor')
    for field,handle,flag in [('StatHandle',stat_handle,'StatTracked'),('StatusHandle',status_handle,'StatusTracked')]:
        if handle:wire(handle[0],handle[1],n,field);value(n,flag,'true')
    if shield:
        handle,amount,broken=shield;wire(handle[0],handle[1],n,'ShieldHandle');wire(amount[0],amount[1],n,'ShieldAmount');value(n,'ShieldTracked','true');value(n,'Break',ASSETS[broken]['flipbook'])
    return n


def input_ref(n,field):
    links=pin(n,field).list_connected_pins()
    base.require(len(links)==1,'Expected linked data '+n.get_name()+'.'+field)
    return links[0].get_owning_node(),str(links[0].get_pin_name())


def source_uid(source,fallback):
    node,_=source
    if has(node,'SourceId'):
        key=pin(node,'SourceId').get_pin_value()
        if key.startswith('Set.'):
            _,sid,stage=key.split('.');return sid+'-'+stage
        return key.removeprefix('Relic.')
    return fallback


def wrap_visual(g,bp,node,callback,condition=None):
    old=pin(node,'then',True).list_connected_pins();pin(node,'then',True).break_pin_links()
    previous=node
    if condition:
        previous=branch(g,node,'then',condition[0],condition[1]);link_outputs(previous,'else',old)
    last=callback(previous);link_outputs(last,'then',old)


OPS={
    'heal':'/Script/Action_RogueLike.ARResourceBlueprintLibrary.RestoreHealth',
    'mana':'/Script/Action_RogueLike.ARResourceBlueprintLibrary.RestoreMana',
    'stamina':'/Script/Action_RogueLike.ARResourceBlueprintLibrary.RestoreStamina',
    'shield':'/Script/Action_RogueLike.ARResourceBlueprintLibrary.ApplyShield',
    'itemstat':'/Script/Action_RogueLike.ARLoadoutItemInstance.ApplyItemStatModifier',
    'stat':'/Script/Action_RogueLike.ARStatsBlueprintLibrary.ApplyStatModifier',
    'cc':'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl',
    'dot':'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyDamageOverTime',
    'damage':'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCombatDamage',
    'groggy':'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult',
    'immunity':'/Script/Action_RogueLike.ARLoadoutItemInstance.ApplyItemCCImmunity',
    'armor':'/Script/Action_RogueLike.ARLoadoutItemInstance.ApplyItemSuperArmor',
}


def bind_operations(bp,fallback,records):
    ensure_emitter(bp)
    for graph in B.list_graphs(bp):
        if graph.get_name() in ['EmitRelicVisual','ClearRelicVisuals','VisualDestroyed']:continue
        g=G.get_graph_editor(graph);original=list(g.list_all_nodes());titles={}
        for op,fn in OPS.items():
            probe=call(g,fn);titles[B.get_node_title(probe)]=op;g.remove_nodes([probe])
        for node in original:
            if not has(node,'then'):continue
            op=titles.get(B.get_node_title(node))
            if not op:continue
            uid=fallback;target=None;spec=None
            if op in ['shield','itemstat','stat','dot','immunity','armor']:
                spec,_=input_ref(node,'Spec');uid=source_uid(input_ref(spec,'Source'),fallback) if has(spec,'Source') else fallback
            elif has(node,'Source'):uid=source_uid(input_ref(node,'Source'),fallback)
            uses=USES.get(uid,{})
            if op in ['heal','mana','stamina']:
                kind={'heal':'체력 회복 입자','mana':'마나 회복 입자','stamina':'스태미나 회복 입자'}[op]
                name=uses.get(kind)
                if not name:continue
                target=input_ref(node,'Target');positive=compare(g,(node,'ReturnValue'),'Greater_DoubleDouble',0)
                wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,uid,name,target,player_clock=True), (positive,'ReturnValue'))
            elif op=='shield':
                names=[uses.get(k) for k in ['보호막 생성','보호막 유지','보호막 파괴']]
                if not all(names):continue
                target=input_ref(node,'Target');amount=input_ref(spec,'Amount') if pin(spec,'Amount').list_connected_pins() else None
                if amount is None:
                    literal=call(g,'/Script/Engine.KismetSystemLibrary.MakeLiteralFloat');value(literal,'Value',pin(spec,'Amount').get_pin_value());amount=(literal,'ReturnValue')
                def shield_emit(prev):
                    prev=emit(g,bp,prev,uid,names[0],target,player_clock=True)
                    return emit(g,bp,prev,uid,names[1],target,loop=True,lifetime=-1,player_clock=True,shield=((node,'ReturnValue'),amount,names[2]))
                wrap_visual(g,bp,node,shield_emit,(node,'bSuccess'));name=names[1]
            elif op in ['itemstat','stat']:
                stat=pin(spec,'StatType').get_pin_value()
                target=input_ref(node,'Target') if op=='stat' else (call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.GetItemOwner'),'ReturnValue')
                if op=='itemstat':wire(*source_item(g,bp),target[0],'self')
                name=uses.get('둔화 부착 루프') if stat=='MoveSpeed' and pin(spec,'Operation').get_pin_value()=='AdditivePercent' and float(pin(spec,'Value').get_pin_value() or 0)<0 else uses.get('그로기 증폭') if stat=='GroggyDamageAmplification' else uses.get('강화 발동 섬광')
                if not name:continue
                loop=name==uses.get('둔화 부착 루프')
                wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,uid,name,target,loop=loop,lifetime=-1 if loop else 0,player_clock=op=='itemstat',stat_handle=(node,'ReturnValue') if loop else None),(node,'bSuccess'))
            elif op=='cc':
                kind='속박 부착 루프' if pin(node,'CCType').get_pin_value()=='Root' else '기절 부착 루프';name=uses.get(kind)
                if not name:continue
                target=input_ref(node,'Target');wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,uid,name,target,loop=True,lifetime=-1,status_handle=(node,'ReturnValue')),(node,'bSuccess'))
            elif op=='dot':
                request,_=input_ref(spec,'DamageRequest');uid=source_uid(input_ref(request,'Source'),fallback);uses=USES.get(uid,{});name=uses.get('지속 피해 부착 루프')
                if not name:continue
                target=input_ref(request,'Target');duration=float(pin(spec,'Duration').get_pin_value());impact=uses.get('적중 섬광')
                def dot_emit(prev):
                    if impact:prev=emit(g,bp,prev,uid,impact,target)
                    return emit(g,bp,prev,uid,name,target,loop=True,lifetime=duration)
                wrap_visual(g,bp,node,dot_emit,(node,'bSuccess'))
            elif op in ['immunity','armor']:
                name=uses.get('상태 면역 윤곽')
                if not name:continue
                target=(call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.GetItemOwner'),'ReturnValue');wire(*source_item(g,bp),target[0],'self')
                duration=float(pin(spec,'Duration').get_pin_value());wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,uid,name,target,loop=True,lifetime=duration,player_clock=True),(node,'bSuccess'))
            else:continue  # Accepted damage requests are handled by bind_damage.
            records.append(dict(asset=bp.get_path_name(),graph=graph.get_name(),node=node.get_name(),id=uid,visual=name,op=op))
        tidy(g)
    base.require(B.compile_blueprint(bp),'Bound visual operations '+bp.get_name())


def bind_geometry(bp,key,records):
    if base.ASSETS.get_metadata_tag(bp,'RelicVisualGeometry')=='1':return
    ensure_emitter(bp)
    if bp.get_name().endswith('_Projectile'):
        uid='S10-2' if '_Set_Projectile' in bp.get_name() else key
        name=USES.get(uid,{}).get('이동 탄환')
        if key=='N077':name='FX_N059_projectile'
        if name:
            g=event_graph(bp);begin=existing_event(bp,g,'ReceiveBeginPlay');old=pin(begin,'then',True).list_connected_pins();pin(begin,'then',True).break_pin_links()
            self_node=p.self_ref(g);n=emit(g,bp,begin,uid,name,(self_node,'self'),loop=True,lifetime=-1,life_actor=(self_node,'self'),motion=True)
            link_outputs(n,'then',old);tidy(g);records.append(dict(asset=bp.get_path_name(),id=uid,visual=name,op='projectile'))
    if key=='N015' and bp.get_name().endswith('_Area'):
        g=event_graph(bp);begin=existing_event(bp,g,'ReceiveBeginPlay');old=pin(begin,'then',True).list_connected_pins();pin(begin,'then',True).break_pin_links();self_node=p.self_ref(g)
        n=emit(g,bp,begin,key,'FX_N015_field',(self_node,'self'),width=400,height=400,loop=True,lifetime=-1,life_actor=(self_node,'self'));link_outputs(n,'then',old);tidy(g);records.append(dict(asset=bp.get_path_name(),id=key,visual='FX_N015_field',op='field'))
    if key in ['N083','N127','N119'] and not any(x in bp.get_name() for x in ['_Set','_Area','_Projectile']):
        g=event_graph(bp);timer_fn='/Script/Action_RogueLike.ARActionComponent.SetGroupedActionTimerByEvent' if key=='N119' else '/Script/Action_RogueLike.ARLoadoutItemInstance.SetGroupedItemTimerByEvent';probe=call(g,timer_fn);title=B.get_node_title(probe);g.remove_nodes([probe])
        for node in list(g.list_all_nodes()):
            if B.get_node_title(node)!=title:continue
            delegate,_=input_ref(node,'Event');handler=str(B.get_create_delegate_function(delegate))
            if handler not in ['StormPulse','GroundPulse']:continue
            name='FX_'+key+'_field'
            def field(prev):
                if key=='N119':return emit(g,bp,prev,key,name,(s.e.owner(g),'ReturnValue'),width=500,height=500,loop=True,lifetime=5)
                center=(get(g,'AreaCenter'),'AreaCenter');width=300 if key=='N083' else 600
                return emit(g,bp,prev,key,name,center=center,width=width,height=width,loop=True,lifetime=3 if key=='N083' else 4)
            wrap_visual(g,bp,node,field,(node,'bSuccess'));records.append(dict(asset=bp.get_path_name(),id=key,visual=name,op='field'))
        tidy(g)
    base.require(B.compile_blueprint(bp),'Geometry '+bp.get_name());base.ASSETS.set_metadata_tag(bp,'RelicVisualGeometry','1')


def matches(g,fn):
    probe=call(g,fn);title=B.get_node_title(probe);g.remove_nodes([probe])
    return [n for n in g.list_all_nodes() if B.get_node_title(n)==title]


def existing_event(bp,g,name):
    probe=B.add_event_override(bp,name,unreal.IntPoint(0,0));title=B.get_node_title(probe)
    nodes=[n for n in g.list_all_nodes() if B.get_node_title(n)==title]
    connected=[n for n in nodes if pin(n,'then',True).list_connected_pins()]
    base.require(len(connected)<=1,'Ambiguous connected '+name)
    chosen=connected[0] if connected else nodes[0]
    g.remove_nodes([n for n in nodes if n!=chosen]);return chosen


def same_ref(a,b):return a[0]==b[0] and a[1]==b[1]


def bind_ranges(bp,key,records):
    if base.ASSETS.get_metadata_tag(bp,'RelicVisualRanges')=='3':return
    for graph in B.list_graphs(bp):
        if graph.get_name() in ['EmitRelicVisual','ClearRelicVisuals','VisualDestroyed','RegisterRelicVisual']:continue
        g=G.get_graph_editor(graph);seen=set()
        for damage in matches(g,OPS['damage']):
            req,_=input_ref(damage,'Request');uid=source_uid(input_ref(req,'Source'),key);name=USES.get(uid,{}).get('광역 파동')
            if not name or any(has(n,'Id') and pin(n,'Id').get_pin_value()==name for n in g.list_all_nodes()):continue
            target=input_ref(req,'Target');loop=target[0]
            if not has(loop,'Array') or not has(loop,'LoopBody'):continue
            query,_=input_ref(loop,'Array')
            if query.get_name() in seen:continue
            locations=[n for n in matches(g,'/Script/Engine.Actor.K2_GetActorLocation') if pin(n,'self').list_connected_pins() and same_ref(input_ref(n,'self'),target)]
            geometry=[]
            # Walk the saved data pins: promotable math nodes change their title with pin types.
            for loc in locations:
                for linked in pin(loc,'ReturnValue',True).list_connected_pins():
                    sub=linked.get_owning_node()
                    if str(linked.get_pin_name())!='A' or not has(sub,'B') or not pin(sub,'B').list_connected_pins() or not has(sub,'ReturnValue'):continue
                    for next_pin in pin(sub,'ReturnValue',True).list_connected_pins():
                        length=next_pin.get_owning_node()
                        if length not in matches(g,'/Script/Engine.KismetMathLibrary.VSizeXY'):continue
                        for distance_pin in pin(length,'ReturnValue',True).list_connected_pins():
                            check=distance_pin.get_owning_node()
                            if not has(check,'B') or not has(check,'ReturnValue'):continue
                            # The target-gate range comparator drives the existing branch.
                            if not any(str(q.get_pin_name())=='Condition' for q in pin(check,'ReturnValue',True).list_connected_pins()):continue
                            radius=input_ref(check,'B') if pin(check,'B').list_connected_pins() else float(pin(check,'B').get_pin_value())
                            geometry.append((input_ref(sub,'B'),radius))
            if len(geometry)!=1:
                unreal.log('VFX_RANGE_DIAGNOSTIC '+bp.get_name()+' '+uid+' '+str(len(geometry)));continue
            center,radius=geometry[0];diameter=(compare(g,radius,'Multiply_DoubleDouble',2),'ReturnValue') if isinstance(radius,tuple) else radius*2
            wrap_visual(g,bp,query,lambda prev:emit(g,bp,prev,uid,name,center=center,width=diameter,height=diameter));seen.add(query.get_name());records.append(dict(asset=bp.get_path_name(),id=uid,visual=name,op='area'))
        if key in ['N009','N120'] and graph.get_name()=='FireRay' and not any(has(n,'Id') and pin(n,'Id').get_pin_value()=='FX_'+key+'_beam' for n in g.list_all_nodes()):
            name='FX_'+key+'_beam'
            for trace in matches(g,'/Script/Engine.KismetSystemLibrary.SphereTraceMultiForObjects'):
                start=input_ref(trace,'Start');end=input_ref(trace,'End');delta=compare(g,end,'Subtract_VectorVector',start)
                length=call(g,'/Script/Engine.KismetMathLibrary.VSizeXY');wire(delta,'ReturnValue',length,'A')
                half=call(g,'/Script/Engine.KismetMathLibrary.VLerp');wire(*start,half,'A');wire(*end,half,'B');value(half,'Alpha',.5)
                facing=call(g,'/Script/Engine.KismetMathLibrary.MakeRotFromX');wire(delta,'ReturnValue',facing,'X');broken=call(g,'/Script/Engine.KismetMathLibrary.BreakRotator');wire(facing,'ReturnValue',broken,'InRot');rotation=call(g,'/Script/Engine.KismetMathLibrary.MakeRotator');wire(broken,'Yaw',rotation,'Yaw');value(rotation,'Roll',-90)
                def beam(prev):
                    n=emit(g,bp,prev,key,name,center=(half,'ReturnValue'),width=(length,'ReturnValue'),height=60 if key=='N009' else 20);pin(n,'Rotation').break_pin_links();wire(rotation,'ReturnValue',n,'Rotation');return n
                wrap_visual(g,bp,trace,beam);records.append(dict(asset=bp.get_path_name(),id=key,visual=name,op='beam'))
        tidy(g)
    base.require(B.compile_blueprint(bp),'Visual ranges '+bp.get_name());base.ASSETS.set_metadata_tag(bp,'RelicVisualRanges','3')


def suspend_shield_loops(bp):
    # The current public shield event aggregates damage with an invalid handle.
    # Replace per-source loops with the approved single aggregate border; keep creation flashes.
    for graph in B.list_graphs(bp):
        g=G.get_graph_editor(graph)
        for node in list(g.list_all_nodes()):
            if not has(node,'ShieldTracked') or not has(node,'then') or pin(node,'ShieldTracked').get_pin_value().lower()!='true':continue
            incoming=pin(node,'execute').list_connected_pins();outgoing=pin(node,'then',True).list_connected_pins()
            for q in incoming:
                for old in outgoing:base.require(q.try_create_connection(old),'Preserve gameplay while shield visual waits')
            g.remove_nodes([node])
    base.require(B.compile_blueprint(bp),'Suspend unobservable per-handle shield loops')


def bind_shields(bp,key,records):
    upgrade_shield_emitter(bp)
    if base.ASSETS.get_metadata_tag(bp,'RelicShieldBinding')=='1':return
    suspend_shield_loops(bp);upgrade_shield_emitter(bp)
    for graph in B.list_graphs(bp):
        g=G.get_graph_editor(graph)
        for node in matches(g,OPS['shield']):
            target=input_ref(node,'Target');spec,_=input_ref(node,'Spec');uid=source_uid(input_ref(spec,'Source'),key)
            if not USES.get(uid,{}).get('보호막 생성'):continue
            literal=call(g,'/Script/Engine.KismetSystemLibrary.MakeLiteralFloat');value(literal,'Value',-1)
            def common(prev):
                n=emit(g,bp,prev,uid,'FX_Shared_shieldLoop',target,loop=True,lifetime=-1,player_clock=True,shield=((node,'ReturnValue'),(literal,'ReturnValue'),'FX_Shared_shieldBreak'))
                value(n,'Key','SharedShield');return n
            wrap_visual(g,bp,node,common,(node,'bSuccess'));records.append(dict(asset=bp.get_path_name(),id=uid,visual='FX_Shared_shieldLoop',op='aggregate_shield'))
        tidy(g)
    base.require(B.compile_blueprint(bp),'Aggregate shield '+bp.get_name());base.ASSETS.set_metadata_tag(bp,'RelicShieldBinding','1')


def segment(g,bp,prev,uid,name,start,end,height=32):
    delta=compare(g,end,'Subtract_VectorVector',start);length=call(g,'/Script/Engine.KismetMathLibrary.VSizeXY');wire(delta,'ReturnValue',length,'A')
    half=call(g,'/Script/Engine.KismetMathLibrary.VLerp');wire(*start,half,'A');wire(*end,half,'B');value(half,'Alpha',.5)
    facing=call(g,'/Script/Engine.KismetMathLibrary.MakeRotFromX');wire(delta,'ReturnValue',facing,'X');broken=call(g,'/Script/Engine.KismetMathLibrary.BreakRotator');wire(facing,'ReturnValue',broken,'InRot');rotation=call(g,'/Script/Engine.KismetMathLibrary.MakeRotator');wire(broken,'Yaw',rotation,'Yaw');value(rotation,'Roll',-90)
    n=emit(g,bp,prev,uid,name,center=(half,'ReturnValue'),width=(length,'ReturnValue'),height=height);pin(n,'Rotation').break_pin_links();wire(rotation,'ReturnValue',n,'Rotation');return n


def bind_damage(bp,key,records):
    if base.ASSETS.get_metadata_tag(bp,'RelicDamageVisuals')=='4':return
    for graph in B.list_graphs(bp):
        g=G.get_graph_editor(graph)
        for old_node in list(g.list_all_nodes()):
            if not has(old_node,'Id') or pin(old_node,'Id').get_pin_value() not in ASSETS:continue
            if ASSETS[pin(old_node,'Id').get_pin_value()]['kind']!='연쇄 연결광':continue
            incoming=pin(old_node,'execute').list_connected_pins();outgoing=pin(old_node,'then',True).list_connected_pins()
            for q in incoming:
                for old in outgoing:base.require(q.try_create_connection(old),'Replace chain orientation')
            g.remove_nodes([old_node])
        for node in matches(g,OPS['damage']):
            req,_=input_ref(node,'Request');uid=source_uid(input_ref(req,'Source'),key);uses=USES.get(uid,{})
            name=uses.get('적중 섬광');chain=uses.get('연쇄 연결광') or uses.get('연쇄 광선')
            # Manifest wording is the source of truth; support its chain asset by ID.
            chain=chain or next((a['name'] for a in PACK['assets'] if a['name'].endswith('_chain') and any(u['id']==uid for u in a['uses'])),None)
            if name and any(has(n,'Id') and pin(n,'Id').get_pin_value()==name for n in g.list_all_nodes()):name=None
            if not name and not chain:continue
            target=input_ref(req,'Target');start=None
            if chain:
                contexts=[n for n in g.list_all_nodes() if has(n,'ARDamageHitContext') and has(n,'Target') and has(n,'Attacker')]
                if contexts:start=(contexts[0],'TargetLocationSnapshot') if uid=='N086' else (p.location(g,contexts[0],'Target'),'ReturnValue')
                elif graph.get_name()=='ContinueChain':
                    field='VFXOrigin'+node.get_name();base.require(g.add_local_variable(field,s.struct('CoreUObject.Vector')),'Chain visual origin snapshot')
                    # Capture before the existing chain center advances to the selected enemy.
                    previous=pin(node,'execute').list_connected_pins()[0].get_owning_node()
                    while not (previous.get_class().get_name()=='K2Node_VariableSet' and has(previous,'ChainOrigin')):
                        previous=pin(previous,'execute').list_connected_pins()[0].get_owning_node()
                    incoming=pin(previous,'execute').list_connected_pins();snapshot=g.add_set_local_variable_node(field);wire(g.add_get_local_variable_node('ChainOrigin'),'ChainOrigin',snapshot,field)
                    for q in incoming:base.require(q.try_create_connection(pin(snapshot,'execute')),'Capture chain origin')
                    wire(snapshot,'then',previous,'execute');start=(g.add_get_local_variable_node(field),field)
                else:start=(p.location(g,*input_ref(req,'Attacker')),'ReturnValue')
            r=action(g,'Utilities|Struct|BreakARCombatDamageResult');wire(node,'ReturnValue',r,'ARCombatDamageResult')
            applied=compare(g,(r,'Outcome'),'EqualEqual_ByteByte',unreal.ARDamageOutcome.APPLIED.value);queued=compare(g,(r,'Outcome'),'EqualEqual_ByteByte',unreal.ARDamageOutcome.QUEUED.value);accepted=compare(g,(applied,'ReturnValue'),'BooleanOR',(queued,'ReturnValue'))
            def play(prev):
                if chain:prev=segment(g,bp,prev,uid,chain,start,(p.location(g,*target),'ReturnValue'))
                if name:prev=emit(g,bp,prev,uid,name,target)
                return prev
            wrap_visual(g,bp,node,play,(accepted,'ReturnValue'));records.append(dict(asset=bp.get_path_name(),id=uid,visual=name or chain,op='accepted_damage'))
        tidy(g)
    base.require(B.compile_blueprint(bp),'Damage visuals '+bp.get_name());base.ASSETS.set_metadata_tag(bp,'RelicDamageVisuals','4')


def bind_special(bp,key,records):
    if base.ASSETS.get_metadata_tag(bp,'RelicSpecialVisuals')=='2':return
    for graph in B.list_graphs(bp):
        g=G.get_graph_editor(graph);original=list(g.list_all_nodes())
        for node in original:
            if node.get_class().get_name()!='K2Node_VariableSet':continue
            if has(node,'Armed'):
                uid='S11-3' if bp.get_name().endswith('_Set') else key
                if not USES.get(uid,{}).get('강화 충전 표시'):continue
                charged=pin(node,'Armed').get_pin_value().lower()=='true'
                if charged:
                    own=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.GetItemOwner');wire(*source_item(g,bp),own,'self')
                    wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,uid,'FX_Shared_charge',(own,'ReturnValue'),loop=True,lifetime=10 if key=='N076' else 6))
                else:
                    def clear(prev):
                        n=call(g,B.generated_class(bp).get_path_name()+'.ClearRelicVisuals');wire(prev,'then',n,'execute');value(n,'Key',uid+':FX_Shared_charge');return n
                    wrap_visual(g,bp,node,clear)
                records.append(dict(asset=bp.get_path_name(),id=uid,visual='FX_Shared_charge',op='charge'))
            if key=='N115' and graph.get_name()=='PlaceMark' and has(node,'MarkLocation'):
                if not any(has(n,'Id') and pin(n,'Id').get_pin_value()=='FX_N115_warning' for n in g.list_all_nodes()):
                    wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,key,'FX_N115_warning',center=(get(g,'MarkLocation'),'MarkLocation'),width=360,height=360,loop=True,lifetime=.6));records.append(dict(asset=bp.get_path_name(),id=key,visual='FX_N115_warning',op='warning'))
            if graph.get_name()=='HandleDamageEvaded' and has(node,'NextProcTime'):
                name=USES.get(key,{}).get('회피 성공 섬광')
                if name:
                    own=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.GetItemOwner');wire(*source_item(g,bp),own,'self')
                    wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,key,name,(own,'ReturnValue'),player_clock=True));records.append(dict(asset=bp.get_path_name(),id=key,visual=name,op='evade'))
        for node in matches(g,OPS['groggy']):
            uid=source_uid(input_ref(node,'Source'),key);name=USES.get(uid,{}).get('그로기 충격 섬광')
            if not name:continue
            out=action(g,'Utilities|Struct|BreakARStaggerResult');wire(node,'ReturnValue',out,'ARStaggerResult');positive=compare(g,(out,'FinalGroggyDamage'),'Greater_IntInt',0)
            r=action(g,'Utilities|Struct|BreakARCombatDamageResult');wire(*input_ref(node,'DamageResult'),r,'ARCombatDamageResult');ctx=s.context(g,r)
            wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,uid,name,(ctx,'Target')),(positive,'ReturnValue'));records.append(dict(asset=bp.get_path_name(),id=uid,visual=name,op='groggy_result'))
        if key=='N037':
            for node in matches(g,OPS['damage']):
                req,_=input_ref(node,'Request')
                if pin(req,'Delivery').get_pin_value()!='DamageOverTime':continue
                r=action(g,'Utilities|Struct|BreakARCombatDamageResult');wire(node,'ReturnValue',r,'ARCombatDamageResult');ok=compare(g,(r,'Outcome'),'EqualEqual_ByteByte',unreal.ARDamageOutcome.APPLIED.value)
                wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,key,'FX_Shared_dotPhysical',input_ref(req,'Target'),loop=True,lifetime=1),(ok,'ReturnValue'));records.append(dict(asset=bp.get_path_name(),id=key,visual='FX_Shared_dotPhysical',op='periodic_dot'))
        if bp.get_name().endswith('_Set_Projectile'):
            for node in matches(g,OPS['damage']):
                req,_=input_ref(node,'Request');r=action(g,'Utilities|Struct|BreakARCombatDamageResult');wire(node,'ReturnValue',r,'ARCombatDamageResult');ok=compare(g,(r,'Outcome'),'EqualEqual_ByteByte',unreal.ARDamageOutcome.APPLIED.value)
                wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,'S10-2','FX_S10_2_impact',input_ref(req,'Target')),(ok,'ReturnValue'));records.append(dict(asset=bp.get_path_name(),id='S10-2',visual='FX_S10_2_impact',op='ghost_hit'))
        tidy(g)
    base.require(B.compile_blueprint(bp),'Special visuals '+bp.get_name());base.ASSETS.set_metadata_tag(bp,'RelicSpecialVisuals','2')


def main():
    make_visual();upgrade_shield_visual();records=[];changed=[]
    unused={'BindLifetime_0','UnbindLifetime_0','UpdateVisual_0'} & set(B.list_graph_names(VISUAL))
    if unused:
        for name in unused:B.remove_function_graph(VISUAL,name)
        base.require(B.compile_blueprint(VISUAL),'Remove unused visual draft functions');base.save(VISUAL)
    if '--bind' in sys.argv:
        keys=['N007','N010','N023','N037','N103','N119'] if '--pilot' in sys.argv else [r['id'] for r in base.ROWS]
        registry=unreal.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(synchronous_search=True)
        for key in keys:
            row=next(r for r in base.ROWS if r['id']==key);root=base.relic_paths(row)['definition_asset'].rsplit('/Data/',1)[0]+'/Runtime'
            for data in registry.get_assets_by_path(root,recursive=True):
                if str(data.asset_class_path.asset_name)!='Blueprint' or str(data.asset_name).endswith('_SetContext'):continue
                bp=data.get_asset()
                if base.ASSETS.get_metadata_tag(bp,'RelicVisualOperations')=='1':
                    ensure_emitter(bp)
                    if '--geometry' in sys.argv:bind_geometry(bp,key,records);bind_ranges(bp,key,records)
                    if '--complete' in sys.argv:bind_shields(bp,key,records);bind_damage(bp,key,records);bind_special(bp,key,records);bind_remaining(bp,key,records);fix_midpoints(bp)
                    base.save(bp);changed.append(str(data.package_name));continue
                before=len(records);bind_operations(bp,key,records)
                base.ASSETS.set_metadata_tag(bp,'RelicVisualOperations','1')
                if '--geometry' in sys.argv:bind_geometry(bp,key,records);bind_ranges(bp,key,records)
                if '--complete' in sys.argv:bind_shields(bp,key,records);bind_damage(bp,key,records);bind_special(bp,key,records);bind_remaining(bp,key,records);fix_midpoints(bp)
                base.save(bp);changed.append(str(data.package_name))
                unreal.log('RELIC_VFX_BOUND '+bp.get_name()+' '+str(len(records)-before))
        (OUT/'operation_bindings.json').write_text(json.dumps(dict(success=True,changed=changed,bindings=records),ensure_ascii=False,indent=2),encoding='utf-8')
        allow_path=OUT/'allowed_changes.json';allowed=json.loads(allow_path.read_text(encoding='utf-8')) if allow_path.exists() else []
        allowed.extend('Content/'+path.removeprefix('/Game/')+'.uasset' for path in changed);allow_path.write_text(json.dumps(sorted(set(allowed)),indent=2),encoding='utf-8')
        import runpy
        runpy.run_path(str(base.PROJECT/'Scripts/Relics/fix_relic_visual_render.py'))
    report=dict(success=True,visual_actor=VISUAL_PATH,operation_bindings=len(records),gameplay_bound='--bind' in sys.argv)
    (OUT/'runtime_create.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if '--verify' in sys.argv:
        import runpy
        runpy.run_path(str(base.PROJECT/'Scripts/Relics/check_relic_vfx.py'))


def bind_remaining(bp,key,records):
    if key not in ['N037','N078','N098'] or base.ASSETS.get_metadata_tag(bp,'RelicRemainingVisuals')=='1':return
    if any(suffix in bp.get_name() for suffix in ['_Set','_Projectile','_Area']):return
    if key=='N037':
        g=G.get_graph_editor_by_name(bp,'OrganPulse')
        for node in matches(g,OPS['damage']):
            req,_=input_ref(node,'Request');r=action(g,'Utilities|Struct|BreakARCombatDamageResult');wire(node,'ReturnValue',r,'ARCombatDamageResult');ok=compare(g,(r,'Outcome'),'EqualEqual_ByteByte',unreal.ARDamageOutcome.APPLIED.value)
            # Current organ pulses deal direct Magic damage. Reuse the particle as a hit residue, not a fake DOT status.
            wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,key,'FX_Shared_dotPhysical',input_ref(req,'Target')),(ok,'ReturnValue'))
        name='FX_Shared_dotPhysical'
    elif key=='N078':
        g=event_graph(bp);node=existing_event(bp,g,'ExecuteItemSkill');own=s.e.owner(g)
        wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,key,'FX_N078_area',(own,'ReturnValue'),width=300,height=300));name='FX_N078_area'
    else:
        g=G.get_graph_editor_by_name(bp,'HandleDamageEvaded');node=next(n for n in g.list_all_nodes() if n.get_class().get_name()=='K2Node_VariableSet' and has(n,'NextProcTime'));own=s.e.owner(g)
        wrap_visual(g,bp,node,lambda prev:emit(g,bp,prev,key,'FX_N098_area',(own,'ReturnValue'),width=360,height=360));name='FX_N098_area'
    tidy(g);base.require(B.compile_blueprint(bp),'Remaining visuals '+bp.get_name());records.append(dict(asset=bp.get_path_name(),id=key,visual=name,op='remaining'));base.ASSETS.set_metadata_tag(bp,'RelicRemainingVisuals','1')


def fix_midpoints(bp):
    if base.ASSETS.get_metadata_tag(bp,'RelicVisualMidpoints')=='1':return
    for graph in B.list_graphs(bp):
        g=G.get_graph_editor(graph)
        for node in list(g.list_all_nodes()):
            if not has(node,'Id') or pin(node,'Id').get_pin_value() not in ASSETS:continue
            if ASSETS[pin(node,'Id').get_pin_value()]['kind'] not in ['연쇄 연결광','직선 광선']:continue
            half,_=input_ref(node,'Center')
            if has(half,'Alpha'):continue
            added,_=input_ref(half,'A')
            midpoint=call(g,'/Script/Engine.KismetMathLibrary.VLerp');wire(*input_ref(added,'A'),midpoint,'A');wire(*input_ref(added,'B'),midpoint,'B');value(midpoint,'Alpha',.5)
            pin(node,'Center').break_pin_links();wire(midpoint,'ReturnValue',node,'Center')
        tidy(g)
    base.require(B.compile_blueprint(bp),'Native midpoint '+bp.get_name());base.ASSETS.set_metadata_tag(bp,'RelicVisualMidpoints','1')


if __name__=='__main__':main()
