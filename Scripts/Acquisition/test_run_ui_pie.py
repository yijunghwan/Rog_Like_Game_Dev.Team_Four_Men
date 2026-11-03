"""Actual PIE UI checks. Test objects/values are transient and no map/DA is saved."""
import gc,json,os,time,traceback
from pathlib import Path
import unreal

P=Path(unreal.Paths.project_dir()).resolve()
O=P/'Saved/AcquisitionUI_20261102';O.mkdir(exist_ok=True)
state={'phase':'waiting','start':time.monotonic(),'checks':[],'deadline':0,'busy':False}
Level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
Q=unreal.MapFacilityEditorTestLibrary
H=unreal.ARRunUIAuthoringLibrary
K=unreal.ARMapRuntimeTestLibrary
def write_result(result):
    text=json.dumps(result,ensure_ascii=False,indent=2)
    (O/'ui_pie_result.json').write_text(text,encoding='utf-8')
    (O/(os.environ.get('AR_UI_RUN_NAME','UI_PIE')+'-result.json')).write_text(text,encoding='utf-8')

def ck(value,name):
    state['checks'].append({'name':name,'ok':bool(value)})
    if not value:raise AssertionError(name)

def shot(name):
    Q.capture_screen(str(O/(name+'.png')))
    c=state['player'].get_component_by_class(unreal.ARRunUIComponent)
    root=c.get_root()
    if not root or not root.is_in_viewport():
        roots=unreal.WidgetLibrary.get_all_widgets_of_class(state['world'],unreal.ARRunHUDWidget,False)
        root=roots[0] if roots else None
    if root:
        r=H.get_widget_rect(H.find_named_widget(root,'ScreenCanvas'))
        (O/(name+'-rect.json')).write_text(json.dumps([r.x,r.y,r.z,r.w]),encoding='utf-8')
def gid(value):return unreal.GuidLibrary.conv_guid_to_string(value)
def named(root,name):
    value=H.find_named_widget(root,name);ck(value is not None,'화면 요소 '+name);return value
def key(name):
    ck(Q.send_key(name,True),'화면 키 누름 '+name);yield .06
    Q.send_key(name,False);yield .25
def click(widget,right=False):
    for _ in range(20):
        area=H.get_widget_rect(widget)
        if area.z>1 and area.w>1:break
        yield .05
    ck(H.click_widget(widget,'RightMouseButton' if right else 'LeftMouseButton'),'실제 마우스 '+widget.get_name());yield .3
def descendants(widget):
    yield widget
    if isinstance(widget,unreal.PanelWidget):
        for child in widget.get_all_children():yield from descendants(child)
def slots(root):return [w for w in descendants(named(root,'RightColumn')) if isinstance(w,unreal.ARRunItemSlot)]

def give(p,index,active=False):
    item=H.give_probe_relic(p,index,active,unreal.load_asset('/Game/Game/UI/Art/T_service_stat'))
    ck(bool(item),'검사 유물 실제 등록')
    return item

