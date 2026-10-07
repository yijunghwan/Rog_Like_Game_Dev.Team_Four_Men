"""Create/check batch 7: periodic attacks, shields, guarantees and DOT defence."""
import json
from pathlib import Path
import sys
import unreal

sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / 'Scripts/Relics'))
import create_effect_relic_batch as effect
import create_relic_combat_batch as combat
import create_relic_resource_batch as resource
from create_effect_relic_batch import B, G, action, branch, call, combat_subscription, enemies_loop, event_graph, owner, pin, power_amount, proc_interval, secondary_damage, source, target_gate, tidy, value, visible_gate, wire
from create_relic_expansion_batch import fraction_amount, ratio_gate, restore
from create_relic_reaction_batch import end_action, own_shield, reaction_function, shield_cleanup

base = effect.base
IDS = ['N027','N028','N037','N055','N061','N071','N082','N086','N088','N100','N104','N109','N111','N112','N115']
ROWS = [r for key in IDS for r in base.ROWS if r['id'] == key]
ACTIVE = {'N037': ('Relic.N037.Organ',32,22,0), 'N082': ('Relic.N082.Spur',20,0,10),
          'N104': ('Relic.N104.Wall',28,14,0), 'N109': ('Relic.N109.Chime',32,20,0)}


def timer(bp, graph, previous, handler, seconds, looping=False, output='then'):
    node = call(graph, '/Script/Action_RogueLike.ARLoadoutItemInstance.SetGroupedItemTimerByEvent')
    wire(previous, output, node, 'execute')
    for key, val in [('Time',seconds),('InitialStartDelay',0),('bLooping',str(looping).lower()),('TimeGroup','World')]:
        value(node,key,val)
    names = [n for n in graph.list_available_nodes([pin(node,'Event')]) if n.startswith('EventDispatchers|')]
    base.require(len(names)==1,'Item timer delegate')
    delegate = action(graph,names[0],[pin(node,'Event')])
    wire(delegate,'OutputDelegate',node,'Event')
    B.set_create_delegate_function(delegate,handler)
    return node


def complete_function(bp, graph, label):
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp),label)


def periodic(bp, handler, seconds):
    graph = event_graph(bp)
    acquired = B.add_event_override(bp,'ReceiveItemRegistered',unreal.IntPoint(0,0))
    timer(bp,graph,acquired,handler,seconds,True)
    tidy(graph)


