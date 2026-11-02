"""Real PIE windows at selected sizes. Fixtures and camera constraints are transient."""
from pathlib import Path
import json,os,sys
import unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/AcquisitionUI_20261102'
sys.path.insert(0,str(P/'Scripts/Acquisition'))
NAME=os.environ.get('AR_UI_RUN_NAME','CameraUI')

def suite():
    s=h.state;w=s['world'];p=s['player'];runtime=s['runtime'];H=h.H;ck=h.ck
    for _ in range(150):
        if runtime.get_current_host() and not runtime.is_busy():break
        yield .1
    c=p.get_component_by_class(unreal.ARRunUIComponent);loadout=p.get_loadout_component()
    camera=p.get_top_down_camera();aspect=float(os.environ.get('AR_UI_TEST_CAMERA_ASPECT','0'))
    camera.set_editor_property('constrain_aspect_ratio',aspect>0)
    if aspect>0:camera.set_editor_property('aspect_ratio',aspect)
    def acquire(path):
        definition=unreal.load_asset(path);ck(bool(definition),'실제 아이템 정의')
        pending=loadout.begin_loadout_acquisition(definition)
        item,status=loadout.commit_loadout_acquisition(pending.token)
        ck(bool(item) and status.result==unreal.ARRequestResult.SUCCESS,'실제 아이템 장착');return item
    weapon=acquire('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur')
    for kind,ids in [('Active',('N083','N084')),('Passive',('N016','N017'))]:
        for item_id in ids:acquire('/Game/Game/Objects/Items/Relics/'+kind+'/'+item_id+'/Data/DA_Relic_'+item_id)
    spec=unreal.ARStatModifierSpec();spec.stat_type=unreal.ARStatType.MONEY;spec.operation=unreal.ARStatModifierOperation.PERMANENT_FLAT
    spec.value=1250-p.get_acquisition_component().get_money();unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
    yield .5
    hud=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunHUDWidget,False)[0]
    width=int(os.environ.get('AR_UI_TEST_WIDTH','1280'));height=int(os.environ.get('AR_UI_TEST_HEIGHT','720'))
    for _ in range(5):
        area=H.get_widget_rect(hud)
        if abs(area.z-width)<3 and abs(area.w-height)<3:break
        ck(H.resize_play_view(hud,width,height),'창 제목줄을 제외한 실제 렌더 크기 설정');yield .7
    area=H.get_widget_rect(hud)
    # Native client borders and float conversion can add two physical pixels.
    (O/(NAME+'_render_size.json')).write_text(json.dumps({'requested':[width,height],'actual':[area.z,area.w]}),encoding='utf-8')
    ck(abs(area.z-width)<3 and abs(area.w-height)<3,'요청한 실제 렌더 크기로 수렴')
    def rect(root,name):return H.get_widget_rect(H.find_named_widget(root,name))
    def capture(page,root):
        origin=H.get_capture_origin(root);v=H.get_camera_rect(root);canvas=rect(root,'ScreenCanvas')
        data={'page':page,'requested':[int(os.environ.get('AR_UI_TEST_WIDTH','1280')),int(os.environ.get('AR_UI_TEST_HEIGHT','720'))],
              'origin':[origin.x,origin.y],'camera':[v.x-origin.x,v.y-origin.y,v.z,v.w],
              'canvas':[canvas.x-origin.x,canvas.y-origin.y,canvas.z,canvas.w]}
        (O/(NAME+'_'+page+'-geometry.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        h.Q.capture_screen(str(O/(NAME+'_'+page+'.png')))
    def hud_geometry(label):
        v=H.get_camera_rect(hud);canvas=rect(hud,'ScreenCanvas');scale=v.w/360
        (O/(NAME+'_layout_debug.json')).write_text(json.dumps({'camera':[v.x,v.y,v.z,v.w],'canvas':[canvas.x,canvas.y,canvas.z,canvas.w],'root':[H.get_widget_rect(hud).x,H.get_widget_rect(hud).y,H.get_widget_rect(hud).z,H.get_widget_rect(hud).w],'scale':h.named(hud,'PixelScale').get_editor_property('user_specified_scale')}),encoding='utf-8')
        ck(max(abs(canvas.x-v.x),abs(canvas.y-v.y),abs(canvas.z-v.z),abs(canvas.w-v.w))<3,label+' HUD가 실제 카메라 영역을 채움')
        hp=rect(hud,'HealthValue');mini=rect(hud,'MiniMap');skills=rect(hud,'SkillStrip')
        ck(abs(hp.x-v.x-40*scale)<3 and abs(hp.y-v.y-13*scale)<3,label+' 체력 좌상단')
        ck(abs(mini.x-v.x-v.z+76*scale)<3 and abs(mini.y-v.y-12*scale)<3,label+' 미니맵 우상단')
        ck(abs(skills.x-v.x-12*scale)<3 and abs(skills.y-v.y-v.w+(84 if v.z/v.w<1.6 else 50)*scale)<3,label+' 스킬 좌하단 반응형')
        return v
    capture('HUD',hud);yield .3
    view=hud_geometry('초기')
    expected=aspect if aspect>0 else int(os.environ.get('AR_UI_TEST_WIDTH','1280'))/int(os.environ.get('AR_UI_TEST_HEIGHT','720'))
    ck(abs(view.z/view.w-expected)<.015,'실제 게임 창/카메라 비율 확인')
    capture('HUD',hud);yield .25
    ck(h.K.input_player_key(w,'I',True),'실제 I 열기');yield .1;h.K.input_player_key(w,'I',False);yield .4
    root=c.get_root();ck(root is not None,'인벤토리 생성')
    def panel_geometry(root,label):
        v=H.get_camera_rect(root);canvas=rect(root,'ScreenCanvas');scale=min(v.z/640,v.w/360)
        ck(abs(canvas.z/canvas.w-640/360)<.005,label+' 시안 종횡비 유지')
        ck(abs(canvas.z-640*scale)<3 and abs(canvas.w-360*scale)<3,label+' 연속 배율로 최대 맞춤')
        ck(abs(canvas.x+canvas.z*.5-v.x-v.z*.5)<3 and abs(canvas.y+canvas.w*.5-v.y-v.w*.5)<3,label+' 카메라 중앙 정렬')
        ck(canvas.x>=v.x-2 and canvas.y>=v.y-2 and canvas.x+canvas.z<=v.x+v.z+2 and canvas.y+canvas.w<=v.y+v.w+2,label+' 화면 잘림 없음')
    panel_geometry(root,'인벤토리')
    preview=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunPlayerPreview,False)[0]
    H.move_pointer(preview,unreal.Vector2D(137,100));yield .2
    capture('Inventory',root);yield .25
    before=p.get_actor_location();h.K.input_player_key(w,'W',True);yield .2;h.K.input_player_key(w,'W',False)
    ck(p.get_actor_location().distance(before)<1,'화면 크기 변경 후에도 인벤토리 이동 차단')
    weapon_slot=next(x for x in h.slots(root) if h.gid(x.get_instance_id())==h.gid(weapon.get_instance_id()))
    yield from h.click(weapon_slot)
    ck('엑스칼리버' in str(h.named(root,'LeftColumn').get_all_children()[0].get_text()),'확대된 화면의 실제 아이템 클릭')
    c.force_close();yield .2
    luck=unreal.ARStatModifierSpec();luck.stat_type=unreal.ARStatType.LUCK;luck.operation=unreal.ARStatModifierOperation.PERMANENT_FLAT
    luck.value=10-p.get_stats_component().get_final_stat(unreal.ARStatType.LUCK);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,luck)
    settings=unreal.ARRewardChestSettings()
    relic=unreal.ARRewardGroupDefinition(kind=unreal.ARRewardKind.RELIC,selection=unreal.ARWeightedChoice(id='Relics',weight=2),gold=unreal.ARMoneyRange(minimum=40,maximum=80))
    reference=unreal.load_asset('/Game/Game/Objects/Items/Relics/Passive/N001/Data/DA_Relic_N001')
    relic.relic_filter=unreal.ARItemTagFilter(type_filter=reference.get_editor_property('item_type_tag'),tags=[list(reference.get_editor_property('additional_tags'))[0]],minimum_matches=1)
    change=unreal.ARStatModifierSpec(stat_type=unreal.ARStatType.ATTACK_POWER,operation=unreal.ARStatModifierOperation.PERMANENT_FLAT,value=8)
    stat=unreal.ARRewardGroupDefinition(kind=unreal.ARRewardKind.STAT,selection=unreal.ARWeightedChoice(id='Attack',weight=1),gold=unreal.ARMoneyRange(minimum=100,maximum=120))
    stat.stat=unreal.ARRewardStatDefinition(reward_id='Attack8',name=unreal.Text('공격력 +8'),description=unreal.Text('이번 판 동안 유지.\n유물 슬롯을\n사용하지 않습니다.'),icon=unreal.load_asset('/Game/Game/UI/Art/T_service_stat'),modifier=change)
    settings.groups=[relic,stat];settings.skip_gold=unreal.ARMoneyRange(minimum=90,maximum=90)
    for seed in range(1,40):
        chest=unreal.new_object(unreal.ARRewardSessionComponent,outer=p);chest.set_editor_property('settings',settings)
        ck(c.open_reward(chest,seed),'실제 보상 열기');cards=chest.get_session().cards
        if any(x.relic for x in cards) and any(x.kind==unreal.ARRewardKind.STAT for x in cards):break
        c.force_close();yield .05
    s['chest']=chest;yield .4;root=c.get_root();panel_geometry(root,'보상')
    H.move_pointer(H.find_named_widget(root,'ScreenCanvas'),unreal.Vector2D(0,0));yield .3
    capture('Reward',root);yield .25
    tokens=chest.get_session().rerolls_remaining
    yield from h.click(H.find_reward_button(root,0,True))
    ck(chest.get_session().rerolls_remaining==tokens-1,'확대된 화면의 실제 리롤 클릭')
    money=p.get_acquisition_component().get_money()
    skip=h.named(root,'PageActions').get_all_children()[0]
    for _ in range(20):
        area=H.get_widget_rect(skip)
        if area.z>1 and area.w>1:break
        yield .05
    area=H.get_widget_rect(skip)
    (O/(NAME+'_skip_debug.json')).write_text(json.dumps({'rect':[area.x,area.y,area.z,area.w],'root_visible':str(root.get_visibility()),'root_on_screen':root.is_in_viewport(),'screen_open':p.get_ui_manager_component().is_screen_open(),'button_visibility':str(skip.get_visibility()),'button_enabled':skip.get_is_enabled()}),encoding='utf-8')
    capture('AfterReroll',root);yield .3
    handled=H.click_widget(skip,'LeftMouseButton');yield .4
    (O/(NAME+'_skip_result.json')).write_text(json.dumps({'mouse_handled':handled,'completed':chest.get_session().completed,'money_before':money,'money_after':p.get_acquisition_component().get_money()}),encoding='utf-8')
    ck(chest.get_session().completed and p.get_acquisition_component().get_money()==money+90,'실제 넘기기·지급·닫기')
    capture('HUD',hud);yield .25
    if not aspect:
        camera.set_editor_property('aspect_ratio',1.0);camera.set_editor_property('constrain_aspect_ratio',True);yield .7
        v=hud_geometry('실행 중 정사각 카메라 전환');ck(abs(v.z/v.w-1)<.005,'실행 중 카메라 검은 여백 제외')
        capture('RuntimeSquare',hud);yield .25
        camera.set_editor_property('constrain_aspect_ratio',False);yield .5;hud_geometry('원래 카메라 복원')
        if int(os.environ.get('AR_UI_TEST_WIDTH','1280'))==1280:
            for _ in range(5):
                area=H.get_widget_rect(hud)
                if abs(area.z-1024)<3 and abs(area.w-768)<3:break
                ck(H.resize_play_view(hud,1024,768),'실행 중 게임 창 크기 변경');yield .7
            v=hud_geometry('실행 중4:3 창 변경');ck(abs(v.z/v.w-4/3)<.005,'실행 중 창 비율 변경 확인')
            capture('RuntimeResize43',hud);yield .25
            ck(p.get_ui_manager_component().open_screen(unreal.ARUIScreen.INVENTORY,p).result==unreal.ARRequestResult.SUCCESS,'크기 변경 뒤 인벤토리 열기');yield .5
            panel_geometry(c.get_root(),'실행 중 크기 변경 뒤 인벤토리');capture('RuntimeResizeInventory',c.get_root());yield .25;c.force_close()

import test_run_ui_pie as h
h.suite=suite
