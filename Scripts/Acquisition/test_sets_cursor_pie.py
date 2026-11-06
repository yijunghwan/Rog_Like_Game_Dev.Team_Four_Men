"""Rendered UI acceptance: actual set items, live tiers, screen cursor & real clicks.
All gameplay fixtures are transient. Never saves maps, styles, stats or item assets.
"""
from pathlib import Path
import json,os,sys,unreal
P=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(P/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
D=unreal.ARRunDescriptionLibrary
evidence={'captures':[],'tiers':[]}


def appearance(menu,label):
    c=h.state['player'].get_component_by_class(unreal.ARRunUIComponent)
    value,is_menu=c.get_pixel_cursor_style()
    h.ck(c.is_pixel_cursor_installed(),label+' 커서 실제 연결')
    h.ck(is_menu==menu,label+' 화면 종류')
    expected='T_Cursor_RoyalGem_32' if menu else 'T_Cursor_Aim_32'
    xy=(5,5) if menu else (16,16)
    h.ck(value.image.get_name()==expected and (value.hotspot.x,value.hotspot.y)==xy,label+' 이미지·기준점')
    h.ck(value.pixel_scale==int(os.environ.get('AR_CURSOR_EXPECTED_SCALE','2')),label+' 승인 표시 배율')
    h.ck(value.display_width==(48 if menu else 0),label+' 승인 표시 너비')
    if menu:h.ck(value.animate_clicks and abs(value.click_duration-.18)<.0001,label+' 클릭 연출 설정 보존')
    return value


def capture(name,root):
    point=unreal.Vector2D(800,400) if name=='WorldAim' else unreal.Vector2D(120,80)
    h.ck(h.H.move_pointer(root,point),'포인터 실제 이동 '+name)
    h.ck(h.H.prepare_cursor_capture(),'촬영 환경 커서 표시 '+name)
    yield .3
    rect=h.H.get_pixel_cursor_paint_rect(h.state['player']);mouse=h.H.get_pointer_screen_position()
    current,menu=h.state['player'].get_component_by_class(unreal.ARRunUIComponent).get_pixel_cursor_style()
    size=current.display_width or 32*current.pixel_scale
    scale=size/32
    h.ck(abs(rect.z-size)<.1 and abs(rect.w-size)<.1,'실제 Slate 커서 표시크기 '+name)
    h.ck(abs(rect.x+current.hotspot.x*scale-mouse.x)<1 and abs(rect.y+current.hotspot.y*scale-mouse.y)<1,'실제 커서 클릭 기준점 '+name)
    h.shot(os.environ.get('AR_UI_RUN_NAME','SetsCursor')+'_'+name)
    pc=unreal.GameplayStatics.get_player_controller(h.state['world'],0)
    evidence['captures'].append({'name':name,'pointer_viewport':str(pc.get_mouse_position()),'root_rect':str(h.H.get_widget_rect(root)),
                                'cursor_rect':str(rect),'pointer_screen':str(mouse),'capture_origin':str(h.H.get_capture_origin(h.state['player'].get_component_by_class(unreal.ARRunUIComponent).get_root() or root))})
    yield .2


def acquire(index,active=False):
    kind='Active' if active else 'Passive'
    path=f'/Game/Game/Objects/Items/Relics/{kind}/N{index:03}/Data/DA_Relic_N{index:03}'
    da=unreal.load_asset(path);h.ck(bool(da),'실제 유물 DA '+str(index))
    load=h.state['player'].get_loadout_component();pending=load.begin_loadout_acquisition(da)
    item,status=load.commit_loadout_acquisition(pending.token)
    h.ck(bool(item) and status.result==unreal.ARRequestResult.SUCCESS,'실제 유물 장착 '+str(index))
    return item


def rich_set():
    left=h.named(f.root(),'LeftColumn')
    return next(x for x in h.descendants(left) if isinstance(x,unreal.ARRunRichText) and '공성 세트' in str(x.get_text()))


def inspect_tier(count):
    p=h.state['player'];text=str(rich_set().get_text())
    h.ck(D.get_equipped_tag_count(p,'Set.S07')==count,'실제 장착 집계 '+str(count))
    h.ck(f'<강조>{count}</>' in text,'상세 화면 장착 개수 '+str(count))
    for tier in (2,4):
        color='세트활성' if count>=tier else '세트미활성'
        h.ck(f'<{color}>{tier}개 효과:' in text,f'{count}개 장착 / {tier}단계 색상')
    h.ck('<세트 태그=' not in text and '<세트개수' not in text,'조건 문법 원문이 화면에 노출되지 않음')
    evidence['tiers'].append({'count':count,'rich_text':text})


def suite():
    p=h.state['player'];w=h.state['world'];ui=p.get_ui_manager_component();c=p.get_component_by_class(unreal.ARRunUIComponent);load=p.get_loadout_component()
    yield from f.settled()
    aspect=float(os.environ.get('AR_UI_TEST_CAMERA_ASPECT','0'))
    camera=p.get_top_down_camera();camera.set_editor_property('constrain_aspect_ratio',aspect>0)
    if aspect>0:camera.set_editor_property('aspect_ratio',aspect)
    p.set_max_passive_relic_count(20)
    yield .5
    appearance(False,'월드 플레이')
    pc=unreal.GameplayStatics.get_player_controller(w,0)
    old_show=pc.get_editor_property('show_mouse_cursor')
    old_default=pc.get_editor_property('default_mouse_cursor')
    old_current=pc.get_editor_property('current_mouse_cursor')
    hud=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunHUDWidget,False)[0]
    yield from capture('WorldAim',hud)
    items=[acquire(16)];yield .2
    h.ck(ui.open_screen(unreal.ARUIScreen.INVENTORY,p).result==unreal.ARRequestResult.SUCCESS,'실제 인벤토리 열기')
    yield .3;appearance(True,'인벤토리')
    root=c.get_root();slot=next(x for x in h.slots(root) if h.gid(x.get_instance_id())==h.gid(items[0].get_instance_id()))
    aim=p.get_aim_direction();yield from h.click(slot);yield .2
    inspect_tier(1);yield from capture('Set1_Inactive',h.named(root,'LeftColumn'))
    for index in (17,18,19):
        items.append(acquire(index));yield .3;inspect_tier(len(items))
    helper=unreal.load_class(None,'/Game/Game/Objects/Items/Relics/Passive/N016/Runtime/BP_Relic_N016_Set.BP_Relic_N016_Set_C')
    actors=unreal.GameplayStatics.get_all_actors_of_class(w,helper)
    h.ck(bool(actors) and any(a.get_editor_property('Level')==4 for a in actors),'실제 세트 BP도4개 단계')
    yield from capture('Set4_AllActive',h.named(root,'LeftColumn'))
    before=unreal.GameplayStatics.get_time_seconds(w);yield .2
    h.ck(not unreal.GameplayStatics.is_game_paused(w) and unreal.GameplayStatics.get_time_seconds(w)>before,'인벤토리 세계 시간 유지')
    h.ck(p.get_aim_direction().distance(aim)<.001,'UI 커서가 실제 플레이어 조준을 변경하지 않음')
    for item in reversed(items[1:]):
        status=load.destroy_owned_relic(item.get_instance_id(),unreal.ARLoadoutItemKind.PASSIVE_RELIC)
        h.ck(status is not None and status.result==unreal.ARRequestResult.SUCCESS,'장착 해제 실제 처리');yield .3
        inspect_tier(D.get_equipped_tag_count(p,'Set.S07'))
    yield from capture('Set1_AfterRemoval',h.named(root,'LeftColumn'))
    passive=acquire(3);active=acquire(4,True);yield .3
    h.ck(D.get_equipped_tag_count(p,'set.s02')==2,'세트에 실제 장착 액티브 포함')
    status=load.destroy_owned_relic(active.get_instance_id(),unreal.ARLoadoutItemKind.ACTIVE_RELIC)
    h.ck(status is not None and status.result==unreal.ARRequestResult.SUCCESS,'액티브 실제 해제');yield .2
    h.ck(D.get_equipped_tag_count(p,' Set.S02 ')==1,'액티브 제거 시 세트 개수 즉시 감소')
    yield from h.key('Escape');appearance(True,'상세 Esc 후 인벤토리')
    yield from h.key('Escape');appearance(False,'인벤토리 닫기')
    # The original controller continues to own visibility, cursor type, aim and capture.
    h.ck(pc.get_editor_property('show_mouse_cursor')==old_show and pc.get_editor_property('default_mouse_cursor')==old_default and pc.get_editor_property('current_mouse_cursor')==old_current,'컨트롤러 커서/입력 설정 보존')
    style=c.get_editor_property('Style');saved_menu=style.get_editor_property('menu_cursor');old_enabled=style.get_editor_property('use_pixel_cursors')
    # Unreal struct properties are live views. Keep an independent value for restore.
    old_menu=unreal.ARRunCursorStyle(image=saved_menu.image,hotspot=unreal.Vector2D(saved_menu.hotspot.x,saved_menu.hotspot.y),pixel_scale=saved_menu.pixel_scale,display_width=saved_menu.display_width,animate_clicks=saved_menu.animate_clicks,click_duration=saved_menu.click_duration)
    try:
        style.set_editor_property('use_pixel_cursors',False);yield .2
        h.ck(not c.is_pixel_cursor_installed(),'설정 끄면 기존 커서로 반환')
        style.set_editor_property('use_pixel_cursors',True);yield .2;appearance(False,'설정 재활성')
        h.ck(ui.open_screen(unreal.ARUIScreen.INVENTORY,p).result==unreal.ARRequestResult.SUCCESS,'스타일 교체 검사 화면')
        yield .2
        changed=unreal.ARRunCursorStyle(image=style.get_editor_property('aim_cursor').image,hotspot=unreal.Vector2D(16,16),pixel_scale=2)
        style.set_editor_property('menu_cursor',changed);yield .2
        actual,menu=c.get_pixel_cursor_style()
        h.ck(menu and actual.image==changed.image and actual.pixel_scale==2 and actual.hotspot==changed.hotspot,'스타일 이미지·기준점·크기 변경 즉시 반영')
        h.H.move_pointer(c.get_root(),unreal.Vector2D(200,150));h.H.prepare_cursor_capture();yield .3
        rect=h.H.get_pixel_cursor_paint_rect(p);mouse=h.H.get_pointer_screen_position()
        h.ck(abs(rect.z-64)<.1 and abs(rect.w-64)<.1,'스타일2배 실제64픽셀')
        h.ck(abs(rect.x+32-mouse.x)<1 and abs(rect.y+32-mouse.y)<1,'스타일2배 클릭 기준점 보존')
        changed.set_editor_property('display_width',48)
        style.set_editor_property('menu_cursor',changed);yield .3
        rect=h.H.get_pixel_cursor_paint_rect(p);mouse=h.H.get_pointer_screen_position()
        h.ck(abs(rect.z-48)<.1 and abs(rect.w-48)<.1,'이미지 그대로 너비만 변경 시48픽셀 즉시 반영')
        h.ck(abs(rect.x+24-mouse.x)<1 and abs(rect.y+24-mouse.y)<1,'너비만 변경해도 클릭 기준점 유지')
    finally:
        style.set_editor_property('menu_cursor',old_menu);style.set_editor_property('use_pixel_cursors',old_enabled)
        c.force_close()
    yield .3;appearance(False,'스타일 복구 후 월드')
    for kind in ('Shop','Evolution','Shrine'):
        npc=f.spawn(kind);yield from f.open_f(npc);appearance(True,kind)
        yield from capture('NPC_'+kind,h.named(f.root(),'FacilityPage'))
        yield from h.key('I');appearance(True,kind+' 내부 인벤토리')
        h.ck(f.root().is_inventory_page() and unreal.GameplayStatics.is_game_paused(w),'NPC 내부 인벤토리·시간정지 유지')
        yield from h.key('Escape');appearance(True,kind+' 인벤토리 복귀')
        yield from f.close();appearance(False,kind+' 종료')
        npc.set_map_actor_active(False)
    # Existing reward pipeline; no world pause or unintended payout while navigating.
    session=unreal.new_object(unreal.ARRewardSessionComponent,outer=p);h.state['cursor_reward_probe']=session
    settings=unreal.ARRewardChestSettings();settings.skip_gold=unreal.ARMoneyRange(minimum=7,maximum=7)
    group=unreal.ARRewardGroupDefinition();group.kind=unreal.ARRewardKind.GOLD
    group.selection=unreal.ARWeightedChoice(id='CursorProbeGold',weight=1)
    group.gold=unreal.ARMoneyRange(minimum=5,maximum=5);settings.groups=[group]
    session.set_editor_property('settings',settings)
    money=p.get_acquisition_component().get_money()
    h.ck(c.open_reward(session,93),'실제 보상 선택 화면')
    yield .3;appearance(True,'보상 선택')
    h.ck(not unreal.GameplayStatics.is_game_paused(w),'보상 선택 중 세계 시간 유지')
    yield from capture('Reward',h.named(c.get_root(),'RewardCards'))
    yield from h.key('I');appearance(True,'보상 내부 인벤토리')
    yield from h.key('Escape');appearance(True,'보상 복귀')
    c.force_close();yield .3;appearance(False,'보상 강제 종료')
    h.ck(not session.get_session().completed and p.get_acquisition_component().get_money()==money,'검사 보상 무지급·결과 보존')
    evidence['camera_rect']=str(h.H.get_camera_rect(hud))
    (h.O/(os.environ.get('AR_UI_RUN_NAME','SetsCursor')+'-evidence.json')).write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')


h.suite=suite
