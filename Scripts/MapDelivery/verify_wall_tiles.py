"""Independent border contracts across basic, shaped and facility room hosts.

Check actual cells after every compatible door-mask change, not generator copies.
"""
from pathlib import Path
import json,sys
import unreal as u
P=Path(u.Paths.project_dir());O=P/'Saved/WallAudit_20261113';O.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path(__file__).parent))
from room_variant_layouts import layouts,tiles,entrance_anchors
from wide_room_layouts import world_size
B=u.BlueprintEditorLibrary;A=u.get_editor_subsystem(u.EditorActorSubsystem);R='/Game/Game/Maps'
checks=0;errors=[];records=[]
def ck(ok,label):
    global checks
    checks+=1
    if not ok:errors.append(label)
def index(tm,x,y,layer=0):
    c=u.ARMapRuntimeTestLibrary.read_template_tile(tm,x,y,layer)
    return c.get_editor_property('tile_set'),c.get_editor_property('packed_tile_index')
def rectangular(x,y,w,h):
    if x==0 and y==0:return {20}
    if x==w-1 and y==0:return {21}
    if x==0 and y==h-1:return {22}
    if x==w-1 and y==h-1:return {23}
    if y==0:return {4,8,9,10}
    if y==h-1:return {6,14,15,16}
    if x==0:return {7,17,18,19}
    if x==w-1:return {5,11,12,13}
    return {0,1,2,3}
specs=[dict(name='Base_'+str(k),path=R+'/Rooms/BP_RoomBase_XY',kind=k,dimensions=world_size(k),mask=15) for k in range(9)]
specs += [dict(name=n,path=R+'/Variants/BP_Room_'+n,kind=0,dimensions=r['size'],mask=sum(1<<d for d in r['doors']),shape=r) for n,r in layouts().items()]
specs += [dict(name=n,path=R+'/Rooms/BP_Room_'+n,kind=k,dimensions=world_size(k),mask=15,skin=n) for n,k in [('Shop',3),('Evolution',7),('Shrine',8)]]
for spec in specs:
    actor=A.spawn_actor_from_class(B.generated_class(u.load_asset(spec['path'])),u.Vector())
    kind=type(actor.get_editor_property('CurrentRoomType'));actor.call_method('GenerateRoomTiles',(u.IntPoint(),kind.cast(spec['kind'])))
    tm=actor.get_component_by_class(u.PaperTileMapComponent).get_editor_property('tile_map');w,h=spec['dimensions']
    ck((tm.map_width,tm.map_height)==(w,h),spec['name']+' dimensions')
    layer1=[(x,y) for y in range(h) for x in range(w) if len(tm.get_editor_property('tile_layers'))>1 and index(tm,x,y,1)[0] is not None]
    record=dict(name=spec['name'],size=[w,h],nonempty_second_layer=layer1,masks=0)
    directions=type(actor.get_editor_property('StageExitDirection'))
    if 'shape' in spec:
        expected=tiles(spec['shape']);anchors=entrance_anchors(spec['shape'])
    else:anchors={0:(w//2,0),1:(w//2,h-1),2:(0,h//2),3:(w-1,h//2)}
    for mask in range(16):
        if mask&~spec['mask']:continue
        for d in range(4):actor.call_method('SetDoorEnabled',(directions.cast(d),bool(mask&(1<<d))))
        active={anchors[d] for d in range(4) if mask&(1<<d)}
        for y in range(h):
            for x in range(w):
                ts,actual=index(tm,x,y)
                if (x,y) in active:
                    ck(ts==actor.get_editor_property('DoorTileSet'),str((spec['name'],mask,x,y,'connected door atlas')));continue
                if 'shape' in spec:
                    want=expected[y*w+x]
                    closed_direction=next((d for d,p in spec['shape']['doors'].items() if p==(x,y)),None)
                    if closed_direction is not None:want=[4,6,7,5][closed_direction]
                    ck((actual==want if want>=0 else ts.get_name()=='TS_VariantBlockedVoid'),str((spec['name'],mask,x,y,'shape cell',want,actual)))
                elif 'skin' not in spec:
                    ck(actual in rectangular(x,y,w,h),str((spec['name'],mask,x,y,'wall/floor',sorted(rectangular(x,y,w,h)),actual)))
                elif x in [0,w-1] or y in [0,h-1]:
                    ck(ts.get_name() in ['TS_'+spec['skin'],'TS_'+spec['skin']+'_Closed'],str((spec['name'],mask,x,y,'facility boundary atlas')))
                    if x==0:ck(actual//15==14,str((spec['name'],mask,x,y,'native south edge',actual)))
                    if x==w-1:ck(actual//15==0,str((spec['name'],mask,x,y,'native north edge',actual)))
                    if y==0:ck(actual%15==0,str((spec['name'],mask,x,y,'native west edge',actual)))
                    if y==h-1:ck(actual%15==14,str((spec['name'],mask,x,y,'native east edge',actual)))
        if 'skin' in spec:
            # World corner order corresponds to native screen bottom-left,
            # top-left, bottom-right and top-right of the approved 15x15 atlas.
            for x,y,want in [(0,0,210),(w-1,0,0),(0,h-1,224),(w-1,h-1,14)]:
                ts,actual=index(tm,x,y)
                ck(ts.get_name()=='TS_'+spec['skin'] and actual==want,str((spec['name'],mask,x,y,'original facility corner',want,actual)))
            for d in range(4):
                if not mask&(1<<d):
                    ts,_=index(tm,*anchors[d]);ck(ts.get_name()=='TS_'+spec['skin']+'_Closed',spec['name']+' closed wall '+str(d))
        record['masks']+=1
    records.append(record);A.destroy_actor(actor)
result=dict(success=not errors,checks=checks,error_count=len(errors),errors=errors[:150],rooms=records)
(O/('before-verification.json' if '-WallBaseline' in u.SystemLibrary.get_command_line() else 'saved-verification.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('WALL_TILE_VERIFICATION',result['success'],checks,len(errors))
if '-WallBaseline' not in u.SystemLibrary.get_command_line():assert not errors,errors[:8]
