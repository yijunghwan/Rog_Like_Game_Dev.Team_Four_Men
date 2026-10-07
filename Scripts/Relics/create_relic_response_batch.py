"""Batch 8: reuse existing item events, timers, shields and damage graphs."""
import json
from pathlib import Path
import sys
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import create_effect_relic_batch as effect
import create_relic_guard_batch as guard
import create_relic_resource_batch as resource
from create_effect_relic_batch import B,G,action,branch,call,combat_subscription,event_graph,hit_function,owner,pin,power_amount,proc_interval,secondary_damage,tidy,value,wire
from create_relic_combat_batch import finish_hit
from create_relic_expansion_batch import fraction_amount,ratio_gate,restore
from create_relic_reaction_batch import reaction_function,own_shield,shield_cleanup
base=effect.base
IDS=['N019','N020','N021','N036','N041','N054','N064','N066','N076','N094','N096','N113','N114']
ROWS=[r for key in IDS for r in base.ROWS if r['id']==key]


def clock(graph):
    node=call(graph,'/Script/Action_RogueLike.ARTimeBlueprintLibrary.GetTimeGroupSeconds')
    value(node,'TimeGroup','World');return node


def store(graph,previous,name,data,output='then'):
    node=graph.add_set_member_variable_node(name);wire(previous,output,node,'execute')
    if isinstance(data,tuple):wire(data[0],data[1],node,name)
    else:value(node,name,data)
    return node


def ready(graph,previous):
    base.require(graph.add_member_variable('NextProcTime',B.get_basic_type_by_name('real'),'0'),'Proc time')
    check=call(graph,'/Script/Engine.KismetMathLibrary.GreaterEqual_DoubleDouble')
    wire(clock(graph),'ReturnValue',check,'A');wire(graph.add_get_member_variable_node('NextProcTime'),'NextProcTime',check,'B')
    return branch(graph,previous,'then',check)


def context(graph,result):
    node=action(graph,'Utilities|Struct|BreakARDamageHitContext');wire(result,'HitContext',node,'ARDamageHitContext');return node


def location(graph,node,field='ReturnValue'):
    loc=call(graph,'/Script/Engine.Actor.K2_GetActorLocation');wire(node,field,loc,'self');return loc