def suite():
    w=state['world'];p=state['player'];runtime=state['runtime'];ui=p.get_ui_manager_component()
    for _ in range(150):
        if runtime.get_current_host() and not runtime.is_busy():break
        yield .1
    state['initial_pickups']=len(unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARLoadoutItemPickup))
    c=p.get_component_by_class(unreal.ARRunUIComponent);ck(c is not None and c.get_editor_property('enabled'),'픽셀 플레이어 새 UI 연결')
    ck(p.get_max_passive_relic_count()==3,'1층 패시브 한도3')
    money=unreal.ARStatModifierSpec();money.stat_type=unreal.ARStatType.MONEY;money.operation=unreal.ARStatModifierOperation.PERMANENT_FLAT
    money.value=137-p.get_acquisition_component().get_money()
    _,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,money);ck(ok,'실제 Money137 설정')
    weapon=unreal.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur');ck(bool(weapon),'실제 엑스칼리버 정의')
    l=p.get_loadout_component();pending=l.begin_loadout_acquisition(weapon)
    equipped,status=l.commit_loadout_acquisition(pending.token)
    ck(bool(equipped) and status.result==unreal.ARRequestResult.SUCCESS,'실제 엑스칼리버 장착')
    for family,main_count,resource_count in [('SealedCaliburn',2,0),('Caliburn',2,1),('Excalibur',3,1)]:
        definition=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family)
        pending=l.begin_loadout_acquisition(definition);current,status=l.commit_loadout_acquisition(pending.token)
        ck(bool(current) and status.result==unreal.ARRequestResult.SUCCESS,'실제 무기 교체 '+family);yield .3
        hud=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunHUDWidget,False)
        ck(len(hud)==1,'교체 후 HUD 하나 '+family)
        ck(len(named(hud[0],'SkillStrip').get_all_children())==main_count,'사용 가능한 메인 스킬·미장착 액티브 숨김 '+family)
        ck(len(named(hud[0],'ResourceSkillStrip').get_all_children())==resource_count,'사용 가능한 전용 스킬 '+family)
        ck(current.get_editor_property('Effects').get_editor_property('StateWidget') is None,'중복 무기 UI 없음 '+family)
        if family=='Excalibur':equipped=current
    state['initial_pickups']=len(unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARLoadoutItemPickup))
    ck(Q.set_mouse_capture_mode(w,2),'게임 입력 캡처 준비')
    yield .3
    shot('UI01_HUD');yield .25
    ck(K.input_player_key(w,'I',True),'I 입력');yield .1
    K.input_player_key(w,'I',False);yield .4
    root=c.get_root();ck(root is not None and ui.is_screen_open(),'I로 실제 인벤토리 열기')
    ck('137' in str(named(root,'MoneyValue').get_text()),'실제 골드 표시')
    ck(not unreal.GameplayStatics.is_game_paused(w),'인벤토리는 세계 시간 진행')
    before=p.get_actor_location();t=unreal.GameplayStatics.get_time_seconds(w)
    K.input_player_key(w,'W',True);yield .35;K.input_player_key(w,'W',False)
    ck(p.get_actor_location().distance(before)<1,'인벤토리 중 이동 차단')
    ck(unreal.GameplayStatics.get_time_seconds(w)>t+.1,'인벤토리 중 게임 시간 경과')
    frozen_aim=p.get_aim_direction()
    weapon_slot=next(s for s in slots(root) if gid(s.get_instance_id())==gid(equipped.get_instance_id()))
    yield from click(weapon_slot)
    ck('엑스칼리버' in str(named(root,'LeftColumn').get_all_children()[0].get_text()),'실제 무기 상세 설명으로 전환')
    ck(p.get_aim_direction().distance(frozen_aim)<.001,'UI 마우스가 실제 플레이어 조준을 바꾸지 않음')
    yield from key('Escape');ck(ui.is_screen_open(),'상세에서 Esc는 인벤토리 유지')
    shot('UI02_Inventory');yield .25
    yield from key('Escape');ck(not ui.is_screen_open(),'Esc 인벤토리 닫기')
    yield .1;ck(Q.get_mouse_capture_mode(w)==2,'입력 캡처 복원')
    p.set_max_passive_relic_count(20)
    items=[give(p,i+1) for i in range(20)];active=give(p,101,True);second_active=give(p,102,True)
    yield .3
    hud=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunHUDWidget,False)
    ck(len(hud)==1,'새 HUD 하나만 유지')
    ck(len(named(hud[0],'SkillStrip').get_all_children())==5,'평타 제외 무기3개·액티브2개 HUD')
    ck(len(named(hud[0],'ResourceSkillStrip').get_all_children())==1,'Q는 전용 자원 옆에 별도 표시')
    rt=l.get_equipped_weapon()
    ck(rt.get_editor_property('Effects').get_editor_property('StateWidget') is None,'새 플레이어는 기존 무기 HUD를 중복 생성하지 않음')
    rt.call_method('PublishUIState')
    tags={str(unreal.GameplayTagLibrary.get_tag_name(s.state_id)) for s in rt.get_item_ui_states()}
    ck('Item.State.Excalibur.Lightning' in tags and 'Item.State.Excalibur.MagicSwords' in tags,'전용 자원은 무기에서 공용 표시값으로 제공')
    shot('UI01b_HUD5');yield .25
    ck(ui.open_screen(unreal.ARUIScreen.INVENTORY,p).result==unreal.ARRequestResult.SUCCESS,'인벤토리 재열기');yield .4
    root=c.get_root();rendered=[s for s in slots(root) if unreal.GuidLibrary.is_valid_guid(s.get_instance_id())]
    ck(len(rendered)==len(p.get_loadout_component().get_loadout_inventory()),'20개 패시브와 액티브 전체 UI 목록 생성')
    scroll=next(s for s in descendants(named(root,'RightColumn')) if isinstance(s,unreal.ScrollBox))
    area=H.get_widget_rect(root);target=H.get_widget_rect(scroll)
    fit=min(area.z/1920,area.w/1080)
    point=unreal.Vector2D(960+(target.x+target.z*.5-area.x-area.z*.5)/fit,540+(target.y+target.w*.5-area.y-area.w*.5)/fit)
    ck(Q.scroll_design_point(root,point,-5),'실제 목록 스크롤 입력');yield .3
    ck(scroll.get_scroll_offset()>0,'화면 아래 유물까지 스크롤 가능')
    scroll.set_scroll_offset(0);yield .3
    ids=c.get_passive_order();inventory_before=p.get_loadout_component().get_loadout_inventory()
    source_id=gid(ids[-1]);inventory_first=gid(inventory_before[0].instance_id)
    ck(c.reorder_passive(ids[-1],ids[0]),'표시 순서 변경 요청');yield .3
    state['order_probe']={'wanted':source_id,'actual':gid(c.get_passive_order()[0]),'source_after':gid(ids[-1])}
    ck(gid(c.get_passive_order()[0])==source_id,'표시 순서 갱신')
    ck(gid(p.get_loadout_component().get_loadout_inventory()[0].instance_id)==inventory_first,'표시 변경이 장착 등록 순서를 변경하지 않음')
    shot('UI03_Inventory20');yield .25
    active_slot=next(s for s in slots(root) if gid(s.get_instance_id())==gid(active.get_instance_id()))
    yield from click(active_slot,True)
    ck(named(root,'ConfirmPanel').get_visibility()==unreal.SlateVisibility.VISIBLE,'액티브 우클릭 파괴 확인')
    yield from key('Escape')
    ck(len(p.get_loadout_component().get_loadout_inventory())==len(inventory_before),'파괴 취소는 소유 유지')
    active_slot=next(s for s in slots(root) if gid(s.get_instance_id())==gid(active.get_instance_id()))
    yield from click(active_slot,True)
    confirm=named(root,'ConfirmContent');buttons=[w for w in confirm.get_all_children() if isinstance(w,unreal.Button)]
    yield from click(buttons[1])
    ck(len(p.get_loadout_component().get_loadout_inventory())==len(inventory_before)-1,'파괴 최종 확인 후 실제 제거')
    ck(len(unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARLoadoutItemPickup))==state['initial_pickups'],'파괴가 월드 픽업을 추가하지 않음')
    c.force_close();yield .25
    chest=unreal.new_object(unreal.ARRewardSessionComponent,outer=p)
    settings=unreal.ARRewardChestSettings();group=unreal.ARRewardGroupDefinition();weighted=unreal.ARWeightedChoice();weighted.id='Gold'
    group.selection=weighted;group.kind=unreal.ARRewardKind.GOLD
    group.gold=unreal.ARMoneyRange(minimum=10,maximum=20);settings.groups=[group];settings.skip_gold=unreal.ARMoneyRange(minimum=7,maximum=7)
    chest.set_editor_property('settings',settings);state['chest']=chest
    luck=unreal.ARStatModifierSpec();luck.stat_type=unreal.ARStatType.LUCK;luck.operation=unreal.ARStatModifierOperation.PERMANENT_FLAT;luck.value=10-p.get_stats_component().get_base_stat(unreal.ARStatType.LUCK)
    unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,luck)
    ck(c.open_reward(chest,812),'실제 상자 선택 컴포넌트 화면 열기');yield .4
    root=c.get_root();first=chest.get_session();money_before=p.get_acquisition_component().get_money()
    ck(len(first.cards)==3 and first.rerolls_remaining==2,'3카드·행운 리롤권 표시 데이터')
    shot('UI04_Reward');yield .25
    yield from key('I');ck(root.is_inventory_page(),'보상 중 I 인벤토리 페이지')
    ck(not chest.get_session().completed and p.get_acquisition_component().get_money()==money_before,'인벤토리 열람이 스킵/지급하지 않음')
    yield from key('Escape');ck(not root.is_inventory_page() and ui.is_screen_open(),'Esc 보상으로 복귀')
    yield from click(H.find_reward_button(root,0,True));after=chest.get_session()
    ck(after.rerolls_remaining==1 and after.cards[0].revision==1,'한 칸 리롤 실제 버튼')
    ck(gid(after.cards[1].card_id)==gid(first.cards[1].card_id) and after.cards[1].gold==first.cards[1].gold,'다른 카드 결과 유지')
    c.force_close();yield .3
    ck(not chest.get_session().completed and p.get_acquisition_component().get_money()==money_before,'강제 닫기 무지급')
    ck(c.open_reward(chest,999),'상자 재열기');yield .3
    ck(chest.get_session().rerolls_remaining==1,'재열기 리롤 보존')
    actions=named(c.get_root(),'PageActions');yield from click(actions.get_all_children()[0])
    ck(chest.get_session().completed and not ui.is_screen_open(),'정상 넘기기 완료·화면 정리')
    ck(p.get_acquisition_component().get_money()==money_before+7,'확정 스킵 골드 한 번 지급')

