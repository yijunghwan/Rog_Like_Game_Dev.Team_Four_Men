"""Read freshly saved fixture assets in a new process and verify actual map host excludes deleted IDs."""
from pathlib import Path
import sys,unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Acquisition'))
import test_run_ui_pie as h
def suite():
    r=h.state['runtime'];w=h.state['world']
    for _ in range(150):
        if r.get_current_host() and not r.is_busy():break
        yield .1
    h.ck(r.get_layout().success and len(r.get_layout().rooms)==2,'저장 후 별도 프로세스에서 실제 지도 생성')
    host=r.get_current_host();h.ck(host is not None,'실제 방 호스트 준비')
    h.ck(host.get_marker('Delete') is None,'삭제한 소환점은 실제 소환 위치에 등록되지 않음')
    transform=host.get_marker('Keep');h.ck(transform is not None,'유지한 소환점은 실제 등록')
    h.ck(transform.translation.distance(unreal.Vector(-220,140,15))<.01,'삭제와 함께 저장한 다른 소환점 위치 유지')
    cls=unreal.load_class(None,'/Game/Game/Maps/Layouts/__DeleteTest_20261103/BP_Layout_DeleteChild.BP_Layout_DeleteChild_C')
    layouts=unreal.GameplayStatics.get_all_actors_of_class(w,cls)
    h.ck(len(layouts)==1,'실제 방의 자식 배치 BP 인스턴스 하나')
    actual=layouts[0]
    h.ck({str(c.get_editor_property('MarkerId')) for c in actual.get_components_by_class(unreal.ARMapSpawnPointComponent)}=={'Keep'},'실행 시 삭제 소환점 컴포넌트 제외')
    h.ck({str(c.get_editor_property('PlacementId')) for c in actual.get_components_by_class(unreal.ARMapPlacementComponent)}=={'Keep'},'실행 시 삭제한 상시 배치 컴포넌트 제외')
    targets=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.TargetPoint)
    h.ck(len(targets)==1,'남긴 상시 배치만 실제 생성')
    h.ck(actual.get_editor_property('RootComponent').get_name()=='LayoutOrigin','배치 원점 유지')
    h.ck(h.state['player'].get_health_component().get_current_health()>0,'기존 픽셀 플레이어 정상 시작')
    yield .1
h.suite=suite
