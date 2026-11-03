"""Read-only saved asset metadata, graph boundaries and protected source/map/player hashes."""
import hashlib,json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/CaliburnFamily_20261029'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
R={'success':False,'stages':[]}
try:
    before=json.loads((OUT/'inspect.json').read_text(encoding='utf8'))
    allowed={'Runtime':{'SetLightningStacks','GainLightningFromWeaponHit','TickWeapon','StartKnightSwordsmanship','HandleCombatHit','AdvanceCharge','PublishUIState','SetLiberationSkillCharges','GrantHeldSword','BeginSwordOrbit','TryLaunchHeldSword','GrantInheritanceUses','CanExecuteItemSkill','RegisterWeapon','UnregisterWeapon'},'OwnerEffects':{'ActivateInheritance','ApplyInheritanceProtection','EndInheritance'},'Attack':{'InitializeExecution','TickExecution','TickTorch','FireTorchFullAttack','PerformHit','ConfigureFirstHit','CacheFamilyConfiguration'},'MagicSword':{'InitializeSword','ResolveSwordTargets'},'Visual':{'UpdatePlayerDepthLayers'},'GroundField':set()}
    def signature(nodes):return sorted((n['name'],n['type'],tuple(sorted((p['name'],p['value'],tuple(sorted(p['links']))) for p in n['pins']))) for n in nodes)
    unchanged=0;changed_graphs={}
    for role,whitelist in allowed.items():
        changed_graphs[role]=[]
        for gr in a.B.list_graphs(a.bp(role)):
            if gr.get_name() not in before[role]['graphs']:continue
            after=[dict(name=n.get_name(),type=n.get_class().get_name(),pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]) for p in n.list_all_pins()]) for n in a.G.get_graph_editor(gr).list_all_nodes()]
            if signature(after)==signature(before[role]['graphs'][gr.get_name()]):unchanged+=1
            else:changed_graphs[role].append(gr.get_name());a.need(gr.get_name() in whitelist,'Unexpected graph '+role+'/'+gr.get_name())
    for key in ['SealedCaliburn','Caliburn','Excalibur']:
        root='/Game/Game/Objects/Items/Weapons/'+key;bp=unreal.load_asset(root+'/RunTime/BP_'+key+'_W');a.compile_bp(bp);cdo=unreal.get_default_object(a.B.generated_class(bp));da=unreal.load_asset(root+'/DA/DA_'+key)
        row={n:str(cdo.get_editor_property(n)) for n in ['FamilyStage','MaximumCharges','MaximumLightning','MagicSwordHitLimit','HasMagicSwords','HasChargedTorch','HasAdvancedTorch','HasInheritance','FamilyBlade','BodyAnimationProfile']}
        blade=cdo.get_editor_property('FamilyBlade');pivot=blade.get_editor_property('custom_pivot_point');a.need(blade.get_editor_property('pivot_mode')==unreal.SpritePivotMode.CUSTOM and abs(pivot.x-16)<.001 and abs(pivot.y-11)<.001,'Grip alignment '+key)
        row['grip_pivot']=[pivot.x,pivot.y]
        row.update(key=key,item_id=da.get_editor_property('item_id'),group=str(da.get_editor_property('evolution_group_id')),stage=da.get_editor_property('evolution_stage'),skills=[str(s.get_editor_property('skill_id')) for s in da.get_editor_property('skill_definitions')],detail=str(da.get_editor_property('detailed_description')),sprite=dict(size=str(cdo.get_editor_property('FamilyBlade').get_editor_property('source_dimension')),pixels_per_unreal_unit=cdo.get_editor_property('FamilyBlade').get_editor_property('pixels_per_unreal_unit')))
        pickup=unreal.load_asset(root+'/BP_'+key+'_Pickup');a.compile_bp(pickup);pickup_definition=unreal.get_default_object(a.B.generated_class(pickup)).get_editor_property('item_definition');a.need(pickup_definition==da,'Saved pickup definition '+key);row['pickup_definition']=pickup_definition.get_path_name()
        R['stages'].append(row)
    changes=[rel.replace('\\','/') for rel,sha in before['protected'].items() if hashlib.sha256((P/rel).read_bytes()).hexdigest()!=sha]
    permitted={'Content/Game/Objects/Items/Weapons/Excalibur/'+q+'.uasset' for q in ['RunTime/BP_Excalibur_W','Actors/BP_Excalibur_Attack','Actors/BP_Excalibur_MagicSword','Actors/BP_Excalibur_OwnerEffects','DA/DA_Excalibur','UI/WBP_ExcaliburState']}
    # Approved 2026-10-30 follow-up: two sprites now use their actual hand grip.
    permitted|={'Content/Game/Art/Items/Weapons/Excalibur/Sprites/'+n+'.uasset' for n in ['S_caliburn_v19_white_center_32x64','S_sealed_caliburn_v03_caliburn_palette_32x64']}
    # Approved heat follow-up: exclude crossguard tips with a blade-width UV gate.
    permitted.add('Content/Game/Art/Items/Weapons/Excalibur/Materials/M_Excalibur_Blade.uasset')
    # Approved 2026-11-01 start balance, pawn collision, and thrust-layer follow-ups.
    permitted|={'Content/Game/Objects/Characters/Player/BP_Player_Pixel.uasset','Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin.uasset','Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin_Archer.uasset','Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset'}
    # A pre-existing user edit to this test map must match the independently saved pre-task hash.
    map_rel='Content/Game/Tests/Maps/Test_Level2.umap'; snapshot=P/'Saved/DocumentationSync_20261030/protected.json'
    if map_rel in changes and snapshot.exists():
        recorded=json.loads(snapshot.read_text(encoding='utf8'));expected=recorded.get(map_rel) or recorded.get(map_rel.replace('/','\\'))
        a.need(expected and hashlib.sha256((P/map_rel).read_bytes()).hexdigest()==expected,'Pre-existing test map edit must remain byte-identical')
        permitted.add(map_rel)
    a.need(set(changes)<=permitted,'Unrelated files changed '+str(set(changes)-permitted));a.need(not unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog(),'Catalog validation')
    a.need(len({r['item_id'] for r in R['stages']})==3,'Unique IDs')
    R.update(success=True,changed_files=changes,protected_files=len(before['protected'])-len(changes),unchanged_graphs=unchanged,changed_graphs=changed_graphs,inheritance_duration=unreal.get_default_object(a.cls('OwnerEffects')).get_editor_property('InheritanceDuration'))
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
(OUT/'audit.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
