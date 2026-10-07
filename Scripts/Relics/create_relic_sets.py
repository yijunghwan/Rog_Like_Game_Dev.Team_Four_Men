"""Add the remaining small-set content using existing AR APIs and graph helpers."""
import json,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import create_effect_relic_batch as e
import create_relic_guard_batch as guard
import create_relic_resource_batch as resource
import create_relic_response_batch as response
import create_relic_projectile_batch as projectile
from create_relic_expansion_batch import fraction_amount,ratio_gate,restore
from create_relic_reaction_batch import own_shield,shield_cleanup
from create_effect_relic_batch import B,G,action,branch,call,event_graph,pin,power_amount,secondary_damage,source,tidy,value,wire
base=e.base
SETS={f'S{i:02}':[r for r in base.ROWS if r['set']==f'S{i:02}'] for i in range(4,13)}
HOST={sid:rows[0] for sid,rows in SETS.items()}
def runtime_path(row):return base.relic_paths(row)['definition_asset'].rsplit('/Data/',1)[0]+'/Runtime/BP_Relic_'+row['id']
CONTEXT_PATH=runtime_path(HOST['S04'])+'_SetContext'
CONTEXT=None
ACTORS={}


def member(g,name,kind,default=None):
    ok=g.add_member_variable(name,kind,default) if default is not None else g.add_member_variable(name,kind)
    base.require(ok or g.add_get_member_variable_node(name) is not None,'Member '+name)
def get(g,name):return g.add_get_member_variable_node(name)
def store(g,prev,name,data,output='then'):return response.store(g,prev,name,data,output)
def local(g,name):return g.add_get_local_variable_node(name)
def obj(cls):return B.get_object_reference_type(cls)
def struct(name):return B.get_struct_type(unreal.load_object(None,'/Script/'+name))
def basic(name):return B.get_basic_type_by_name(name)
def set_row(sid,stage):return dict(id='Set.'+sid+'.'+str(stage),name=sid+' '+str(stage)+'세트')
def caster(g):
    n=e.owner(g);wire(get(g,'OwningItem'),'OwningItem',n,'self');return n
def complete(bp,g,label,public=False):
    # Actor content calls item-lifetime APIs through its actual owning runtime.
    for n in g.list_all_nodes():
        for p in n.list_all_pins():
            if str(p.get_pin_name())=='self' and not p.list_connected_pins() and 'ARLoadoutItemInstance' in p.get_pin_type().export_text():
                wire(get(g,'OwningItem'),'OwningItem',n,'self')
    if public:g.set_function_is_public()
    else:g.set_function_is_private()
    tidy(g);base.require(B.compile_blueprint(bp),label)
def compare(g,a,op,b):
    n=call(g,'/Script/Engine.KismetMathLibrary.'+op)
    wire(a[0],a[1],n,'A')
    if isinstance(b,tuple):wire(b[0],b[1],n,'B')
    else:value(n,'B',b)
    return n
def clock(g):return response.clock(g)
def ready(g,prev,variable,seconds=None,output='then'):
    member(g,variable,basic('real'),'0')
    test=compare(g,(clock(g),'ReturnValue'),'GreaterEqual_DoubleDouble',(get(g,variable),variable));check=branch(g,prev,output,test)
    if seconds is None:return check
    next_time=compare(g,(clock(g),'ReturnValue'),'Add_DoubleDouble',seconds);return store(g,check,variable,(next_time,'ReturnValue'))
def query(g,prev,output='then'):
    n=call(g,B.generated_class(CONTEXT).get_path_name()+'.QueryMembership');wire(prev,output,n,'execute');return n
def gate(g,prev,stage,leader=True,output='then'):
    q=query(g,prev,output);test=compare(g,(q,'Count'),'GreaterEqual_IntInt',stage)
    check=branch(g,q,'then',test)
    return branch(g,check,'then',q,'Leader') if leader else check
def active_gate(g,prev,stage,output='then'):
    valid=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered');check=branch(g,prev,output,valid);return gate(g,check,stage)
