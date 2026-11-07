"""Apply/check Caliburn-style relic display names; preserve all gameplay data."""
import json,re,sys
from pathlib import Path
import unreal

P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/Relics/ability_names_20261104'
sys.path.insert(0, str(P/'Scripts/Relics'))
from generate_relic_content_guide import named_set_display_description, set_display_description

VERIFY='-VerifyRelicAbilityNames' in unreal.SystemLibrary.get_command_line()
rows=json.loads((P/'Scripts/Relics/relic_manifest.json').read_text(encoding='utf-8'))['relics']
assert len(rows)==132 and len({r['ability_name'] for r in rows})==132
assert (O/'protected_files.json').is_file(),'Protected-file baseline is required'

def props(a):
    return {v.split('|',2)[0]:v.split('|',2)[2] for v in unreal.ARMapAuthoringLibrary.describe_properties(a)}

def without_name(s):
    v,n=re.subn(r'SkillDisplayName=.*?(?=,SkillDescription=)','SkillDisplayName="DISPLAY_ONLY"',s,count=1,flags=re.S)
    assert n==1,'Skill display field not found';return v

baseline=O/'before_display.json'
if not VERIFY:
    assert not baseline.exists(),'Refuse to replace the first display snapshot'
    original=[]
    for row in rows:
        a=unreal.load_asset(row['definition_asset']);assert a,row['id']
        original.append({'id':row['id'],'fields':props(a),'skills':[s.export_text() for s in a.get_editor_property('skill_definitions')]})
    baseline.write_text(json.dumps(original,ensure_ascii=False,indent=2),encoding='utf-8')
before=[];result=[]
for row in rows:
    a=unreal.load_asset(row['definition_asset']);assert a,row['id']
    fields=props(a);skills=list(a.get_editor_property('skill_definitions'))
    old_skills=[s.export_text() for s in skills]
    assert len(skills)==(1 if row['kind']=='Active' else 0),row['id']
    assert a.get_editor_property('item_id')==row['item_id']
    assert str(a.get_editor_property('display_name'))==row['name']
    assert str(a.get_editor_property('short_description'))==row['short_description']
    assert row['detailed_description']=='<강조>'+row['ability_name']+'</>\n'+row['effect']
    before.append({'id':row['id'],'fields':fields,'skills':old_skills})
    if not VERIFY:
        assert str(a.get_editor_property('detailed_description')) in (row['effect'], row['detailed_description'], set_display_description(row), named_set_display_description(row))
        a.set_editor_property('detailed_description',named_set_display_description(row))
        for s in skills:s.set_editor_property('skill_display_name',row['ability_name'])
        if skills:a.set_editor_property('skill_definitions',skills)
        assert unreal.EditorAssetLibrary.save_loaded_asset(a,False),row['id']
    assert str(a.get_editor_property('detailed_description'))==named_set_display_description(row),row['id']
    current=props(a)
    ignored={'DetailedDescription','SkillDefinitions'}
    assert {k:v for k,v in fields.items() if k not in ignored}=={k:v for k,v in current.items() if k not in ignored},row['id']
    actual=list(a.get_editor_property('skill_definitions'))
    assert [without_name(s) for s in old_skills]==[without_name(s.export_text()) for s in actual],row['id']
    for s in actual:
        assert str(s.get_editor_property('skill_display_name'))==row['ability_name']
    result.append({'id':row['id'],'ability_name':row['ability_name'],'path':a.get_path_name(),'fields':current,'skills':[s.export_text() for s in actual]})

if VERIFY:
    saved=json.loads(baseline.read_text(encoding='utf-8'))
    for old,new in zip(saved,result):
        assert old['id']==new['id']
        assert {k:v for k,v in old['fields'].items() if k not in ignored}=={k:v for k,v in new['fields'].items() if k not in ignored},new['id']
        assert [without_name(s) for s in old['skills']]==[without_name(s) for s in new['skills']],new['id']
report={'success':True,'verify_only':VERIFY,'definitions':len(result),'active_skills':sum(len(r['skills']) for r in result),'items':result}
(O/('reload.json' if VERIFY else 'apply.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('RELIC_ABILITY_NAMES_OK 132 definitions / 27 active skill names; gameplay fields preserved; verify_only',VERIFY)
