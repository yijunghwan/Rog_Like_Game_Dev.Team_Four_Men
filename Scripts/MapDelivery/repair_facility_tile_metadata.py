"""Restore named collision metadata after loading a resized atlas allocation. No pixel edits."""
from pathlib import Path
import json,os,traceback,unreal as u
P=Path(u.Paths.project_dir());data=json.loads(Path(os.environ['AR_FACILITY_SPEC']).read_text(encoding='utf-8'))
assert data['facility'] in ['Shop','Evolution']
O=P/'Saved'/data['run_name']
try:
    ts=u.load_asset('/Game/Game/Maps/FacilityRooms/'+data['facility']+'/Modular/TS_Main')
    md=list(ts.get_editor_property('per_tile_data'));assert len(md)>=data['tile_count']
    for name,i in data['tile_indices'].items():
        m=u.PaperTileMetadata();geo=u.SpriteGeometryCollection();geo.set_editor_property('geometry_type',u.SpritePolygonMode.FULLY_CUSTOM)
        if not name.startswith(('Floor','Ivy')):
            shape=u.SpriteGeometryShape();assert shape.import_text('(ShapeType=Box,BoxSize=(X=32,Y=32),BoxPosition=(X=0,Y=0))')
            geo.set_editor_property('shapes',[shape])
        m.set_editor_property('collision_data',geo);m.set_editor_property('user_data_name',name);md[i]=m
    # Keep the loaded physical slot count (352), including its final unused slot.
    ts.set_editor_property('per_tile_data',md)
    assert u.EditorAssetLibrary.save_loaded_asset(ts,False)
    report={'success':True,'saved':[ts.get_path_name()],'allocated_slots':len(md),'named_slots':len(data['tile_indices']),'pixels_changed':False}
except Exception:report={'success':False,'error':traceback.format_exc()}
(O/'apply_metadata.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('FACILITY_METADATA',report)
u.SystemLibrary.quit_editor()