def context(g,result):return response.context(g,result)
def target_valid(g,prev,owner,target):
    n=call(g,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget');wire(owner,'ReturnValue',n,'Attacker');wire(target[0],target[1],n,'Target');return branch(g,prev,'then',n)
def hit(bp,name='HandleSetHit'):
    g,check,result,owner=e.hit_function(bp,False,name)
    return g,gate(g,check,2),result,owner,context(g,result)
def prepend(g,event,node,end=None):
    old=pin(event,'then',True).list_connected_pins();pin(event,'then',True).break_pin_links();wire(event,'then',node,'execute')
    for p in old:base.require(pin(end or node,'then',True).try_create_connection(p),'Keep event chain')
def delegate(g,node,handler):
    names=[n for n in g.list_available_nodes([pin(node,'Delegate')]) if n.startswith('EventDispatchers|')]
    base.require(len(names)==1,'Delegate action');n=action(g,names[0],[pin(node,'Delegate')]);wire(n,'OutputDelegate',node,'Delegate');B.set_create_delegate_function(n,handler);return n
def subscribe(bp,category,event,handler,component):
    g=event_graph(bp);begin=g.find_event_node('ReceiveBeginPlay') or B.add_event_override(bp,'ReceiveBeginPlay',unreal.IntPoint(0,0))
    target=component(g);bound='Bound'+category+event;member(g,bound,pin(target,'ReturnValue').get_pin_type());saved=g.add_set_member_variable_node(bound);wire(target,'ReturnValue',saved,bound)
    bind=action(g,'AR|'+category+'|BindEventto'+event);wire(saved,'then',bind,'execute');wire(get(g,bound),bound,bind,'self');d=delegate(g,bind,handler);prepend(g,begin,saved,bind)
    end=g.find_event_node('ReceiveEndPlay') or B.add_event_override(bp,'ReceiveEndPlay',unreal.IntPoint(0,800));old=pin(end,'then',True).list_connected_pins();pin(end,'then',True).break_pin_links()
    valid=call(g,'/Script/Engine.KismetSystemLibrary.IsValid');wire(get(g,bound),bound,valid,'Object');check=branch(g,end,'then',valid)
    unbind=action(g,'AR|'+category+'|UnbindEventfrom'+event);wire(check,'then',unbind,'execute');wire(get(g,bound),bound,unbind,'self');wire(d,'OutputDelegate',unbind,'Delegate')
    for p in old:
        base.require(pin(unbind,'then',True).try_create_connection(p),'Keep end chain');base.require(pin(check,'else',True).try_create_connection(p),'Keep invalid-owner end chain')
    tidy(g)
def loadout(g):
    n=call(g,'/Script/Action_RogueLike.ARPlayerCharacter.GetLoadoutComponent');wire(caster(g),'ReturnValue',n,'self');return n
def combat(g):
    names=[n for n in g.list_available_nodes([]) if n.endswith('|GetARCombatSubsystem')];base.require(len(names)==1,'Combat subsystem');return action(g,names[0])
def component(g,resource_name):
    n=call(g,'/Script/Action_RogueLike.'+('ARBaseCharacter.GetHealthComponent' if resource_name=='Health' else 'ARPlayerCharacter.Get'+resource_name+'Component'));wire(caster(g),'ReturnValue',n,'self');return n
def timer(bp,g,prev,handler,seconds,looping=False,output='then'):
    n=guard.timer(bp,g,prev,handler,seconds,looping,output=output);wire(get(g,'OwningItem'),'OwningItem',n,'self');return n
def clear_timer(g,prev,name,output='then'):
    n=call(g,'/Script/Action_RogueLike.ARTimeBlueprintLibrary.ClearTimeGroupTimer');wire(prev,output,n,'execute');wire(get(g,name),name,n,'Handle');return n
def bool_and(g,a,b):return compare(g,a,'BooleanAND',b)


def make_context():
    global CONTEXT
    if base.ASSETS.does_asset_exist(CONTEXT_PATH):CONTEXT=base.load(CONTEXT_PATH,unreal.Blueprint);return CONTEXT
    base.require(not base.CHECK_ONLY,'Missing set context')
    bp=B.create_blueprint_asset_with_parent(CONTEXT_PATH,unreal.Actor);CONTEXT=bp;g=event_graph(bp)
    member(g,'OwningItem',obj(unreal.ARLoadoutItemInstance));member(g,'MemberDefinitions',B.get_array_type(obj(unreal.ARItemDefinition)))
    B.set_blueprint_variable_instance_editable(bp,'OwningItem',True);B.set_blueprint_variable_expose_on_spawn(bp,'OwningItem',True)
    g=G.create_and_edit_function_graph(bp,'GetItemOwner');entry=g.list_all_nodes()[0];c=caster(g);returned=g.add_graph_output_parameter('ReturnValue',pin(c,'ReturnValue').get_pin_type());wire(entry,'then',returned,'execute');wire(c,'ReturnValue',returned,'ReturnValue');complete(bp,g,'Set owner',True)
    g=G.create_and_edit_function_graph(bp,'QueryMembership');entry=g.list_all_nodes()[0]
    returned=g.add_graph_output_parameter('Count',basic('int'));g.add_graph_output_parameter('Leader',basic('bool'))
    for name,kind in [('Instances',B.get_array_type(obj(unreal.ARLoadoutItemInstance))),('Distinct',B.get_array_type(obj(unreal.ARItemDefinition))),('First',obj(unreal.ARLoadoutItemInstance))]:base.require(g.add_local_variable(name,kind),'Set query '+name)
    own_loadout=loadout(g);items=call(g,'/Script/Action_RogueLike.ARLoadoutComponent.GetPassiveRelics');wire(own_loadout,'ReturnValue',items,'self');active=call(g,'/Script/Action_RogueLike.ARLoadoutComponent.GetActiveRelics');wire(own_loadout,'ReturnValue',active,'self')
    copied=g.add_set_local_variable_node('Instances');wire(entry,'then',copied,'execute');wire(items,'ReturnValue',copied,'Instances');append=call(g,'/Script/Engine.KismetArrayLibrary.Array_Append');wire(copied,'then',append,'execute');wire(local(g,'Instances'),'Instances',append,'TargetArray');wire(active,'ReturnValue',append,'SourceArray')
    loop=g.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop');wire(append,'then',loop,'Exec');wire(local(g,'Instances'),'Instances',loop,'Array')
    valid=call(g,'/Script/Engine.KismetSystemLibrary.IsValid');wire(loop,'ArrayElement',valid,'Object');check=branch(g,loop,'LoopBody',valid);registered=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered');wire(loop,'ArrayElement',registered,'self');check=branch(g,check,'then',registered)
    definition=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.GetItemDefinition');wire(loop,'ArrayElement',definition,'self');contains=call(g,'/Script/Engine.KismetArrayLibrary.Array_Contains');wire(get(g,'MemberDefinitions'),'MemberDefinitions',contains,'TargetArray');wire(definition,'ReturnValue',contains,'ItemToFind');check=branch(g,check,'then',contains)
    add=call(g,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(check,'then',add,'execute');wire(local(g,'Distinct'),'Distinct',add,'TargetArray');wire(definition,'ReturnValue',add,'NewItem')
    first=call(g,'/Script/Engine.KismetSystemLibrary.IsValid');wire(local(g,'First'),'First',first,'Object');check=branch(g,add,'then',first);remember=g.add_set_local_variable_node('First');wire(check,'else',remember,'execute');wire(loop,'ArrayElement',remember,'First')
    count=call(g,'/Script/Engine.KismetArrayLibrary.Array_Length');wire(local(g,'Distinct'),'Distinct',count,'TargetArray');same=compare(g,(get(g,'OwningItem'),'OwningItem'),'EqualEqual_ObjectObject',(local(g,'First'),'First'))
    wire(loop,'Completed',returned,'execute');wire(count,'ReturnValue',returned,'Count');wire(same,'ReturnValue',returned,'Leader');complete(bp,g,'Distinct registered members and stable first-member leader',True)
    g=G.create_and_edit_function_graph(bp,'IsRegistered');entry=g.list_all_nodes()[0];returned=g.add_graph_output_parameter('ReturnValue',basic('bool'));reg=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered');check=branch(g,entry,'then',reg);q=query(g,check);count=compare(g,(q,'Count'),'GreaterEqual_IntInt',2);ok=bool_and(g,(count,'ReturnValue'),(q,'Leader'));wire(q,'then',returned,'execute');wire(ok,'ReturnValue',returned,'ReturnValue');wire(check,'else',returned,'execute');complete(bp,g,'Projectile set validity',True)
    base.save(bp);return bp


def seed_actor(sid):
    path=runtime_path(HOST[sid])+'_Set'
    if base.ASSETS.does_asset_exist(path):bp=base.load(path,unreal.Blueprint);ACTORS[sid]=bp;return bp,False
    base.require(not base.CHECK_ONLY,'Missing '+sid)
    bp=B.create_blueprint_asset_with_parent(path,B.generated_class(CONTEXT));ACTORS[sid]=bp;g=event_graph(bp)
    for name,kind,default in [('Level',basic('int'),'0'),('PreviousLevel',basic('int'),'0')]:member(g,name,kind,default)
    base.require(B.compile_blueprint(bp),'Seed '+sid);cdo=unreal.get_default_object(B.generated_class(bp));cdo.set_editor_property('MemberDefinitions',[base.load(base.definition_path(r['id']),unreal.ARItemDefinition) for r in SETS[sid]])
    return bp,True


def membership_handler(bp,sid):
    g=G.create_and_edit_function_graph(bp,'MembershipChanged');g.add_graph_input_parameter('Revision',basic('int'));entry=g.list_all_nodes()[0];previous=store(g,entry,'PreviousLevel',(get(g,'Level'),'Level'));q=query(g,previous);threshold=compare(g,(q,'Count'),'GreaterEqual_IntInt',2);wanted=bool_and(g,(threshold,'ReturnValue'),(q,'Leader'));chosen=call(g,'/Script/Engine.KismetMathLibrary.SelectInt');wire(q,'Count',chosen,'A');value(chosen,'B',0);wire(wanted,'ReturnValue',chosen,'bPickA');previous=store(g,q,'Level',(chosen,'ReturnValue'))
    if sid=='S10':
        active=compare(g,(get(g,'Level'),'Level'),'GreaterEqual_IntInt',2);old=compare(g,(get(g,'PreviousLevel'),'PreviousLevel'),'GreaterEqual_IntInt',2);changed=compare(g,(active,'ReturnValue'),'NotEqual_BoolBool',(old,'ReturnValue'));check=branch(g,previous,'then',changed);check=branch(g,check,'then',active);scheduled=timer(bp,g,check,'GhostPulse',8,True);member(g,'GhostTimer',pin(scheduled,'ReturnValue').get_pin_type());store(g,scheduled,'GhostTimer',(scheduled,'ReturnValue'));cleanup=call(g,B.generated_class(bp).get_path_name()+'.CleanupSet');wire(check,'else',cleanup,'execute')
    elif sid=='S12':
        update=call(g,B.generated_class(bp).get_path_name()+'.UpdateHealth');wire(previous,'then',update,'execute')
    elif sid in ['S07','S08','S09','S11']:
        pending=[(previous,'then')]
        for threshold,names in ({'S07':[(4,['Hits'])],'S08':[(2,['Targets2','Counts2','Times2']),(4,['Targets4','Counts4','Times4'])],'S09':[(4,['Accumulated'])],'S11':[(3,['Armed'])]}[sid]):
            below=compare(g,(get(g,'Level'),'Level'),'Less_IntInt',threshold);check=g.add_branch_node();wire(below,'ReturnValue',check,'Condition')
            for n,output in pending:wire(n,output,check,'execute')
            failed=check
            for name in names:
                if name.startswith(('Targets','Counts','Times')):
                    clear=call(g,'/Script/Engine.KismetArrayLibrary.Array_Clear');wire(check,'then',clear,'execute');wire(get(g,name),name,clear,'TargetArray');check=clear
                else:check=store(g,check,name,'false' if name=='Armed' else 0)
            pending=[(failed,'else'),(check,'then')]
    if sid=='S07':
        from migrate_relic_groggy_015 import set_membership_cleanup
        set_membership_cleanup(bp,g)
    complete(bp,g,'Membership transition '+sid)
    subscribe(bp,'Loadout','OnLoadoutChanged','MembershipChanged',loadout)


def make_simple_hit(bp,sid):
    g,check,result,owner,hit_context=hit(bp);row=set_row(sid,2)
    if sid=='S04':
        base.require(g.add_local_variable('Excluded',B.get_array_type(obj(unreal.Actor))),'Original exclusion');add=call(g,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(check,'then',add,'execute');wire(local(g,'Excluded'),'Excluded',add,'TargetArray');wire(hit_context,'Target',add,'NewItem')
        center=response.location(g,hit_context,'Target');near,target=guard.nearest(g,add,owner,(center,'ReturnValue'),250,(local(g,'Excluded'),'Excluded'))
        secondary_damage(g,ready(g,near,'Next2',4),row,owner,(target,'NearestTarget'),(power_amount(g,owner,.7),'ReturnValue'),'Magic')
    elif sid=='S06':
        check=target_valid(g,check,owner,(hit_context,'Target'));check=ready(g,check,'Next2',5)
        request=action(g,'Utilities|Struct|MakeARCombatDamageRequest');wire(owner,'ReturnValue',request,'Attacker');wire(hit_context,'Target',request,'Target');wire(power_amount(g,owner,.2),'ReturnValue',request,'BaseDamage')
        for name,val in [('Delivery','DamageOverTime'),('bApplyGroggyDamage','false'),('Attribute','Physical'),('bCanCrit','false'),('bApplyAbsorption','false'),('bApplyOnHitEffects','false'),('bApplyEvasion','false'),('bIgnoreDamageNameInterval','true'),('DamageName',row['id'])]:value(request,name,val)
        wire(source(g,row),'ARSourceInfo',request,'Source');spec=action(g,'Utilities|Struct|MakeARDamageOverTimeSpec');wire(request,'ARCombatDamageRequest',spec,'DamageRequest')
        for name,val in [('Duration',4),('TickInterval',1),('DotName',row['id']),('StackPolicy','RefreshSameName'),('bApplyStaggerAndGroggyEachTick','false')]:value(spec,name,val)
        apply=call(g,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyDamageOverTime');wire(check,'then',apply,'execute');wire(spec,'ARDamageOverTimeSpec',apply,'Spec');member(g,'OwnDots',B.get_array_type(pin(apply,'ReturnValue').get_pin_type()));ok=branch(g,apply,'then',apply,'bSuccess');projectile.array_add(g,ok,'OwnDots',apply,'ReturnValue')
    elif sid=='S07':
        resource.groggy_buff(g,ready(g,check,'Next2',2),row,20)
    complete(bp,g,'Set direct trigger '+sid);subscribe(bp,'Combat','OnDamageHit','HandleSetHit',combat)


def make_shield_set(bp):
    for stage in [2,3]:
        row=set_row('S05',stage);name='ResolveBreak'+str(stage)
        g=G.create_and_edit_function_graph(bp,name);check=active_gate(g,g.list_all_nodes()[0],stage);owner=caster(g)
        if stage==2:own_shield(g,check,row,owner,(fraction_amount(g,owner,.12),'ReturnValue'),5)
        else:guard.burst(g,check,row,owner,(response.location(g,owner),'ReturnValue'),220,1.8,'Magic',stun_seconds=.8)
        complete(bp,g,'Post-damage shield set stage '+str(stage))
        g=G.create_and_edit_function_graph(bp,'HandleBreak'+str(stage));g.add_graph_input_parameter('Target',obj(unreal.Actor));probe=call(g,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource');g.add_graph_input_parameter('PreviousShield',pin(probe,'Current').get_pin_type());g.remove_nodes([probe]);probe=call(g,'/Script/Action_RogueLike.ARBaseCharacter.ReceiveShieldBroken');g.add_graph_input_parameter('Reason',pin(probe,'Reason').get_pin_type());g.remove_nodes([probe]);entry=g.list_all_nodes()[0]
        reason=compare(g,(entry,'Reason'),'EqualEqual_ByteByte',unreal.ARResourceChangeReason.DAMAGE.value);check=branch(g,entry,'then',reason);check=gate(g,check,stage);timer(bp,g,ready(g,check,'Next'+str(stage),12),name,.001);complete(bp,g,'Damage-only shield break '+str(stage))
        subscribe(bp,'Health','OnShieldBroken','HandleBreak'+str(stage),lambda graph:component(graph,'Health'))


def pending_target(bp,sid,stage,fraction,apply_groggy=False,root=0):
    g=G.create_and_edit_function_graph(bp,'ResolveTarget'+str(stage));entry=g.list_all_nodes()[0];owner=caster(g);check=active_gate(g,entry,stage);member(g,'PendingTarget'+str(stage),obj(unreal.Actor));target=(get(g,'PendingTarget'+str(stage)),'PendingTarget'+str(stage));check=target_valid(g,check,owner,target)
    applied=secondary_damage(g,check,set_row(sid,stage),owner,target,(power_amount(g,owner,fraction),'ReturnValue'),'Physical')
    if apply_groggy:
        impact=call(g,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult');wire(applied,'then',impact,'execute');wire(applied,'ReturnValue',impact,'DamageResult');value(impact,'BaseStaggerDamage',0);value(impact,'EffectName',set_row(sid,stage)['id']);wire(source(g,set_row(sid,stage)),'ARSourceInfo',impact,'Source')
    if root:
        r=action(g,'Utilities|Struct|BreakARCombatDamageResult');wire(applied,'ReturnValue',r,'ARCombatDamageResult');ok=compare(g,(r,'Outcome'),'EqualEqual_ByteByte',unreal.ARDamageOutcome.APPLIED.value);check=branch(g,applied,'then',ok);cc=call(g,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl');wire(check,'then',cc,'execute');wire(target[0],target[1],cc,'Target');value(cc,'CCType','Root');value(cc,'Duration',root);wire(source(g,set_row(sid,stage)),'ARSourceInfo',cc,'Source')
    complete(bp,g,'Deferred set extra hit '+sid)


def make_four_hits(bp):
    pending_target(bp,'S07',4,1.4,apply_groggy=True)
    g,check,result,owner,hit_context=hit(bp,'HandleFourHits');check=gate(g,check,4);member(g,'Hits',basic('int'),'0');check=ready(g,check,'Next4')
    amount=compare(g,(get(g,'Hits'),'Hits'),'Add_IntInt',1);previous=store(g,check,'Hits',(amount,'ReturnValue'));enough=compare(g,(get(g,'Hits'),'Hits'),'GreaterEqual_IntInt',4);check=branch(g,previous,'then',enough)
    previous=store(g,ready(g,check,'Next4',5),'Hits',0);previous=store(g,previous,'PendingTarget4',(hit_context,'Target'));timer(bp,g,previous,'ResolveTarget4',.001);complete(bp,g,'Four fresh direct hits outside interval');subscribe(bp,'Combat','OnDamageHit','HandleFourHits',combat)


def array_read(g,name,index):
    n=call(g,'/Script/Engine.KismetArrayLibrary.Array_Get');wire(get(g,name),name,n,'TargetArray');wire(index,'CounterIndex',n,'Index');return n
def array_write(g,prev,name,index,item):
    n=call(g,'/Script/Engine.KismetArrayLibrary.Array_Set');wire(prev,'then',n,'execute');wire(get(g,name),name,n,'TargetArray');wire(index,'CounterIndex',n,'Index');value(n,'bSizeToFit','false')
    if isinstance(item,tuple):wire(item[0],item[1],n,'Item')
    else:value(n,'Item',item)
    return n


def make_target_hits(bp,stage):
    if stage==4:pending_target(bp,'S08',4,1.8,root=1)
    g,check,result,owner,hit_context=hit(bp,'HandleTargetHits'+str(stage));check=gate(g,check,stage);check=ready(g,check,'Next'+str(stage))
    ref=call(g,'/Script/Engine.KismetSystemLibrary.Conv_ObjectToSoftObjectReference');wire(hit_context,'Target',ref,'Object')
    for prefix,kind in [('Targets',pin(ref,'ReturnValue').get_pin_type()),('Counts',basic('int')),('Times',basic('real'))]:member(g,prefix+str(stage),B.get_array_type(kind))
    index_name='CounterIndex';base.require(g.add_local_variable(index_name,basic('int')),'Counter index');find=call(g,'/Script/Engine.KismetArrayLibrary.Array_Find');wire(get(g,'Targets'+str(stage)),'Targets'+str(stage),find,'TargetArray');wire(ref,'ReturnValue',find,'ItemToFind')
    saved=g.add_set_local_variable_node(index_name);wire(check,'then',saved,'execute');wire(find,'ReturnValue',saved,index_name);idx=local(g,index_name);new=compare(g,(idx,index_name),'Less_IntInt',0);check=branch(g,saved,'then',new)
    add=call(g,'/Script/Engine.KismetArrayLibrary.Array_Add');wire(check,'then',add,'execute');wire(get(g,'Targets'+str(stage)),'Targets'+str(stage),add,'TargetArray');wire(ref,'ReturnValue',add,'NewItem');saved=g.add_set_local_variable_node(index_name);wire(add,'then',saved,'execute');wire(add,'ReturnValue',saved,index_name);previous=saved
    for prefix in ['Counts','Times']:
        n=call(g,'/Script/Engine.KismetArrayLibrary.Array_Add');wire(previous,'then',n,'execute');wire(get(g,prefix+str(stage)),prefix+str(stage),n,'TargetArray');value(n,'NewItem',0);previous=n
    age=compare(g,(clock(g),'ReturnValue'),'Subtract_DoubleDouble',(array_read(g,'Times'+str(stage),idx),'Item'));expired=compare(g,(age,'ReturnValue'),'Greater_DoubleDouble',5);selected=call(g,'/Script/Engine.KismetMathLibrary.SelectInt');value(selected,'A',0);wire(array_read(g,'Counts'+str(stage),idx),'Item',selected,'B');wire(expired,'ReturnValue',selected,'bPickA');increased=compare(g,(selected,'ReturnValue'),'Add_IntInt',1)
    update=array_write(g,previous,'Counts'+str(stage),idx,(increased,'ReturnValue'));wire(check,'else',update,'execute');update=array_write(g,update,'Times'+str(stage),idx,(clock(g),'ReturnValue'));enough=compare(g,(array_read(g,'Counts'+str(stage),idx),'Item'),'GreaterEqual_IntInt',2 if stage==2 else 3);check=branch(g,update,'then',enough)
    previous=array_write(g,ready(g,check,'Next'+str(stage),4 if stage==2 else 6),'Counts'+str(stage),idx,0)
    if stage==2:restore(g,previous,set_row('S08',2),owner,'Stamina',10)
    else:timer(bp,g,store(g,previous,'PendingTarget4',(hit_context,'Target')),'ResolveTarget4',.001)
    complete(bp,g,'Sliding target counter '+str(stage));subscribe(bp,'Combat','OnDamageHit','HandleTargetHits'+str(stage),combat)


def make_circulation(bp):
    row=set_row('S09',4);g=G.create_and_edit_function_graph(bp,'TryStoredCharge');entry=g.list_all_nodes()[0];member(g,'Accumulated',basic('real'),'0');check=active_gate(g,entry,4);enough=compare(g,(get(g,'Accumulated'),'Accumulated'),'GreaterEqual_DoubleDouble',50);check=branch(g,check,'then',enough);previous=ready(g,check,'Next4',8);left=compare(g,(get(g,'Accumulated'),'Accumulated'),'Subtract_DoubleDouble',50);previous=store(g,previous,'Accumulated',(left,'ReturnValue'));owner=caster(g);previous,_=own_shield(g,previous,row,owner,(fraction_amount(g,owner,.15),'ReturnValue'),6);loop=guard.burst(g,previous,row,owner,(response.location(g,owner),'ReturnValue'),200,1.5,'Magic');scheduled=timer(bp,g,loop,'TryStoredCharge',8,output='Completed');member(g,'ChargeTimer',pin(scheduled,'ReturnValue').get_pin_type());store(g,scheduled,'ChargeTimer',(scheduled,'ReturnValue'));complete(bp,g,'Single stored fifty-resource charge')
    for resource_name,other in [('Mana','Stamina'),('Stamina','Mana')]:
        g=G.create_and_edit_function_graph(bp,'Consume'+resource_name+'Amount');g.add_graph_input_parameter('Amount',basic('real'));entry=g.list_all_nodes()[0];positive=compare(g,(entry,'Amount'),'GreaterEqual_DoubleDouble',10);check=branch(g,entry,'then',positive);restore(g,ready(g,check,'Next2',5),set_row('S09',2),caster(g),other,10)
        complete(bp,g,'Shared conversion interval '+resource_name)
        # Add the accumulator before the conversion chain, so conversion cannot skip it.
        g=G.get_graph_editor_by_name(bp,'Consume'+resource_name+'Amount');entry=g.list_all_nodes()[0];old=pin(entry,'then',True).list_connected_pins();pin(entry,'then',True).break_pin_links();check=gate(g,entry,4,leader=False);summed=compare(g,(get(g,'Accumulated'),'Accumulated'),'Add_DoubleDouble',(entry,'Amount'));is_ready=compare(g,(clock(g),'ReturnValue'),'GreaterEqual_DoubleDouble',(get(g,'Next4'),'Next4'));limit=call(g,'/Script/Engine.KismetMathLibrary.SelectFloat');value(limit,'A',100);value(limit,'B',50);wire(is_ready,'ReturnValue',limit,'bPickA');capped=compare(g,(summed,'ReturnValue'),'FMin',(limit,'ReturnValue'));saved=store(g,check,'Accumulated',(capped,'ReturnValue'));run=call(g,B.generated_class(bp).get_path_name()+'.TryStoredCharge');wire(saved,'then',run,'execute')
        for p in old:base.require(pin(run,'then',True).try_create_connection(p),'Continue conversion');base.require(pin(check,'else',True).try_create_connection(p),'Continue conversion without full set')
        complete(bp,g,'Consumed resource accumulator '+resource_name)

        g,entry=resource.resource_handler(bp,resource_name,'Consume'+resource_name);reason=compare(g,(entry,'Reason'),'EqualEqual_ByteByte',unreal.ARResourceChangeReason.CONSUME.value);check=branch(g,entry,'then',reason);negative=compare(g,(entry,'Delta'),'Less_DoubleDouble',0);check=branch(g,check,'then',negative);check=active_gate(g,check,2)
        used=compare(g,(entry,'Delta'),'Multiply_DoubleDouble',-1)
        # Separate handlers keep stage 2 and stage 4 independent.
        n=call(g,B.generated_class(bp).get_path_name()+'.Consume'+resource_name+'Amount');wire(check,'then',n,'execute');wire(used,'ReturnValue',n,'Amount');complete(bp,g,'Actual consumption event '+resource_name)
        subscribe(bp,resource_name,'OnResourceChanged','Consume'+resource_name,lambda graph,r=resource_name:component(graph,r))


def make_choir(bp):
    row=set_row('S11',2);g=G.create_and_edit_function_graph(bp,'ChoirWave');entry=g.list_all_nodes()[0];check=active_gate(g,entry,2);owner=caster(g)
    member(g,'WaveCenter',struct('CoreUObject.Vector'));member(g,'WaveLevel',basic('int'),'0');base.require(g.add_local_variable('AnyHit',basic('bool'),'false'),'Wave hit');base.require(g.add_local_variable('WaveDamage',basic('real')),'Wave amount')
    full=compare(g,(get(g,'WaveLevel'),'WaveLevel'),'GreaterEqual_IntInt',5);fraction=call(g,'/Script/Engine.KismetMathLibrary.SelectFloat');value(fraction,'A',1.3);value(fraction,'B',.65);wire(full,'ReturnValue',fraction,'bPickA');amount=compare(g,(power_amount(g,owner,1),'ReturnValue'),'Multiply_DoubleDouble',(fraction,'ReturnValue'));saved=g.add_set_local_variable_node('WaveDamage');wire(check,'then',saved,'execute');wire(amount,'ReturnValue',saved,'WaveDamage')
    loop=e.enemies_loop(g,saved);check,loc,_=e.target_gate(g,loop,owner,(get(g,'WaveCenter'),'WaveCenter'),180);check=e.visible_gate(g,check,(get(g,'WaveCenter'),'WaveCenter'),loc);applied=secondary_damage(g,check,row,owner,(loop,'ArrayElement'),(local(g,'WaveDamage'),'WaveDamage'),'Magic');r=action(g,'Utilities|Struct|BreakARCombatDamageResult');wire(applied,'ReturnValue',r,'ARCombatDamageResult');ok=compare(g,(r,'Outcome'),'EqualEqual_ByteByte',unreal.ARDamageOutcome.APPLIED.value);check=branch(g,applied,'then',ok);yes=g.add_set_local_variable_node('AnyHit');wire(check,'then',yes,'execute');value(yes,'AnyHit','true');check=branch(g,loop,'Completed',local(g,'AnyHit'),'AnyHit');check=branch(g,check,'then',full);restore(g,check,set_row('S11',5),owner,'Health',(fraction_amount(g,owner,.04),'ReturnValue'));complete(bp,g,'One strengthened choir wave and at most one heal')
    g,check,result,owner,hit_context=hit(bp,'HandleChoirCrit');check=branch(g,check,'then',result,'bCritical');previous=ready(g,check,'Next2',4);previous=store(g,previous,'WaveCenter',(response.location(g,hit_context,'Target'),'ReturnValue'));q=query(g,previous);previous=store(g,q,'WaveLevel',(q,'Count'));timer(bp,g,previous,'ChoirWave',.001);complete(bp,g,'Ordinary direct critical triggers one wave');subscribe(bp,'Combat','OnDamageHit','HandleChoirCrit',combat)
    g,check,result,owner,hit_context=hit(bp,'HandlePreparedHit');check=gate(g,check,3);response.charge_members(g);check=branch(g,check,'then',get(g,'Armed'),'Armed');unexpired=compare(g,(clock(g),'ReturnValue'),'Less_DoubleDouble',(get(g,'ChargeExpiresAt'),'ChargeExpiresAt'));check=branch(g,check,'then',unexpired);previous=store(g,ready(g,check,'Next3',5),'Armed','false');secondary_damage(g,previous,set_row('S11',3),owner,(hit_context,'Target'),(power_amount(g,owner,1),'ReturnValue'),'Magic');complete(bp,g,'Prepared set hit');subscribe(bp,'Combat','OnDamageHit','HandlePreparedHit',combat)
    g,entry=resource.resource_handler(bp,'Mana','PrepareChoirHit');check=active_gate(g,entry,3);reason=compare(g,(entry,'Reason'),'EqualEqual_ByteByte',unreal.ARResourceChangeReason.CONSUME.value);check=branch(g,check,'then',reason);enough=compare(g,(entry,'Delta'),'LessEqual_DoubleDouble',-10);check=branch(g,check,'then',enough);response.arm(g,ready(g,check,'Next3'));complete(bp,g,'One six-second charge, no preparation during interval');subscribe(bp,'Mana','OnResourceChanged','PrepareChoirHit',lambda graph:component(graph,'Mana'))


def make_blood(bp):
    g=G.create_and_edit_function_graph(bp,'UpdateBoost');entry=g.list_all_nodes()[0];owner=caster(g);member(g,'Boosted',basic('bool'),'false');member(g,'BoostHandle',struct('Action_RogueLike.ARStatModifierHandle'));current=call(g,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource');wire(owner,'ReturnValue',current,'Target');value(current,'ResourceType','Health')
    threshold=compare(g,(current,'Maximum'),'Multiply_DoubleDouble',.5);low=compare(g,(current,'Current'),'LessEqual_DoubleDouble',(threshold,'ReturnValue'));alive=compare(g,(current,'Current'),'Greater_DoubleDouble',0);level=compare(g,(get(g,'Level'),'Level'),'GreaterEqual_IntInt',2);wanted=bool_and(g,(low,'ReturnValue'),(level,'ReturnValue'));wanted=bool_and(g,(wanted,'ReturnValue'),(alive,'ReturnValue'));changed=compare(g,(wanted,'ReturnValue'),'NotEqual_BoolBool',(get(g,'Boosted'),'Boosted'));check=branch(g,entry,'then',changed);previous=store(g,check,'Boosted',(wanted,'ReturnValue'));enabled=branch(g,previous,'then',wanted);apply=resource.item_modifier(g,enabled,set_row('S12',2),'DirectDamageAmplification','Flat',15);store(g,apply,'BoostHandle',(apply,'ReturnValue'));remove=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.RemoveOwnItemModifier');wire(enabled,'else',remove,'execute');wire(get(g,'BoostHandle'),'BoostHandle',remove,'Handle');complete(bp,g,'Low-health owned set amplification')
    g=G.create_and_edit_function_graph(bp,'UpdateLowEdge');entry=g.list_all_nodes()[0];owner=caster(g);member(g,'LowHealth',basic('bool'),'false');current=call(g,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource');wire(owner,'ReturnValue',current,'Target');value(current,'ResourceType','Health');threshold=compare(g,(current,'Maximum'),'Multiply_DoubleDouble',.35);low=compare(g,(current,'Current'),'LessEqual_DoubleDouble',(threshold,'ReturnValue'));alive=compare(g,(current,'Current'),'Greater_DoubleDouble',0);level=compare(g,(get(g,'Level'),'Level'),'GreaterEqual_IntInt',5);wanted=bool_and(g,(low,'ReturnValue'),(level,'ReturnValue'));wanted=bool_and(g,(wanted,'ReturnValue'),(alive,'ReturnValue'));changed=compare(g,(wanted,'ReturnValue'),'NotEqual_BoolBool',(get(g,'LowHealth'),'LowHealth'));check=branch(g,entry,'then',changed);previous=store(g,check,'LowHealth',(wanted,'ReturnValue'));check=branch(g,previous,'then',wanted);previous=ready(g,check,'Next5',25);previous,_=own_shield(g,previous,set_row('S12',5),owner,(fraction_amount(g,owner,.30),'ReturnValue'),8);apply=guard.guarantee(g,previous,set_row('S12',5),4);member(g,'OwnImmunity',pin(apply,'ReturnValue').get_pin_type());store(g,apply,'OwnImmunity',(apply,'ReturnValue'));complete(bp,g,'Low-health entry with recovery re-arm and twenty-five-second interval')
    g=G.create_and_edit_function_graph(bp,'UpdateHealth');entry=g.list_all_nodes()[0];boost=call(g,B.generated_class(bp).get_path_name()+'.UpdateBoost');wire(entry,'then',boost,'execute');low=call(g,B.generated_class(bp).get_path_name()+'.UpdateLowEdge');wire(boost,'then',low,'execute');complete(bp,g,'Update health-based set state')
    g,entry=resource.resource_handler(bp,'Health','HandleSetHealth');update=call(g,B.generated_class(bp).get_path_name()+'.UpdateHealth');wire(entry,'then',update,'execute');complete(bp,g,'Health-change update');subscribe(bp,'Health','OnHealthChanged','HandleSetHealth',lambda graph:component(graph,'Health'))
    g,check,result,owner,hit_context=hit(bp);check=gate(g,check,3);check=ratio_gate(g,check,owner,'Health',.5);restore(g,ready(g,check,'Next3',5),set_row('S12',3),owner,'Health',(fraction_amount(g,owner,.03),'ReturnValue'));complete(bp,g,'Low-health on-hit healing');subscribe(bp,'Combat','OnDamageHit','HandleSetHit',combat)


def cleanup_actor(bp,sid):
    g=G.create_and_edit_function_graph(bp,'CleanupSet');entry=g.list_all_nodes()[0];previous,output=entry,'then'
    if sid in ['S05','S09','S12']:
        shield_cleanup(bp,g,previous);previous=next(n for n in g.list_all_nodes() if unreal.Object.get_class(n).get_name()=='K2Node_MacroInstance');output='Completed'
    if sid=='S07':
        remove=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.RemoveOwnItemModifier');wire(previous,output,remove,'execute');wire(get(g,'GroggyBuffHandle'),'GroggyBuffHandle',remove,'Handle');previous,output=remove,'then'
    if sid=='S06':
        loop=projectile.array_loop(g,previous,'OwnDots',output);remove=call(g,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.RemoveDamageOverTime');wire(loop,'LoopBody',remove,'execute');wire(loop,'ArrayElement',remove,'Handle');previous,output=loop,'Completed'
    if sid=='S10':
        loop=projectile.array_loop(g,previous,'OwnedActors',output);valid=call(g,'/Script/Engine.KismetSystemLibrary.IsValid');wire(loop,'ArrayElement',valid,'Object');check=branch(g,loop,'LoopBody',valid);destroy=call(g,'/Script/Engine.Actor.K2_DestroyActor');wire(check,'then',destroy,'execute');wire(loop,'ArrayElement',destroy,'self');previous,output=loop,'Completed';previous=clear_timer(g,previous,'GhostTimer',output);output='then'
    if sid=='S09':previous=clear_timer(g,previous,'ChargeTimer',output);output='then'
    if sid=='S12':
        remove=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.RemoveOwnItemModifier');wire(previous,output,remove,'execute');wire(get(g,'BoostHandle'),'BoostHandle',remove,'Handle');immunity=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.RemoveOwnItemCCImmunity');wire(remove,'then',immunity,'execute');wire(get(g,'OwnImmunity'),'OwnImmunity',immunity,'Handle')
    complete(bp,g,'Set-owned cleanup '+sid)
    g=event_graph(bp);end=g.find_event_node('ReceiveEndPlay') or B.add_event_override(bp,'ReceiveEndPlay',unreal.IntPoint(0,800));cleanup=call(g,B.generated_class(bp).get_path_name()+'.CleanupSet');prepend(g,end,cleanup);tidy(g)


def build_actor(sid):
    path=runtime_path(HOST[sid])+'_Set'
    if base.ASSETS.does_asset_exist(path):
        old=base.load(path,unreal.Blueprint)
        if base.ASSETS.get_metadata_tag(old,'RelicSetLogic')=='1':ACTORS[sid]=old;return old
        # Only an unfinished, newly generated set helper may be replaced.
        base.require(not base.CHECK_ONLY,'Incomplete '+sid)
        base.require(base.ASSETS.delete_asset(path),'Remove unfinished set helper '+sid)
    bp,_=seed_actor(sid)
    if sid in ['S04','S06','S07']:make_simple_hit(bp,sid)
    if sid=='S05':make_shield_set(bp)
    if sid=='S07':make_four_hits(bp)
    if sid=='S08':
        make_target_hits(bp,2);make_target_hits(bp,4)
    if sid=='S09':make_circulation(bp)
    if sid=='S10':make_ghosts(bp)
    if sid=='S11':make_choir(bp)
    if sid=='S12':make_blood(bp)
    cleanup_actor(bp,sid);membership_handler(bp,sid)
    g=event_graph(bp);begin=g.find_event_node('ReceiveBeginPlay');refresh=call(g,B.generated_class(bp).get_path_name()+'.MembershipChanged');value(refresh,'Revision',0);old=pin(begin,'then',True).list_connected_pins();pin(begin,'then',True).break_pin_links();wire(begin,'then',refresh,'execute')
    for p in old:base.require(pin(refresh,'then',True).try_create_connection(p),'Begin set state')
    base.require(B.compile_blueprint(bp),'Final set actor '+sid)
    unreal.get_default_object(B.generated_class(bp)).set_editor_property('MemberDefinitions',[base.load(base.definition_path(r['id']),unreal.ARItemDefinition) for r in SETS[sid]])
    base.ASSETS.set_metadata_tag(bp,'RelicSetLogic','1');base.ASSETS.set_metadata_tag(bp,'RelicSetId',sid);base.save(bp);return bp


def make_ghosts(bp):
    row=dict(id='S10',name='혼불 유령탄',runtime_asset=runtime_path(HOST['S10'])+'_Set')
    g=event_graph(bp)
    member(g,'OwnedActors',B.get_array_type(obj(unreal.Actor)));member(g,'WaveId',basic('int'),'0');member(g,'PaidWaves',B.get_array_type(basic('int')));member(g,'GhostTimer',struct('Engine.TimerHandle'))
    g=G.create_and_edit_function_graph(bp,'NotifyGhostHit');g.add_graph_input_parameter('Result',struct('Action_RogueLike.ARCombatDamageResult'));g.add_graph_input_parameter('Wave',basic('int'));g.add_graph_input_parameter('Reward',basic('bool'));entry=g.list_all_nodes()[0]
    check=active_gate(g,entry,2);check=branch(g,check,'then',entry,'Reward');r=action(g,'Utilities|Struct|BreakARCombatDamageResult');wire(entry,'Result',r,'ARCombatDamageResult');ok=compare(g,(r,'Outcome'),'EqualEqual_ByteByte',unreal.ARDamageOutcome.APPLIED.value);check=branch(g,check,'then',ok);contains=call(g,'/Script/Engine.KismetArrayLibrary.Array_Contains');wire(get(g,'PaidWaves'),'PaidWaves',contains,'TargetArray');wire(entry,'Wave',contains,'ItemToFind');fresh=call(g,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(contains,'ReturnValue',fresh,'A');check=branch(g,check,'then',fresh);added=projectile.array_add(g,check,'PaidWaves',entry,'Wave');restore(g,added,set_row('S10',5),caster(g),'Mana',6);complete(bp,g,'One mana reward per successfully hit ghost wave',True)
    projectile.SHOTS['S10']=(-1,700,1,'Magic',False)
    shot=projectile.make_projectile_actor(row,bp,unreal.ARLoadoutItemInstance)
    if base.ASSETS.get_metadata_tag(shot,'SetGhostCallback')!='1':
        g=event_graph(shot)
        for name,kind in [('OwningSet',obj(B.generated_class(bp))),('Wave',basic('int')),('Reward',basic('bool'))]:
            member(g,name,kind);B.set_blueprint_variable_instance_editable(shot,name,True);B.set_blueprint_variable_expose_on_spawn(shot,name,True)
        g=G.get_graph_editor_by_name(shot,'ImpactTarget');applied=next(n for n in g.list_all_nodes() if any(str(p.get_pin_name())=='Request' for p in n.list_all_pins()));old=pin(applied,'then',True).list_connected_pins();pin(applied,'then',True).break_pin_links();notify=call(g,B.generated_class(bp).get_path_name()+'.NotifyGhostHit');wire(applied,'then',notify,'execute');wire(applied,'ReturnValue',notify,'Result');wire(get(g,'OwningSet'),'OwningSet',notify,'self');wire(get(g,'Wave'),'Wave',notify,'Wave');wire(get(g,'Reward'),'Reward',notify,'Reward')
        for p in old:base.require(pin(notify,'then',True).try_create_connection(p),'Keep projectile impact')
        tidy(g);base.require(B.compile_blueprint(shot),'Ghost callback');base.ASSETS.set_metadata_tag(shot,'SetGhostCallback','1');base.save(shot)
    g=G.create_and_edit_function_graph(bp,'GhostPulse');entry=g.list_all_nodes()[0];check=active_gate(g,entry,2);owner=caster(g);origin=response.location(g,owner);near,target=guard.nearest(g,check,owner,(origin,'ReturnValue'),600)
    count=compare(g,(get(g,'WaveId'),'WaveId'),'Add_IntInt',1);previous=store(g,near,'WaveId',(count,'ReturnValue'));q=query(g,previous);full=compare(g,(q,'Count'),'GreaterEqual_IntInt',5);fraction=call(g,'/Script/Engine.KismetMathLibrary.SelectFloat');value(fraction,'A',1.4);value(fraction,'B',.8);wire(full,'ReturnValue',fraction,'bPickA');damage=compare(g,(power_amount(g,owner,1),'ReturnValue'),'Multiply_DoubleDouble',(fraction,'ReturnValue'))
    def spawn(prev,target_node,field,alternate=None):
        n=action(g,'Game|SpawnActorfromClass');value(n,'Class',B.generated_class(shot).get_path_name());wire(prev,'then',n,'execute')
        if alternate:wire(alternate[0],alternate[1],n,'execute')
        transform=call(g,'/Script/Engine.KismetMathLibrary.MakeTransform');wire(origin,'ReturnValue',transform,'Location');wire(transform,'ReturnValue',n,'SpawnTransform');value(n,'CollisionHandlingOverride','AlwaysSpawn');wire(owner,'ReturnValue',n,'Owner');wire(get(g,'OwningItem'),'OwningItem',n,'OwningItem');wire(projectile.self_ref(g),'self',n,'OwningSet');wire(target_node,field,n,'HomingTarget');wire(projectile.target_direction(g,(origin,'ReturnValue'),target_node,field),'ReturnValue',n,'Direction');wire(damage,'ReturnValue',n,'DamageAmount');wire(get(g,'WaveId'),'WaveId',n,'Wave');wire(full,'ReturnValue',n,'Reward');value(n,'DamageName','Set.S10.Ghost');return projectile.array_add(g,n,'OwnedActors',n,'ReturnValue')
    first=spawn(q,target,'NearestTarget');two=compare(g,(q,'Count'),'GreaterEqual_IntInt',3);check=branch(g,first,'then',two);base.require(g.add_local_variable('Selected',B.get_array_type(obj(unreal.Actor))),'Ghost exclusions');add=call(g,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(check,'then',add,'execute');wire(local(g,'Selected'),'Selected',add,'TargetArray');wire(target,'NearestTarget',add,'NewItem');second,other=guard.nearest(g,add,owner,(origin,'ReturnValue'),600,(local(g,'Selected'),'Selected'),prefix='Second');fallback=g.add_set_local_variable_node('SecondNearestTarget');wire(second,'else',fallback,'execute');wire(target,'NearestTarget',fallback,'SecondNearestTarget');spawn(second,other,'SecondNearestTarget',(fallback,'then'));complete(bp,g,'One or two ghosts; highest stage replaces damage and rewards')


def runtime_complete(bp,g,public=False):
    if public:g.set_function_is_public()
    else:g.set_function_is_private()
    tidy(g);base.require(B.compile_blueprint(bp),'Runtime set hook')


def attach_member(row,actor):
    row.update(base.relic_paths(row));path=row.get('runtime_asset') or row['definition_asset'].rsplit('/Data/',1)[0]+'/Runtime/BP_Relic_'+row['id'];row['runtime_asset']=path
    if base.ASSETS.does_asset_exist(path):bp=base.load(path,unreal.Blueprint)
    else:
        base.require(not base.CHECK_ONLY,'Missing member runtime '+row['id']);bp=B.create_blueprint_asset_with_parent(path,unreal.ARLoadoutItemInstance);base.ASSETS.set_metadata_tag(bp,'RelicCatalogueId',row['id'])
    if base.ASSETS.get_metadata_tag(bp,'RelicSetMember')==row['set']:
        row['set_runtime_actor']=actor.get_path_name().split('.')[0];return bp
    base.require(not base.CHECK_ONLY,'Missing set attachment '+row['id']);g=event_graph(bp);member(g,'SetActor',obj(B.generated_class(CONTEXT)))
    registered=g.find_event_node('ReceiveItemRegistered') or B.add_event_override(bp,'ReceiveItemRegistered',unreal.IntPoint(0,0));spawn=action(g,'Game|SpawnActorfromClass');value(spawn,'Class',B.generated_class(actor).get_path_name());value(spawn,'CollisionHandlingOverride','AlwaysSpawn');owner=e.owner(g);wire(owner,'ReturnValue',spawn,'Owner');wire(projectile.self_ref(g),'self',spawn,'OwningItem');transform=call(g,'/Script/Engine.KismetMathLibrary.MakeTransform');wire(response.location(g,owner),'ReturnValue',transform,'Location');wire(transform,'ReturnValue',spawn,'SpawnTransform');saved=g.add_set_member_variable_node('SetActor');wire(spawn,'then',saved,'execute');wire(spawn,'ReturnValue',saved,'SetActor');prepend(g,registered,spawn,saved)
    removed=g.find_event_node('ReceiveItemUnregistered') or B.add_event_override(bp,'ReceiveItemUnregistered',unreal.IntPoint(0,800));old=pin(removed,'then',True).list_connected_pins();pin(removed,'then',True).break_pin_links();valid=call(g,'/Script/Engine.KismetSystemLibrary.IsValid');wire(get(g,'SetActor'),'SetActor',valid,'Object');check=branch(g,removed,'then',valid);destroy=call(g,'/Script/Engine.Actor.K2_DestroyActor');wire(check,'then',destroy,'execute');wire(get(g,'SetActor'),'SetActor',destroy,'self')
    for p in old:base.require(pin(destroy,'then',True).try_create_connection(p),'Keep member cleanup');base.require(pin(check,'else',True).try_create_connection(p),'Keep cleanup without helper')
    g=G.create_and_edit_function_graph(bp,'GetSetCount');entry=g.list_all_nodes()[0];returned=g.add_graph_output_parameter('Count',basic('int'));valid=call(g,'/Script/Engine.KismetSystemLibrary.IsValid');wire(get(g,'SetActor'),'SetActor',valid,'Object');check=branch(g,entry,'then',valid);q=call(g,B.generated_class(CONTEXT).get_path_name()+'.QueryMembership');wire(check,'then',q,'execute');wire(get(g,'SetActor'),'SetActor',q,'self');wire(q,'then',returned,'execute');wire(q,'Count',returned,'Count');wire(check,'else',returned,'execute');runtime_complete(bp,g,True)
    base.ASSETS.set_metadata_tag(bp,'RelicSetMember',row['set']);base.save(bp)
    if 'stat' in row:
        item=base.load(row['definition_asset'],unreal.ARItemDefinition);item.set_editor_property('runtime_behavior_class',B.generated_class(bp));base.save(item)
    row['set_runtime_actor']=actor.get_path_name().split('.')[0];return bp


def enhance_beam(row,bp):
    if base.ASSETS.get_metadata_tag(bp,'SetBeamExtension')=='1':return
    base.require(not base.CHECK_ONLY,'Missing beam set extension');g=G.create_and_edit_function_graph(bp,'SetBeamHit');g.add_graph_input_parameter('Result',struct('Action_RogueLike.ARCombatDamageResult'));entry=g.list_all_nodes()[0];q=call(g,B.generated_class(bp).get_path_name()+'.GetSetCount');wire(entry,'then',q,'execute');full=compare(g,(q,'Count'),'GreaterEqual_IntInt',3);check=branch(g,q,'then',full);result=action(g,'Utilities|Struct|BreakARCombatDamageResult');wire(entry,'Result',result,'ARCombatDamageResult');ok=compare(g,(result,'Outcome'),'EqualEqual_ByteByte',unreal.ARDamageOutcome.APPLIED.value);check=branch(g,check,'then',ok);ctx=context(g,result);owner=e.owner(g);check=target_valid(g,check,owner,(ctx,'Target'));applied=secondary_damage(g,check,set_row('S04',3),owner,(ctx,'Target'),(power_amount(g,owner,.8),'ReturnValue'),'Magic');impact=call(g,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult');wire(applied,'then',impact,'execute');wire(applied,'ReturnValue',impact,'DamageResult');value(impact,'BaseStaggerDamage',0);value(impact,'EffectName','Set.S04.3');wire(source(g,set_row('S04',3)),'ARSourceInfo',impact,'Source');runtime_complete(bp,g)
    g=G.get_graph_editor_by_name(bp,'FireRay');impact=next(n for n in g.list_all_nodes() if any(str(p.get_pin_name())=='DamageResult' for p in n.list_all_pins()));old=pin(impact,'then',True).list_connected_pins();pin(impact,'then',True).break_pin_links();bonus=call(g,B.generated_class(bp).get_path_name()+'.SetBeamHit');wire(impact,'then',bonus,'execute')
    for p in pin(impact,'DamageResult').list_connected_pins():base.require(pin(bonus,'Result').try_create_connection(p),'Beam original result')
    for p in old:base.require(pin(bonus,'then',True).try_create_connection(p),'Beam continuation')
    runtime_complete(bp,g);base.ASSETS.set_metadata_tag(bp,'SetBeamExtension','1');base.save(bp)


def enhance_poison(row,bp):
    if base.ASSETS.get_metadata_tag(bp,'SetPoisonExtension')=='1':return
    base.require(not base.CHECK_ONLY,'Missing poison set extension');area=base.load(row['runtime_asset']+'_Area',unreal.Blueprint);g=event_graph(area);member(g,'Enhanced',basic('bool'),'false');B.set_blueprint_variable_instance_editable(area,'Enhanced',True);B.set_blueprint_variable_expose_on_spawn(area,'Enhanced',True)
    g=G.get_graph_editor_by_name(area,'UpdateField');added=next(n for n in g.list_all_nodes() if any(str(p.get_pin_name())=='Spec' for p in n.list_all_pins()));old=pin(added,'then',True).list_connected_pins();pin(added,'then',True).break_pin_links();check=branch(g,added,'then',get(g,'Enhanced'),'Enhanced');cc=call(g,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl');wire(check,'then',cc,'execute')
    for p in pin(added,'Target').list_connected_pins():base.require(pin(cc,'Target').try_create_connection(p),'First field entry target')
    value(cc,'CCType','Root');value(cc,'Duration',1);wire(source(g,set_row('S06',3)),'ARSourceInfo',cc,'Source')
    for p in old:base.require(pin(cc,'then',True).try_create_connection(p),'Keep aura entry');base.require(pin(check,'else',True).try_create_connection(p),'Keep unenhanced aura entry')
    tidy(g);base.require(B.compile_blueprint(area),'Enhanced aura');base.save(area)
    g=event_graph(bp);member(g,'AreaPowerFraction',basic('real'),'.4');old_spawn=next(n for n in g.list_all_nodes() if any(str(p.get_pin_name())=='SightOrigin' for p in n.list_all_pins()));inputs={name:pin(old_spawn,name).list_connected_pins() for name in ['execute','SpawnTransform','Owner','OwningItem','SightOrigin']};outputs={name:pin(old_spawn,name,True).list_connected_pins() for name in ['then','ReturnValue']};g.remove_nodes([old_spawn]);q=call(g,B.generated_class(bp).get_path_name()+'.GetSetCount')
    for p in inputs['execute']:base.require(pin(q,'execute').try_create_connection(p),'Cast completion level')
    full=compare(g,(q,'Count'),'GreaterEqual_IntInt',3);fraction=call(g,'/Script/Engine.KismetMathLibrary.SelectFloat');value(fraction,'A',.7);value(fraction,'B',.4);wire(full,'ReturnValue',fraction,'bPickA');saved=store(g,q,'AreaPowerFraction',(fraction,'ReturnValue'));spawn=action(g,'Game|SpawnActorfromClass');value(spawn,'Class',B.generated_class(area).get_path_name());value(spawn,'CollisionHandlingOverride','AlwaysSpawn');wire(saved,'then',spawn,'execute');wire(full,'ReturnValue',spawn,'Enhanced')
    for name,links in inputs.items():
        if name!='execute':
            for p in links:base.require(pin(spawn,name).try_create_connection(p),'Keep poison spawn '+name)
    for name,links in outputs.items():
        for p in links:base.require(pin(spawn,name,True).try_create_connection(p),'Keep poison spawn output')
    runtime_complete(bp,g)
    g=G.get_graph_editor_by_name(bp,'PoisonPulse');scaled=next(n for n in g.list_all_nodes() if any(str(p.get_pin_name())=='B' and p.get_pin_value() and abs(float(p.get_pin_value())-.4)<.00001 for p in n.list_all_pins()));pin(scaled,'B').break_pin_links();wire(get(g,'AreaPowerFraction'),'AreaPowerFraction',scaled,'B');runtime_complete(bp,g);base.ASSETS.set_metadata_tag(bp,'SetPoisonExtension','1');base.save(bp)


def main():
    make_context()
    for sid in SETS:build_actor(sid)
    for sid,rows in SETS.items():
        for row in rows:
            bp=attach_member(row,ACTORS[sid])
            if row['id']=='N009':enhance_beam(row,bp)
            if row['id']=='N015':enhance_poison(row,bp)
            base.require(B.compile_blueprint(bp),'Member reload '+row['id'])
    errors=unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog();base.require(errors is not None and not errors,'Set catalogue '+str(errors));mode='check' if base.CHECK_ONLY else 'create'
    if not base.CHECK_ONLY:
        base.MANIFEST['version']='0.2.0-relics-sets-1';(base.PROJECT/'Scripts/Relics/relic_manifest.json').write_text(json.dumps(base.MANIFEST,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base.PROJECT/('Saved/Relics/sets_'+mode+'.json')).write_text(json.dumps({'sets':list(SETS),'added_stages':21,'preserved_stages':3,'members':36,'catalogue_valid':True,'gameplay_tested':False},indent=2),encoding='utf-8')


if __name__=='__main__':main()
