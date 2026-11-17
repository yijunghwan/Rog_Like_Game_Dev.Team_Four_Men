"""Reuse the tested modular facility importer for the Evolution child assets only."""
from pathlib import Path
import json,os,unreal

spec=Path(os.environ['AR_FACILITY_SPEC'])
data=json.loads(spec.read_text(encoding='utf-8'))
assert data['facility']=='Evolution' and data['npc_kind']=='Lake' and data['room_kind']==7
assert data['engine_tiles']==[13,23] and len(data['footprints'])==55
source_path=Path(unreal.Paths.project_dir())/'Scripts/MapDelivery/import_approved_shop.py'
source=source_path.read_text(encoding='utf-8')
changes={"assert facility in ['Shop','Shrine']":"assert facility in ['Shop','Shrine','Evolution']",
         "label='상점' if facility=='Shop' else '성소'":"label={'Shop':'상점','Shrine':'성소','Evolution':'강화소'}[facility]"}
for before,after in changes.items():
    assert source.count(before)==1,'Importer contract changed: '+before
    source=source.replace(before,after)
exec(compile(source,str(source_path),'exec'),globals())
