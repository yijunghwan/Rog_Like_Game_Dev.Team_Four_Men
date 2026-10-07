"""Last sixteen relics: content actors, existing AR damage/lifetime APIs only."""
import json,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import create_relic_response_batch as shared
import create_effect_relic_batch as effect
import create_relic_guard_batch as guard
from create_relic_reaction_batch import end_action
from create_relic_combat_batch import finish_hit
from create_effect_relic_batch import B,G,action,branch,call,event_graph,hit_function,owner,pin,power_amount,secondary_damage,source,tidy,value,wire
base=effect.base
IDS=['N009','N015','N023','N030','N032','N059','N077','N079','N087','N101','N102','N103','N105','N120','N121','N131']
ACTIVE={'N009':(26,18,0),'N015':(26,16,0),'N023':(24,12,8),'N077':(18,6,0),'N079':(16,6,0),'N101':(26,16,0),'N102':(28,18,0),'N103':(24,12,0),'N105':(24,16,0),'N120':(32,25,0),'N121':(30,24,0),'N131':(30,24,0)}
# range -1: homing lasts until impact, lost target, obstacle or item shutdown.
SHOTS={'N023':(650,900,2,'Physical',False),'N030':(-1,700,.65,'Magic',False),'N032':(-1,700,.75,'Magic',False),'N059':(600,350,.45,'Physical',False),'N077':(300,900,.35,'Physical',False),'N079':(400,900,1,'Magic',False),'N087':(450,900,.45,'Magic',False),'N101':(600,900,.8,'Physical',True),'N103':(450,900,.6,'Physical',False),'N105':(-1,700,1.4,'Magic',False),'N121':(900,900,3,'Physical',True),'N131':(700,900,2.5,'Physical',True)}
ROOTS={'N023':2,'N121':1}
DOTS={'N103':(.4,5),'N131':(.7,4)}
ACTORS={}
ENV_TYPES='(ObjectTypeQuery1,ObjectTypeQuery2,ObjectTypeQuery13)'


def object_type(cls):return B.get_object_reference_type(cls)
def struct_type(name):return B.get_struct_type(unreal.load_object(None,'/Script/'+name))
def get(graph,name):return graph.add_get_member_variable_node(name)
def store(graph,prev,name,data,output='then'):return shared.store(graph,prev,name,data,output)
def location(graph,node,field='ReturnValue'):return shared.location(graph,node,field)
def vector(graph,previous_name):return (get(graph,previous_name),previous_name)
def complete(bp,graph,label,public=False):
    if public:graph.set_function_is_public();tidy(graph);base.require(B.compile_blueprint(bp),label)
    else:guard.complete_function(bp,graph,label)
def actor_caster(graph):
    item=get(graph,'OwningItem');caster=owner(graph);wire(item,'OwningItem',caster,'self');return caster

def add_var(graph,name,kind,default=None):
    ok=graph.add_member_variable(name,kind,default) if default is not None else graph.add_member_variable(name,kind)
    base.require(ok or get(graph,name) is not None,'Member '+name)

def array_loop(graph,prev,name,output='then',local=False):
    loop=graph.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    wire(prev,output,loop,'Exec');wire(graph.add_get_local_variable_node(name) if local else get(graph,name),name,loop,'Array');return loop

