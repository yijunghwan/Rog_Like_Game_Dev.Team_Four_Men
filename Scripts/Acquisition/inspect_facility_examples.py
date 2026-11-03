"""Fresh-process read/compile of saved service examples; no asset saving."""
from pathlib import Path
import json,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/NPCServices_20261103';ROOT='/Game/Game/Maps/Facilities/Services'
print('\n'.join((P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]))
result=[]
for name,kind in [('BP_ServiceShop_Example',unreal.MapFacilityKind.SHOP),('BP_ServiceEvolution_Example',unreal.MapFacilityKind.EVOLUTION),('BP_ServiceShrine_Example',unreal.MapFacilityKind.SHRINE)]:
    bp=unreal.load_asset(ROOT+'/'+name);assert bp
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    assert 'ERROR' not in str(bp.get_editor_property('Status')).upper()
    cls=unreal.load_class(None,ROOT+'/'+name+'.'+name+'_C');cdo=unreal.get_default_object(cls)
    s=cdo.get_editor_property('Services');d=cdo.get_editor_property('Dialogue');cfg=s.get_editor_property('Settings')
    assert cdo.get_editor_property('Kind')==kind and s.get_outer()==cdo and d.get_outer()==cdo
    assert d.get_editor_property('Definition') and len(d.get_editor_property('Definition').get_editor_property('Rules'))==8
    if kind==unreal.MapFacilityKind.SHOP:assert len(cfg.groups)==7 and cfg.offer_count==6
    result.append({'asset':ROOT+'/'+name,'groups':len(cfg.groups),'title':str(s.get_editor_property('Title')),'portrait':bool(s.get_editor_property('Portrait')),'compiled':True})
(O/'saved-example-validation.json').write_text(json.dumps({'success':True,'examples':result},ensure_ascii=False,indent=2),encoding='utf-8')
print('Saved examples verified:',result)
