"""Rendered acceptance checks for padding, tooltips, rich text and equipped previews.
All fixtures are transient. No map, stats, item or reward asset is saved.
"""
from pathlib import Path
import json, math, os, sys
import unreal
P=Path(unreal.Paths.project_dir()).resolve(); O=P/'Saved/UIReadability_20261102/After'; O.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P/'Scripts/Acquisition'))
evidence={'poses':[], 'text_geometry':[]}

def suite():
    s=h.state; p=s['player']; w=s['world']; H=h.H; ck=h.ck
    for _ in range(150):
        if s['runtime'].get_current_host() and not s['runtime'].is_busy():break
        yield .1
    c=p.get_component_by_class(unreal.ARRunUIComponent); l=p.get_loadout_component()
    aspect=float(os.environ.get('AR_UI_TEST_CAMERA_ASPECT','0'))
    camera_component=p.get_top_down_camera();camera_component.set_editor_property('constrain_aspect_ratio',aspect>0)
    if aspect>0:camera_component.set_editor_property('aspect_ratio',aspect)
    yield .3
    style=unreal.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle')
    ck(len(style.get_editor_property('stat_descriptions'))==54,'54개 스탯 기능 설명 등록')
    p.set_max_passive_relic_count(7)
    for i in range(7):h.give(p,300+i)
    h.give(p,401,True);h.give(p,402,True)
    def shot(name,root):
        origin=H.get_capture_origin(root); rect=H.get_camera_rect(root)
        h.Q.capture_screen(str(O/(name+'.png')))
        (O/(name+'-camera.json')).write_text(json.dumps([rect.x-origin.x,rect.y-origin.y,rect.z,rect.w]),encoding='utf-8')
    def acquire(family):
        da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family)
        ck(len(str(da.get_editor_property('detailed_description')))>150,family+' 플레이어용 긴 설명')
        pending=l.begin_loadout_acquisition(da); item,result=l.commit_loadout_acquisition(pending.token)
        ck(bool(item) and result.result==unreal.ARRequestResult.SUCCESS,family+' 실제 장착')
        return da,item
    da,item=acquire('Excalibur');yield .4
    hud=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunHUDWidget,False)[0]
    nodes=c.get_mini_map().nodes
    ck(any(n.current for n in nodes),'미니맵 실제 현재 방 제공')
    # A room's authored icon must survive a separate current-position marker.
    current=next(n for n in nodes if n.current)
    icon=unreal.load_asset('/Game/Game/UI/Art/T_service_stat')
    current.definition.set_editor_property('mini_map_icon',icon)
    yield .3
    mini=H.find_named_widget(hud,'MiniMap')
    ck(any(x.get_name().startswith('MiniMapCurrentMarker') for x in mini.get_all_children()),'방 아이콘과 별개의 현재 위치 표식')
    ck(any(isinstance(x,unreal.Image) and x.get_editor_property('brush').get_editor_property('resource_object')==icon for x in mini.get_all_children()),'현재 방 커스텀 DA 아이콘 보존')
    shot('HUD',hud);yield .2
    ck(p.get_ui_manager_component().open_screen(unreal.ARUIScreen.INVENTORY,p).result==unreal.ARRequestResult.SUCCESS,'인벤토리 실제 열기');yield .4
    root=c.get_root(); left=H.find_named_widget(root,'LeftColumn'); right=H.find_named_widget(root,'RightColumn')
    camera_rect=H.get_camera_rect(root)
    if aspect>0:ck(abs(camera_rect.z/camera_rect.w-aspect)<.01,'제한 카메라 실제 비율 확인')
    before=p.get_aim_direction()
    for family in ('SealedCaliburn','Caliburn','Excalibur'):
        da,item=acquire(family);yield .4
        preview=next(x for x in left.get_all_children() if isinstance(x,unreal.ARRunPlayerPreview))
        blade=H.find_named_widget(preview,'PreviewBlade'); body=H.find_named_widget(preview,'PreviewBody')
        profile=da.get_editor_property('inventory_preview_pose'); poses=profile.get_editor_property('poses')
        ck(preview.get_editor_property('clipping')==unreal.WidgetClipping.CLIP_TO_BOUNDS_ALWAYS,family+' 미리보기 경계 클리핑')
        size=preview.slot.get_size(); center=unreal.Vector2D(size.x*.5,size.y*.5)
        for direction,pose in enumerate(poses):
            a=math.radians(-90+45*direction)
            ck(H.move_pointer(preview,unreal.Vector2D(center.x+80*math.cos(a),center.y+80*math.sin(a))),'실제 포인터 '+family+str(direction));yield .6
            cell=blade.slot; pos=cell.get_position(); extent=cell.get_size(); pivot=blade.get_editor_property('render_transform_pivot')
            grip=unreal.Vector2D(pos.x+pivot.x*extent.x-center.x,pos.y+pivot.y*extent.y-center.y)
            angle=blade.get_editor_property('render_transform').angle
            delta=(angle-pose.angle_degrees+180)%360-180
            debug={'family':family,'direction':direction,'grip':[grip.x,grip.y],'expected_grip':[pose.grip_offset.x*2,pose.grip_offset.y*2],'angle':angle,'expected_angle':pose.angle_degrees,'body_direction':preview.get_preview_direction(),'preview_rect':str(H.get_widget_rect(preview)),'local_size':[size.x,size.y]}
            (O/'pose_debug.json').write_text(json.dumps(debug,ensure_ascii=False,indent=2),encoding='utf-8')
            # Native desktop cursor rounds to physical pixels; stay below one original dot.
            if abs(grip.x-pose.grip_offset.x*2)>=.75 or abs(grip.y-pose.grip_offset.y*2)>=.75 or abs(delta)>=1:shot('PoseFailure',root);yield .2
            ck(abs(grip.x-pose.grip_offset.x*2)<.75 and abs(grip.y-pose.grip_offset.y*2)<.75 and abs(delta)<1,
               family+str(direction)+' 실제 장착 손잡이·각도 일치')
            ck(cell.get_z_order()==(2 if pose.get_editor_property('bInFront') else 0),family+str(direction)+' 무기 앞뒤 일치')
            evidence['poses'].append({'family':family,'direction':direction,'grip':[grip.x,grip.y],'angle':angle,'layer':cell.get_z_order()})
            if family=='Excalibur':shot('Preview_'+str(direction),root);yield .1
        ck(abs(body.slot.get_size().x-64)<.1 and abs(body.slot.get_size().y-64)<.1,'몸 원본32x32 비율 보존 '+family)
    ck(p.get_aim_direction().distance(before)<.001,'미리보기 조준이 월드 조준에 영향 없음')
    H.move_pointer(root,unreal.Vector2D(15,15));yield .6
    shot('Inventory',root);yield .2
    scale=H.get_widget_rect(H.find_named_widget(root,'ScreenCanvas')).z/640
    scroll=next(x for x in h.descendants(left) if isinstance(x,unreal.ScrollBox))
    buttons=[x for x in h.descendants(scroll) if isinstance(x,unreal.Button)]
    for b in buttons[:7]:
        row=b.get_parent()
        for t in row.get_all_children():
            if not isinstance(t,unreal.TextBlock):continue
            r=H.get_widget_rect(t); desired=t.get_desired_size()
            evidence['text_geometry'].append({'text':str(t.get_text()),'slot_height':r.w/scale,'desired_height':desired.y})
            ck(desired.y*scale<=r.w+1,'스탯 줄 글씨 높이 '+str(t.get_text()))
    passive_scroll=next(x for x in h.descendants(right) if isinstance(x,unreal.ScrollBox))
    passive_cells=[x for x in h.descendants(passive_scroll) if isinstance(x,unreal.ARRunItemSlot)]
    ck(len(passive_cells)==7,'패시브7개 모두 배치')
    ar=H.get_widget_rect(passive_scroll); last=H.get_widget_rect(passive_cells[-1])
    ck(last.y+last.w<=ar.y+ar.w+1,'패시브7개 두 줄 안에 표시')
    # Real Slate hover, with tooltip measured in the same physical camera coordinates.
    ck(H.move_pointer(buttons[3],unreal.Vector2D(80,8)),'스탯 실제 호버');yield 1.4
    tips=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunTooltip,False)
    visible=[t for t in tips if H.is_widget_presented(t) and H.get_widget_rect(t).z>200 and H.get_widget_rect(t).w>5]
    ck(bool(visible),'커스텀 툴팁 실제 표시')
    tip=visible[-1]; rect=H.get_widget_rect(tip); camera=H.get_camera_rect(root)
    (O/'tooltip_debug.json').write_text(json.dumps({'tooltip':str(rect),'camera':str(camera),'visible_tips':len(visible)},ensure_ascii=False,indent=2),encoding='utf-8')
    shot('StatTooltip',root);yield .2
    ck(abs(rect.z-292*scale)<5,'툴팁 확대·카메라 배율 일치')
    ck(rect.x>=camera.x+4 and rect.y>=camera.y+4 and rect.x+rect.z<=camera.x+camera.z-4 and rect.y+rect.w<=camera.y+camera.w-4,'툴팁 화면 가장자리 보정')
    shot('StatTooltip',root);yield .2
    yield from h.click(buttons[3]);yield .2
    rich=[x for x in h.descendants(left) if isinstance(x,unreal.ARRunRichText)]
    ck(any('공격' in str(x.get_text()) for x in rich),'스탯 좌클릭 기능 설명')
    shot('StatDetail',root);yield .2
    yield from h.key('Escape');ck(root.is_inventory_page() and p.get_ui_manager_component().is_screen_open(),'스탯 상세 Esc 한 단계 복귀')
    slot=next(x for x in h.slots(root) if h.gid(x.get_instance_id())==h.gid(item.get_instance_id()))
    yield from h.click(slot)
    rich=[x for x in h.descendants(left) if isinstance(x,unreal.ARRunRichText)]
    ck(any('계승' in str(x.get_text()) for x in rich),'실제 엑스칼리버 큰 상세 설명')
    shot('WeaponDetail',root);yield .2
    # A transient item exercises existing FText fields without changing their DA schema.
    yield from h.key('Escape')
    definition=da
    previous_copy=definition.get_editor_property('detailed_description')
    definition.set_editor_property('detailed_description',unreal.Text('기존 일반 문장 A < B & C\n<화염>화염 강조 문장</> <img id="마법검"/>\n<img id="없는그림"/> <미등록>원문 보존</>'))
    probe_slot=next(x for x in h.slots(root) if h.gid(x.get_instance_id())==h.gid(item.get_instance_id()))
    yield from h.click(probe_slot)
    rich=[x for x in h.descendants(left) if isinstance(x,unreal.ARRunRichText)]
    marked=next(x for x in rich if '기존 일반' in str(x.get_text()))
    text=str(marked.get_text())
    ck('&lt;' in text and '&amp;' in text,'일반 문장 특수기호 보존')
    ck('<화염>' in text and '<img id="마법검"/>' in text,'색상과 인라인 아이콘 마크업')
    ck('없는그림' in text and '&lt;미등록&gt;' in text,'누락 아이콘·미등록 태그 대체')
    ck(marked.get_desired_size().y>30,'아이콘 포함 설명 실제 레이아웃 생성')
    H.move_pointer(root,unreal.Vector2D(15,15));yield .6
    shot('InlineDescription',root);yield .2
    definition.set_editor_property('detailed_description',previous_copy)
    c.force_close();yield .2
    # Long Korean names/body use wrapped title and scrollable body within padded cards.
    settings=unreal.ARRewardChestSettings(); group=unreal.ARRewardGroupDefinition(kind=unreal.ARRewardKind.STAT,selection=unreal.ARWeightedChoice(id='Long',weight=1),gold=unreal.ARMoneyRange(minimum=100,maximum=100))
    group.stat=unreal.ARRewardStatDefinition(reward_id='Long',name=unreal.Text('영구 공격력 강화와 추가 보너스'),description=unreal.Text('<강조>이번 판 동안 유지됩니다.</>\n<img id="강화"/> 공격력 +8\n유물 슬롯을 사용하지 않습니다.\n상세한 설명이 길어져도 카드 안에서 스크롤합니다.'),icon=icon,modifier=unreal.ARStatModifierSpec(stat_type=unreal.ARStatType.ATTACK_POWER,operation=unreal.ARStatModifierOperation.PERMANENT_FLAT,value=8))
    settings.groups=[group]; settings.skip_gold=unreal.ARMoneyRange(minimum=90,maximum=90)
    chest=unreal.new_object(unreal.ARRewardSessionComponent,outer=p);chest.set_editor_property('settings',settings);s['chest']=chest
    ck(c.open_reward(chest,123),'긴 설명 보상 열기');yield .5
    root=c.get_root(); cards=H.find_named_widget(root,'RewardCards')
    for i,frame in enumerate(cards.get_all_children()):
        inner=frame.get_content(); fr=H.get_widget_rect(frame); ir=H.get_widget_rect(inner)
        ck(min(ir.x-fr.x,ir.y-fr.y,fr.x+fr.z-ir.x-ir.z,fr.y+fr.w-ir.y-ir.w)>=6*scale,'카드 테두리+패딩 확보 '+str(i))
        for child in inner.get_all_children():
            r=H.get_widget_rect(child)
            ck(r.x>=ir.x-1 and r.y>=ir.y-1 and r.x+r.z<=ir.x+ir.z+1 and r.y+r.w<=ir.y+ir.w+1,'카드 내용 패딩 내부 '+str(i)+child.get_name())
    H.move_pointer(root,unreal.Vector2D(15,15));yield .6
    shot('RewardLong',root);yield .2
    c.force_close();ck(not chest.get_session().completed,'검사 보상 무지급 정리')
    (O/'evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')

import test_run_ui_pie as h
h.suite=suite
