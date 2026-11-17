"""Exercise the saved BP's actual floor dispatcher plus the normal stat path in PIE."""
from pathlib import Path
import sys,unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Acquisition'))
import test_run_ui_pie as h
def settled():
    for _ in range(200):
        if not h.state['runtime'].is_busy():return
        yield .05
    raise AssertionError('Floor transition did not settle')
def suite():
    yield from settled()
    p=h.state['player'];r=h.state['runtime'];m=r.get_owner();s=p.get_stats_component()
    stat=unreal.ARStatType.MAX_PASSIVE_RELIC_COUNT
    h.ck(p.get_max_passive_relic_count()==3,'시작 한도 3 / 최초 층에서는 증가 없음')
    h.ck(s.get_base_stat(stat)==3,'플레이어 기본 Stats 값이 한도 원본')
    h.ck(m.get_editor_property('층당_추가_패시브칸')==2,'BP의 편집 가능한 증가량 기본값 +2')
    style=unreal.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle')
    h.ck(str(dict(style.get_editor_property('stat_names'))[stat])=='최대 패시브 유물 수','한국어 스탯 이름')
    h.ck(stat in [x.stat_type for x in s.get_all_final_stat_views()],'인벤토리 일반 스탯 목록 포함')
    spec=unreal.ARStatModifierSpec(stat_type=stat,operation=unreal.ARStatModifierOperation.PERMANENT_FLAT,value=1)
    unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
    h.ck(p.get_max_passive_relic_count()==4,'일반 스탯 노드 Permanent Flat +1')
    h.ck(r.get_floor_number()==1 and len(r.get_layout().rooms)==2,'실제 맵 실행에 임시 두 방 검사 층 사용')
    def to_checkpoint():
        at=r.get_context().room_key.coord
        target=next(x.coord for x in r.get_layout().rooms if x.coord!=at)
        direction=[(0,1),(0,-1),(-1,0),(1,0)].index((target.x-at.x,target.y-at.y))
        h.ck(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'보스방 실제 이동')
        yield from settled();yield .3
        h.ck(r.request_checkpoint_room(r.get_context().room_instance_id).accepted,'중간 점검방 실제 이동')
        yield from settled();yield .2
    yield from to_checkpoint()
    h.ck(p.get_max_passive_relic_count()==4,'일반방·중간방 이동으로는 칸 증가 없음')
    h.ck(r.request_next_floor(r.get_context().room_instance_id).accepted,'실제 다음 층 요청')
    yield from settled();yield .2
    h.ck(r.get_floor_number()==2 and p.get_max_passive_relic_count()==6,'2층 완료 이벤트 → 기본4 +2 =6')
    m.call_method('패시브칸_층변경처리',(2,))
    h.ck(p.get_max_passive_relic_count()==6,'같은 층 중복 알림에 추가 지급 없음')
    yield from to_checkpoint()
    h.ck(p.get_max_passive_relic_count()==6,'재방문·중간방에 중복 증가 없음')
    m.set_editor_property('층당_추가_패시브칸',4)
    h.ck(r.request_next_floor(r.get_context().room_instance_id).accepted,'증가량 변경 후 실제 다음 층 요청')
    yield from settled();yield .2
    h.ck(r.get_floor_number()==3 and p.get_max_passive_relic_count()==10,'BP 수치 변경만으로 3층 +4 =10 / 7개 초과 지원')
    h.ck(s.get_base_stat(stat)==10,'층당 증가는 영구 고정치로 기본 스탯에 누적')
    h.ck(not any(x for x in s.get_all_final_stat_views() if x.stat_type==stat and x.breakdown.flat_total!=0),'층 증가가 별도 중복 보정 기록을 남기지 않음')
    # Restore only transient state; saved player/style/maps stay untouched.
    h.state['capacity_final']=p.get_max_passive_relic_count()
h.suite=suite
# PIE has been requested, but has not begun until the next editor tick. Replace
# only this unsaved editor instance's initial floor, not the saved map or DA.
floor=unreal.ARMapRuntimeTestLibrary.make_contract_floor()
floor.groups[0].candidates[0].room.set_editor_property('use_combat',False)
h.state['floor_fixture']=floor
manager=next(a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
             if a.get_component_by_class(unreal.ARMapRuntimeComponent))
manager.get_component_by_class(unreal.ARMapRuntimeComponent).set_editor_property('initial_floor',floor)