def finish(ok,error=None):
    state.update(phase='ending',success=ok,error=error);Level.editor_request_end_play()

def tick(dt):
    if state['busy']:return
    if state['phase']=='ending':
        if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
            if 'cleanup_at' not in state:
                state['cleanup_at']=time.monotonic();return
            if time.monotonic()-state['cleanup_at']<1:return
            result={k:v for k,v in state.items() if k in ('success','error','checks','order_probe')}
            write_result(result)
            unreal.unregister_slate_post_tick_callback(callback)
            state.clear();gc.collect();unreal.SystemLibrary.collect_garbage()
            unreal.EditorPythonScripting.set_keep_python_script_alive(False)
        return
    state['busy']=True
    try:
        if time.monotonic()-state['start']>210:raise TimeoutError('UI PIE timeout')
        w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not w:return
        if state['phase']=='waiting':
            p=unreal.GameplayStatics.get_player_character(w,0)
            cls=unreal.load_class(None,'/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C')
            managers=unreal.GameplayStatics.get_all_actors_of_class(w,cls)
            if not p or not managers:return
            state.update(world=w,player=p,runtime=managers[0].get_component_by_class(unreal.ARMapRuntimeComponent),phase='testing',suite=suite(),initial_pickups=len(unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARLoadoutItemPickup)))
        if time.monotonic()<state['deadline']:return
        state['deadline']=time.monotonic()+next(state['suite'])
    except StopIteration:finish(True)
    except Exception:finish(False,traceback.format_exc())
    finally:state['busy']=False

try:
    unreal.SystemLibrary.execute_console_command(None,'Slate.bAllowNotifications 0')
    unreal.EditorLoadingAndSavingUtils.load_map(os.environ.get('AR_UI_TEST_MAP','/Game/Game/Maps/Main/LevelTestXY'))
    callback=unreal.register_slate_post_tick_callback(tick)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    if os.environ.get('AR_UI_TEST_WIDTH'):
        assert H.request_play_window(int(os.environ['AR_UI_TEST_WIDTH']),int(os.environ['AR_UI_TEST_HEIGHT']))
    else:Level.editor_request_begin_play()
except Exception:
    write_result({'success':False,'error':traceback.format_exc()})
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
