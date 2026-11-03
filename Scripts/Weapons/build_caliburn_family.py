"""Shared sword gameplay with two data-configured Blueprint children; no Foundation changes."""
import hashlib,json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
OUT=P/'Saved/CaliburnFamily_20261029';OUT.mkdir(parents=True,exist_ok=True);a.OUT=OUT
a.PATHS['StateUI']=a.ROOT+'/UI/WBP_ExcaliburState'
R={'success':False,'created':[],'changes':[]}

def ed(bp,fn):return a.G.get_graph_editor_by_name(bp,fn)
def node(bp,fn,ident):return next(n for n in ed(bp,fn).list_all_nodes() if n.get_name()==ident)
def getter(bp,fn,name,role=None,target=None):
    n=ed(bp,fn).add_get_member_variable_node(name,a.cls(role).get_path_name() if role else '')
    if target is not None:a.put(n,'self',target)
    return a.V(n,name)
def literal_to(bp,fn,ident,pin,value):
    q=node(bp,fn,ident).find_input_pin(pin);a.need(q.is_valid() and not q.list_connected_pins(),'Literal '+fn+'/'+ident+'.'+pin);a.put(q.get_owning_node(),pin,value)
def replace_constant(bp,fn,ident,value):
    n=node(bp,fn,ident);q=n.find_output_pin('ReturnValue');targets=list(q.list_connected_pins());a.need(targets,'Used constant '+fn+'/'+ident)
    q.break_pin_links()
    for target in targets:a.need(value.handle().try_create_connection(target),'Replace constant '+fn+'/'+ident)
def splice(bp,fn,from_pin,call_name,target=None):
    connections=list(from_pin.list_connected_pins());from_pin.break_pin_links()
    call=ed(bp,fn).add_call_function_node(a.function_path(a_role(bp),call_name))
    if target is not None:a.put(call,'self',target)
    a.need(from_pin.try_create_connection(call.find_input_pin('execute')),'Splice '+fn)
    for q in connections:a.need(call.find_output_pin('then').try_create_connection(q),'Resume '+fn)
    return call
def a_role(bp):return next(k for k in a.PATHS if a.bp(k)==bp)
def prepend(bp,fn,helper):
    n=next(n for n in ed(bp,fn).list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
    return splice(bp,fn,n.find_output_pin('then'),helper)
def guard(bp,fn,flag):
    entry=next(n for n in ed(bp,fn).list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
    q=entry.find_output_pin('then');targets=list(q.list_connected_pins());q.break_pin_links()
    branch=ed(bp,fn).add_branch_node();a.put(branch,'Condition',getter(bp,fn,flag));a.need(q.try_create_connection(branch.find_input_pin('execute')),'Guard '+fn)
    for target in targets:a.need(branch.find_output_pin('then').try_create_connection(target),'Guard flow '+fn)
def signature(gr):
    return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())) for p in n.list_all_pins())),sort_keys=True) for n in a.G.get_graph_editor(gr).list_all_nodes())
def class_defaults(role):return unreal.get_default_object(a.cls(role))

