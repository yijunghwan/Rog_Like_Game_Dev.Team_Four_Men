"""Point current authoring, tests and guides at existing Content/Game/Maps."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
mapping={'/Game/MAPS/'+old:'/Game/Game/Maps/'+new for old,new in {
    'LevelTestXY':'Main/LevelTestXY','BP_RoomManager':'System/BP_RoomManager',
    'BP_RoomBase_XY':'Rooms/BP_RoomBase_XY','BP_RoomBase':'Rooms/BP_RoomBase',
    'NewPaperTileMap':'Rooms/NewPaperTileMap','Door/':'Rooms/Door/',
    'E_Direction':'System/E_Direction','E_RoomType':'System/E_RoomType'}.items()}
files=['Scripts/MapDelivery/create_room_runtime.py','Scripts/MapDelivery/repair_layout_origins.py','Scripts/MapDelivery/test_room_runtime_pie.py','Scripts/MapDelivery/test_map_contracts_pie.py','Scripts/MapDelivery/test_map_movement_pie.py','Source/Action_RogueLikeEditor/Private/Tests/ARMapRuntimeTestLibrary.cpp','Docs/Guides/environment/MAP_CONTENT_CREATION_GUIDE_KO.html','Docs/AI/AI전용.md','Docs/Map/0.4.0/README.md','Docs/Map/0.4.0/IMPLEMENTATION_STATUS_KO.md']
for name in files:
    path=ROOT/name;text=path.read_text(encoding='utf8')
    for old,new in sorted(mapping.items(),key=lambda pair:-len(pair[0])):text=text.replace(old,new)
    text=text.replace('/Game/MAPS','/Game/Game/Maps')
    for obj in ['BP_RoomBase_XY','BP_RoomBase']:text=text.replace("ROOT+'/"+obj,"ROOT+'/Rooms/"+obj)
    text=text.replace("ROOT+'/BP_RoomManager","ROOT+'/System/BP_RoomManager")
    text=text.replace('콘텐츠 → MAPS → LevelTestXY','콘텐츠 → Game → Maps → Main → LevelTestXY').replace('콘텐츠/MAPS','콘텐츠/Game/Maps')
    text=text.replace('MAPS_WORKSPACE_AND_MOVEMENT_KO.md','GAME_MAPS_LAYOUT_KO.md')
    if name.endswith('AI전용.md'):
        text=text.replace('│  ├─ Maps/                        이전 맵 자료 보존','│  ├─ Maps/                        현재 본편 맵·방 BP·층/방 DA·배치·시설')
        text=text.replace('├─ Content/MAPS/                   현재 맵·방 BP·층/방 DA·배치·시설\n','')
    path.write_text(text,encoding='utf8')
print('Current tools, fixtures and guides use Content/Game/Maps; main level is Main/LevelTestXY.')
