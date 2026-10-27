"""Move the active authoring/test/doc entry points to /Game/MAPS. No asset writes."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
files=['Scripts/MapDelivery/create_room_runtime.py','Scripts/MapDelivery/repair_layout_origins.py','Scripts/MapDelivery/test_room_runtime_pie.py','Scripts/MapDelivery/test_map_contracts_pie.py','Scripts/MapDelivery/test_map_movement_pie.py','Source/Action_RogueLikeEditor/Private/Tests/ARMapRuntimeTestLibrary.cpp','Docs/Guides/environment/MAP_CONTENT_CREATION_GUIDE_KO.html']
for name in files:
    p=ROOT/name;text=p.read_text(encoding='utf8')
    text=text.replace('/Game/Game/Maps','/Game/MAPS').replace('/Game/Map/','/Game/MAPS/').replace('/Game/LevelTestXY','/Game/MAPS/LevelTestXY')
    if name.endswith('test_map_movement_pie.py'):
        text=text.replace("arg('MapMovementName','original')","arg('MapMovementName','maps')")
        text=text.replace("if MAP=='/Game/MAPS/LevelTestXY':","if MAP=='/Game/LevelTestXY':")
    if name.endswith('MAP_CONTENT_CREATION_GUIDE_KO.html'):
        text=text.replace('콘텐츠 브라우저의 <strong>모두 → 콘텐츠</strong>에서 <code>LevelTestXY</code>를 검색해도 됩니다.','콘텐츠 브라우저의 <strong>콘텐츠 → MAPS → LevelTestXY</strong>를 엽니다. 같은 이름의 원본 레벨과 경로를 구분하세요.')
        marker='<p class="note" id="maps-workspace"><strong>현재 제작 루트는 /Game/MAPS입니다.</strong> 레벨·방 BP·DA·배치·시설 자료가 이 폴더 아래에 있습니다. 기존 맵은 보존하며 새 제작은 콘텐츠/MAPS에서 진행합니다. <a href="../../Map/0.4.0/MAPS_WORKSPACE_AND_MOVEMENT_KO.md">이동 수정·폴더 구성 기록</a></p>'
        if 'id="maps-workspace"' not in text:text=text.replace('<article id="start">',marker+'<article id="start">',1)
    p.write_text(text,encoding='utf8')
print('Active tools, test fixtures and guide now use /Game/MAPS')