def make_first(bp,row):
    graph,check,result,item_owner=hit_function(bp,False);hit=context(graph,result)
    valid=call(graph,'/Script/Engine.KismetSystemLibrary.IsValid');wire(hit,'Target',valid,'Object');check=branch(graph,check,'then',valid)
    if row['id']!='N021':
        current=call(graph,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource');wire(hit,'Target',current,'Target');value(current,'ResourceType','Health')
        actual=call(graph,'/Script/Engine.KismetMathLibrary.Conv_IntToDouble');wire(result,'HealthDamage',actual,'InInt')
        before=call(graph,'/Script/Engine.KismetMathLibrary.Add_DoubleDouble');wire(current,'Current',before,'A');wire(actual,'ReturnValue',before,'B')
        full=call(graph,'/Script/Engine.KismetMathLibrary.GreaterEqual_DoubleDouble');wire(before,'ReturnValue',full,'A');wire(current,'Maximum',full,'B');check=branch(graph,check,'then',full)
    reference=call(graph,'/Script/Engine.KismetSystemLibrary.Conv_ObjectToSoftObjectReference');wire(hit,'Target',reference,'Object')
    base.require(graph.add_member_variable('SeenTargets',B.get_array_type(pin(reference,'ReturnValue').get_pin_type())),'Soft target records')
    seen=graph.add_get_member_variable_node('SeenTargets')
    contains=call(graph,'/Script/Engine.KismetArrayLibrary.Array_Contains');wire(seen,'SeenTargets',contains,'TargetArray');wire(reference,'ReturnValue',contains,'ItemToFind')
    new=call(graph,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(contains,'ReturnValue',new,'A');check=branch(graph,check,'then',new)
    remember=call(graph,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(check,'then',remember,'execute');wire(seen,'SeenTargets',remember,'TargetArray');wire(reference,'ReturnValue',remember,'NewItem')
    if row['id']=='N066':restore(graph,remember,row,item_owner,'Stamina',5)
    else:secondary_damage(graph,remember,row,item_owner,(hit,'Target'),(power_amount(graph,item_owner,.25 if row['id']=='N021' else .35),'ReturnValue'),'Physical' if row['id']=='N021' else 'Magic')
    events,unbind=finish_hit(bp,graph)
    clear=call(events,'/Script/Engine.KismetArrayLibrary.Array_Clear');wire(unbind,'then',clear,'execute');wire(events.add_get_member_variable_node('SeenTargets'),'SeenTargets',clear,'TargetArray');tidy(events)


def make_low_health(bp,row):
    graph=G.create_and_edit_function_graph(bp,'CheckLowHealth');entry=graph.list_all_nodes()[0];item_owner=owner(graph)
    base.require(graph.add_member_variable('LowHealth',B.get_basic_type_by_name('bool'),'false'),'Low health edge')
    check=branch(graph,entry,'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    current=call(graph,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource');wire(item_owner,'ReturnValue',current,'Target');value(current,'ResourceType','Health')
    alive=call(graph,'/Script/Engine.KismetMathLibrary.Greater_DoubleDouble');wire(current,'Current',alive,'A');value(alive,'B',0);check=branch(graph,check,'then',alive)
    limit=call(graph,'/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble');wire(current,'Maximum',limit,'A');value(limit,'B',.35 if row['id']=='N041' else .30)
    wanted=call(graph,'/Script/Engine.KismetMathLibrary.LessEqual_DoubleDouble');wire(current,'Current',wanted,'A');wire(limit,'ReturnValue',wanted,'B')
    different=call(graph,'/Script/Engine.KismetMathLibrary.NotEqual_BoolBool');wire(wanted,'ReturnValue',different,'A');wire(graph.add_get_member_variable_node('LowHealth'),'LowHealth',different,'B');check=branch(graph,check,'then',different)
    saved=store(graph,check,'LowHealth',(wanted,'ReturnValue'));check=branch(graph,saved,'then',wanted)
    previous=proc_interval(graph,check,20 if row['id']=='N041' else 30)
    added,_=own_shield(graph,previous,row,item_owner,(fraction_amount(graph,item_owner,.15 if row['id']=='N041' else .30),'ReturnValue'),6 if row['id']=='N041' else 8)
    if row['id']=='N114':restore(graph,added,row,item_owner,'Health',(fraction_amount(graph,item_owner,.10),'ReturnValue'))
    guard.complete_function(bp,graph,row['id']+' low health')
    graph,entry=resource.resource_handler(bp,'Health','HandleHealthChanged');update=call(graph,B.generated_class(bp).get_path_name()+'.CheckLowHealth');wire(entry,'then',update,'execute');guard.complete_function(bp,graph,'Health edge notification')
    events=event_graph(bp);removed=B.add_event_override(bp,'ReceiveItemUnregistered',unreal.IntPoint(0,600));shield_cleanup(bp,events,removed)
    resource.resource_subscription(bp,'Health','HandleHealthChanged','CheckLowHealth')


def make_near_buff(bp,row):
    # ponytail: scan all enemies at 10 Hz; use overlap candidates if large rooms make this costly.
    graph=G.create_and_edit_function_graph(bp,'UpdateNearEnemy');item_owner=owner(graph)
    base.require(graph.add_member_variable('ConditionActive',B.get_basic_type_by_name('bool'),'false'),'Near condition')
    base.require(graph.add_member_variable('ConditionHandle',B.get_struct_type(unreal.load_object(None,'/Script/Action_RogueLike.ARStatModifierHandle'))),'Near modifier')
    check=branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    loc=location(graph,item_owner);near,target=guard.nearest(graph,check,item_owner,(loc,'ReturnValue'),150,visible=False)
    wanted=call(graph,'/Script/Engine.KismetSystemLibrary.IsValid');wire(target,'NearestTarget',wanted,'Object')
    different=call(graph,'/Script/Engine.KismetMathLibrary.NotEqual_BoolBool');wire(wanted,'ReturnValue',different,'A');wire(graph.add_get_member_variable_node('ConditionActive'),'ConditionActive',different,'B')
    changed=branch(graph,near,'then',different);wire(near,'else',changed,'execute')
    saved=store(graph,changed,'ConditionActive',(wanted,'ReturnValue'));enabled=branch(graph,saved,'then',wanted)
    apply=resource.item_modifier(graph,enabled,row,'MoveSpeed','AdditivePercent',10)
    store(graph,apply,'ConditionHandle',(apply,'ReturnValue'))
    remove=call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.RemoveOwnItemModifier');wire(enabled,'else',remove,'execute');wire(graph.add_get_member_variable_node('ConditionHandle'),'ConditionHandle',remove,'Handle')
    guard.complete_function(bp,graph,'Near enemy modifier')
    events=event_graph(bp);acquired=B.add_event_override(bp,'ReceiveItemRegistered',unreal.IntPoint(0,0))
    timer=guard.timer(bp,events,acquired,'UpdateNearEnemy',.1,True);initial=call(events,B.generated_class(bp).get_path_name()+'.UpdateNearEnemy');wire(timer,'then',initial,'execute');tidy(events)


def charge_members(graph):
    base.require(graph.add_member_variable('Armed',B.get_basic_type_by_name('bool'),'false'),'One charge')
    base.require(graph.add_member_variable('ChargeExpiresAt',B.get_basic_type_by_name('real'),'0'),'Charge expiry')


def arm(graph,previous):
    expiry=call(graph,'/Script/Engine.KismetMathLibrary.Add_DoubleDouble');wire(clock(graph),'ReturnValue',expiry,'A');value(expiry,'B',6)
    expiry=store(graph,previous,'ChargeExpiresAt',(expiry,'ReturnValue'));return store(graph,expiry,'Armed','true')


def make_charge_hit(bp,row):
    graph,check,result,item_owner=hit_function(bp,False);charge_members(graph);hit=context(graph,result)
    check=branch(graph,check,'then',graph.add_get_member_variable_node('Armed'),'Armed')
    valid=call(graph,'/Script/Engine.KismetMathLibrary.Less_DoubleDouble');wire(clock(graph),'ReturnValue',valid,'A');wire(graph.add_get_member_variable_node('ChargeExpiresAt'),'ChargeExpiresAt',valid,'B');check=branch(graph,check,'then',valid)
    previous=proc_interval(graph,check,5 if row['id']=='N036' else 6 if row['id']=='N096' else 0)
    previous=store(graph,previous,'Armed','false')
    attribute=(graph.add_get_member_variable_node('StoredAttribute'),'StoredAttribute') if row['id']=='N096' else 'Magic'
    secondary_damage(graph,previous,row,item_owner,(hit,'Target'),(power_amount(graph,item_owner,{'N036':.6,'N076':.4,'N096':.9}[row['id']]),'ReturnValue'),attribute)
    finish_hit(bp,graph)


def make_charge(bp,row):
    if row['id']=='N096':
        graph,check,result,item_owner,hit=reaction_function(bp)
        charge_members(graph);base.require(graph.add_member_variable('StoredAttribute',pin(hit,'Attribute').get_pin_type()),'Attribute memory')
        check=ready(graph,check);previous=store(graph,check,'StoredAttribute',(hit,'Attribute'));arm(graph,previous)
        guard.complete_function(bp,graph,'Store latest received attribute')
        combat_subscription(bp,'HandleDamageReceived','OnDamageReceived')
    elif row['id']=='N036':
        graph,entry=resource.resource_handler(bp,'Mana','HandleManaChanged');charge_members(graph)
        check=branch(graph,entry,'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
        reason=call(graph,'/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte');wire(entry,'Reason',reason,'A');value(reason,'B',unreal.ARResourceChangeReason.CONSUME.value);check=branch(graph,check,'then',reason)
        enough=call(graph,'/Script/Engine.KismetMathLibrary.LessEqual_DoubleDouble');wire(entry,'Delta',enough,'A');value(enough,'B',-10);check=branch(graph,check,'then',enough);arm(graph,ready(graph,check))
        guard.complete_function(bp,graph,'Single actual mana consume')
        resource.resource_subscription(bp,'Mana','HandleManaChanged')
    else:
        graph=G.create_and_edit_function_graph(bp,'PreparePeriodicCharge');charge_members(graph)
        check=branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
        item_owner=owner(graph);loc=location(graph,item_owner);check,_=guard.nearest(graph,check,item_owner,(loc,'ReturnValue'),600,visible=False)
        expires=call(graph,'/Script/Engine.KismetMathLibrary.Add_DoubleDouble');wire(clock(graph),'ReturnValue',expires,'A');value(expires,'B',10)
        arm_time=store(graph,check,'ChargeExpiresAt',(expires,'ReturnValue'));store(graph,arm_time,'Armed','true');guard.complete_function(bp,graph,'One periodic charge');guard.periodic(bp,'PreparePeriodicCharge',10)
    make_charge_hit(bp,row)


def make_no_hit(bp,row):
    graph,check,result,item_owner,hit=reaction_function(bp,health_only=False)
    base.require(graph.add_member_variable('LastDirectHit',B.get_basic_type_by_name('real'),'0'),'No hit timestamp')
    positive=call(graph,'/Script/Engine.KismetMathLibrary.Greater_IntInt');wire(result,'FinalDamage',positive,'A');value(positive,'B',0);check=branch(graph,check,'then',positive)
    store(graph,check,'LastDirectHit',(clock(graph),'ReturnValue'));guard.complete_function(bp,graph,'Remember direct damage including shield')
    graph=G.create_and_edit_function_graph(bp,'NoHitPulse');item_owner=owner(graph)
    check=branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    elapsed=call(graph,'/Script/Engine.KismetMathLibrary.Subtract_DoubleDouble');wire(clock(graph),'ReturnValue',elapsed,'A');wire(graph.add_get_member_variable_node('LastDirectHit'),'LastDirectHit',elapsed,'B')
    enough=call(graph,'/Script/Engine.KismetMathLibrary.GreaterEqual_DoubleDouble');wire(elapsed,'ReturnValue',enough,'A');value(enough,'B',4 if row['id']=='N064' else 6);check=branch(graph,check,'then',enough)
    loc=location(graph,item_owner);check,_=guard.nearest(graph,check,item_owner,(loc,'ReturnValue'),600,visible=False)
    if row['id']=='N064':restore(graph,check,row,item_owner,'Mana',10)
    else:own_shield(graph,check,row,item_owner,15,6)
    guard.complete_function(bp,graph,row['id']+' no-hit periodic pulse');guard.periodic(bp,'NoHitPulse',10 if row['id']=='N064' else 8)
    events,unbind=combat_subscription(bp,'HandleDamageReceived','OnDamageReceived')
    if row['id']=='N094':shield_cleanup(bp,events,unbind)


def make_chain(bp,row):
    graph,check,result,item_owner=hit_function(bp,False);hit=context(graph,result)
    valid=call(graph,'/Script/Engine.KismetSystemLibrary.IsValid');wire(hit,'Target',valid,'Object');check=branch(graph,check,'then',valid)
    base.require(graph.add_local_variable('Excluded',B.get_array_type(B.get_object_reference_type(unreal.Actor.static_class()))),'Chain exclusions')
    excluded=graph.add_get_local_variable_node('Excluded');add=call(graph,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(check,'then',add,'execute');wire(excluded,'Excluded',add,'TargetArray');wire(hit,'Target',add,'NewItem')
    origin=location(graph,hit,'Target');first_check,first=guard.nearest(graph,add,item_owner,(origin,'ReturnValue'),300,(excluded,'Excluded'))
    previous=proc_interval(graph,first_check,4)
    previous=secondary_damage(graph,previous,row,item_owner,(first,'NearestTarget'),(power_amount(graph,item_owner,1),'ReturnValue'),'Physical')
    add=call(graph,'/Script/Engine.KismetArrayLibrary.Array_AddUnique');wire(previous,'then',add,'execute');wire(excluded,'Excluded',add,'TargetArray');wire(first,'NearestTarget',add,'NewItem')
    second_check,second=guard.nearest(graph,add,item_owner,(origin,'ReturnValue'),300,(excluded,'Excluded'),prefix='Second')
    secondary_damage(graph,second_check,row,item_owner,(second,'SecondNearestTarget'),(power_amount(graph,item_owner,1),'ReturnValue'),'Physical');finish_hit(bp,graph)


def make_counter_burst(bp,row):
    graph=G.create_and_edit_function_graph(bp,'CounterBurst');item_owner=owner(graph)
    base.require(graph.add_member_variable('BurstLocation',B.get_struct_type(unreal.load_object(None,'/Script/CoreUObject.Vector'))),'Fixed burst location')
    check=branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    if row['id']=='N129':
        check=restore(graph,check,row,item_owner,'Mana',15);check=restore(graph,check,row,item_owner,'Stamina',15)
    guard.burst(graph,check,row,item_owner,(graph.add_get_member_variable_node('BurstLocation'),'BurstLocation'),240 if row['id']=='N129' else 220,2.2 if row['id']=='N129' else .75,'Magic' if row['id']=='N129' else 'Physical',apply_groggy=row['id']=='N019')
    guard.complete_function(bp,graph,'Deferred counter burst')
    graph,check,result,item_owner=hit_function(bp,False);hit=context(graph,result)
    base.require(graph.add_member_variable('HitCount',B.get_basic_type_by_name('int'),'0'),'Four hits')
    check=ready(graph,check)
    add=call(graph,'/Script/Engine.KismetMathLibrary.Add_IntInt');wire(graph.add_get_member_variable_node('HitCount'),'HitCount',add,'A');value(add,'B',1)
    count=store(graph,check,'HitCount',(add,'ReturnValue'))
    enough=call(graph,'/Script/Engine.KismetMathLibrary.GreaterEqual_IntInt');wire(graph.add_get_member_variable_node('HitCount'),'HitCount',enough,'A');value(enough,'B',3 if row['id']=='N129' else 4);check=branch(graph,count,'then',enough)
    previous=store(graph,proc_interval(graph,check,5 if row['id']=='N129' else 6),'HitCount',0);loc=location(graph,hit,'Target');previous=store(graph,previous,'BurstLocation',(loc,'ReturnValue'))
    guard.timer(bp,graph,previous,'CounterBurst',.001);finish_hit(bp,graph)


def main():
    base.preflight()
    builders={key:make_first for key in ['N021','N054','N066']}
    builders.update({key:make_charge for key in ['N036','N076','N096']})
    builders.update({key:make_low_health for key in ['N041','N114']})
    builders.update({key:make_no_hit for key in ['N064','N094']})
    builders.update(N019=make_counter_burst,N020=make_near_buff,N113=make_chain);effect.BUILDERS.update(builders)
    for row in ROWS:
        row.update(base.relic_paths(row));texture=base.icon(row);bp=effect.runtime(row,with_sets=False)
        item=effect.definition(row,texture,bp);base.pickup(row,item,base.sprite(row,texture));unreal.log('RELIC_RESPONSE verified '+row['id'])
    errors=unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog();base.require(errors is not None and not errors,'Catalogue '+str(errors))
    mode='check' if base.CHECK_ONLY else 'create'
    if not base.CHECK_ONLY:
        base.MANIFEST['version']='0.2.0-relics-batch-8';(base.PROJECT/'Scripts/Relics/relic_manifest.json').write_text(json.dumps(base.MANIFEST,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base.PROJECT/('Saved/Relics/batch8_'+mode+'.json')).write_text(json.dumps({'ids':IDS,'mode':mode,'item_catalog_valid':True,'gameplay_tested':False,'vfx_implemented':False,'sets_implemented':[]},indent=2),encoding='utf-8')
    unreal.log('RELIC_RESPONSE complete')



BATCH9_IDS=['N093','N116','N117','N118','N122','N124','N130']


def array_get(graph,name,index):
    node=call(graph,'/Script/Engine.KismetArrayLibrary.Array_Get')
    wire(graph.add_get_member_variable_node(name),name,node,'TargetArray');wire(index,'CounterIndex',node,'Index')
    return node


def array_set(graph,previous,name,index,item):
    node=call(graph,'/Script/Engine.KismetArrayLibrary.Array_Set')
    wire(previous,'then',node,'execute');wire(graph.add_get_member_variable_node(name),name,node,'TargetArray');wire(index,'CounterIndex',node,'Index')
    if isinstance(item,tuple):wire(item[0],item[1],node,'Item')
    else:value(node,'Item',item)
    value(node,'bSizeToFit','false');return node


def make_target_counter(bp,row):
    if row['id']=='N130':
        from migrate_relic_groggy_015 import make_deferred_target_damage
        make_deferred_target_damage(bp,row)
    graph,check,result,item_owner=hit_function(bp,False);hit=context(graph,result)
    ref=call(graph,'/Script/Engine.KismetSystemLibrary.Conv_ObjectToSoftObjectReference');wire(hit,'Target',ref,'Object')
    for name,kind in [('CounterTargets',pin(ref,'ReturnValue').get_pin_type()),('CounterHits',B.get_basic_type_by_name('int')),('CounterTimes',B.get_basic_type_by_name('real'))]:
        base.require(graph.add_member_variable(name,B.get_array_type(kind)),'Target counter '+name)
    base.require(graph.add_local_variable('CounterIndex',B.get_basic_type_by_name('int')),'Target index')
    check=ready(graph,check)
    find=call(graph,'/Script/Engine.KismetArrayLibrary.Array_Find');wire(graph.add_get_member_variable_node('CounterTargets'),'CounterTargets',find,'TargetArray');wire(ref,'ReturnValue',find,'ItemToFind')
    idx=graph.add_set_local_variable_node('CounterIndex');wire(check,'then',idx,'execute');wire(find,'ReturnValue',idx,'CounterIndex')
    index=graph.add_get_local_variable_node('CounterIndex')
    missing=call(graph,'/Script/Engine.KismetMathLibrary.Less_IntInt');wire(index,'CounterIndex',missing,'A');value(missing,'B',0);check=branch(graph,idx,'then',missing)
    add=call(graph,'/Script/Engine.KismetArrayLibrary.Array_Add');wire(check,'then',add,'execute');wire(graph.add_get_member_variable_node('CounterTargets'),'CounterTargets',add,'TargetArray');wire(ref,'ReturnValue',add,'NewItem')
    idx=graph.add_set_local_variable_node('CounterIndex');wire(add,'then',idx,'execute');wire(add,'ReturnValue',idx,'CounterIndex')
    previous=idx
    for name in ['CounterHits','CounterTimes']:
        add=call(graph,'/Script/Engine.KismetArrayLibrary.Array_Add');wire(previous,'then',add,'execute');wire(graph.add_get_member_variable_node(name),name,add,'TargetArray');value(add,'NewItem',0);previous=add
    elapsed=call(graph,'/Script/Engine.KismetMathLibrary.Subtract_DoubleDouble');wire(clock(graph),'ReturnValue',elapsed,'A');wire(array_get(graph,'CounterTimes',index),'Item',elapsed,'B')
    expired=call(graph,'/Script/Engine.KismetMathLibrary.GreaterEqual_DoubleDouble');wire(elapsed,'ReturnValue',expired,'A');value(expired,'B',5)
    age=branch(graph,previous,'then',expired);wire(check,'else',age,'execute')
    reset=array_set(graph,age,'CounterHits',index,0)
    add=call(graph,'/Script/Engine.KismetMathLibrary.Add_IntInt');wire(array_get(graph,'CounterHits',index),'Item',add,'A');value(add,'B',1)
    count=array_set(graph,reset,'CounterHits',index,(add,'ReturnValue'));wire(age,'else',count,'execute')
    previous=array_set(graph,count,'CounterTimes',index,(clock(graph),'ReturnValue'))
    enough=call(graph,'/Script/Engine.KismetMathLibrary.GreaterEqual_IntInt');wire(array_get(graph,'CounterHits',index),'Item',enough,'A');value(enough,'B',3);check=branch(graph,previous,'then',enough)
    previous=array_set(graph,proc_interval(graph,check,6 if row['id']=='N093' else 5),'CounterHits',index,0)
    if row['id']=='N130':
        previous=store(graph,previous,'PendingDamageTarget',(hit,'Target'));guard.timer(bp,graph,previous,'ResolveTargetDamage',.001)
    else:secondary_damage(graph,previous,row,item_owner,(hit,'Target'),(power_amount(graph,item_owner,1.2),'ReturnValue'),'Physical')
    events,previous=finish_hit(bp,graph)
    for name in ['CounterTargets','CounterHits','CounterTimes']:
        clear=call(events,'/Script/Engine.KismetArrayLibrary.Array_Clear');wire(previous,'then',clear,'execute');wire(events.add_get_member_variable_node(name),name,clear,'TargetArray');previous=clear
    tidy(events)


def make_n117(bp,row):
    graph,check,result,item_owner=hit_function(bp,True)
    for name,kind,default in [('KillStacks',B.get_basic_type_by_name('int'),'0'),('StackShieldGiven',B.get_basic_type_by_name('bool'),'false'),('KillBoost',B.get_struct_type(unreal.load_object(None,'/Script/Action_RogueLike.ARStatModifierHandle')),None)]:base.require(graph.add_member_variable(name,kind,default) if default is not None else graph.add_member_variable(name,kind),'Kill stack '+name)
    stats=call(graph,'/Script/Action_RogueLike.ARBaseCharacter.GetStatsComponent');wire(item_owner,'ReturnValue',stats,'self')
    remaining=call(graph,'/Script/Action_RogueLike.ARStatsComponent.GetModifierRemainingTime');wire(stats,'ReturnValue',remaining,'self');wire(graph.add_get_member_variable_node('KillBoost'),'KillBoost',remaining,'Handle')
    active=call(graph,'/Script/Engine.KismetMathLibrary.Greater_DoubleDouble');wire(remaining,'RemainingSeconds',active,'A');value(active,'B',0);check=branch(graph,check,'then',active)
    reset=store(graph,check,'KillStacks',0,output='else');reset=store(graph,reset,'StackShieldGiven','false')
    add=call(graph,'/Script/Engine.KismetMathLibrary.Add_IntInt');wire(graph.add_get_member_variable_node('KillStacks'),'KillStacks',add,'A');value(add,'B',1)
    cap=call(graph,'/Script/Engine.KismetMathLibrary.Min');wire(add,'ReturnValue',cap,'A');value(cap,'B',4)
    count=store(graph,reset,'KillStacks',(cap,'ReturnValue'));wire(check,'then',count,'execute')
    remove=call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.RemoveOwnItemModifier');wire(count,'then',remove,'execute');wire(graph.add_get_member_variable_node('KillBoost'),'KillBoost',remove,'Handle')
    spec=action(graph,'Utilities|Struct|MakeARStatModifierSpec');value(spec,'StatType','AttackSpeed');value(spec,'Operation','AdditivePercent');value(spec,'Duration',6);wire(effect.source(graph,row),'ARSourceInfo',spec,'Source')
    amount=call(graph,'/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble');wire(graph.add_get_member_variable_node('KillStacks'),'KillStacks',amount,'A');value(amount,'B',5);wire(amount,'ReturnValue',spec,'Value')
    apply=call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.ApplyItemStatModifier');wire(remove,'then',apply,'execute');wire(spec,'ARStatModifierSpec',apply,'Spec');previous=store(graph,apply,'KillBoost',(apply,'ReturnValue'))
    full=call(graph,'/Script/Engine.KismetMathLibrary.EqualEqual_IntInt');wire(graph.add_get_member_variable_node('KillStacks'),'KillStacks',full,'A');value(full,'B',4);check=branch(graph,previous,'then',full)
    fresh=call(graph,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(graph.add_get_member_variable_node('StackShieldGiven'),'StackShieldGiven',fresh,'A');check=branch(graph,check,'then',fresh)
    previous=store(graph,check,'StackShieldGiven','true');own_shield(graph,previous,row,item_owner,(fraction_amount(graph,item_owner,.15),'ReturnValue'),6)
    events,unbind=finish_hit(bp,graph);shield_cleanup(bp,events,unbind)


def make_accumulated(bp,row):
    graph=G.create_and_edit_function_graph(bp,'FlushCharge');entry=graph.list_all_nodes()[0];item_owner=owner(graph)
    base.require(graph.add_member_variable('Accumulated',B.get_basic_type_by_name('real'),'0'),'Accumulated resource')
    base.require(graph.add_member_variable('ChargeReady',B.get_basic_type_by_name('bool'),'false'),'Held single charge')
    base.require(graph.add_member_variable('ChargeCost',B.get_basic_type_by_name('real'),'40' if row['id']=='N116' else '0'),'Held threshold')
    check=branch(graph,entry,'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    health=call(graph,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource');wire(item_owner,'ReturnValue',health,'Target');value(health,'ResourceType','Health')
    alive=call(graph,'/Script/Engine.KismetMathLibrary.Greater_DoubleDouble');wire(health,'Current',alive,'A');value(alive,'B',0);check=branch(graph,check,'then',alive)
    threshold=fraction_amount(graph,item_owner,.2) if row['id']=='N118' else None
    held=branch(graph,check,'then',graph.add_get_member_variable_node('ChargeReady'),'ChargeReady')
    enough=call(graph,'/Script/Engine.KismetMathLibrary.GreaterEqual_DoubleDouble');wire(graph.add_get_member_variable_node('Accumulated'),'Accumulated',enough,'A')
    if threshold:wire(threshold,'ReturnValue',enough,'B')
    else:value(enough,'B',40)
    enough=branch(graph,held,'else',enough)
    cost=store(graph,enough,'ChargeCost',(threshold,'ReturnValue') if threshold else 40);cost=store(graph,cost,'ChargeReady','true')
    can=ready(graph,cost);wire(held,'then',can,'execute')
    cap=call(graph,'/Script/Engine.KismetMathLibrary.FMin');wire(graph.add_get_member_variable_node('Accumulated'),'Accumulated',cap,'A');wire(graph.add_get_member_variable_node('ChargeCost'),'ChargeCost',cap,'B')
    capped=store(graph,can,'Accumulated',(cap,'ReturnValue'),output='else')
    effect_gate=can
    if row['id']=='N118':
        loc=location(graph,item_owner);effect_gate,_=guard.nearest(graph,can,item_owner,(loc,'ReturnValue'),220);wire(effect_gate,'else',capped,'execute')
    minus=call(graph,'/Script/Engine.KismetMathLibrary.Subtract_DoubleDouble');wire(graph.add_get_member_variable_node('Accumulated'),'Accumulated',minus,'A');wire(graph.add_get_member_variable_node('ChargeCost'),'ChargeCost',minus,'B')
    rest=call(graph,'/Script/Engine.KismetMathLibrary.FClamp');wire(minus,'ReturnValue',rest,'Value');value(rest,'Min',0)
    if threshold:wire(threshold,'ReturnValue',rest,'Max')
    else:value(rest,'Max',40)
    previous=store(graph,proc_interval(graph,effect_gate,5 if row['id']=='N116' else 10),'Accumulated',(rest,'ReturnValue'));previous=store(graph,previous,'ChargeReady','false')
    if row['id']=='N116':
        previous=restore(graph,previous,row,item_owner,'Mana',20);own_shield(graph,previous,row,item_owner,(fraction_amount(graph,item_owner,.1),'ReturnValue'),5)
    else:guard.burst(graph,previous,row,item_owner,(loc,'ReturnValue'),220,1.8,'Magic')
    guard.complete_function(bp,graph,'Automatic stored charge')
    kind='Stamina' if row['id']=='N116' else 'Health'
    graph,entry=resource.resource_handler(bp,kind,'HandleAccumulation')
    check=branch(graph,entry,'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    reason=call(graph,'/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte');wire(entry,'Reason',reason,'A');value(reason,'B',(unreal.ARResourceChangeReason.CONSUME if kind=='Stamina' else unreal.ARResourceChangeReason.RESTORE).value);check=branch(graph,check,'then',reason)
    positive=call(graph,'/Script/Engine.KismetMathLibrary.Less_DoubleDouble' if kind=='Stamina' else '/Script/Engine.KismetMathLibrary.Greater_DoubleDouble');wire(entry,'Delta',positive,'A');value(positive,'B',0);check=branch(graph,check,'then',positive)
    delta=call(graph,'/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble');wire(entry,'Delta',delta,'A');value(delta,'B',-1 if kind=='Stamina' else 1)
    total=call(graph,'/Script/Engine.KismetMathLibrary.Add_DoubleDouble');wire(graph.add_get_member_variable_node('Accumulated'),'Accumulated',total,'A');wire(delta,'ReturnValue',total,'B')
    previous=store(graph,check,'Accumulated',(total,'ReturnValue'));flush=call(graph,B.generated_class(bp).get_path_name()+'.FlushCharge');wire(previous,'then',flush,'execute');guard.complete_function(bp,graph,'Only actual consumption or healing')
    guard.periodic(bp,'FlushCharge',.1)
    if row['id']=='N116':
        events=event_graph(bp);removed=B.add_event_override(bp,'ReceiveItemUnregistered',unreal.IntPoint(0,600));shield_cleanup(bp,events,removed)
    resource.resource_subscription(bp,kind,'HandleAccumulation')


def make_n122(bp,row):
    graph,check,result,item_owner=hit_function(bp,False);hit=context(graph,result)
    secondary_damage(graph,proc_interval(graph,check,3),row,item_owner,(hit,'Target'),(power_amount(graph,item_owner,1.8),'ReturnValue'),'Physical',ignore_defense=True);finish_hit(bp,graph)


def main9():
    base.preflight();effect.BUILDERS.update(N093=make_target_counter,N130=make_target_counter,N116=make_accumulated,N118=make_accumulated,N117=make_n117,N122=make_n122,N124=lambda bp,row:resource.make_n031(bp,row,'Stamina',20,12,30))
    for row in [r for key in BATCH9_IDS for r in base.ROWS if r['id']==key]:
        row.update(base.relic_paths(row));texture=base.icon(row);bp=effect.runtime(row,with_sets=False);item=effect.definition(row,texture,bp);base.pickup(row,item,base.sprite(row,texture));unreal.log('RELIC_BATCH9 verified '+row['id'])
    errors=unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog();base.require(errors is not None and not errors,'Catalogue '+str(errors));mode='check' if base.CHECK_ONLY else 'create'
    if not base.CHECK_ONLY:
        base.MANIFEST['version']='0.2.0-relics-batch-9';(base.PROJECT/'Scripts/Relics/relic_manifest.json').write_text(json.dumps(base.MANIFEST,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base.PROJECT/('Saved/Relics/batch9_'+mode+'.json')).write_text(json.dumps({'ids':BATCH9_IDS,'mode':mode,'item_catalog_valid':True,'gameplay_tested':False,'vfx_implemented':False,'sets_implemented':[]}),encoding='utf-8')


BATCH10_IDS=['N022','N072']


def make_n022(bp,row):
    graph=G.create_and_edit_function_graph(bp,'EnableLens');item_owner=owner(graph)
    base.require(graph.add_member_variable('LensHandle',B.get_struct_type(unreal.load_object(None,'/Script/Action_RogueLike.ARStatModifierHandle'))),'Lens modifier handle')
    check=branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    health=call(graph,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource');wire(item_owner,'ReturnValue',health,'Target');value(health,'ResourceType','Health')
    alive=call(graph,'/Script/Engine.KismetMathLibrary.Greater_DoubleDouble');wire(health,'Current',alive,'A');value(alive,'B',0);check=branch(graph,check,'then',alive)
    apply=resource.item_modifier(graph,check,row,'DirectDamageAmplification','Flat',15)
    success=branch(graph,apply,'then',apply,'bSuccess');store(graph,success,'LensHandle',(apply,'ReturnValue'));guard.complete_function(bp,graph,'Lens after three damage-free seconds')
    graph,check,result,_,_=reaction_function(bp,health_only=False)
    positive=call(graph,'/Script/Engine.KismetMathLibrary.Greater_IntInt');wire(result,'FinalDamage',positive,'A');value(positive,'B',0);check=branch(graph,check,'then',positive)
    remove=call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.RemoveOwnItemModifier');wire(check,'then',remove,'execute');wire(graph.add_get_member_variable_node('LensHandle'),'LensHandle',remove,'Handle')
    guard.timer(bp,graph,remove,'EnableLens',3);guard.complete_function(bp,graph,'Direct damage removes boost and replaces the pending timer')
    graph=event_graph(bp);acquired=B.add_event_override(bp,'ReceiveItemRegistered',unreal.IntPoint(0,0));guard.timer(bp,graph,acquired,'EnableLens',3)
    combat_subscription(bp,'HandleDamageReceived','OnDamageReceived')


def make_n072(bp,row):
    graph=G.create_and_edit_function_graph(bp,'RecoverLowMana');item_owner=owner(graph)
    check=branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    health=call(graph,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource');wire(item_owner,'ReturnValue',health,'Target');value(health,'ResourceType','Health')
    alive=call(graph,'/Script/Engine.KismetMathLibrary.Greater_DoubleDouble');wire(health,'Current',alive,'A');value(alive,'B',0);check=branch(graph,check,'then',alive)
    check=ratio_gate(graph,check,item_owner,'Mana',.5)
    loc=location(graph,item_owner);check,_=guard.nearest(graph,check,item_owner,(loc,'ReturnValue'),600,visible=False)
    restore(graph,check,row,item_owner,'Mana',3);guard.complete_function(bp,graph,'Low mana and nearby living enemy');guard.periodic(bp,'RecoverLowMana',2)


def main10():
    base.preflight();effect.BUILDERS.update(N022=make_n022,N072=make_n072)
    for row in [r for key in BATCH10_IDS for r in base.ROWS if r['id']==key]:
        row.update(base.relic_paths(row));texture=base.icon(row);bp=effect.runtime(row,with_sets=False);item=effect.definition(row,texture,bp);base.pickup(row,item,base.sprite(row,texture));unreal.log('RELIC_BATCH10 verified '+row['id'])
    errors=unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog();base.require(errors is not None and not errors,'Catalogue '+str(errors));mode='check' if base.CHECK_ONLY else 'create'
    if not base.CHECK_ONLY:
        base.MANIFEST['version']='0.2.0-relics-batch-10';(base.PROJECT/'Scripts/Relics/relic_manifest.json').write_text(json.dumps(base.MANIFEST,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base.PROJECT/('Saved/Relics/batch10_'+mode+'.json')).write_text(json.dumps({'ids':BATCH10_IDS,'mode':mode,'item_catalog_valid':True,'gameplay_tested':False,'vfx_implemented':False,'sets_implemented':[]}),encoding='utf-8')


BATCH11_IDS=['N123','N125','N126','N128','N129','N132']


def make_reactive_defence(bp,row):
    evaded=row['id']=='N126'
    graph,check,result,item_owner,hit=reaction_function(bp,evaded)
    if evaded:
        stats=call(graph,'/Script/Action_RogueLike.ARBaseCharacter.GetStatsComponent');wire(item_owner,'ReturnValue',stats,'self')
        guaranteed=call(graph,'/Script/Action_RogueLike.ARStatsComponent.HasGuaranteedEvasion');wire(stats,'ReturnValue',guaranteed,'self')
        ordinary=call(graph,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(guaranteed,'ReturnValue',ordinary,'A');check=branch(graph,check,'then',ordinary)
        loc=location(graph,item_owner);check,target=guard.nearest(graph,check,item_owner,(loc,'ReturnValue'),600);target_ref=(target,'NearestTarget')
    else:
        eligible=call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget');wire(item_owner,'ReturnValue',eligible,'Attacker');wire(hit,'Attacker',eligible,'Target');check=branch(graph,check,'then',eligible)
        loc=location(graph,item_owner);target_loc=location(graph,hit,'Attacker');check=effect.visible_gate(graph,check,(loc,'ReturnValue'),target_loc);target_ref=(hit,'Attacker')
    previous=proc_interval(graph,check,6 if evaded else 10)
    if evaded:previous=restore(graph,previous,row,item_owner,'Health',(fraction_amount(graph,item_owner,.1),'ReturnValue'))
    else:previous,_=own_shield(graph,previous,row,item_owner,(fraction_amount(graph,item_owner,.25),'ReturnValue'),8)
    secondary_damage(graph,previous,row,item_owner,target_ref,(power_amount(graph,item_owner,1.7 if evaded else 1.5),'ReturnValue'),'Magic');guard.complete_function(bp,graph,'Return and counter require a valid visible target')
    events,unbind=combat_subscription(bp,'HandleDamageEvaded' if evaded else 'HandleDamageReceived','OnDamageEvaded' if evaded else 'OnDamageReceived')
    if evaded:
        acquired=events.find_event_node('ReceiveItemRegistered');old=pin(acquired,'then',True).list_connected_pins();pin(acquired,'then',True).break_pin_links()
        apply=resource.item_modifier(events,acquired,row,'Evasion','Flat',10)
        for p in old:base.require(pin(apply,'then',True).try_create_connection(p),'Preserve evade subscription')
        tidy(events)
    else:shield_cleanup(bp,events,unbind)


def make_replacing_shield(bp,row):
    # These two relics have the same 35% / 12-second shield, each owns one handle.
    graph=G.create_and_edit_function_graph(bp,'GrantShield');item_owner=owner(graph)
    apply=call(graph,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.ApplyShield')
    base.require(graph.add_member_variable('LatestShield',pin(apply,'ReturnValue').get_pin_type()),'Latest owned shield')
    check=branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    health=call(graph,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource');wire(item_owner,'ReturnValue',health,'Target');value(health,'ResourceType','Health')
    alive=call(graph,'/Script/Engine.KismetMathLibrary.Greater_DoubleDouble');wire(health,'Current',alive,'A');value(alive,'B',0);check=branch(graph,check,'then',alive)
    remove=call(graph,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.RemoveShield');wire(check,'then',remove,'execute');wire(item_owner,'ReturnValue',remove,'Target');wire(graph.add_get_member_variable_node('LatestShield'),'LatestShield',remove,'Handle')
    spec=action(graph,'Utilities|Struct|MakeARShieldSpec');wire(fraction_amount(graph,item_owner,.35),'ReturnValue',spec,'Amount');value(spec,'Duration',12);wire(effect.source(graph,row),'ARSourceInfo',spec,'Source')
    wire(remove,'then',apply,'execute');wire(item_owner,'ReturnValue',apply,'Target');wire(spec,'ARShieldSpec',apply,'Spec')
    check=branch(graph,apply,'then',apply,'bSuccess');store(graph,check,'LatestShield',(apply,'ReturnValue'));guard.complete_function(bp,graph,'Replace only this relic shield')


def remove_latest_shield(graph,previous):
    remove=call(graph,'/Script/Action_RogueLike.ARResourceBlueprintLibrary.RemoveShield');wire(previous,'then',remove,'execute');wire(owner(graph),'ReturnValue',remove,'Target');wire(graph.add_get_member_variable_node('LatestShield'),'LatestShield',remove,'Handle');tidy(graph)


def make_n125(bp,row):
    make_replacing_shield(bp,row)
    graph=G.create_and_edit_function_graph(bp,'TryNoHitShield');entry=graph.list_all_nodes()[0]
    base.require(graph.add_member_variable('LastDirectHit',B.get_basic_type_by_name('real'),'0'),'No-hit timestamp')
    base.require(graph.add_member_variable('ShieldArmed',B.get_basic_type_by_name('bool'),'true'),'Once per direct-hit cycle')
    check=branch(graph,entry,'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'));check=branch(graph,check,'then',graph.add_get_member_variable_node('ShieldArmed'),'ShieldArmed')
    elapsed=call(graph,'/Script/Engine.KismetMathLibrary.Subtract_DoubleDouble');wire(clock(graph),'ReturnValue',elapsed,'A');wire(graph.add_get_member_variable_node('LastDirectHit'),'LastDirectHit',elapsed,'B')
    enough=call(graph,'/Script/Engine.KismetMathLibrary.GreaterEqual_DoubleDouble');wire(elapsed,'ReturnValue',enough,'A');value(enough,'B',8);check=branch(graph,check,'then',enough)
    previous=store(graph,proc_interval(graph,check,16),'ShieldArmed','false');grant=call(graph,B.generated_class(bp).get_path_name()+'.GrantShield');wire(previous,'then',grant,'execute');guard.complete_function(bp,graph,'Eight-second window and sixteen-second interval')
    graph,check,result,_,_=reaction_function(bp,health_only=False)
    positive=call(graph,'/Script/Engine.KismetMathLibrary.Greater_IntInt');wire(result,'FinalDamage',positive,'A');value(positive,'B',0);check=branch(graph,check,'then',positive)
    previous=store(graph,check,'LastDirectHit',(clock(graph),'ReturnValue'));store(graph,previous,'ShieldArmed','true');guard.complete_function(bp,graph,'Only a new direct hit rearms the shield')
    events=event_graph(bp);acquired=B.add_event_override(bp,'ReceiveItemRegistered',unreal.IntPoint(0,0));previous=resource.item_modifier(events,acquired,row,'OverallDamageReduction','IndependentDamageReduction',20)
    previous=store(events,previous,'LastDirectHit',(clock(events),'ReturnValue'));guard.timer(bp,events,previous,'TryNoHitShield',.1,True)
    events,unbind=combat_subscription(bp,'HandleDamageReceived','OnDamageReceived');remove_latest_shield(events,unbind)


def make_n128(bp,row):
    make_replacing_shield(bp,row)
    graph,check,item_owner=resource.shield_break_function(bp);loc=location(graph,item_owner)
    guard.burst(graph,proc_interval(graph,check,12),row,item_owner,(loc,'ReturnValue'),260,2.2,'Magic');guard.complete_function(bp,graph,'Only damage breaking the total shield causes a wave')
    events=event_graph(bp);acquired=B.add_event_override(bp,'ReceiveItemRegistered',unreal.IntPoint(0,0));grant=call(events,B.generated_class(bp).get_path_name()+'.GrantShield');wire(acquired,'then',grant,'execute');guard.timer(bp,events,grant,'GrantShield',20,True)
    events,unbind=resource.shield_break_subscription(bp);remove_latest_shield(events,unbind)


def make_n132(bp,row):
    graph=G.create_and_edit_function_graph(bp,'RazorWave');item_owner=owner(graph)
    base.require(graph.add_member_variable('RazorLocation',B.get_struct_type(unreal.load_object(None,'/Script/CoreUObject.Vector'))),'Kill position')
    guard.burst(graph,branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered')),row,item_owner,(graph.add_get_member_variable_node('RazorLocation'),'RazorLocation'),260,2.5,'Physical');guard.complete_function(bp,graph,'Kill wave excludes secondary triggers')
    graph,check,result,item_owner=hit_function(bp,True);hit=context(graph,result)
    loc=location(graph,hit,'Target');previous=store(graph,proc_interval(graph,check,4),'RazorLocation',(loc,'ReturnValue'))
    near,_=guard.nearest(graph,previous,item_owner,(graph.add_get_member_variable_node('RazorLocation'),'RazorLocation'),260,visible=False)
    recovered=restore(graph,near,row,item_owner,'Stamina',25,output='else')
    wave=call(graph,B.generated_class(bp).get_path_name()+'.RazorWave');wire(recovered,'then',wave,'execute');wire(near,'then',wave,'execute');finish_hit(bp,graph)


def main11():
    base.preflight();effect.BUILDERS.update(N123=make_reactive_defence,N125=make_n125,N126=make_reactive_defence,N128=make_n128,N129=make_counter_burst,N132=make_n132)
    for row in [r for key in BATCH11_IDS for r in base.ROWS if r['id']==key]:
        row.update(base.relic_paths(row));texture=base.icon(row);bp=effect.runtime(row,with_sets=False);item=effect.definition(row,texture,bp);base.pickup(row,item,base.sprite(row,texture));unreal.log('RELIC_BATCH11 verified '+row['id'])
    errors=unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog();base.require(errors is not None and not errors,'Catalogue '+str(errors));mode='check' if base.CHECK_ONLY else 'create'
    if not base.CHECK_ONLY:
        base.MANIFEST['version']='0.2.0-relics-batch-11';(base.PROJECT/'Scripts/Relics/relic_manifest.json').write_text(json.dumps(base.MANIFEST,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base.PROJECT/('Saved/Relics/batch11_'+mode+'.json')).write_text(json.dumps({'ids':BATCH11_IDS,'mode':mode,'item_catalog_valid':True,'gameplay_tested':False,'vfx_implemented':False,'sets_implemented':[]}),encoding='utf-8')


BATCH12_IDS=['N057','N098','N083','N106','N119','N127']
BATCH12_ACTIVE={'N083':('Relic.N083.Oil',22,8,0),'N106':('Relic.N106.Trap',26,0,18),'N119':('Relic.N119.Storm',34,28,0),'N127':('Relic.N127.Fountain',32,26,0)}


def make_evade_slow(bp,row):
    graph,check,_,item_owner,hit=reaction_function(bp,True)
    stats=call(graph,'/Script/Action_RogueLike.ARBaseCharacter.GetStatsComponent');wire(item_owner,'ReturnValue',stats,'self')
    guaranteed=call(graph,'/Script/Action_RogueLike.ARStatsComponent.HasGuaranteedEvasion');wire(stats,'ReturnValue',guaranteed,'self')
    ordinary=call(graph,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(guaranteed,'ReturnValue',ordinary,'A');check=branch(graph,check,'then',ordinary)
    loc=location(graph,item_owner)
    if row['id']=='N057':
        eligible=call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget');wire(item_owner,'ReturnValue',eligible,'Attacker');wire(hit,'Attacker',eligible,'Target');check=branch(graph,check,'then',eligible)
        check=effect.visible_gate(graph,check,(loc,'ReturnValue'),location(graph,hit,'Attacker'));effect.slow(graph,proc_interval(graph,check,5),(hit,'Attacker'),row,10,2)
    else:
        check,_=guard.nearest(graph,check,item_owner,(loc,'ReturnValue'),180)
        loop=effect.enemies_loop(graph,proc_interval(graph,check,6));check,target_loc,_=effect.target_gate(graph,loop,item_owner,(loc,'ReturnValue'),180);check=effect.visible_gate(graph,check,(loc,'ReturnValue'),target_loc)
        effect.slow(graph,check,(loop,'ArrayElement'),row,15,2)
    guard.complete_function(bp,graph,'Probabilistic evasion only, source refresh and additive slowing')
    _,unbind=combat_subscription(bp,'HandleDamageEvaded','OnDamageEvaded');effect.slow_cleanup(bp,unbind,[row['id']])


def action_timer(bp,graph,previous,handler,seconds=1):
    item_owner=owner(graph);actions=call(graph,'/Script/Action_RogueLike.ARBaseCharacter.GetActionComponent');wire(item_owner,'ReturnValue',actions,'self')
    node=call(graph,'/Script/Action_RogueLike.ARActionComponent.SetGroupedActionTimerByEvent');wire(previous,'then',node,'execute');wire(actions,'ReturnValue',node,'self');wire(graph.add_get_member_variable_node('StormAction'),'StormAction',node,'ActionHandle')
    for key,val in [('Time',seconds),('InitialStartDelay',0),('bLooping','false'),('TimeGroup','World')]:value(node,key,val)
    names=[n for n in graph.list_available_nodes([pin(node,'Event')]) if n.startswith('EventDispatchers|')];base.require(len(names)==1,'Action timer delegate')
    delegate=action(graph,names[0],[pin(node,'Event')]);wire(delegate,'OutputDelegate',node,'Event');B.set_create_delegate_function(delegate,handler)
    return node


def end_storm(graph,previous,output='then'):
    end=call(graph,'/Script/Action_RogueLike.ARActionComponent.EndAction');wire(previous,output,end,'execute');wire(call_storm_actions(graph),'ReturnValue',end,'self');wire(graph.add_get_member_variable_node('StormAction'),'StormAction',end,'Handle');return end


def call_storm_actions(graph):
    actions=call(graph,'/Script/Action_RogueLike.ARBaseCharacter.GetActionComponent');wire(owner(graph),'ReturnValue',actions,'self');return actions


def make_n119(bp,row):
    graph=G.create_and_edit_function_graph(bp,'StormPulse');entry=graph.list_all_nodes()[0];item_owner=owner(graph)
    base.require(graph.add_member_variable('StormAction',B.get_struct_type(unreal.load_object(None,'/Script/Action_RogueLike.ARActionHandle'))),'Storm action handle')
    base.require(graph.add_member_variable('PulseCount',B.get_basic_type_by_name('int'),'0'),'Five pulses')
    check=branch(graph,entry,'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    active=call(graph,'/Script/Action_RogueLike.ARActionComponent.IsActionActive');wire(call_storm_actions(graph),'ReturnValue',active,'self');wire(graph.add_get_member_variable_node('StormAction'),'StormAction',active,'Handle');check=branch(graph,check,'then',active)
    count=call(graph,'/Script/Engine.KismetMathLibrary.Add_IntInt');wire(graph.add_get_member_variable_node('PulseCount'),'PulseCount',count,'A');value(count,'B',1);previous=store(graph,check,'PulseCount',(count,'ReturnValue'))
    first=call(graph,'/Script/Engine.KismetMathLibrary.EqualEqual_IntInt');wire(graph.add_get_member_variable_node('PulseCount'),'PulseCount',first,'A');value(first,'B',1);duration=call(graph,'/Script/Engine.KismetMathLibrary.SelectFloat');value(duration,'A',.8);value(duration,'B',0);wire(first,'ReturnValue',duration,'bPickA')
    loc=location(graph,item_owner);loop=guard.burst(graph,previous,row,item_owner,(loc,'ReturnValue'),250,.9,'Magic',stun_seconds=(duration,'ReturnValue'))
    more=call(graph,'/Script/Engine.KismetMathLibrary.Less_IntInt');wire(graph.add_get_member_variable_node('PulseCount'),'PulseCount',more,'A');value(more,'B',5);check=branch(graph,loop,'Completed',more)
    scheduled=action_timer(bp,graph,check,'StormPulse');ok=branch(graph,scheduled,'then',scheduled,'bSuccess');end_storm(graph,ok,output='else');end_storm(graph,check,output='else');guard.complete_function(bp,graph,'Five following waves; only first stuns; last ends action')
    graph=event_graph(bp);execute=B.add_event_override(bp,'ExecuteItemSkill',unreal.IntPoint(0,0));previous=store(graph,execute,'StormAction',(execute,'ActionHandle'));previous=store(graph,previous,'PulseCount',0)
    scheduled=action_timer(bp,graph,previous,'StormPulse');ok=branch(graph,scheduled,'then',scheduled,'bSuccess');end_storm(graph,ok,output='else');tidy(graph)


BATCH12_READY_IDS=['N057','N098','N119']


def main12():
    base.preflight();effect.BUILDERS.update(N057=make_evade_slow,N098=make_evade_slow,N119=make_n119)
    for row in [r for key in BATCH12_READY_IDS for r in base.ROWS if r['id']==key]:
        row.update(base.relic_paths(row));texture=base.icon(row);bp=effect.runtime(row,with_sets=False);item=effect.definition(row,texture,bp,BATCH12_ACTIVE.get(row['id']));base.pickup(row,item,base.sprite(row,texture));unreal.log('RELIC_BATCH12 verified '+row['id'])
    errors=unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog();base.require(errors is not None and not errors,'Catalogue '+str(errors));mode='check' if base.CHECK_ONLY else 'create'
    if not base.CHECK_ONLY:
        base.MANIFEST['version']='0.2.0-relics-batch-12';(base.PROJECT/'Scripts/Relics/relic_manifest.json').write_text(json.dumps(base.MANIFEST,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base.PROJECT/('Saved/Relics/batch12_'+mode+'.json')).write_text(json.dumps({'ids':BATCH12_READY_IDS,'pending_ids':[k for k in BATCH12_IDS if k not in BATCH12_READY_IDS],'mode':mode,'item_catalog_valid':True,'gameplay_tested':False,'vfx_implemented':False,'sets_implemented':[]}),encoding='utf-8')


BATCH13_IDS=['N083','N106','N127']


def aim_precondition(bp):
    base.require(B.add_function_override(bp,'CanExecuteItemSkill') is not None,'Aim precondition override')
    graph=G.get_graph_editor_by_name(bp,'CanExecuteItemSkill');nodes=graph.list_all_nodes()
    kind=lambda n:unreal.Object.get_class(n).get_name()
    entry=next(n for n in nodes if kind(n)=='K2Node_FunctionEntry');result=next(n for n in nodes if kind(n)=='K2Node_FunctionResult')
    graph.remove_nodes([n for n in nodes if kind(n)=='K2Node_CallParentFunction'])
    query=call(graph,'/Script/Action_RogueLike.ARPlayerCharacter.HasAimWorldLocation');wire(owner(graph),'ReturnValue',query,'self')
    wire(query,'ReturnValue',result,'ReturnValue');wire(entry,'then',result,'execute');tidy(graph);base.require(B.compile_blueprint(bp),'Read-only aim precondition')


def place_ground(graph,previous,row,item_owner):
    origin=location(graph,item_owner)
    aim=call(graph,'/Script/Action_RogueLike.ARPlayerCharacter.GetAimWorldLocation');wire(item_owner,'ReturnValue',aim,'self')
    origin_parts=call(graph,'/Script/Engine.KismetMathLibrary.BreakVector');wire(origin,'ReturnValue',origin_parts,'InVec')
    aim_parts=call(graph,'/Script/Engine.KismetMathLibrary.BreakVector');wire(aim,'ReturnValue',aim_parts,'InVec')
    plane=call(graph,'/Script/Engine.KismetMathLibrary.MakeVector');wire(aim_parts,'X',plane,'X');wire(aim_parts,'Y',plane,'Y');wire(origin_parts,'Z',plane,'Z')
    delta=call(graph,'/Script/Engine.KismetMathLibrary.Subtract_VectorVector');wire(plane,'ReturnValue',delta,'A');wire(origin,'ReturnValue',delta,'B')
    bounded=call(graph,'/Script/Engine.KismetMathLibrary.Vector_ClampSize2D');wire(delta,'ReturnValue',bounded,'A');value(bounded,'Min',0);value(bounded,'Max',600 if row['id']=='N127' else 450)
    endpoint=call(graph,'/Script/Engine.KismetMathLibrary.Add_VectorVector');wire(origin,'ReturnValue',endpoint,'A');wire(bounded,'ReturnValue',endpoint,'B')
    trace=call(graph,'/Script/Engine.KismetSystemLibrary.LineTraceSingleForObjects');wire(previous,'then',trace,'execute');wire(origin,'ReturnValue',trace,'Start');wire(endpoint,'ReturnValue',trace,'End');value(trace,'DrawDebugType','None');value(trace,'bTraceComplex','false')
    base.require(graph.add_member_variable('ObstacleTypes',pin(trace,'ObjectTypes').get_pin_type(),'(ObjectTypeQuery1,ObjectTypeQuery2,ObjectTypeQuery13)'),'Placement obstacle types');wire(graph.add_get_member_variable_node('ObstacleTypes'),'ObstacleTypes',trace,'ObjectTypes')
    hit=call(graph,'/Script/Engine.GameplayStatics.BreakHitResult');wire(trace,'OutHit',hit,'Hit')
    center=call(graph,'/Script/Engine.KismetMathLibrary.SelectVector');wire(hit,'ImpactPoint',center,'A');wire(endpoint,'ReturnValue',center,'B');wire(trace,'ReturnValue',center,'bPickA')
    # Keep the visual/range center at impact; offset only LOS to avoid tracing inside the wall.
    backward=call(graph,'/Script/Engine.KismetMathLibrary.Subtract_VectorVector');wire(origin,'ReturnValue',backward,'A');wire(center,'ReturnValue',backward,'B')
    epsilon=call(graph,'/Script/Engine.KismetMathLibrary.Vector_ClampSize2D');wire(backward,'ReturnValue',epsilon,'A');value(epsilon,'Min',0);value(epsilon,'Max',.5)
    outside=call(graph,'/Script/Engine.KismetMathLibrary.Add_VectorVector');wire(hit,'ImpactPoint',outside,'A');wire(epsilon,'ReturnValue',outside,'B')
    los_origin=call(graph,'/Script/Engine.KismetMathLibrary.SelectVector');wire(outside,'ReturnValue',los_origin,'A');wire(endpoint,'ReturnValue',los_origin,'B');wire(trace,'ReturnValue',los_origin,'bPickA')
    previous=store(graph,trace,'AreaCenter',(center,'ReturnValue'));return store(graph,previous,'AreaTraceOrigin',(los_origin,'ReturnValue'))


def make_ground_active(bp,row):
    graph=event_graph(bp)
    for name in ['AreaCenter','AreaTraceOrigin']:base.require(graph.add_member_variable(name,B.get_struct_type(unreal.load_object(None,'/Script/CoreUObject.Vector'))),'Fixed area '+name)
    if row['id']!='N106':
        graph=G.create_and_edit_function_graph(bp,'GroundPulse');item_owner=owner(graph);entry=graph.list_all_nodes()[0]
        base.require(graph.add_member_variable('PulseCount',B.get_basic_type_by_name('int'),'0'),'Finite ground pulses')
        check=branch(graph,entry,'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
        add=call(graph,'/Script/Engine.KismetMathLibrary.Add_IntInt');wire(graph.add_get_member_variable_node('PulseCount'),'PulseCount',add,'A');value(add,'B',1);previous=store(graph,check,'PulseCount',(add,'ReturnValue'))
        root=0
        if row['id']=='N127':
            first=call(graph,'/Script/Engine.KismetMathLibrary.EqualEqual_IntInt');wire(graph.add_get_member_variable_node('PulseCount'),'PulseCount',first,'A');value(first,'B',1)
            duration=call(graph,'/Script/Engine.KismetMathLibrary.SelectFloat');value(duration,'A',1.5);value(duration,'B',0);wire(first,'ReturnValue',duration,'bPickA');root=(duration,'ReturnValue')
        loop=guard.burst(graph,previous,row,item_owner,(graph.add_get_member_variable_node('AreaCenter'),'AreaCenter'),300 if row['id']=='N127' else 150,1.3 if row['id']=='N127' else .3,'Magic' if row['id']=='N127' else 'Fire',root_seconds=root,delivery='Direct' if row['id']=='N127' else 'DamageOverTime',trace_center=(graph.add_get_member_variable_node('AreaTraceOrigin'),'AreaTraceOrigin'))
        more=call(graph,'/Script/Engine.KismetMathLibrary.Less_IntInt');wire(graph.add_get_member_variable_node('PulseCount'),'PulseCount',more,'A');value(more,'B',4 if row['id']=='N127' else 3);check=branch(graph,loop,'Completed',more);guard.timer(bp,graph,check,'GroundPulse',1);guard.complete_function(bp,graph,'Fixed area, finite item-owned ticks and first-only root')
    else:
        graph=G.create_and_edit_function_graph(bp,'DetonateTrap');item_owner=owner(graph)
        check=branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
        guard.burst(graph,check,row,item_owner,(graph.add_get_member_variable_node('AreaCenter'),'AreaCenter'),200,.7,'Physical',root_seconds=2,trace_center=(graph.add_get_member_variable_node('AreaTraceOrigin'),'AreaTraceOrigin'));guard.complete_function(bp,graph,'Immediate trap damage and root')
    aim_precondition(bp)
    graph=event_graph(bp);execute=B.add_event_override(bp,'ExecuteItemSkill',unreal.IntPoint(0,0));item_owner=owner(graph);previous=place_ground(graph,execute,row,item_owner)
    if row['id']=='N106':
        detonate=call(graph,B.generated_class(bp).get_path_name()+'.DetonateTrap');wire(previous,'then',detonate,'execute')
        from create_relic_reaction_batch import end_action
        end_action(graph,execute,item_owner,detonate)
    else:
        previous=store(graph,previous,'PulseCount',0);scheduled=guard.timer(bp,graph,previous,'GroundPulse',1)
        from create_relic_reaction_batch import end_action
        end_action(graph,execute,item_owner,scheduled)
    tidy(graph)


def main13():
    base.preflight();effect.BUILDERS.update({k:make_ground_active for k in BATCH13_IDS})
    for row in [r for key in BATCH13_IDS for r in base.ROWS if r['id']==key]:
        row.update(base.relic_paths(row));texture=base.icon(row);bp=effect.runtime(row,with_sets=False);item=effect.definition(row,texture,bp,BATCH12_ACTIVE[row['id']]);base.pickup(row,item,base.sprite(row,texture));unreal.log('RELIC_BATCH13 verified '+row['id'])
    errors=unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog();base.require(errors is not None and not errors,'Catalogue '+str(errors));mode='check' if base.CHECK_ONLY else 'create'
    if not base.CHECK_ONLY:
        base.MANIFEST['version']='0.2.0-relics-batch-13';(base.PROJECT/'Scripts/Relics/relic_manifest.json').write_text(json.dumps(base.MANIFEST,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base.PROJECT/('Saved/Relics/batch13_'+mode+'.json')).write_text(json.dumps({'ids':BATCH13_IDS,'mode':mode,'item_catalog_valid':True,'gameplay_tested':False,'vfx_implemented':False,'sets_implemented':[]}),encoding='utf-8')


if __name__=='__main__':
    if '--batch13' in sys.argv:main13()
    elif '--batch12' in sys.argv:main12()
    elif '--batch11' in sys.argv:main11()
    elif '--batch10' in sys.argv:main10()
    elif '--batch9' in sys.argv:main9()
    else:main()
