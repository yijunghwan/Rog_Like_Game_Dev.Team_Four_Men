"""Align only unused entry anchors; preserve real doorways and room terrain."""
from pathlib import Path
import sys,json,unreal as u
P=Path(u.Paths.project_dir()).resolve()
sys.path.insert(0,str(Path(__file__).parent))
from room_variant_layouts import layouts,entrance_anchors,tiles
B,E=u.BlueprintEditorLibrary,u.EditorAssetLibrary
ROOT='/Game/Game/Maps/Variants/'
report=[]
helper=u.load_asset(ROOT+'BP_VariantRoomOcclusion')
assert B.compile_blueprint(helper)
# Reload fixes engine-assigned comment GUIDs from the preceding graph edit.
assert E.save_loaded_asset(helper,False)
for name,room in layouts().items():
    if room['family']!='Corner':continue
    bp=u.load_asset(ROOT+'BP_Room_'+name)
    default=u.get_default_object(B.generated_class(bp))
    before=dict(x=list(default.get_editor_property('VariantDoorXs')),y=list(default.get_editor_property('VariantDoorYs')))
    anchors=entrance_anchors(room)
    for direction,point in room['doors'].items():
        assert (before['x'][direction],before['y'][direction])==point
    width,height=room['size'];cells=tiles(room)
    closed=[[4,6,7,5][d] if d in room['doors'] else cells[anchors[d][1]*width+anchors[d][0]] for d in range(4)]
    for key,value in [('VariantDoorXs',[anchors[d][0] for d in range(4)]),
                      ('VariantDoorYs',[anchors[d][1] for d in range(4)]),('VariantClosedCells',closed)]:
        default.set_editor_property(key,value)
    assert B.compile_blueprint(bp)
    assert E.save_loaded_asset(bp,False)
    report.append(dict(room=name,before=before,after=anchors))
out=P/'Saved/RoomVariantMapFix_20261107'
(out/'anchors-applied.json').write_text(json.dumps(dict(success=True,rooms=report),ensure_ascii=False,indent=2),encoding='utf-8')
print('VARIANT_MAP_ANCHORS_OK',len(report))
