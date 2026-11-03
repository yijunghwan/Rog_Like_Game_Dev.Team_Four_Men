"""Connect existing dungeon NPC defaults to the already configured service examples.

Only empty stock/dialogue/presentation fields are populated. Maps, room/layout DAs,
world art, existing nonempty service settings and player resources are preserved.
"""
from pathlib import Path
import hashlib,json,shutil,datetime,unreal
P=Path(unreal.Paths.project_dir()).resolve()
print('\n'.join((P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]))
B=P.parent/'_Backups'/('NPCDefaults_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
O=P/'Saved/NPCServices_20261103';O.mkdir(exist_ok=True)
rows=[]
for name,example in [('Fox','Shop'),('Lake','Evolution'),('Stag','Shrine')]:
    path='/Game/Game/Maps/Facilities/BP_'+name+'Facility'
    src='/Game/Game/Maps/Facilities/Services/BP_Service'+example+'_Example'
    file=P/('Content/'+path.removeprefix('/Game/')+'.uasset')
    target=B/file.relative_to(P);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(file,target)
    before=hashlib.sha256(file.read_bytes()).hexdigest()
    bp=unreal.load_asset(path);unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    cdo=unreal.get_default_object(unreal.load_class(None,path+'.BP_'+name+'Facility_C'))
    ref=unreal.get_default_object(unreal.load_class(None,src+'.BP_Service'+example+'_Example_C'))
    s=cdo.get_editor_property('Services');d=cdo.get_editor_property('Dialogue')
    assert s.get_outer()==cdo and d.get_outer()==cdo
    cdo.modify();s.modify();d.modify();bp.modify();changed=[]
    if example=='Shop' and not s.get_editor_property('Settings').groups:
        original=s.get_editor_property('Settings');template=ref.get_editor_property('Services').get_editor_property('Settings')
        original.groups=template.groups;original.offer_count=template.offer_count
        s.set_editor_property('Settings',original);changed+=['shop.groups','shop.offer_count']
    for field in ('Title','Speaker','Portrait'):
        if not s.get_editor_property(field):s.set_editor_property(field,ref.get_editor_property('Services').get_editor_property(field));changed.append(field)
    if not d.get_editor_property('Definition') and not d.get_editor_property('Rules'):
        d.set_editor_property('Definition',ref.get_editor_property('Dialogue').get_editor_property('Definition'));changed.append('Dialogue.Definition')
    if not d.get_editor_property('Rules'):
        line={'Shop':'필요한 것이 있으면 천천히 살펴보세요.','Evolution':'검에 잠든 힘을 깨울 준비가 되었나요?','Shrine':'머물러 쉬게나. 짐을 내려놓으렴.'}[example]
        rule=unreal.ARDialogueRule();rule.id='FacilityWelcome';rule.event='열기';rule.priority=1;rule.lines=[line]
        custom=[rule]
        if example=='Evolution':
            for family,text in [('SealedCaliburn','그 검의 봉인을 한 겹 걷어낼게요.'),('Caliburn','기사왕의 검에 잠든 마지막 힘을 깨울게요.')]:
                rule=unreal.ARDialogueRule();rule.id='Welcome'+family;rule.event='열기';rule.priority=2;rule.lines=[text]
                condition=unreal.ARDialogueCondition();condition.value=unreal.ARDialogueValue.WEAPON;condition.number=1
                condition.item=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family)
                group=unreal.ARDialogueConditionGroup();group.conditions=[condition];rule.groups=[group];custom.append(rule)
        d.set_editor_property('Rules',custom);changed.append('Dialogue.Rules')
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    assert unreal.EditorAssetLibrary.save_loaded_asset(bp,False),path
    rows.append(dict(asset=path,fields=changed,before=before,after=hashlib.sha256(file.read_bytes()).hexdigest(),backup=str(target)))
(O/'existing-npc-connection.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print('Connected:',rows)
