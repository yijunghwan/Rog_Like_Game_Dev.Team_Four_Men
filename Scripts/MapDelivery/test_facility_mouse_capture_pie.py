import json,time,traceback
from pathlib import Path
import unreal
out=Path(unreal.Paths.project_saved_dir())/'NpcMouseDiagnosis_20261028'/'capture_probe.json'
state={'phase':'waiting','start':time.monotonic(),'checks':[],'events':[],'deadline':0}
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);Q=unreal.MapFacilityEditorTestLibrary
foxcls=unreal.load_class(None,'/Game/Game/Maps/Facilities/BP_FoxFacility.BP_FoxFacility_C')
def ck(ok,name):
    state['checks'].append({'name':name,'ok':bool(ok)})
    if not ok:raise AssertionError(name)
def mode(label):
    value=Q.get_mouse_capture_mode(state['world']);state['events'].append({'step':label,'capture_mode':value});return value
def open_npc(npc):
    p=state['player'];p.get_interaction_component().refresh_interaction_candidate()
    ck(p.get_interaction_component().get_current_candidate()==npc,'NPC 상호작용 대상')
    unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],'F',True);yield .1
    unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],'F',False);yield .2
    ck(p.get_ui_manager_component().is_screen_open(),'F로 NPC UI 열기')
def suite():
    w=state['world'];p=state['player'];r=state['runtime'];ui=p.get_ui_manager_component()
    for _ in range(100):
        if r.get_current_host() and not r.is_busy():break
        yield .1
    npc=unreal.ARMapRuntimeTestLibrary.spawn_probe_actor(w,foxcls,unreal.Transform(location=unreal.Vector(-250,0,0)))
    ck(bool(npc),'상점 NPC 생성')
    loc=npc.get_actor_location();loc.x+=100;loc.z=p.get_actor_location().z
    p.set_actor_location(loc,False,True);yield .3
    state['headless_initial']=mode('헤드리스 초기값')
    ck(Q.set_mouse_capture_mode(w,2),'프로젝트의 정상 게임 캡처 설정 재현')
    original=mode('게임 설정');ck(original==2,'게임 캡처 설정은 최초 클릭 전달')
    yield from open_npc(npc);mode('NPC 화면 열림')
    npc.close_presentation();yield .2
    ck(not ui.is_screen_open() and not unreal.GameplayStatics.is_game_paused(w),'NPC 창 닫힘')
    result=mode('NPC 직접 닫기 후');state['first_result']=result
    ck(result==original,'NPC 직접 닫기 후 최초 클릭 전달 설정 유지')
    yield from open_npc(npc)
    ui.close_current_screen();yield .2
    state['external_result']=mode('UI 관리자에서 닫은 후')
    ck(state['external_result']==original,'외부 UI 종료 후 최초 클릭 전달 설정 유지')
    ck(Q.set_mouse_capture_mode(w,3),'다른 캡처 설정 준비')
    yield from open_npc(npc);npc.close_presentation();yield .2
    state['custom_result']=mode('사용자 지정 캡처 설정 복원')
    ck(state['custom_result']==3,'기존에 지정한 다른 캡처 방식 복원')
    ck(Q.set_mouse_capture_mode(w,2),'기본 설정으로 복귀')
    yield from open_npc(npc);npc.close_presentation()
    status=ui.open_screen(unreal.ARUIScreen.INVENTORY,None)
    ck(status.result==unreal.ARRequestResult.SUCCESS,'다른 UI 즉시 열기')
    ck(Q.set_mouse_capture_mode(w,4),'다른 UI의 캡처 설정')
    yield .25
    state['other_ui_result']=mode('다른 UI 열려 있을 때')
    ck(state['other_ui_result']==4,'다른 UI의 캡처 방식을 덮어쓰지 않음')
    ui.close_current_screen();yield .2
    ck(Q.set_mouse_capture_mode(w,2),'독립 입력 변경 검사 전 초기 설정')
    yield from open_npc(npc);npc.close_presentation()
    ck(Q.set_mouse_capture_mode(w,4),'다른 시스템의 입력 설정')
    yield .2
    ck(mode('다른 시스템이 설정 변경')==4,'다른 시스템의 입력 설정을 덮어쓰지 않음')
    ck(Q.set_mouse_capture_mode(w,2),'진화 NPC 검사 전 초기 설정')
    lakecls=unreal.load_class(None,'/Game/Game/Maps/Facilities/BP_LakeFacility.BP_LakeFacility_C')
    lake=unreal.ARMapRuntimeTestLibrary.spawn_probe_actor(w,lakecls,unreal.Transform(location=unreal.Vector(-250,300,0)))
    ck(bool(lake),'진화 NPC 생성')
    loc=lake.get_actor_location();loc.x+=100;loc.z=p.get_actor_location().z
    p.set_actor_location(loc,False,True);yield .25
    yield from open_npc(lake);lake.close_presentation();yield .2
    ck(mode('진화 NPC 닫은 후')==2,'진화 NPC 종료 후 클릭 전달 설정 유지')
    yield from open_npc(lake);lake.destroy_actor();yield .3
    ck(not ui.is_screen_open() and not unreal.GameplayStatics.is_game_paused(w),'NPC 제거 시 창과 일시정지 정리')
    ck(mode('NPC 제거 후')==2,'NPC 제거 시에도 클릭 전달 설정 유지')
def finish(ok,error=None):
    if state['phase']=='ending':return
    state.update(phase='ending',success=ok,error=error);level.editor_request_end_play()
def tick(dt):
    if state.get('busy'):return
    if state['phase']=='ending':
        if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
            state['phase']='done';out.write_text(json.dumps({k:v for k,v in state.items() if k in ('success','error','checks','events','headless_initial','first_result','external_result','custom_result','other_ui_result')},ensure_ascii=False,indent=2),encoding='utf8');unreal.unregister_slate_post_tick_callback(callback);unreal.SystemLibrary.quit_editor()
        return
    state['busy']=True
    try:
        if time.monotonic()-state['start']>150:raise RuntimeError('PIE timeout')
        w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not w:return
        if state['phase']=='waiting':
            managers=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.load_class(None,'/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C'))
            p=unreal.GameplayStatics.get_player_character(w,0)
            if not managers or not p:return
            state.update(world=w,player=p,runtime=managers[0].get_component_by_class(unreal.ARMapRuntimeComponent),phase='testing',suite=suite())
        if time.monotonic()<state['deadline']:return
        state['deadline']=time.monotonic()+next(state['suite'])
    except StopIteration:finish(True)
    except Exception:finish(False,traceback.format_exc())
    finally:state['busy']=False
try:
    unreal.EditorLoadingAndSavingUtils.load_map('/Game/Game/Maps/Main/LevelTestXY')
    callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorPythonScripting.set_keep_python_script_alive(True);level.editor_request_begin_play()
except Exception:
    out.write_text(json.dumps({'success':False,'error':traceback.format_exc()},ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
