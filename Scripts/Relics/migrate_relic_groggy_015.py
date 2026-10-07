"""Migrate only approved relic content to the team's HP-based groggy formula.

Run using Unreal's PythonScript commandlet; --check reloads without saving.
Original triggers, counters, subscriptions, costs and set attachments stay intact.
"""
import json, sys
from pathlib import Path
import unreal

sys.path.insert(0, str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import create_relic_sets as sets
import create_relic_resource_batch as resource
from create_effect_relic_batch import B, G, action, call, pin, tidy, value, wire
base = sets.base
OUT = base.PROJECT/'Saved/Relics/upstream_update_20261007'
AMPLIFIERS = {'N007':10, 'N017':15, 'N018':30, 'N058':25, 'N092':25}
DAMAGE = {'N009':('FireRay',1.8,1.5), 'N019':('CounterBurst',.9,.75),
          'N121':('FireShots',3.6,3), 'N130':('HandleDamageHit',3,2.4)}
TAG = 'GroggyFormula015'


def nodes_with(g, field):
    return [n for n in g.list_all_nodes() if any(str(p.get_pin_name())==field for p in n.list_all_pins())]


def single(nodes, label):
    base.require(len(nodes)==1, label+' expected one node, got '+str(len(nodes)))
    return nodes[0]


def multiplier(g, before, after):
    candidates=[]
    for n in nodes_with(g, 'B'):
        p=pin(n,'B')
        try:
            if 'real' in p.get_pin_type().export_text() and not p.list_connected_pins() and abs(float(p.get_pin_value())-before)<.00001:candidates.append(n)
        except (ValueError, TypeError):pass
    value(single(candidates,'Power coefficient '+str(before)),'B',after)


def replace_original_result(g, row, amount):
    old=single(nodes_with(g,'DamageResult'),'Original-result groggy')
    incoming=pin(old,'execute').list_connected_pins()
    outgoing=pin(old,'then',True).list_connected_pins()
    saved=resource.groggy_buff(g,old,row,amount)
    # Its remove node is the sole new execution continuation of the old call.
    remove=single([n for n in nodes_with(g,'Handle')
                   if pin(n,'execute').list_connected_pins()==[pin(old,'then',True)]], 'New owned-handle removal')
    pin(remove,'execute').break_pin_links()
    for p in incoming:base.require(p.try_create_connection(pin(remove,'execute')),'Keep proc gate')
    for p in outgoing:base.require(pin(saved,'then',True).try_create_connection(p),'Keep proc continuation')
    g.remove_nodes([old])


def remove_buff(g, previous):
    n=call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.RemoveOwnItemModifier')
    wire(previous,'then',n,'execute')
    wire(sets.get(g,'GroggyBuffHandle'),'GroggyBuffHandle',n,'Handle')
    return n


def set_membership_cleanup(bp,g):
    saved=single([n for n in nodes_with(g,'Level')
                  if unreal.Object.get_class(n).get_name()=='K2Node_VariableSet'], 'Set level assignment')
    old=pin(saved,'then',True).list_connected_pins();pin(saved,'then',True).break_pin_links()
    below=sets.compare(g,(sets.get(g,'Level'),'Level'),'Less_IntInt',2)
    gate=sets.branch(g,saved,'then',below);removed=remove_buff(g,gate)
    for p in old:
        base.require(pin(removed,'then',True).try_create_connection(p),'Continue membership after cleanup')
        base.require(pin(gate,'else',True).try_create_connection(p),'Continue active set membership')


def damage_result(g, fix_original=False):
    impact=single(nodes_with(g,'DamageResult'),'Own damage groggy')
    if fix_original:
        applied=single(nodes_with(g,'Request'),'Apply own secondary damage')
        pin(impact,'DamageResult').break_pin_links();wire(applied,'ReturnValue',impact,'DamageResult')


def make_deferred_target_damage(bp,row):
    g=G.create_and_edit_function_graph(bp,'ResolveTargetDamage');entry=g.list_all_nodes()[0]
    sets.member(g,'PendingDamageTarget',B.get_object_reference_type(unreal.Actor))
    caster=sets.e.owner(g);target=(sets.get(g,'PendingDamageTarget'),'PendingDamageTarget')
    check=sets.branch(g,entry,'then',call(g,'/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    check=sets.target_valid(g,check,caster,target)
    damage=sets.secondary_damage(g,check,row,caster,target,(sets.power_amount(g,caster,2.4),'ReturnValue'),'Physical')
    impact=call(g,'/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult')
    wire(damage,'then',impact,'execute');wire(damage,'ReturnValue',impact,'DamageResult')
    value(impact,'BaseStaggerDamage',0);value(impact,'EffectName','Relic.N130')
    wire(sets.source(g,row),'ARSourceInfo',impact,'Source');sets.guard.complete_function(bp,g,'Deferred N130 own HP result')


def defer_n130(bp,row):
    make_deferred_target_damage(bp,row)
    g=G.get_graph_editor_by_name(bp,'HandleDamageHit')
    applied=single(nodes_with(g,'Request'),'Old reentrant damage');impact=single(nodes_with(g,'DamageResult'),'Old result processing')
    request=single(nodes_with(g,'BaseDamage'),'Old damage request')
    incoming=pin(applied,'execute').list_connected_pins();target=single(pin(request,'Target').list_connected_pins(),'Pending target')
    saved=g.add_set_member_variable_node('PendingDamageTarget')
    base.require(target.try_create_connection(pin(saved,'PendingDamageTarget')),'Keep selected target')
    for p in incoming:base.require(p.try_create_connection(pin(saved,'execute')),'Keep target counter gate')
    sets.guard.timer(bp,g,saved,'ResolveTargetDamage',.001)
    g.remove_nodes([applied,impact]);tidy(g)
    base.ASSETS.set_metadata_tag(bp,'GroggyFormula015Deferred','1');finish(bp)


def finish(bp, actor=False):
    base.require(B.compile_blueprint(bp),'Migration compile '+bp.get_path_name())
    base.ASSETS.set_metadata_tag(bp,TAG,'1');base.save(bp)


def preserve_dot_defaults():
    # Native struct defaults changed in 0.1.5; saved Make Struct nodes inherited True.
    changed=[];pins_checked=0
    registry=unreal.AssetRegistryHelpers.get_asset_registry()
    roots={base.relic_paths(r)['definition_asset'].rsplit('/Data/',1)[0] for r in base.ROWS}
    for data in registry.get_assets_by_path('/Game/Game/Objects/Items/Relics',recursive=True):
        if str(data.asset_class_path.asset_name)!='Blueprint':continue
        if not any(str(data.package_name).startswith(p+'/') for p in roots):continue
        bp=data.get_asset();dirty=False
        for graph in B.list_graphs(bp):
            g=G.get_graph_editor(graph)
            for n in nodes_with(g,'bApplyStaggerAndGroggyEachTick'):
                p=pin(n,'bApplyStaggerAndGroggyEachTick');pins_checked+=1
                if p.get_pin_value().lower()!='false':
                    base.require(not base.CHECK_ONLY,'Unexpected DOT groggy '+bp.get_path_name())
                    value(n,'bApplyStaggerAndGroggyEachTick','false');dirty=True
        if dirty:
            base.require(B.compile_blueprint(bp),'Preserved DOT compile');base.save(bp);changed.append(str(data.package_name))
    if not base.CHECK_ONLY:
        allowed_path=OUT/'allowed_changes.json';allowed=json.loads(allowed_path.read_text(encoding='utf-8'))
        allowed.extend('Content/'+p.removeprefix('/Game/')+'.uasset' for p in changed)
        allowed_path.write_text(json.dumps(sorted(set(allowed)),indent=2),encoding='utf-8')
    (OUT/('dot_defaults_check.json' if base.CHECK_ONLY else 'dot_defaults_migrate.json')).write_text(json.dumps(dict(pins_checked=pins_checked,changed=changed,all_false=True),indent=2),encoding='utf-8')
    return changed


def main():
    sets.make_context();changed=[]
    planned=[]
    for key in list(AMPLIFIERS)+list(DAMAGE):
        row=next(r for r in base.ROWS if r['id']==key);paths=base.relic_paths(row)
        planned.extend([paths['runtime_asset'],paths['definition_asset']])
        if key=='N121':planned.append(paths['runtime_asset']+'_Projectile')
    planned.extend(sets.runtime_path(sets.HOST[sid])+'_Set' for sid in ['S06','S07'])
    if not base.CHECK_ONLY:
        allowed_path=OUT/'allowed_changes.json'
        allowed=json.loads(allowed_path.read_text(encoding='utf-8')) if allowed_path.exists() else []
        allowed.extend('Content/'+p.removeprefix('/Game/')+'.uasset' for p in planned)
        allowed_path.write_text(json.dumps(sorted(set(allowed)),indent=2),encoding='utf-8')
    for key in list(AMPLIFIERS)+list(DAMAGE):
        row=next(r for r in base.ROWS if r['id']==key);row.update(base.relic_paths(row))
        bp=base.load(row['runtime_asset'],unreal.Blueprint)
        if not base.CHECK_ONLY and base.ASSETS.get_metadata_tag(bp,TAG)!='1':
            g=G.get_graph_editor_by_name(bp,'HandleDamageHit' if key in AMPLIFIERS else DAMAGE[key][0])
            if key in AMPLIFIERS:replace_original_result(g,row,AMPLIFIERS[key])
            else:
                multiplier(g,DAMAGE[key][1],DAMAGE[key][2])
                if key!='N121':damage_result(g,fix_original=key=='N130')
                if key=='N009':
                    extra=G.get_graph_editor_by_name(bp,'SetBeamHit');multiplier(extra,1,.8);damage_result(extra)
            tidy(g);finish(bp);changed.append(row['runtime_asset'])
        base.require(base.ASSETS.get_metadata_tag(bp,TAG)=='1','Unmigrated '+key)
        if key=='N130':
            if not base.CHECK_ONLY and base.ASSETS.get_metadata_tag(bp,'GroggyFormula015Deferred')!='1':defer_n130(bp,row)
            base.require(base.ASSETS.get_metadata_tag(bp,'GroggyFormula015Deferred')=='1','N130 queued result migration')
        base.require(B.compile_blueprint(bp),'Reload '+key)
        if key=='N121':
            actor=base.load(row['runtime_asset']+'_Projectile',unreal.Blueprint)
            if not base.CHECK_ONLY and base.ASSETS.get_metadata_tag(actor,TAG)!='1':
                damage_result(G.get_graph_editor_by_name(actor,'ImpactTarget'));finish(actor);changed.append(row['runtime_asset']+'_Projectile')
            base.require(base.ASSETS.get_metadata_tag(actor,TAG)=='1' and B.compile_blueprint(actor),'N121 projectile reload')
        item=base.load(row['definition_asset'],unreal.ARItemDefinition)
        short=row.get('short_description',row['effect'])
        if not base.CHECK_ONLY and (str(item.get_editor_property('short_description'))!=short or str(item.get_editor_property('detailed_description'))!=row['effect']):
            item.set_editor_property('short_description',short);item.set_editor_property('detailed_description',row['effect'])
            skills=item.get_editor_property('skill_definitions')
            for skill in skills:skill.set_editor_property('skill_description',row['effect'])
            item.set_editor_property('skill_definitions',skills);base.save(item);changed.append(row['definition_asset'])
        base.require(str(item.get_editor_property('short_description'))==short,'Updated description '+key)
    for sid in ['S06','S07']:
        path=sets.runtime_path(sets.HOST[sid])+'_Set';bp=base.load(path,unreal.Blueprint)
        if not base.CHECK_ONLY and base.ASSETS.get_metadata_tag(bp,TAG)!='1':
            g=G.get_graph_editor_by_name(bp,'HandleSetHit')
            if sid=='S06':value(single(nodes_with(g,'bApplyStaggerAndGroggyEachTick'),'S06 DOT'),'bApplyStaggerAndGroggyEachTick','false')
            else:
                replace_original_result(g,sets.set_row(sid,2),20);sets.complete(bp,g,'Set owned groggy buff')
                extra=G.get_graph_editor_by_name(bp,'ResolveTarget4');multiplier(extra,1.8,1.4);damage_result(extra)
                cleanup=G.get_graph_editor_by_name(bp,'CleanupSet');remove_buff(cleanup,cleanup.list_all_nodes()[0]);sets.complete(bp,cleanup,'Remove set buff on cleanup')
                member=G.get_graph_editor_by_name(bp,'MembershipChanged');set_membership_cleanup(bp,member);sets.complete(bp,member,'Remove set buff on membership loss')
            finish(bp);changed.append(path)
        base.require(base.ASSETS.get_metadata_tag(bp,TAG)=='1' and B.compile_blueprint(bp),'Set reload '+sid)
    changed.extend(preserve_dot_defaults())
    errors=unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog();base.require(errors is not None and not errors,'Catalogue '+str(errors))
    report=dict(success=True,mode='check' if base.CHECK_ONLY else 'migrate',relics=list(AMPLIFIERS)+list(DAMAGE),set_stages=['S04.3','S07.2','S07.4'],dot_preserved_false='S06.2',changed=changed,catalogue_valid=True)
    (OUT/('groggy_check.json' if base.CHECK_ONLY else 'groggy_migrate.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('RELIC_GROGGY_015 '+str(report))


if __name__=='__main__':main()