def nearest(graph, previous, item_owner, center, radius, excluded=None, prefix="", visible=True):
    base.require(graph.add_local_variable(prefix+'NearestTarget',B.get_object_reference_type(unreal.Actor.static_class())),'Nearest target')
    base.require(graph.add_local_variable(prefix+'NearestDistance',B.get_basic_type_by_name('real')),'Nearest distance')
    reset = graph.add_set_local_variable_node(prefix+'NearestTarget')
    wire(previous,'then',reset,'execute')
    distance_reset = graph.add_set_local_variable_node(prefix+'NearestDistance')
    wire(reset,'then',distance_reset,'execute')
    value(distance_reset,prefix+'NearestDistance',radius+.001)
    loop = enemies_loop(graph,distance_reset)
    check,location,delta = target_gate(graph,loop,item_owner,center,radius)
    if excluded is not None:
        contains = call(graph,'/Script/Engine.KismetArrayLibrary.Array_Contains')
        wire(excluded[0],excluded[1],contains,'TargetArray');wire(loop,'ArrayElement',contains,'ItemToFind')
        other = call(graph,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(contains,'ReturnValue',other,'A')
        check = branch(graph,check,'then',other)
    if visible:
        check = visible_gate(graph,check,center,location)
    distance = call(graph,'/Script/Engine.KismetMathLibrary.VSizeXY')
    wire(delta,'ReturnValue',distance,'A')
    better = call(graph,'/Script/Engine.KismetMathLibrary.Less_DoubleDouble')
    wire(distance,'ReturnValue',better,'A')
    wire(graph.add_get_local_variable_node(prefix+'NearestDistance'),prefix+'NearestDistance',better,'B')
    check = branch(graph,check,'then',better)
    remember = graph.add_set_local_variable_node(prefix+'NearestTarget')
    wire(check,'then',remember,'execute')
    wire(loop,'ArrayElement',remember,prefix+'NearestTarget')
    remember_distance = graph.add_set_local_variable_node(prefix+'NearestDistance')
    wire(remember,'then',remember_distance,'execute')
    wire(distance,'ReturnValue',remember_distance,prefix+'NearestDistance')
    target = graph.add_get_local_variable_node(prefix+'NearestTarget')
    valid = call(graph,'/Script/Engine.KismetSystemLibrary.IsValid')
    wire(target,prefix+'NearestTarget',valid,'Object')
    return branch(graph,loop,'Completed',valid),target


def burst(graph, previous, row, item_owner, center, radius, fraction, attribute, output='then', stun_seconds=0, apply_groggy=False, root_seconds=0, delivery='Direct', trace_center=None):
    base.require(graph.add_local_variable('WaveDamage',B.get_basic_type_by_name('real')),'Wave snapshot')
    snapshot = graph.add_set_local_variable_node('WaveDamage')
    wire(previous,output,snapshot,'execute')
    wire(power_amount(graph,item_owner,fraction),'ReturnValue',snapshot,'WaveDamage')
    loop = enemies_loop(graph,snapshot)
    check,location,_ = target_gate(graph,loop,item_owner,center,radius)
    check = visible_gate(graph,check,trace_center or center,location)
    amount = graph.add_get_local_variable_node('WaveDamage')
    applied = secondary_damage(graph,check,row,item_owner,(loop,'ArrayElement'),(amount,'WaveDamage'),attribute,delivery=delivery)
    if stun_seconds or root_seconds:
        result = action(graph,'Utilities|Struct|BreakARCombatDamageResult')
        wire(applied,'ReturnValue',result,'ARCombatDamageResult')
        ok = call(graph,'/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte')
        wire(result,'Outcome',ok,'A');value(ok,'B',unreal.ARDamageOutcome.APPLIED.value)
        check = branch(graph,applied,'then',ok)
        cc = call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl')
        wire(check,'then',cc,'execute');wire(loop,'ArrayElement',cc,'Target')
        duration=root_seconds or stun_seconds
        if isinstance(duration,tuple):
            positive=call(graph,'/Script/Engine.KismetMathLibrary.Greater_DoubleDouble');wire(duration[0],duration[1],positive,'A');value(positive,'B',0)
            check=branch(graph,check,'then',positive);pin(cc,'execute').break_pin_links();wire(check,'then',cc,'execute');wire(duration[0],duration[1],cc,'Duration')
        else:value(cc,'Duration',duration)
        value(cc,'CCType','Root' if root_seconds else 'Stun')
        wire(source(graph,row),'ARSourceInfo',cc,'Source')
    if apply_groggy:
        impact = call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult')
        wire(applied,'then',impact,'execute');wire(applied,'ReturnValue',impact,'DamageResult')
        value(impact,'BaseStaggerDamage',0)
        value(impact,'EffectName','Relic.'+row['id']);wire(source(graph,row),'ARSourceInfo',impact,'Source')
    return loop


def guarantee(graph, previous, row, duration, armor=False):
    kind = 'SuperArmor' if armor else 'CCImmunity'
    spec = action(graph,'Utilities|Struct|MakeAR'+kind+'Spec')
    value(spec,'Duration',duration)
    wire(source(graph,row),'ARSourceInfo',spec,'Source')
    node = call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.ApplyItem'+kind)
    wire(previous,'then',node,'execute')
    wire(spec,'AR'+kind+'Spec',node,'Spec')
    return node


def make_n027(bp,row):
    graph = G.create_and_edit_function_graph(bp,'ResourceShieldPulse')
    item_owner = owner(graph)
    check = branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    check = ratio_gate(graph,check,item_owner,'Mana',.8,True)
    check = ratio_gate(graph,check,item_owner,'Stamina',.8,True)
    own_shield(graph,check,row,item_owner,(fraction_amount(graph,item_owner,.12),'ReturnValue'),6)
    complete_function(bp,graph,'N027 pulse')
    periodic(bp,'ResourceShieldPulse',10)
    events = event_graph(bp)
    removed = B.add_event_override(bp,'ReceiveItemUnregistered',unreal.IntPoint(0,600))
    shield_cleanup(bp,events,removed)


def apply_dot(graph, previous, row, item_owner, target):
    request = action(graph,'Utilities|Struct|MakeARCombatDamageRequest')
    wire(item_owner,'ReturnValue',request,'Attacker')
    wire(target,'NearestTarget',request,'Target')
    wire(power_amount(graph,item_owner,.15),'ReturnValue',request,'BaseDamage')
    for key,val in [('Delivery','DamageOverTime'),('bApplyGroggyDamage','false'),('Attribute','Fire'),('bCanCrit','false'),('bApplyAbsorption','false'),('bApplyOnHitEffects','false'),('bApplyEvasion','false'),('DamageName','Relic.'+row['id']),('bIgnoreDamageNameInterval','true')]:
        value(request,key,val)
    wire(source(graph,row),'ARSourceInfo',request,'Source')
    spec = action(graph,'Utilities|Struct|MakeARDamageOverTimeSpec')
    wire(request,'ARCombatDamageRequest',spec,'DamageRequest')
    for key,val in [('Duration',3),('TickInterval',1),('DotName','Relic.'+row['id']),('StackPolicy','RefreshSameName'),('bApplyStaggerAndGroggyEachTick','false')]:value(spec,key,val)
    apply = call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyDamageOverTime')
    wire(previous,'then',apply,'execute')
    wire(spec,'ARDamageOverTimeSpec',apply,'Spec')
    base.require(graph.add_member_variable('OwnDots',B.get_array_type(pin(apply,'ReturnValue').get_pin_type())),'Owned DOTs')
    add = call(graph,'/Script/Engine.KismetArrayLibrary.Array_AddUnique')
    wire(graph.add_get_member_variable_node('OwnDots'),'OwnDots',add,'TargetArray')
    wire(apply,'ReturnValue',add,'NewItem')
    wire(branch(graph,apply,'then',apply,'bSuccess'),'then',add,'execute')


def make_periodic_target(bp,row):
    graph = G.create_and_edit_function_graph(bp,'TargetPulse')
    item_owner = owner(graph)
    check = branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    origin = call(graph,'/Script/Engine.Actor.K2_GetActorLocation')
    wire(item_owner,'ReturnValue',origin,'self')
    check,target = nearest(graph,check,item_owner,(origin,'ReturnValue'),600)
    if row['id']=='N028':
        secondary_damage(graph,check,row,item_owner,(target,'NearestTarget'),(power_amount(graph,item_owner,.35),'ReturnValue'),'Magic')
    elif row['id']=='N055':apply_dot(graph,check,row,item_owner,target)
    else:guarantee(graph,check,row,2)
    complete_function(bp,graph,row['id']+' periodic target')
    periodic(bp,'TargetPulse',12 if row['id']=='N100' else 10)
    if row['id']=='N055':
        events = event_graph(bp)
        removed = B.add_event_override(bp,'ReceiveItemUnregistered',unreal.IntPoint(0,600))
        loop = events.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
        wire(removed,'then',loop,'Exec')
        wire(events.add_get_member_variable_node('OwnDots'),'OwnDots',loop,'Array')
        remove = call(events,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.RemoveDamageOverTime')
        wire(loop,'LoopBody',remove,'execute')
        wire(loop,'ArrayElement',remove,'Handle')
        tidy(events)


def make_n088(bp,row):
    graph = G.create_and_edit_function_graph(bp,'CrowdPulse')
    base.require(graph.add_local_variable('EnemyCount',B.get_basic_type_by_name('int')),'Enemy count')
    check = branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    reset = graph.add_set_local_variable_node('EnemyCount')
    wire(check,'then',reset,'execute');value(reset,'EnemyCount',0)
    item_owner = owner(graph)
    origin = call(graph,'/Script/Engine.Actor.K2_GetActorLocation');wire(item_owner,'ReturnValue',origin,'self')
    loop = enemies_loop(graph,reset)
    check,location,_ = target_gate(graph,loop,item_owner,(origin,'ReturnValue'),250)
    check = visible_gate(graph,check,(origin,'ReturnValue'),location)
    added = call(graph,'/Script/Engine.KismetMathLibrary.Add_IntInt')
    wire(graph.add_get_local_variable_node('EnemyCount'),'EnemyCount',added,'A');value(added,'B',1)
    store = graph.add_set_local_variable_node('EnemyCount')
    wire(check,'then',store,'execute');wire(added,'ReturnValue',store,'EnemyCount')
    enough = call(graph,'/Script/Engine.KismetMathLibrary.GreaterEqual_IntInt')
    wire(graph.add_get_local_variable_node('EnemyCount'),'EnemyCount',enough,'A');value(enough,'B',2)
    check = branch(graph,loop,'Completed',enough)
    burst(graph,check,row,item_owner,(origin,'ReturnValue'),250,.85,'Magic')
    complete_function(bp,graph,'N088 crowd pulse');periodic(bp,'CrowdPulse',8)


def make_n115(bp,row):
    base.require(event_graph(bp).add_member_variable('MarkLocation',B.get_struct_type(unreal.load_object(None,'/Script/CoreUObject.Vector'))),'Mark location')
    graph = G.create_and_edit_function_graph(bp,'DetonateMark')
    item_owner = owner(graph)
    check = branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    burst(graph,check,row,item_owner,(graph.add_get_member_variable_node('MarkLocation'),'MarkLocation'),180,1.8,'Fire')
    complete_function(bp,graph,'N115 detonation')
    graph = G.create_and_edit_function_graph(bp,'PlaceMark')
    check = branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    item_owner = owner(graph)
    origin = call(graph,'/Script/Engine.Actor.K2_GetActorLocation');wire(item_owner,'ReturnValue',origin,'self')
    check,target = nearest(graph,check,item_owner,(origin,'ReturnValue'),600)
    location = call(graph,'/Script/Engine.Actor.K2_GetActorLocation');wire(target,'NearestTarget',location,'self')
    store = graph.add_set_member_variable_node('MarkLocation')
    wire(check,'then',store,'execute');wire(location,'ReturnValue',store,'MarkLocation')
    timer(bp,graph,store,'DetonateMark',.6)
    complete_function(bp,graph,'N115 marking');periodic(bp,'PlaceMark',7)


def make_shield_burst(bp,row):
    if row['id']=='N112':
        base.require(event_graph(bp).add_member_variable('ShieldBurstLocation',B.get_struct_type(unreal.load_object(None,'/Script/CoreUObject.Vector'))),'Shield burst location')
        graph = G.create_and_edit_function_graph(bp,'ShieldBurst')
        check = branch(graph,graph.list_all_nodes()[0],'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
        # A minimal item-owned next-tick delay leaves the original combat dispatch
        # before damage. The resulting Applied outcome can then gate the stun.
        burst(graph,check,row,owner(graph),(graph.add_get_member_variable_node('ShieldBurstLocation'),'ShieldBurstLocation'),230,2.3,'Magic',stun_seconds=1)
        complete_function(bp,graph,'N112 deferred shield burst')
    graph,check,item_owner = resource.shield_break_function(bp)
    origin = call(graph,'/Script/Engine.Actor.K2_GetActorLocation');wire(item_owner,'ReturnValue',origin,'self')
    store = proc_interval(graph,check,10 if row['id']=='N061' else 14)
    if row['id']=='N061':burst(graph,store,row,item_owner,(origin,'ReturnValue'),120,.45,'Magic')
    else:
        snapshot = graph.add_set_member_variable_node('ShieldBurstLocation')
        wire(store,'then',snapshot,'execute');wire(origin,'ReturnValue',snapshot,'ShieldBurstLocation')
        timer(bp,graph,snapshot,'ShieldBurst',.001)
    complete_function(bp,graph,row['id']+' shield break')
    resource.shield_break_subscription(bp)


def make_n111(bp,row):
    graph,check,result,item_owner,context = reaction_function(bp,True)
    stats = call(graph,'/Script/Action_RogueLike.ARBaseCharacter.GetStatsComponent');wire(item_owner,'ReturnValue',stats,'self')
    guaranteed = call(graph,'/Script/Action_RogueLike.ARStatsComponent.HasGuaranteedEvasion');wire(stats,'ReturnValue',guaranteed,'self')
    ordinary = call(graph,'/Script/Engine.KismetMathLibrary.Not_PreBool');wire(guaranteed,'ReturnValue',ordinary,'A')
    check = branch(graph,check,'then',ordinary)
    eligible = call(graph,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget')
    wire(item_owner,'ReturnValue',eligible,'Attacker');wire(context,'Attacker',eligible,'Target')
    check = branch(graph,check,'then',eligible)
    origin = call(graph,'/Script/Engine.Actor.K2_GetActorLocation');wire(item_owner,'ReturnValue',origin,'self')
    location = call(graph,'/Script/Engine.Actor.K2_GetActorLocation');wire(context,'Attacker',location,'self')
    check = visible_gate(graph,check,(origin,'ReturnValue'),location)
    store = proc_interval(graph,check,6)
    damage = secondary_damage(graph,store,row,item_owner,(context,'Attacker'),(power_amount(graph,item_owner,1.5),'ReturnValue'),'Magic')
    own_shield(graph,damage,row,item_owner,(fraction_amount(graph,item_owner,.15),'ReturnValue'),6)
    complete_function(bp,graph,'N111 evade reaction')
    events,unbind = combat_subscription(bp,'HandleDamageEvaded','OnDamageEvaded')
    shield_cleanup(bp,events,unbind)


def make_active(bp,row):
    graph = event_graph(bp)
    execute = B.add_event_override(bp,'ExecuteItemSkill',unreal.IntPoint(0,0))
    item_owner = owner(graph)
    if row['id']=='N082':
        speed = resource.item_modifier(graph,execute,row,'MoveSpeed','AdditivePercent',20,3)
        previous = guarantee(graph,speed,row,3)
    elif row['id']=='N109':
        healed = restore(graph,execute,row,item_owner,'Health',(fraction_amount(graph,item_owner,.2),'ReturnValue'))
        previous = guarantee(graph,healed,row,2)
    else:
        add,success = own_shield(graph,execute,row,item_owner,(fraction_amount(graph,item_owner,.25),'ReturnValue'),8)
        previous = guarantee(graph,add,row,3,True)
        end_action(graph,execute,item_owner,previous,success)
        removed = B.add_event_override(bp,'ReceiveItemUnregistered',unreal.IntPoint(0,600))
        shield_cleanup(bp,graph,removed);tidy(graph)
        return
    end_action(graph,execute,item_owner,previous);tidy(graph)


def make_n037(bp,row):
    base.require(event_graph(bp).add_member_variable('PulseCount',B.get_basic_type_by_name('int'),'0'),'Organ pulse count')
    graph = G.create_and_edit_function_graph(bp,'OrganPulse')
    entry = graph.list_all_nodes()[0]
    check = branch(graph,entry,'then',call(graph,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    left = call(graph,'/Script/Engine.KismetMathLibrary.Less_IntInt')
    wire(graph.add_get_member_variable_node('PulseCount'),'PulseCount',left,'A');value(left,'B',5)
    check = branch(graph,check,'then',left)
    add = call(graph,'/Script/Engine.KismetMathLibrary.Add_IntInt')
    wire(graph.add_get_member_variable_node('PulseCount'),'PulseCount',add,'A');value(add,'B',1)
    count = graph.add_set_member_variable_node('PulseCount');wire(check,'then',count,'execute');wire(add,'ReturnValue',count,'PulseCount')
    item_owner = owner(graph)
    healed = restore(graph,count,row,item_owner,'Health',(fraction_amount(graph,item_owner,.03),'ReturnValue'))
    origin = call(graph,'/Script/Engine.Actor.K2_GetActorLocation');wire(item_owner,'ReturnValue',origin,'self')
    loop = burst(graph,healed,row,item_owner,(origin,'ReturnValue'),220,.6,'Magic')
    more = call(graph,'/Script/Engine.KismetMathLibrary.Less_IntInt')
    wire(graph.add_get_member_variable_node('PulseCount'),'PulseCount',more,'A');value(more,'B',5)
    check = branch(graph,loop,'Completed',more)
    timer(bp,graph,check,'OrganPulse',1)
    complete_function(bp,graph,'N037 five paid pulses')
    graph = event_graph(bp)
    execute = B.add_event_override(bp,'ExecuteItemSkill',unreal.IntPoint(0,0))
    reset = graph.add_set_member_variable_node('PulseCount');wire(execute,'then',reset,'execute');value(reset,'PulseCount',0)
    scheduled = timer(bp,graph,reset,'OrganPulse',1)
    end_action(graph,execute,owner(graph),scheduled);tidy(graph)


def main():
    base.preflight()
    effect.BUILDERS.update(N027=make_n027,N028=make_periodic_target,N037=make_n037,N055=make_periodic_target,
        N061=make_shield_burst,N082=make_active,N086=lambda bp,row: combat.make_n008(bp,row,4,.55),
        N088=make_n088,N100=make_periodic_target,N104=make_active,N109=make_active,N111=make_n111,
        N112=make_shield_burst,N115=make_n115)
    for row in ROWS:
        row.update(base.relic_paths(row))
        texture = base.icon(row)
        if row['id']=='N071':item = base.definition(row,texture)
        else:
            bp = effect.runtime(row,with_sets=False)
            item = effect.definition(row,texture,bp,ACTIVE.get(row['id']))
        base.pickup(row,item,base.sprite(row,texture))
        unreal.log('RELIC_GUARD verified '+row['id'])
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    base.require(errors is not None and not errors,'Catalogue: '+str(errors))
    report = {'version':'0.2.0-relics-batch-7','mode':'check' if base.CHECK_ONLY else 'create','ids':IDS,
              'item_catalog_valid':True,'runtime_blueprints':14,'data_only':['N071'],
              'gameplay_tested':False,'vfx_implemented':False,'sets_implemented':[]}
    if not base.CHECK_ONLY:
        base.MANIFEST['version'] = report['version']
        (base.PROJECT/'Scripts/Relics/relic_manifest.json').write_text(json.dumps(base.MANIFEST,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base.PROJECT/('Saved/Relics/batch7_'+report['mode']+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    unreal.log('RELIC_GUARD complete')


if __name__ == '__main__':main()