def array_add(graph,prev,name,node,field):
    add=call(graph,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(prev,'then',add,'execute');wire(get(graph,name),name,add,'TargetArray');wire(node,field,add,'NewItem');return add

def actor_destroy(graph,prev,output='then'):
    n=call(graph,'/Script/Engine.Actor.K2_DestroyActor');wire(prev,output,n,'execute');return n

def wall_trace(graph,prev,start,end,radius=10):
    n=call(graph,'/Script/Engine.KismetSystemLibrary.SphereTraceSingleForObjects');wire(prev,'then',n,'execute');wire(start[0],start[1],n,'Start');wire(end[0],end[1],n,'End')
    value(n,'Radius',radius);value(n,'bTraceComplex','false');value(n,'DrawDebugType','None')
    add_var(graph,'ObstacleTypes',pin(n,'ObjectTypes').get_pin_type(),ENV_TYPES);wire(get(graph,'ObstacleTypes'),'ObstacleTypes',n,'ObjectTypes')
    hit=call(graph,'/Script/Engine.GameplayStatics.BreakHitResult');wire(n,'OutHit',hit,'Hit')
    clipped=call(graph,'/Script/Engine.KismetMathLibrary.SelectVector');wire(hit,'Location',clipped,'A');wire(end[0],end[1],clipped,'B');wire(n,'ReturnValue',clipped,'bPickA');return n,clipped

def enemy_trace(graph,prev,start,end,radius=10,excluded=None):
    n=call(graph,'/Script/Engine.KismetSystemLibrary.SphereTraceMultiForObjects');wire(prev,'then',n,'execute');wire(start[0],start[1],n,'Start');wire(end[0],end[1],n,'End')
    value(n,'Radius',radius);value(n,'bTraceComplex','false');value(n,'DrawDebugType','None')
    # Native ARBaseEnemy uses Pawn; content enemies may use AREnemy. Damage API filters teams.
    add_var(graph,'EnemyObjectTypes',pin(n,'ObjectTypes').get_pin_type(),'(ObjectTypeQuery3,ObjectTypeQuery8)');wire(get(graph,'EnemyObjectTypes'),'EnemyObjectTypes',n,'ObjectTypes')
    if excluded:wire(excluded[0],excluded[1],n,'ActorsToIgnore')
    loop=graph.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak');wire(n,'then',loop,'Exec');wire(n,'OutHits',loop,'Array')
    hit=call(graph,'/Script/Engine.GameplayStatics.BreakHitResult');wire(loop,'ArrayElement',hit,'Hit');return loop,hit

def ray_endpoint(graph,caster,distance,direction=None):
    origin=location(graph,caster)
    aim=call(graph,'/Script/Action_RogueLike.ARBaseCharacter.GetAimDirection') if direction is None else direction[0]
    if direction is None:wire(caster,'ReturnValue',aim,'self')
    normal=call(graph,'/Script/Engine.KismetMathLibrary.Vector_Normal2D');wire(aim,'ReturnValue' if direction is None else direction[1],normal,'A')
    length=call(graph,'/Script/Engine.KismetMathLibrary.Vector_ClampSize2D');wire(normal,'ReturnValue',length,'A');value(length,'Min',distance);value(length,'Max',distance)
    end=call(graph,'/Script/Engine.KismetMathLibrary.Add_VectorVector');wire(origin,'ReturnValue',end,'A');wire(length,'ReturnValue',end,'B');return origin,normal,end


def seed_runtime(bp,row):
    graph=event_graph(bp);add_var(graph,'OwnedActors',B.get_array_type(object_type(unreal.Actor)))
    if row['id'] in DOTS:
        add_var(graph,'OwnDots',B.get_array_type(struct_type('Action_RogueLike.ARDotHandle')))
        g=G.create_and_edit_function_graph(bp,'RememberDot');g.add_graph_input_parameter('Handle',struct_type('Action_RogueLike.ARDotHandle'));entry=g.list_all_nodes()[0]
        check=branch(g,entry,'then',call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'));array_add(g,check,'OwnDots',entry,'Handle')
        remove=call(g,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.RemoveDamageOverTime');wire(check,'else',remove,'execute');wire(entry,'Handle',remove,'Handle');complete(bp,g,'Owned DOT handoff',True)
    if row['id']=='N079':
        add_var(graph,'SlowTargets',B.get_array_type(object_type(unreal.Actor)))
        g=G.create_and_edit_function_graph(bp,'RememberSlow');g.add_graph_input_parameter('Target',object_type(unreal.Actor));array_add(g,g.list_all_nodes()[0],'SlowTargets',g.list_all_nodes()[0],'Target');complete(bp,g,'Owned slow handoff',True)
    base.require(B.compile_blueprint(bp),'Runtime seed')


def runtime_cleanup(bp,row):
    # ponytail: spent handles stay until item shutdown; compact on reuse if long-run profiling warrants it.
    graph=G.create_and_edit_function_graph(bp,'CleanupContent');entry=graph.list_all_nodes()[0];loop=array_loop(graph,entry,'OwnedActors')
    valid=call(graph,'/Script/Engine.KismetSystemLibrary.IsValid');wire(loop,'ArrayElement',valid,'Object');check=branch(graph,loop,'LoopBody',valid)
    destroy=call(graph,'/Script/Engine.Actor.K2_DestroyActor');wire(check,'then',destroy,'execute');wire(loop,'ArrayElement',destroy,'self')
    previous,output=loop,'Completed'
    if row['id'] in DOTS:
        loop=array_loop(graph,previous,'OwnDots',output);remove=call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.RemoveDamageOverTime');wire(loop,'LoopBody',remove,'execute');wire(loop,'ArrayElement',remove,'Handle');previous,output=loop,'Completed'
    if row['id']=='N079':
        loop=array_loop(graph,previous,'SlowTargets',output);valid=call(graph,'/Script/Engine.KismetSystemLibrary.IsValid');wire(loop,'ArrayElement',valid,'Object');check=branch(graph,loop,'LoopBody',valid)
        remove=call(graph,'/Script/Action_RogueLike.ARStatsBlueprintLibrary.RemoveStatModifiersBySource');wire(check,'then',remove,'execute');wire(loop,'ArrayElement',remove,'Target');value(remove,'Category','Relic');value(remove,'SourceId',row['id']);previous,output=loop,'Completed'
    clear=call(graph,'/Script/Engine.KismetArrayLibrary.Array_Clear');wire(previous,output,clear,'execute');wire(get(graph,'OwnedActors'),'OwnedActors',clear,'TargetArray');complete(bp,graph,'Content shutdown')
    graph=event_graph(bp);removed=graph.find_event_node('ReceiveItemUnregistered') or B.add_event_override(bp,'ReceiveItemUnregistered',unreal.IntPoint(0,600));old=pin(removed,'then',True).list_connected_pins();pin(removed,'then',True).break_pin_links()
    cleanup=call(graph,B.generated_class(bp).get_path_name()+'.CleanupContent');wire(removed,'then',cleanup,'execute')
    for p in old:base.require(pin(cleanup,'then',True).try_create_connection(p),'Keep existing unbind')
    tidy(graph)


def self_ref(graph):
    for name in [n for n in graph.list_available_nodes([]) if n.split('|')[0] in ['Variables','변수']]:
        node=action(graph,name)
        if unreal.Object.get_class(node).get_name()=='K2Node_Self':return node
        graph.remove_nodes([node])
    raise RuntimeError('No Self reference in variable actions: '+str([n for n in graph.list_available_nodes([]) if '변수' in n or 'Variables' in n]))


def spawn_shot(graph,prev,row,caster,start,direction,target=None,angle=0,damage_name=None,alternate=None):
    actor=ACTORS[row['id']];spawn=action(graph,'Game|SpawnActorfromClass');value(spawn,'Class',B.generated_class(actor).get_path_name());wire(prev,'then',spawn,'execute')
    if alternate:wire(alternate[0],alternate[1],spawn,'execute')
    transform=call(graph,'/Script/Engine.KismetMathLibrary.MakeTransform');wire(start[0],start[1],transform,'Location');wire(transform,'ReturnValue',spawn,'SpawnTransform');value(spawn,'CollisionHandlingOverride','AlwaysSpawn')
    wire(caster,'ReturnValue',spawn,'Owner')
    # The owning runtime is ExposeOnSpawn; all movement state is per spawned actor.
    self_node=self_ref(graph);wire(self_node,'self',spawn,'OwningItem')
    wire(power_amount(graph,caster,SHOTS[row['id']][2]),'ReturnValue',spawn,'DamageAmount')
    rotated=call(graph,'/Script/Engine.KismetMathLibrary.RotateAngleAxis');wire(direction[0],direction[1],rotated,'InVect');value(rotated,'AngleDeg',angle);value(rotated,'Axis','(X=0,Y=0,Z=1)');wire(rotated,'ReturnValue',spawn,'Direction')
    if target:wire(target[0],target[1],spawn,'HomingTarget')
    if damage_name:value(spawn,'DamageName',damage_name)
    return array_add(graph,spawn,'OwnedActors',spawn,'ReturnValue')


def make_projectile_actor(row,runtime_bp,owning_item_class=None):
    path=row['runtime_asset']+'_Projectile'
    if base.ASSETS.does_asset_exist(path):
        actor=base.load(path,unreal.Blueprint);base.require(B.compile_blueprint(actor),'Projectile reload');ACTORS[row['id']]=actor;return actor
    base.require(not base.CHECK_ONLY,'Missing '+path)
    actor=B.create_blueprint_asset_with_parent(path,unreal.Actor);graph=event_graph(actor)
    actor_type=object_type(unreal.Actor);vec=struct_type('CoreUObject.Vector');real=B.get_basic_type_by_name('real')
    for name,kind,default in [('OwningItem',object_type(owning_item_class or B.generated_class(runtime_bp)),None),('Direction',vec,None),('HomingTarget',actor_type,None),('DamageAmount',real,'0'),('DamageName',B.get_basic_type_by_name('name'),'Relic.'+row['id']),('Position',vec,None),('Remaining',real,str(SHOTS[row['id']][0])),('HitActors',B.get_array_type(actor_type),None),('Consumed',B.get_basic_type_by_name('bool'),'false')]:add_var(graph,name,kind,default)
    for name in ['OwningItem','Direction','HomingTarget','DamageAmount','DamageName']:
        B.set_blueprint_variable_instance_editable(actor,name,True);B.set_blueprint_variable_expose_on_spawn(actor,name,True)
    graph=G.create_and_edit_function_graph(actor,'ImpactTarget');graph.add_graph_input_parameter('Target',actor_type);entry=graph.list_all_nodes()[0];caster=actor_caster(graph)
    applied=secondary_damage(graph,entry,row,caster,(entry,'Target'),(get(graph,'DamageAmount'),'DamageAmount'),SHOTS[row['id']][3])
    # Each N032 bolt has its own request name while still suppressing on-hit recursion.
    request=next(n for n in graph.list_all_nodes() if any(str(p.get_pin_name())=='DamageName' for p in n.list_all_pins()))
    pin(request,'DamageName').break_pin_links();wire(get(graph,'DamageName'),'DamageName',request,'DamageName')
    result=action(graph,'Utilities|Struct|BreakARCombatDamageResult');wire(applied,'ReturnValue',result,'ARCombatDamageResult')
    ok=call(graph,'/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte');wire(result,'Outcome',ok,'A');value(ok,'B',unreal.ARDamageOutcome.APPLIED.value);check=branch(graph,applied,'then',ok)
    alive=call(graph,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(result,'bKilledTarget',alive,'A');check=branch(graph,check,'then',alive)
    if row['id']=='N121':
        impact=call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult');wire(check,'then',impact,'execute');wire(applied,'ReturnValue',impact,'DamageResult');value(impact,'BaseStaggerDamage',0);value(impact,'EffectName','Relic.N121');wire(source(graph,row),'ARSourceInfo',impact,'Source');check=impact
    if row['id'] in ROOTS:
        cc=call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl');wire(check,'then',cc,'execute');wire(entry,'Target',cc,'Target');value(cc,'CCType','Root');value(cc,'Duration',ROOTS[row['id']]);wire(source(graph,row),'ARSourceInfo',cc,'Source')
    if row['id']=='N079':
        added=effect.slow(graph,check,(entry,'Target'),row,10,3)
        remember=call(graph,B.generated_class(runtime_bp).get_path_name()+'.RememberSlow');wire(added,'then',remember,'execute');wire(get(graph,'OwningItem'),'OwningItem',remember,'self');wire(entry,'Target',remember,'Target')
    if row['id'] in DOTS:
        fraction,duration=DOTS[row['id']];amount=call(graph,'/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble');wire(get(graph,'DamageAmount'),'DamageAmount',amount,'A');value(amount,'B',fraction/SHOTS[row['id']][2])
        req=action(graph,'Utilities|Struct|MakeARCombatDamageRequest');wire(caster,'ReturnValue',req,'Attacker');wire(entry,'Target',req,'Target');wire(amount,'ReturnValue',req,'BaseDamage')
        for name,val in [('Delivery','DamageOverTime'),('bApplyGroggyDamage','false'),('Attribute','Physical'),('bCanCrit','false'),('bApplyAbsorption','false'),('bApplyOnHitEffects','false'),('bApplyEvasion','false'),('bIgnoreDamageNameInterval','true'),('DamageName','Relic.'+row['id']+'.DOT')]:value(req,name,val)
        wire(source(graph,row),'ARSourceInfo',req,'Source');spec=action(graph,'Utilities|Struct|MakeARDamageOverTimeSpec');wire(req,'ARCombatDamageRequest',spec,'DamageRequest')
        for name,val in [('Duration',duration),('TickInterval',1),('DotName','Relic.'+row['id']),('StackPolicy','RefreshSameName'),('bApplyStaggerAndGroggyEachTick','false')]:value(spec,name,val)
        dot=call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyDamageOverTime');wire(check,'then',dot,'execute');wire(spec,'ARDamageOverTimeSpec',dot,'Spec');check=branch(graph,dot,'then',dot,'bSuccess')
        remember=call(graph,B.generated_class(runtime_bp).get_path_name()+'.RememberDot');wire(check,'then',remember,'execute');wire(get(graph,'OwningItem'),'OwningItem',remember,'self');wire(dot,'ReturnValue',remember,'Handle')
    complete(actor,graph,'Projectile impact effects')
    graph=G.create_and_edit_function_graph(actor,'Advance');graph.add_graph_input_parameter('Delta',real);entry=graph.list_all_nodes()[0];caster=actor_caster(graph)
    valid=call(graph,'/Script/Engine.KismetSystemLibrary.IsValid');wire(get(graph,'OwningItem'),'OwningItem',valid,'Object');check=branch(graph,entry,'then',valid);actor_destroy(graph,check,'else')
    reg=call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered');wire(get(graph,'OwningItem'),'OwningItem',reg,'self');check=branch(graph,check,'then',reg);actor_destroy(graph,check,'else')
    if SHOTS[row['id']][0]<0:
        eligible=call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget');wire(caster,'ReturnValue',eligible,'Attacker');wire(get(graph,'HomingTarget'),'HomingTarget',eligible,'Target');check=branch(graph,check,'then',eligible);actor_destroy(graph,check,'else')
        loc=location(graph,get(graph,'HomingTarget'),'HomingTarget');delta=call(graph,'/Script/Engine.KismetMathLibrary.Subtract_VectorVector');wire(loc,'ReturnValue',delta,'A');wire(get(graph,'Position'),'Position',delta,'B')
        normal=call(graph,'/Script/Engine.KismetMathLibrary.Vector_Normal2D');wire(delta,'ReturnValue',normal,'A');check=store(graph,check,'Direction',(normal,'ReturnValue'))
    else:
        remains=call(graph,'/Script/Engine.KismetMathLibrary.Greater_DoubleDouble');wire(get(graph,'Remaining'),'Remaining',remains,'A');value(remains,'B',0);check=branch(graph,check,'then',remains);actor_destroy(graph,check,'else')
    distance=call(graph,'/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble');wire(entry,'Delta',distance,'A');value(distance,'B',SHOTS[row['id']][1])
    if SHOTS[row['id']][0]>=0:
        bounded=call(graph,'/Script/Engine.KismetMathLibrary.FMin');wire(distance,'ReturnValue',bounded,'A');wire(get(graph,'Remaining'),'Remaining',bounded,'B');distance=bounded
    step=call(graph,'/Script/Engine.KismetMathLibrary.Vector_ClampSize2D');wire(get(graph,'Direction'),'Direction',step,'A');wire(distance,'ReturnValue',step,'Min');wire(distance,'ReturnValue',step,'Max')
    endpoint=call(graph,'/Script/Engine.KismetMathLibrary.Add_VectorVector');wire(get(graph,'Position'),'Position',endpoint,'A');wire(step,'ReturnValue',endpoint,'B')
    wall,end=wall_trace(graph,check,vector(graph,'Position'),(endpoint,'ReturnValue'))
    base.require(graph.add_local_variable('Endpoint',vec),'Frame endpoint');saved=graph.add_set_local_variable_node('Endpoint');wire(wall,'then',saved,'execute');wire(end,'ReturnValue',saved,'Endpoint');endpoint=graph.add_get_local_variable_node('Endpoint')
    loop,hit=enemy_trace(graph,saved,vector(graph,'Position'),(endpoint,'Endpoint'),excluded=vector(graph,'HitActors'))
    eligible=call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget');wire(caster,'ReturnValue',eligible,'Attacker');wire(hit,'HitActor',eligible,'Target');check=branch(graph,loop,'LoopBody',eligible)
    previous=array_add(graph,check,'HitActors',hit,'HitActor');impact=call(graph,B.generated_class(actor).get_path_name()+'.ImpactTarget');wire(previous,'then',impact,'execute');wire(hit,'HitActor',impact,'Target')
    if not SHOTS[row['id']][4]:
        consumed=store(graph,impact,'Consumed','true');wire(consumed,'then',loop,'Break')
    finished=branch(graph,loop,'Completed',get(graph,'Consumed'),'Consumed');actor_destroy(graph,finished)
    move=store(graph,finished,'Position',(endpoint,'Endpoint'),output='else')
    moved=call(graph,'/Script/Engine.Actor.K2_SetActorLocation');wire(move,'then',moved,'execute');wire(get(graph,'Position'),'Position',moved,'NewLocation');value(moved,'bSweep','false');value(moved,'bTeleport','true')
    previous=moved
    if SHOTS[row['id']][0]>=0:
        minus=call(graph,'/Script/Engine.KismetMathLibrary.Subtract_DoubleDouble');wire(get(graph,'Remaining'),'Remaining',minus,'A');wire(distance,'ReturnValue',minus,'B');previous=store(graph,previous,'Remaining',(minus,'ReturnValue'))
    check=branch(graph,previous,'then',wall);actor_destroy(graph,check);complete(actor,graph,'World tick swept projectile movement')
    graph=event_graph(actor);begin=B.add_event_override(actor,'ReceiveBeginPlay',unreal.IntPoint(0,0));position=store(graph,begin,'Position',(call(graph,'/Script/Engine.Actor.K2_GetActorLocation'),'ReturnValue'))
    enable=call(graph,'/Script/Engine.Actor.SetActorTickEnabled');wire(position,'then',enable,'execute');value(enable,'bEnabled','true')
    tick=B.add_event_override(actor,'ReceiveTick',unreal.IntPoint(0,400));advance=call(graph,B.generated_class(actor).get_path_name()+'.Advance');wire(tick,'then',advance,'execute');wire(tick,'DeltaSeconds',advance,'Delta')
    tidy(graph);base.require(B.compile_blueprint(actor),'Projectile actor compile');base.ASSETS.set_metadata_tag(actor,'RelicActorOwner',row['id']);base.save(actor);ACTORS[row['id']]=actor;return actor


def target_direction(graph,start,target,field):
    loc=location(graph,target,field);delta=call(graph,'/Script/Engine.KismetMathLibrary.Subtract_VectorVector');wire(loc,'ReturnValue',delta,'A');wire(start[0],start[1],delta,'B')
    normal=call(graph,'/Script/Engine.KismetMathLibrary.Vector_Normal2D');wire(delta,'ReturnValue',normal,'A');return normal


def make_active_shots(bp,row):
    graph=G.create_and_edit_function_graph(bp,'FireShots');entry=graph.list_all_nodes()[0];caster=owner(graph);origin=location(graph,caster)
    if row['id']=='N105':
        base.require(graph.add_local_variable('Selected',B.get_array_type(object_type(unreal.Actor))),'Selected star targets')
        chosen=graph.add_get_local_variable_node('Selected');previous=entry
        for i in range(3):
            near,target=guard.nearest(graph,previous,caster,(origin,'ReturnValue'),500,(chosen,'Selected'),prefix='Star'+str(i))
            field='Star'+str(i)+'NearestTarget';direction=target_direction(graph,(origin,'ReturnValue'),target,field)
            previous=spawn_shot(graph,near,row,caster,(origin,'ReturnValue'),(direction,'ReturnValue'),(target,field))
            add=call(graph,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(previous,'then',add,'execute');wire(chosen,'Selected',add,'TargetArray');wire(target,field,add,'NewItem');previous=add
    else:
        aim=call(graph,'/Script/Action_RogueLike.ARBaseCharacter.GetAimDirection');wire(caster,'ReturnValue',aim,'self');previous=entry
        angles=[-20,0,20] if row['id']=='N077' else [-15,0,15] if row['id']=='N101' else [0]
        for angle in angles:previous=spawn_shot(graph,previous,row,caster,(origin,'ReturnValue'),(aim,'ReturnValue'),angle=angle)
        if row['id']=='N131':
            from create_relic_expansion_batch import fraction_amount,restore
            restore(graph,previous,row,caster,'Health',(fraction_amount(graph,caster,.15),'ReturnValue'))
    complete(bp,graph,'Active finite volleys')
    if row['id']=='N105':
        base.require(B.add_function_override(bp,'CanExecuteItemSkill') is not None,'Targeted precondition')
        g=G.get_graph_editor_by_name(bp,'CanExecuteItemSkill');nodes=g.list_all_nodes();kind=lambda n:unreal.Object.get_class(n).get_name();entry=next(n for n in nodes if kind(n)=='K2Node_FunctionEntry');result=next(n for n in nodes if kind(n)=='K2Node_FunctionResult');g.remove_nodes([n for n in nodes if kind(n)=='K2Node_CallParentFunction'])
        caster=owner(g);loc=location(g,caster);near,target=guard.nearest(g,entry,caster,(loc,'ReturnValue'),500)
        valid=call(g,'/Script/Engine.KismetSystemLibrary.IsValid');wire(target,'NearestTarget',valid,'Object');wire(valid,'ReturnValue',result,'ReturnValue');wire(near,'then',result,'execute');wire(near,'else',result,'execute');tidy(g);base.require(B.compile_blueprint(bp),'Visible living target precondition')
    graph=event_graph(bp);execute=B.add_event_override(bp,'ExecuteItemSkill',unreal.IntPoint(0,0));fire=call(graph,B.generated_class(bp).get_path_name()+'.FireShots');wire(execute,'then',fire,'execute');end_action(graph,execute,owner(graph),fire);tidy(graph)


def make_automatic_shots(bp,row):
    if row['id'] in ['N030','N087']:
        graph,check,result,caster=hit_function(bp,row['id']=='N030');hit=shared.context(graph,result)
        if row['id']=='N030':
            pos=location(graph,hit,'Target');near,target=guard.nearest(graph,check,caster,(pos,'ReturnValue'),350)
            direction=target_direction(graph,(pos,'ReturnValue'),target,'NearestTarget')
            spawn_shot(graph,effect.proc_interval(graph,near,4),row,caster,(pos,'ReturnValue'),(direction,'ReturnValue'),(target,'NearestTarget'))
        else:
            check=branch(graph,check,'then',result,'bCritical');origin=location(graph,caster);direction=target_direction(graph,(origin,'ReturnValue'),hit,'Target');previous=effect.proc_interval(graph,check,5)
            for angle in [-15,15]:previous=spawn_shot(graph,previous,row,caster,(origin,'ReturnValue'),(direction,'ReturnValue'),angle=angle)
        finish_hit(bp,graph)
    else:
        graph=G.create_and_edit_function_graph(bp,'AutomaticShots');caster=owner(graph);origin=location(graph,caster);check=branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
        near,target=guard.nearest(graph,check,caster,(origin,'ReturnValue'),600);direction=target_direction(graph,(origin,'ReturnValue'),target,'NearestTarget')
        previous=spawn_shot(graph,near,row,caster,(origin,'ReturnValue'),(direction,'ReturnValue'),(target,'NearestTarget') if row['id']=='N032' else None,damage_name='Relic.'+row['id']+'.1')
        if row['id']=='N032':
            base.require(graph.add_local_variable('Selected',B.get_array_type(object_type(unreal.Actor))),'Ghost exclusions');selected=graph.add_get_local_variable_node('Selected')
            add=call(graph,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(previous,'then',add,'execute');wire(selected,'Selected',add,'TargetArray');wire(target,'NearestTarget',add,'NewItem')
            second,other=guard.nearest(graph,add,caster,(origin,'ReturnValue'),600,(selected,'Selected'),prefix='Second')
            fallback=graph.add_set_local_variable_node('SecondNearestTarget');wire(second,'else',fallback,'execute');wire(target,'NearestTarget',fallback,'SecondNearestTarget')
            direction=target_direction(graph,(origin,'ReturnValue'),other,'SecondNearestTarget');spawn_shot(graph,second,row,caster,(origin,'ReturnValue'),(direction,'ReturnValue'),(other,'SecondNearestTarget'),damage_name='Relic.N032.2',alternate=(fallback,'then'))
        complete(bp,graph,'Periodic targeted shots');guard.periodic(bp,'AutomaticShots',6 if row['id']=='N032' else 9)


def ray_targets(graph,prev,caster,distance,radius):
    origin,_,end=ray_endpoint(graph,caster,distance);wall,clipped=wall_trace(graph,prev,(origin,'ReturnValue'),(end,'ReturnValue'),radius)
    loop,hit=enemy_trace(graph,wall,(origin,'ReturnValue'),(clipped,'ReturnValue'),radius)
    return loop,hit


def make_instant(bp,row):
    if row['id']=='N120':
        g=G.create_and_edit_function_graph(bp,'ResolveVoidReward');g.add_graph_input_parameter('Result',struct_type('Action_RogueLike.ARCombatDamageResult'));entry=g.list_all_nodes()[0];r=action(g,'Utilities|Struct|BreakARCombatDamageResult');wire(entry,'Result',r,'ARCombatDamageResult')
        ok=call(g,'/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte');wire(r,'Outcome',ok,'A');value(ok,'B',unreal.ARDamageOutcome.APPLIED.value);check=branch(g,entry,'then',ok);check=branch(g,check,'then',r,'bKilledTarget')
        from create_relic_expansion_batch import restore
        mana=restore(g,check,row,owner(g),'Mana',15);restore(g,mana,row,owner(g),'Stamina',20);complete(bp,g,'Reward only this successful void kill')
    if row['id']=='N102':
        g=G.create_and_edit_function_graph(bp,'ContinueChain');g.add_graph_input_parameter('First',object_type(unreal.Actor));g.add_graph_input_parameter('Origin',struct_type('CoreUObject.Vector'));entry=g.list_all_nodes()[0];caster=owner(g)
        base.require(g.add_local_variable('Visited',B.get_array_type(object_type(unreal.Actor))),'Chain visits');visited=g.add_get_local_variable_node('Visited');add=call(g,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(entry,'then',add,'execute');wire(visited,'Visited',add,'TargetArray');wire(entry,'First',add,'NewItem')
        base.require(g.add_local_variable('ChainOrigin',struct_type('CoreUObject.Vector')),'Chain center');saved=g.add_set_local_variable_node('ChainOrigin');wire(add,'then',saved,'execute');wire(entry,'Origin',saved,'ChainOrigin');previous=saved
        for i in range(3):
            origin=g.add_get_local_variable_node('ChainOrigin');near,target=guard.nearest(g,previous,caster,(origin,'ChainOrigin'),250,(visited,'Visited'),prefix='Chain'+str(i));field='Chain'+str(i)+'NearestTarget'
            loc=location(g,target,field);saved=g.add_set_local_variable_node('ChainOrigin');wire(near,'then',saved,'execute');wire(loc,'ReturnValue',saved,'ChainOrigin')
            add=call(g,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(saved,'then',add,'execute');wire(visited,'Visited',add,'TargetArray');wire(target,field,add,'NewItem')
            previous=secondary_damage(g,add,row,caster,(target,field),(power_amount(g,caster,.9),'ReturnValue'),'Magic')
        complete(bp,g,'Nearest unvisited chain; center captured before each damage')
    graph=G.create_and_edit_function_graph(bp,'FireRay');caster=owner(graph);entry=graph.list_all_nodes()[0]
    loop,hit=ray_targets(graph,entry,caster,650 if row['id']=='N009' else 600 if row['id']=='N102' else 700,30 if row['id']=='N009' else 10)
    eligible=call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget');wire(caster,'ReturnValue',eligible,'Attacker');wire(hit,'HitActor',eligible,'Target');check=branch(graph,loop,'LoopBody',eligible)
    base.require(graph.add_local_variable('Visited',B.get_array_type(object_type(unreal.Actor))),'Ray visits');visited=graph.add_get_local_variable_node('Visited');contains=call(graph,'/Script/Engine.KismetArrayLibrary.Array_Contains');wire(visited,'Visited',contains,'TargetArray');wire(hit,'HitActor',contains,'ItemToFind');fresh=call(graph,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(contains,'ReturnValue',fresh,'A');check=branch(graph,check,'then',fresh)
    add=call(graph,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(check,'then',add,'execute');wire(visited,'Visited',add,'TargetArray');wire(hit,'HitActor',add,'NewItem');previous=add
    if row['id']=='N102':
        base.require(graph.add_local_variable('InitialOrigin',struct_type('CoreUObject.Vector')),'Initial chain point');loc=location(graph,hit,'HitActor');saved=graph.add_set_local_variable_node('InitialOrigin');wire(add,'then',saved,'execute');wire(loc,'ReturnValue',saved,'InitialOrigin');previous=saved
    damage=secondary_damage(graph,previous,row,caster,(hit,'HitActor'),(power_amount(graph,caster,1.5 if row['id']=='N009' else .9 if row['id']=='N102' else 3.2),'ReturnValue'),'Void' if row['id']=='N120' else 'Magic')
    if row['id']=='N009':
        impact=call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult');wire(damage,'then',impact,'execute');wire(damage,'ReturnValue',impact,'DamageResult');value(impact,'BaseStaggerDamage',0);value(impact,'EffectName','Relic.N009');wire(source(graph,row),'ARSourceInfo',impact,'Source')
    else:
        callback=call(graph,B.generated_class(bp).get_path_name()+('.ContinueChain' if row['id']=='N102' else '.ResolveVoidReward'));wire(damage,'then',callback,'execute')
        if row['id']=='N102':wire(hit,'HitActor',callback,'First');wire(graph.add_get_local_variable_node('InitialOrigin'),'InitialOrigin',callback,'Origin')
        else:wire(damage,'ReturnValue',callback,'Result')
        wire(callback,'then',loop,'Break')
    complete(bp,graph,'Instant line damage')
    graph=event_graph(bp);execute=B.add_event_override(bp,'ExecuteItemSkill',unreal.IntPoint(0,0));fire=call(graph,B.generated_class(bp).get_path_name()+'.FireRay');wire(execute,'then',fire,'execute');end_action(graph,execute,owner(graph),fire);tidy(graph)


def make_poison_area_actor(row,runtime_bp):
    path=row['runtime_asset']+'_Area'
    if base.ASSETS.does_asset_exist(path):return base.load(path,unreal.Blueprint)
    base.require(not base.CHECK_ONLY,'Missing area actor')
    bp=B.create_blueprint_asset_with_parent(path,unreal.Actor);g=event_graph(bp);vec=struct_type('CoreUObject.Vector');real=B.get_basic_type_by_name('real');actor_type=object_type(unreal.Actor)
    for name,kind,default in [('OwningItem',object_type(B.generated_class(runtime_bp)),None),('SightOrigin',vec,None),('Elapsed',real,'0'),('SlowTargets',B.get_array_type(actor_type),None)]:add_var(g,name,kind,default)
    for name in ['OwningItem','SightOrigin']:B.set_blueprint_variable_instance_editable(bp,name,True);B.set_blueprint_variable_expose_on_spawn(bp,name,True)
    g=G.create_and_edit_function_graph(bp,'IsInside');g.add_graph_input_parameter('Target',actor_type);returned=g.add_graph_output_parameter('Inside',B.get_basic_type_by_name('bool'));entry=g.list_all_nodes()[0]
    base.require(g.add_local_variable('InsideResult',B.get_basic_type_by_name('bool'),'false'),'Inside result');caster=actor_caster(g)
    eligible=call(g,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget');wire(caster,'ReturnValue',eligible,'Attacker');wire(entry,'Target',eligible,'Target');check=branch(g,entry,'then',eligible)
    loc=location(g,entry,'Target');center=call(g,'/Script/Engine.Actor.K2_GetActorLocation');delta=call(g,'/Script/Engine.KismetMathLibrary.Subtract_VectorVector');wire(loc,'ReturnValue',delta,'A');wire(center,'ReturnValue',delta,'B');size=call(g,'/Script/Engine.KismetMathLibrary.VSizeXY');wire(delta,'ReturnValue',size,'A');within=call(g,'/Script/Engine.KismetMathLibrary.LessEqual_DoubleDouble');wire(size,'ReturnValue',within,'A');value(within,'B',200);range_check=branch(g,check,'then',within)
    visible=effect.visible_gate(g,range_check,vector(g,'SightOrigin'),loc);yes=g.add_set_local_variable_node('InsideResult');wire(visible,'then',yes,'execute');value(yes,'InsideResult','true')
    wire(g.add_get_local_variable_node('InsideResult'),'InsideResult',returned,'Inside');wire(yes,'then',returned,'execute');wire(visible,'else',returned,'execute');wire(range_check,'else',returned,'execute');wire(check,'else',returned,'execute');complete(bp,g,'Poison field distance and LOS')
    g=G.create_and_edit_function_graph(bp,'UpdateField');g.add_graph_input_parameter('Delta',real);entry=g.list_all_nodes()[0]
    valid=call(g,'/Script/Engine.KismetSystemLibrary.IsValid');wire(get(g,'OwningItem'),'OwningItem',valid,'Object');check=branch(g,entry,'then',valid);actor_destroy(g,check,'else');registered=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered');wire(get(g,'OwningItem'),'OwningItem',registered,'self');check=branch(g,check,'then',registered);actor_destroy(g,check,'else')
    elapsed=call(g,'/Script/Engine.KismetMathLibrary.Add_DoubleDouble');wire(get(g,'Elapsed'),'Elapsed',elapsed,'A');wire(entry,'Delta',elapsed,'B');previous=store(g,check,'Elapsed',(elapsed,'ReturnValue'));ended=call(g,'/Script/Engine.KismetMathLibrary.GreaterEqual_DoubleDouble');wire(get(g,'Elapsed'),'Elapsed',ended,'A');value(ended,'B',4);check=branch(g,previous,'then',ended);actor_destroy(g,check)
    base.require(g.add_local_variable('OldTargets',B.get_array_type(actor_type)),'Stable old target snapshot');old=g.add_set_local_variable_node('OldTargets');wire(check,'else',old,'execute');wire(get(g,'SlowTargets'),'SlowTargets',old,'OldTargets');loop=array_loop(g,old,'OldTargets',local=True)
    inside=call(g,B.generated_class(bp).get_path_name()+'.IsInside');wire(loop,'LoopBody',inside,'execute');wire(loop,'ArrayElement',inside,'Target');leave=branch(g,inside,'then',inside,'Inside')
    valid=call(g,'/Script/Engine.KismetSystemLibrary.IsValid');wire(loop,'ArrayElement',valid,'Object');check=branch(g,leave,'else',valid)
    remove=call(g,'/Script/Action_RogueLike.ARStatsBlueprintLibrary.RemoveStatModifiersBySource');wire(check,'then',remove,'execute');wire(loop,'ArrayElement',remove,'Target');value(remove,'Category','Relic');value(remove,'SourceId','N015')
    delete=call(g,'/Script/Engine.KismetArrayLibrary.Array_RemoveItem');wire(remove,'then',delete,'execute');wire(check,'else',delete,'execute');wire(get(g,'SlowTargets'),'SlowTargets',delete,'TargetArray');wire(loop,'ArrayElement',delete,'Item')
    enemies=effect.enemies_loop(g,loop,output='Completed');inside=call(g,B.generated_class(bp).get_path_name()+'.IsInside');wire(enemies,'LoopBody',inside,'execute');wire(enemies,'ArrayElement',inside,'Target');check=branch(g,inside,'then',inside,'Inside')
    already=call(g,'/Script/Engine.KismetArrayLibrary.Array_Contains');wire(get(g,'SlowTargets'),'SlowTargets',already,'TargetArray');wire(enemies,'ArrayElement',already,'ItemToFind');new=call(g,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(already,'ReturnValue',new,'A');check=branch(g,check,'then',new);effect.slow(g,check,(enemies,'ArrayElement'),row,15,-1);complete(bp,g,'Frame-level aura enter and leave cleanup')
    g=event_graph(bp);begin=B.add_event_override(bp,'ReceiveBeginPlay',unreal.IntPoint(0,0));enable=call(g,'/Script/Engine.Actor.SetActorTickEnabled');wire(begin,'then',enable,'execute');value(enable,'bEnabled','true')
    tick=B.add_event_override(bp,'ReceiveTick',unreal.IntPoint(0,300));update=call(g,B.generated_class(bp).get_path_name()+'.UpdateField');wire(tick,'then',update,'execute');wire(tick,'DeltaSeconds',update,'Delta')
    ended=B.add_event_override(bp,'ReceiveEndPlay',unreal.IntPoint(0,600));effect.slow_cleanup(bp,ended,['N015']);base.require(B.compile_blueprint(bp),'Poison aura actor');base.ASSETS.set_metadata_tag(bp,'RelicActorOwner','N015');base.save(bp);return bp


def make_poison_runtime(bp,row):
    g=event_graph(bp)
    for name in ['AreaCenter','AreaTraceOrigin']:add_var(g,name,struct_type('CoreUObject.Vector'))
    add_var(g,'PulseCount',B.get_basic_type_by_name('int'),'0')
    area=make_poison_area_actor(row,bp)
    g=G.create_and_edit_function_graph(bp,'PoisonPulse');check=branch(g,g.list_all_nodes()[0],'then',call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'));caster=owner(g)
    add=call(g,'/Script/Engine.KismetMathLibrary.Add_IntInt');wire(get(g,'PulseCount'),'PulseCount',add,'A');value(add,'B',1);previous=store(g,check,'PulseCount',(add,'ReturnValue'))
    loop=guard.burst(g,previous,row,caster,vector(g,'AreaCenter'),200,.4,'Physical',delivery='DamageOverTime',trace_center=vector(g,'AreaTraceOrigin'))
    more=call(g,'/Script/Engine.KismetMathLibrary.Less_IntInt');wire(get(g,'PulseCount'),'PulseCount',more,'A');value(more,'B',4);check=branch(g,loop,'Completed',more);guard.timer(bp,g,check,'PoisonPulse',1);complete(bp,g,'Four area DOT ticks')
    shared.aim_precondition(bp)
    g=event_graph(bp);execute=B.add_event_override(bp,'ExecuteItemSkill',unreal.IntPoint(0,0));caster=owner(g);previous=shared.place_ground(g,execute,row,caster)
    spawn=action(g,'Game|SpawnActorfromClass');value(spawn,'Class',B.generated_class(area).get_path_name());wire(previous,'then',spawn,'execute');value(spawn,'CollisionHandlingOverride','AlwaysSpawn')
    transform=call(g,'/Script/Engine.KismetMathLibrary.MakeTransform');wire(get(g,'AreaCenter'),'AreaCenter',transform,'Location');wire(transform,'ReturnValue',spawn,'SpawnTransform');self_node=self_ref(g);wire(self_node,'self',spawn,'OwningItem');wire(get(g,'AreaTraceOrigin'),'AreaTraceOrigin',spawn,'SightOrigin');wire(caster,'ReturnValue',spawn,'Owner')
    previous=array_add(g,spawn,'OwnedActors',spawn,'ReturnValue');previous=store(g,previous,'PulseCount',0);scheduled=guard.timer(bp,g,previous,'PoisonPulse',1);end_action(g,execute,caster,scheduled);tidy(g)


def main():
    base.preflight();outputs=[]
    for row in [r for key in IDS for r in base.ROWS if r['id']==key]:
        row.update(base.relic_paths(row));path=row['runtime_asset']
        if not base.ASSETS.does_asset_exist(path):
            base.require(not base.CHECK_ONLY,'Missing '+path);bp=B.create_blueprint_asset_with_parent(path,unreal.ARLoadoutItemInstance);seed_runtime(bp,row)
            if row['id'] in SHOTS:
                make_projectile_actor(row,bp)
                (make_automatic_shots if row['kind']=='Passive' else make_active_shots)(bp,row)
            elif row['id']=='N015':make_poison_runtime(bp,row)
            else:make_instant(bp,row)
            runtime_cleanup(bp,row);base.require(B.compile_blueprint(bp),'Runtime compile');base.ASSETS.set_metadata_tag(bp,'RelicCatalogueId',row['id']);base.save(bp)
        bp=effect.runtime(row,with_sets=False);texture=base.icon(row);config=('Relic.'+row['id']+'.Skill',)+ACTIVE[row['id']] if row['id'] in ACTIVE else None
        item=effect.definition(row,texture,bp,config);base.pickup(row,item,base.sprite(row,texture))
        if row['id'] in SHOTS:
            actor=base.load(path+'_Projectile',unreal.Blueprint);base.require(B.get_blueprint_parent_class(actor)==unreal.Actor.static_class(),'Actor parent');base.require(B.compile_blueprint(actor),'Actor compile');outputs.append(path+'_Projectile')
        if row['id']=='N015':base.require(B.compile_blueprint(base.load(path+'_Area',unreal.Blueprint)),'Aura compile');outputs.append(path+'_Area')
        unreal.log('RELIC_BATCH14 verified '+row['id'])
    errors=unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog();base.require(errors is not None and not errors,'Catalog '+str(errors));mode='check' if base.CHECK_ONLY else 'create'
    if not base.CHECK_ONLY:
        base.MANIFEST['version']='0.2.0-relics-batch-14';(base.PROJECT/'Scripts/Relics/relic_manifest.json').write_text(json.dumps(base.MANIFEST,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base.PROJECT/('Saved/Relics/batch14_'+mode+'.json')).write_text(json.dumps({'ids':IDS,'actors':outputs,'mode':mode,'item_catalog_valid':True,'gameplay_tested':False,'vfx_implemented':False,'sets_implemented':[]}),encoding='utf-8')


if __name__=='__main__':main()
