"""Exercise saved Designer templates through real inventory/NPC/reward input.
Saved-asset probes are opt-in; the host runner restores the exact pre-test file after exit.
All gameplay fixtures and balances are transient.
"""
from pathlib import Path
import sys,json,copy,os,unreal as u
sys.path.insert(0,str(Path(u.Paths.project_dir())/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
import build_designer_views as recipes
probe_path,probe_parent,probe_original=recipes.PARTS['shrine']
probe_tree=copy.deepcopy(probe_original)
def edit_probe(n):
    if n.get('name')=='Money':n['font']=8;n['rect']=[439,53,132,18]
    for child in n.get('children',[]):edit_probe(child)
edit_probe(probe_tree)
asset_probe=os.environ.get('AR_UI_ALLOW_ASSET_PROBE')=='1'
if asset_probe:assert h.H.build_designer_view(probe_path,probe_parent,json.dumps(probe_tree,ensure_ascii=False),True)
original_write_result=h.write_result
def restore_and_write(result):
    restored=not asset_probe or h.H.build_designer_view(probe_path,probe_parent,json.dumps(probe_original,ensure_ascii=False),True)
    result['designer_asset_restored']=bool(restored)
    if not restored:result.update(success=False,error='Designer probe restore failed')
    original_write_result(result)
h.write_result=restore_and_write

def find(view,name):return h.named(view,name)
def text(view,name):return str(find(view,name).get_text())
def suite():
    yield from f.settled()
    p=h.state['player'];w=h.state['world'];ui=p.get_ui_manager_component();c=p.get_component_by_class(u.ARRunUIComponent)
    style=c.get_editor_property('Style')
    h.ck(style.get_editor_property('use_designer_views'),'저장된 Designer 경로 사용')
    mapping=style.get_editor_property('designer_parts')
    h.ck(len(mapping)>=30,'NPC·인벤토리·보상·HUD·커서·설명창 실제 에셋 연결')
    h.Q.focus_viewport();yield .3
    h.ck(ui.open_screen(u.ARUIScreen.INVENTORY,p).result==u.ARRequestResult.SUCCESS,'실제 UIManager 인벤토리 열기');yield .3
    root=c.get_root();h.ck(root.get_class().get_name()=='WBP_RunScreen_C','실제 WBP 런 화면 생성')
    h.ck(any(v.get_class().get_name()=='WBP_CharacterSummary_C' for v in h.descendants(root)),'저장된 캐릭터 요약 부품')
    h.shot('Designer_Inventory');yield .1
    stats=find(root,'StatList');row=stats.get_all_children()[3]
    yield from h.click(find(row,'Action'));h.ck('공격력' in text(root,'Title'),'스탯 클릭 실제 상세 전환')
    yield from h.key('Escape');h.ck(root.is_inventory_page(),'상세에서 인벤토리 복귀')
    yield from h.key('Escape')
    h.shot('Designer_HUD_Empty');yield .15
    load=p.get_loadout_component();definition=u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur')
    pending=load.begin_loadout_acquisition(definition);equipped,status=load.commit_loadout_acquisition(pending.token)
    h.ck(bool(equipped),'실제 엑스칼리버 HUD 연결')
    h.give(p,8871,True);h.give(p,8872,True);yield .5
    hud=u.WidgetLibrary.get_all_widgets_of_class(w,u.ARRunHUDWidget,False)[0]
    h.ck(len(find(hud,'SkillStrip').get_all_children())==5,'Designer HUD 무기3·액티브2')
    h.ck(len(find(hud,'ResourceSkillStrip').get_all_children())==1,'Designer HUD Q 전용 표시')
    h.shot('Designer_HUD_Full');yield .15
    for family in ['SealedCaliburn','Caliburn','Excalibur']:
        definition=u.load_asset('/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family)
        pending=load.begin_loadout_acquisition(definition);equipped,status=load.commit_loadout_acquisition(pending.token);h.ck(bool(equipped),'무기 교체 '+family);yield .25
        cells=find(hud,'SkillStrip').get_all_children();inputs=[text(v,'Input') for v in cells]
        h.ck(inputs[-2:]==['E','R'] and inputs[0]=='RMB','무기 교체 후 스킬·액티브 순서 유지 '+family)
    p.set_max_passive_relic_count(20)
    passives=[h.give(p,8890+i) for i in range(20)];yield .2
    h.ck(ui.open_screen(u.ARUIScreen.INVENTORY,p).result==u.ARRequestResult.SUCCESS,'인벤토리 조작 검사 열기');yield .3
    root=c.get_root();inventory_before=load.get_loadout_inventory()
    h.ck(len([v for v in h.slots(root) if u.GuidLibrary.is_valid_guid(v.get_instance_id())])==len(inventory_before),'20개 패시브·무기·액티브 모두 표시')
    yield from h.click(next(v for v in h.slots(root) if h.gid(v.get_instance_id())==h.gid(load.get_equipped_weapon().get_instance_id())))
    h.ck('엑스칼리버' in text(root,'Name'),'장착 무기 클릭 상세 설명');yield from h.key('Escape')
    passive_slot=next(v for v in h.slots(root) if h.gid(v.get_instance_id())==h.gid(passives[0].get_instance_id()))
    yield from h.click(passive_slot,True)
    h.ck(find(root,'ConfirmPanel').get_visibility()==u.SlateVisibility.COLLAPSED,'패시브 우클릭에는 버리기 확인창 없음')
    active_id=next(i.instance_id for i in load.get_loadout_inventory() if i.kind==u.ARLoadoutItemKind.ACTIVE_RELIC)
    active_slot=next(v for v in h.slots(root) if h.gid(v.get_instance_id())==h.gid(active_id))
    yield from h.click(active_slot,True);h.ck(find(root,'ConfirmPanel').get_visibility()==u.SlateVisibility.VISIBLE,'액티브 우클릭 확인창')
    yield from h.click(find(root,'DiscardCancel'));h.ck(len(load.get_loadout_inventory())==len(inventory_before),'버리기 취소는 소유 유지')
    active_slot=next(v for v in h.slots(root) if h.gid(v.get_instance_id())==h.gid(active_id))
    yield from h.click(active_slot,True);yield from h.click(find(root,'DiscardConfirm'))
    h.ck(len(load.get_loadout_inventory())==len(inventory_before)-1,'최종 확인에서만 실제 액티브 제거')
    ids=c.get_passive_order();first=h.gid(ids[-1]);h.ck(c.reorder_passive(ids[-1],ids[0]),'패시브 표시 순서 변경');yield .2
    h.ck(h.gid(c.get_passive_order()[0])==first and h.gid(load.get_loadout_inventory()[0].instance_id)==h.gid(inventory_before[0].instance_id),'표시 순서만 변경하고 장착 등록 순서는 유지')
    scroll=find(root,'PassiveScroll');area=h.H.get_widget_rect(root);target=h.H.get_widget_rect(scroll);fit=min(area.z/1920,area.w/1080)
    point=u.Vector2D(960+(target.x+target.z*.5-area.x-area.z*.5)/fit,540+(target.y+target.w*.5-area.y-area.w*.5)/fit)
    h.ck(h.Q.scroll_design_point(root,point,-5),'패시브 목록 실제 스크롤');yield .3
    h.ck(scroll.get_scroll_offset()>0,'20개 패시브 스크롤 영역 유지')
    c.force_close();yield .2
    f.setstat(u.ARStatType.MONEY,5000)
    for kind in ['Shop','Evolution','Shrine']:
        npc=f.spawn(kind);s=f.service(npc)
        yield from f.open_f(npc)
        root=c.get_root();page=find(root,'FacilityPage')
        portrait=find(root,'FacilityPortrait');brush=portrait.get_editor_property('brush');area=h.H.get_widget_rect(portrait)
        h.ck(brush.resource_object is not None and area.z>8 and area.w>8,'NPC 초상화 이미지·실제 표시 영역 '+kind)
        h.ck(page.get_outer().get_outer().get_class().get_name()=='WBP_NPC_'+kind+'_C','실제 NPC Designer 페이지 '+kind)
        h.shot('Designer_'+kind);yield .12
        if kind=='Shrine' and asset_probe:
            money=find(root,'Money');rect=money.get_editor_property('slot').get_position()
            h.ck(abs(money.get_editor_property('font').size-6)<.001 and rect==u.Vector2D(439,53),'저장·컴파일한 Designer 글꼴/좌표가 실제 NPC에 반영')
        # Font/position modified as a Designer would be must survive both value refresh and result.
        money=find(root,'Money');before=money.get_editor_property('font');font=money.get_editor_property('font');font.size=8;money.set_font(font)
        slot=money.get_editor_property('slot');pos=slot.get_position();changed=u.Vector2D(pos.x-3,pos.y+2);slot.set_position(changed)
        for i in range(6):f.setstat(u.ARStatType.MONEY,f.money()+1);yield .04
        h.ck(find(root,'Money')==money and money.get_editor_property('font').size==8 and slot.get_position()==changed,'C++ 값 갱신이 Designer 글꼴/위치를 덮지 않음 '+kind)
        h.H.move_pointer(find(root,'FacilityClose'),u.Vector2D(4,4));yield .1
        yield from h.key('I');h.ck(root.is_inventory_page(),'NPC 인벤토리 연결 '+kind)
        yield from h.key('Escape');h.ck(not root.is_inventory_page(),'NPC 복귀 '+kind)
        yield from f.close()
    chest=u.new_object(u.ARRewardSessionComponent,outer=p);h.state['chest']=chest
    settings=u.ARRewardChestSettings();group=u.ARRewardGroupDefinition();selection=u.ARWeightedChoice();selection.id='Gold';group.selection=selection;group.kind=u.ARRewardKind.GOLD;group.gold=u.ARMoneyRange(minimum=10,maximum=20);settings.groups=[group];settings.skip_gold=u.ARMoneyRange(minimum=7,maximum=7);chest.set_editor_property('settings',settings)
    f.setstat(u.ARStatType.LUCK,10);before=f.money()
    h.ck(c.open_reward(chest,812),'실제 보상 선택 열기');yield .4
    first=chest.get_session();h.ck(len(first.cards)==3 and first.rerolls_remaining==2,'저장된 보상 카드3·리롤2')
    h.shot('Designer_Reward');yield .15
    yield from h.key('I');h.ck(c.get_root().is_inventory_page(),'보상에서 인벤토리 열람');yield from h.key('Escape')
    yield from h.click(h.H.find_reward_button(c.get_root(),0,True));after=chest.get_session()
    h.ck(after.rerolls_remaining==1 and after.cards[0].revision==1,'한 칸 리롤 버튼 실제 처리')
    h.ck(h.gid(after.cards[1].card_id)==h.gid(first.cards[1].card_id) and after.cards[1].gold==first.cards[1].gold,'다른 보상 칸 보존')
    c.force_close();yield .2;h.ck(f.money()==before and not chest.get_session().completed,'보상 강제 닫기 무지급')
    h.ck(c.open_reward(chest,999),'보상 재열기');yield .2
    h.ck(chest.get_session().rerolls_remaining==1,'재열기 리롤 보존')
    yield from h.click(find(c.get_root(),'Skip'))
    h.ck(chest.get_session().completed and f.money()==before+7 and not ui.is_screen_open(),'정상 스킵 한 번 지급·화면 종료')
h.suite=suite