try:
    a.need(not(OUT/'build.json').exists(),'Inspect previous build receipt before applying again')
    snapshot=json.loads((OUT/'inspect.json').read_text(encoding='utf8'));a.need('protected' in snapshot,'Completed inspection required')
    before={role:{gr.get_name():signature(gr) for gr in a.B.list_graphs(a.bp(role))} for role in a.PATHS}
    rt,fx,atk,sword,ui=[a.bp(k) for k in ['Runtime','OwnerEffects','Attack','MagicSword','StateUI']]
    config=[('FamilyStage','int','3'),('MaximumCharges','int','3'),('MaximumLightning','int','45'),('MagicSwordHitLimit','int','3'),
            ('HasMagicSwords','bool','true'),('HasChargedTorch','bool','true'),('HasAdvancedTorch','bool','true'),('HasInheritance','bool','true'),
            ('FamilyBlade','PaperSprite',a.ART+'/Sprites/S_excalibur_v18_wide_fuller_32x64'),('FamilyIcon','Texture2D',a.ART+'/Textures/T_excalibur_icon_v02_32x32')]
    for name,kind,default in config:
        if kind=='Texture2D':kind=unreal.Texture2D.static_class()
        a.variable(rt,name,kind,default,'무기 단계|설정',True)
    a.variable(fx,'InheritanceDuration','real','10','계승|설정',True)
    for name,kind,default in [('StageChargedTorch','bool','true'),('StageAdvancedTorch','bool','true'),('StageConfigReady','bool','false')]:a.variable(atk,name,kind,default,'무기 단계|실행')
    a.variable(sword,'StageHitLimit','int','3','무기 단계|실행')
    a.declare(rt,'ApplyFamilyBlade');a.declare(rt,'DetachOwnedFamilyEffects');a.declare(atk,'CacheFamilyConfiguration');a.declare(sword,'CacheFamilyConfiguration')
    a.declare(atk,'ApplyBasicChargeResistance')
    for bp in [rt,fx,atk,sword,ui]:a.compile_bp(bp)
    for name,kind,default in config:class_defaults('Runtime').set_editor_property(name,unreal.load_asset(default) if name in ['FamilyBlade','FamilyIcon'] else (default=='true' if kind=='bool' else int(default)))
    class_defaults('OwnerEffects').set_editor_property('InheritanceDuration',10)

    # The existing Excalibur parent stays the authoritative shared animation/action implementation.
    for fn,ident,pin in [('SetLightningStacks','K2Node_CallFunction_4','Max'),('GainLightningFromWeaponHit','K2Node_CommutativeAssociativeBinaryOperator_3','B')]:
        literal_to(rt,fn,ident,pin,getter(rt,fn,'MaximumLightning'))
    replace_constant(rt,'GainLightningFromWeaponHit','K2Node_CallFunction_13',getter(rt,'GainLightningFromWeaponHit','MaximumLightning'))
    for fn,ident in [('TickWeapon','K2Node_CallFunction_1'),('StartKnightSwordsmanship','K2Node_CallFunction_0'),('HandleCombatHit','K2Node_CallFunction_8')]:
        replace_constant(rt,fn,ident,getter(rt,fn,'MaximumCharges'))
    literal_to(rt,'AdvanceCharge','K2Node_CommutativeAssociativeBinaryOperator_0','B',getter(rt,'AdvanceCharge','MaximumCharges'))
    literal_to(rt,'PublishUIState','K2Node_PromotableOperator_1','B',getter(rt,'PublishUIState','MaximumCharges'))
    literal_to(rt,'PublishUIState','K2Node_CallFunction_4','MaximumValue',getter(rt,'PublishUIState','MaximumCharges'))
    # The existing X helper clamps by the same capacity.
    if ed(rt,'SetLiberationSkillCharges'):
        for n in list(ed(rt,'SetLiberationSkillCharges').list_all_nodes()):
            for q in n.list_all_pins():
                if str(q.get_pin_name()) in ['Max','B'] and str(q.get_pin_value())=='3' and not q.list_connected_pins():a.put(n,str(q.get_pin_name()),getter(rt,'SetLiberationSkillCharges','MaximumCharges'))
    for fn in ['GrantHeldSword','BeginSwordOrbit','TryLaunchHeldSword']:guard(rt,fn,'HasMagicSwords')
    guard(rt,'GrantInheritanceUses','HasInheritance')
    for ident,flag in [('K2Node_FunctionResult_13','HasMagicSwords'),('K2Node_FunctionResult_14','HasInheritance')]:
        q=node(rt,'CanExecuteItemSkill',ident).find_input_pin('ReturnValue');old=list(q.list_connected_pins());a.need(len(old)==1,'Skill predicate')
        q.break_pin_links();n=ed(rt,'CanExecuteItemSkill').add_call_function_node('/Script/Engine.KismetMathLibrary.BooleanAND')
        a.need(old[0].try_create_connection(n.find_input_pin('A')),'Existing skill predicate');a.put(n,'B',getter(rt,'CanExecuteItemSkill',flag));a.need(n.find_output_pin('ReturnValue').try_create_connection(q),'Stage predicate')

    g=a.Graph(rt,'ApplyFamilyBlade');g.branch(g.valid(g.get('Effects')));g.set('Player',g.owner(),g.get('Effects'),'OwnerEffects');g.set('Runtime',g.fn_self(),g.get('Effects'),'OwnerEffects');g.branch(g.valid(g.get('Visual')))
    blade=a.V(g.method('Visual','Read_Blade',target=g.get('Visual')),'Value')
    g.engine('PaperSpriteComponent.SetSprite',self=blade,NewSprite=g.get('FamilyBlade'));g.result()
    visual_set=next(n for n in ed(rt,'RegisterWeapon').list_all_nodes() if n.get_class().get_name()=='K2Node_VariableSet' and n.find_input_pin('Visual').is_valid() and not n.find_input_pin('self').is_valid())
    splice(rt,'RegisterWeapon',visual_set.find_output_pin('then'),'ApplyFamilyBlade')
    g=a.Graph(rt,'DetachOwnedFamilyEffects');g.branch(g.valid(g.get('Effects')));g.branch(g.same(g.get('Runtime',g.get('Effects'),'OwnerEffects'),g.fn_self()));g.set('Runtime','None',g.get('Effects'),'OwnerEffects');g.result()
    old=node(rt,'UnregisterWeapon','K2Node_VariableSet_3');incoming=list(old.find_input_pin('execute').list_connected_pins());a.need(len(incoming)==1,'Original effect detachment');old.find_input_pin('execute').break_pin_links();call=ed(rt,'UnregisterWeapon').add_call_function_node(a.function_path('Runtime','DetachOwnedFamilyEffects'));a.need(incoming[0].try_create_connection(call.find_input_pin('execute')),'Current-owner-only detachment');ed(rt,'UnregisterWeapon').remove_nodes([old])

    # Cache configuration at creation so committed projectiles retain their own weapon-stage rules after unequip.
    g=a.Graph(atk,'CacheFamilyConfiguration');g.branch(g.no(g.get('StageConfigReady')));g.branch(g.valid(g.get('Runtime')));runtime=g.cast(g.get('Runtime'),'Runtime')
    for name,src in [('StageChargedTorch','HasChargedTorch'),('StageAdvancedTorch','HasAdvancedTorch')]:g.set(name,g.get(src,runtime,'Runtime'))
    g.set('StageConfigReady',True)
    g.branch(g.yes(g.eq(g.get('Kind'),21),g.no(g.get('StageChargedTorch'))));g.set('Released',True);g.result()
    prepend(atk,'InitializeExecution','CacheFamilyConfiguration')
    prepend(atk,'TickExecution','CacheFamilyConfiguration')
    g=a.Graph(sword,'CacheFamilyConfiguration');g.branch(g.valid(g.get('Runtime')));runtime=g.cast(g.get('Runtime'),'Runtime');g.set('StageHitLimit',g.get('MagicSwordHitLimit',runtime,'Runtime'));g.result()
    prepend(sword,'InitializeSword','CacheFamilyConfiguration')
    for ident in ['K2Node_CallFunction_27','K2Node_CallFunction_29']:replace_constant(sword,'ResolveSwordTargets',ident,getter(sword,'ResolveSwordTargets','StageHitLimit'))
    # Stage 1 automatically performs the same normal burst; stage 2 adds full charge, stage 3 adds charge immunity/shield break.
    q=node(atk,'TickTorch','K2Node_IfThenElse_8').find_input_pin('Condition');old=list(q.list_connected_pins());a.need(len(old)==1,'Full charge boundary');q.break_pin_links()
    n=ed(atk,'TickTorch').add_call_function_node('/Script/Engine.KismetMathLibrary.BooleanAND');a.need(old[0].try_create_connection(n.find_input_pin('A')),'Original full time');a.put(n,'B',getter(atk,'TickTorch','StageChargedTorch'));a.need(n.find_output_pin('ReturnValue').try_create_connection(q),'Full charge enabled')
    for fn,ident in [('FireTorchFullAttack','K2Node_MakeStruct_3'),('PerformHit','K2Node_MakeStruct_9')]:literal_to(atk,fn,ident,'bIgnoreShield',getter(atk,fn,'StageAdvancedTorch'))
    # Replace only the entry to charge protection; existing shield/mana/normal/full damage are unchanged.
    first=node(atk,'ConfigureFirstHit','K2Node_CallFunction_22');q=first.find_input_pin('execute');incoming=list(q.list_connected_pins());a.need(len(incoming)==1,'Charge protection chain');q.break_pin_links()
    branch=ed(atk,'ConfigureFirstHit').add_branch_node();a.put(branch,'Condition',getter(atk,'ConfigureFirstHit','StageAdvancedTorch'));a.need(incoming[0].try_create_connection(branch.find_input_pin('execute')),'Charge protection guard');a.need(branch.find_output_pin('then').try_create_connection(q),'Advanced protection')
    g=a.Graph(atk,'ApplyBasicChargeResistance');spec=g.make('ARStatModifierSpec',StatType='StaggerResistance',Operation='Multiplicative',Value=2,Duration=3,Source=g.source('Excalibur.Torch.Charge.Resistance'));g.api('ARStatsBlueprintLibrary.ApplyStatModifier',Target=g.owner(),Spec=spec);g.result()
    call=ed(atk,'ConfigureFirstHit').add_call_function_node(a.function_path('Attack','ApplyBasicChargeResistance'));a.need(branch.find_output_pin('else').try_create_connection(call.find_input_pin('execute')),'Basic resistance')

    replace_constant(fx,'ActivateInheritance','K2Node_CallFunction_5',getter(fx,'ActivateInheritance','InheritanceDuration'))
    for ident in ['K2Node_MakeStruct_1','K2Node_MakeStruct_2']:literal_to(fx,'ApplyInheritanceProtection',ident,'Duration',getter(fx,'ApplyInheritanceProtection','InheritanceDuration'))
    effect=getter(rt,'PublishUIState','Effects');literal_to(rt,'PublishUIState','K2Node_CallFunction_7','MaximumValue',getter(rt,'PublishUIState','InheritanceDuration','OwnerEffects',effect))
    call=node(rt,'PublishUIState','K2Node_CallFunction_7');q=call.find_input_pin('execute');incoming=list(q.list_connected_pins());a.need(len(incoming)==1,'Inheritance UI chain');q.break_pin_links()
    branch=ed(rt,'PublishUIState').add_branch_node();a.put(branch,'Condition',getter(rt,'PublishUIState','HasInheritance'));a.need(incoming[0].try_create_connection(branch.find_input_pin('execute')),'Optional inheritance UI');a.need(branch.find_output_pin('then').try_create_connection(q),'Publish available state only')
    # Shared HUD follows actual capacity and duration; unavailable skills are hidden rather than showing dead inputs.
    casts=[n for n in ed(ui,'UpdateState').list_all_nodes() if n.get_class().get_name()=='K2Node_DynamicCast' and any('AsBP Excalibur W'==str(q.get_pin_name()) for q in n.list_all_pins())]
    a.need(len(casts)==1,'HUD runtime cast');runtime=a.V(casts[0],'AsBP Excalibur W')
    for n in list(ed(ui,'UpdateState').list_all_nodes()):
        q=n.find_input_pin('Value')
        if q.is_valid() and not q.list_connected_pins() and str(q.get_pin_value())=='3':replace_constant(ui,'UpdateState',n.get_name(),getter(ui,'UpdateState','MaximumCharges','Runtime',runtime))
    setpercent=next(n for n in ed(ui,'UpdateState').list_all_nodes() if n.find_input_pin('InPercent').is_valid() and n.find_input_pin('self').is_valid() and any(str(q.get_pin_name())=='InheritanceBar' for q in n.find_input_pin('self').list_connected_pins()))
    div=setpercent.find_input_pin('InPercent').list_connected_pins()[0].get_owning_node();constant=div.find_input_pin('B').list_connected_pins()[0].get_owning_node()
    a.need(constant.find_input_pin('Value').get_pin_value()=='7','Inheritance HUD denominator')
    replace_constant(ui,'UpdateState',constant.get_name(),getter(ui,'UpdateState','InheritanceDuration','OwnerEffects',getter(ui,'UpdateState','Effects')))
    # The current general resource HUD obtains its icons/inputs from registered DA skills.
    # The old weapon-only SkillIcon/SkillNumber widget variables have already been removed.

    for bp in [rt,fx,atk,sword,ui]:a.compile_bp(bp)
    # Only the intended graphs may change; the timing/animation/damage paths not listed remain byte-for-byte equivalent graphs.
    allowed={'Runtime':{'SetLightningStacks','GainLightningFromWeaponHit','TickWeapon','StartKnightSwordsmanship','HandleCombatHit','AdvanceCharge','PublishUIState','SetLiberationSkillCharges','GrantHeldSword','BeginSwordOrbit','TryLaunchHeldSword','GrantInheritanceUses','CanExecuteItemSkill','RegisterWeapon','UnregisterWeapon'},
             'OwnerEffects':{'ActivateInheritance','ApplyInheritanceProtection','UpdateStateUI'},'Attack':{'InitializeExecution','TickExecution','TickTorch','FireTorchFullAttack','PerformHit','ConfigureFirstHit'},'MagicSword':{'InitializeSword','ResolveSwordTargets'},'StateUI':{'UpdateState'},'Visual':set(),'GroundField':set()}
    for role,old in before.items():
        changed=[gr.get_name() for gr in a.B.list_graphs(a.bp(role)) if gr.get_name() in old and signature(gr)!=old[gr.get_name()]]
        a.need(set(changed)<=allowed[role],'Unexpected graph changes '+role+' '+str(changed));R['changes'].append({'role':role,'graphs':changed})

    source_da=unreal.load_asset(a.ROOT+'/DA/DA_Excalibur')
    registry=unreal.AssetRegistryHelpers.get_asset_registry()
    assets=registry.get_assets_by_class(unreal.TopLevelAssetPath('/Script/Action_RogueLike','ARItemDefinition'),True)
    ids=[int(x.get_asset().get_editor_property('item_id')) for x in assets];next_id=max(ids+[1])+1
    definitions=[]
    for index,(key,label,stage,cap,hitlimit,sprite_name,icon_name) in enumerate([
        ('SealedCaliburn','봉인된 칼리번',1,15,0,'sealed_caliburn_v03_caliburn_palette_32x64','caliburn'),
        ('Caliburn','칼리번',2,30,2,'caliburn_v19_white_center_32x64','caliburn')]):
        root='/Game/Game/Objects/Items/Weapons/'+key;bp_path=root+'/RunTime/BP_'+key+'_W'
        a.need(not a.A.does_asset_exist(bp_path),'Existing stage '+key);a.need(a.B.create_blueprint_asset_with_parent(bp_path,a.cls('Runtime')),'Create stage '+key)
        child=unreal.load_asset(bp_path);a.compile_bp(child);defaults=unreal.get_default_object(a.B.generated_class(child))
        values=dict(FamilyStage=stage,MaximumCharges=2,MaximumLightning=cap,MagicSwordHitLimit=hitlimit,HasMagicSwords=stage>=2,HasChargedTorch=stage>=2,HasAdvancedTorch=False,HasInheritance=False,FamilyBlade=unreal.load_asset(a.ART+'/Sprites/S_'+sprite_name),FamilyIcon=unreal.load_asset(a.ART+'/Textures/T_'+icon_name+'_icon_v02_32x32'))
        for name,value in values.items():defaults.set_editor_property(name,value)
        da=a.A.duplicate_asset(a.ROOT+'/DA/DA_Excalibur',root+'/DA/DA_'+key);a.need(da,'Create DA '+key)
        da.set_editor_property('item_id',next_id+index);da.set_editor_property('display_name',label);da.set_editor_property('runtime_behavior_class',a.B.generated_class(child));da.set_editor_property('icon',values['FamilyIcon'])
        da.set_editor_property('short_description',label+' — 검술 2충전, 격렬한 벼락 최대 '+str(cap)+'스택. '+('마법검과 완충 해방을 사용한다.' if stage==2 else '기본 검술과 일반 횃불빛 격발을 사용한다.'))
        da.set_editor_property('detailed_description','현행 엑스칼리버의 평타·검술 선후딜/계수/거리/취소 규칙을 공유한다. 평타 적중 +1, 1스킬 적중 +3(AAA1S 꽂기만), 10초마다 15 감소, 실제 체력 피해마다 9 감소. 계승은 사용할 수 없다.')
        skills=[]
        for skill in source_da.get_editor_property('skill_definitions'):
            if str(skill.get_editor_property('skill_id'))=='Liberation' or (stage==1 and str(skill.get_editor_property('skill_id'))=='SwordThrow'):continue
            if str(skill.get_editor_property('skill_id'))=='BasicAttack':skill.set_editor_property('skill_icon',values['FamilyIcon'])
            skills.append(skill)
        da.set_editor_property('skill_definitions',skills)
        ui_rows=[]
        for row in source_da.get_editor_property('ui_state_display_definitions'):
            if str(row.get_editor_property('display_name')) in ['계승','계승의 반동']:continue
            row.set_editor_property('max_display_slots',2);ui_rows.append(row)
        da.set_editor_property('ui_state_display_definitions',ui_rows);da.set_editor_property('evolution_group_id','Caliburn');da.set_editor_property('evolution_stage',stage)
        pickup_path=root+'/BP_'+key+'_Pickup';pickup=a.A.duplicate_asset(a.ROOT+'/BP_Excalibur_Pickup',pickup_path);a.need(pickup,'Create pickup '+key)
        sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
        sprites=[lib.get_associated_object(lib.get_data(h)) for h in sub.k2_gather_subobject_data_for_blueprint(pickup) if isinstance(lib.get_associated_object(lib.get_data(h)),unreal.PaperSpriteComponent)]
        a.need(len(sprites)==1,'Pickup sprite '+key);sprites[0].set_sprite(values['FamilyBlade']);a.compile_bp(pickup);unreal.get_default_object(a.B.generated_class(pickup)).set_editor_property('item_definition',da)
        a.compile_bp(child)
        for asset in [child,da,pickup]:a.save(asset);R['created'].append(asset.get_path_name())
        definitions.append(da)
    definitions[0].set_editor_property('next_evolution_candidates',[definitions[1]])
    definitions[1].set_editor_property('next_evolution_candidates',[source_da])
    source_da.set_editor_property('evolution_group_id','Caliburn');source_da.set_editor_property('evolution_stage',3)
    for asset in definitions+[source_da,rt,fx,atk,sword,ui]:a.save(asset)
    a.need(not unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog(),'Item catalog validation')
    changed_files=[]
    for rel,digest in snapshot['protected'].items():
        if hashlib.sha256((P/rel).read_bytes()).hexdigest()!=digest:changed_files.append(rel)
    expected={str((P/'Content'/Path(a.PATHS[role].removeprefix('/Game/'))).relative_to(P))+'.uasset' for role in ['Runtime','OwnerEffects','Attack','MagicSword','StateUI']}
    expected.add('Content/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur.uasset')
    a.need({x.replace('\\','/') for x in changed_files}<={x.replace('\\','/') for x in expected},'Unexpected file changes '+str(set(changed_files)-expected))
    R.update(success=True,changed_files=changed_files,protected_files=len(snapshot['protected'])-len(changed_files),item_ids=[next_id,next_id+1],inheritance=10,recoil=7)
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
(OUT/'build.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf8')
unreal.SystemLibrary.quit_editor()
