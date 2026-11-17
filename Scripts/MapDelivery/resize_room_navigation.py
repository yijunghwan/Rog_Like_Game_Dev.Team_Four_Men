"""Keep owned test levels navigable across the largest approved room."""
from pathlib import Path
import json,sys,unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from wide_room_layouts import world_size
width,height=world_size(4);required_x,required_y=width*50+250,height*50+250
A=u.get_editor_subsystem(u.EditorActorSubsystem);L=u.get_editor_subsystem(u.LevelEditorSubsystem);rows=[]
for path in ['/Game/Game/Maps/Main/LevelTestXY','/Game/Game/Maps/Variants/L_RoomVariants']:
    assert L.load_level(path)
    bounds=[a for a in A.get_all_level_actors() if isinstance(a,u.NavMeshBoundsVolume)]
    assert bounds,path
    for a in bounds:
        origin,ext=a.get_actor_bounds(False);scale=a.get_actor_scale3d()
        row=dict(level=path,name=a.get_name(),before=[ext.x,ext.y,ext.z])
        a.set_actor_scale3d(u.Vector(scale.x*max(1,required_x/ext.x),scale.y*max(1,required_y/ext.y),scale.z))
        origin,ext=a.get_actor_bounds(False);row['after']=[ext.x,ext.y,ext.z];rows.append(row)
        assert ext.x>=required_x and ext.y>=required_y
    assert L.save_current_level()
out=Path(u.Paths.project_dir())/'Saved/DoubleRooms_20261113';out.mkdir(parents=True,exist_ok=True)
(out/'navigation.json').write_text(json.dumps(rows,indent=2))
print('DOUBLE_NAVIGATION_OK',rows)
