"""Saved example settings and approved NPC layouts, wide/square camera, real F. No saves."""
from pathlib import Path
import sys,unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
def spawn(name):
    p=h.state['player'];r=h.state['runtime'];w=h.state['world']
    for old in f.fixtures:
        if unreal.SystemLibrary.is_valid(old):old.set_map_actor_active(False)
    path='/Game/Game/Maps/Facilities/Services/'+name
    cls=unreal.load_class(None,path+'.'+name+'_C')
    a=h.K.spawn_probe_actor(w,cls,unreal.Transform(location=r.get_current_host().get_owner().get_actor_location()+unreal.Vector(0,160,p.get_actor_location().z)))
    h.ck(bool(a),'저장된 예제 BP 생성 '+name);a.set_owner(r.get_current_host().get_owner())
    result=r.register_room_actor(r.get_context(),a,'SavedExample'+str(len(f.fixtures)),unreal.ARMapActorRole.NPC,True)
    h.ck(bool(result[0] if isinstance(result,tuple) else result),'예제 방 등록');f.fixtures.append(a);return a
def suite():
    p=h.state['player'];w=h.state['world'];load=p.get_loadout_component()
    yield from f.settled();f.setstat(unreal.ARStatType.MONEY,5000)
    sealed=unreal.load_asset('/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn')
    pending=load.begin_loadout_acquisition(sealed);weapon,status=load.commit_loadout_acquisition(pending.token);h.ck(bool(weapon),'예제 실제 무기 장착')
    h.give(p,8601)
    shop=spawn('BP_ServiceShop_Example');s=f.service(shop)
    h.ck(len(s.get_editor_property('Settings').groups)==7,'저장된7개 상품 그룹을 실제 액터가 상속')
    yield from f.open_f(shop);h.ck(len(s.get_record().offers)==6,'저장 예제의 진열6개')
    h.ck(str(s.get_line())=='필요한 것이 있으면 천천히 살펴보세요.','공유 대사 DA 실제 연결')
    product=next(o for o in s.get_record().offers if o.reward.relic and not o.empty)
    yield from h.click(f.button(str(product.reward.relic.get_editor_property('DisplayName'))))
    unreal.GameplayStatics.get_player_controller(w,0).set_mouse_location(5,5);yield .4
    h.shot('NPCSaved01_Shop');yield .15
    owned=h.named(f.root(),'FacilityOwnedEquipment')
    labels=[str(t.get_text()) for t in h.descendants(owned) if isinstance(t,unreal.TextBlock)]
    h.ck(any('장착 무기' in t for t in labels) and any('액티브 유물' in t for t in labels) and any('패시브' in t for t in labels),'상점 보유 장비를 세 종류로 구분')
    ownedbutton=next(b for b in h.descendants(owned) if isinstance(b,unreal.Button))
    yield from h.click(ownedbutton)
    h.ck(f.root().is_inventory_page() and unreal.GameplayStatics.is_game_paused(w),'보유 무기 클릭은 실제 인벤토리 상세·정지 유지')
    yield from h.key('Escape');yield from h.key('Escape');h.ck(not f.root().is_inventory_page(),'장비 상세·인벤토리에서 NPC로 순서대로 복귀')
    yield from h.click(f.button('구매 '))
    h.ck(str(s.get_line())=='좋은 선택이에요.','구매 성공의 조건 대사 선택')
    copy=[str(t.get_text()) for t in h.descendants(h.named(f.root(),'FacilityPage')) if isinstance(t,unreal.RichTextBlock)]
    h.ck(str(s.get_line()) in copy,'일반 성공 메시지가 NPC 성공 대사를 덮지 않음')
    yield from f.close()
    evo=spawn('BP_ServiceEvolution_Example');s=f.service(evo)
    d=evo.get_editor_property('Dialogue');d.set_editor_property('Definition',None)
    rule=unreal.ARDialogueRule();rule.id='WeaponMatch';rule.event='열기';rule.priority=10;rule.lines=['그 검의 봉인을 한 겹 걷어낼게요.']
    condition=unreal.ARDialogueCondition();condition.value=unreal.ARDialogueValue.WEAPON;condition.item=sealed;condition.number=1
    group=unreal.ARDialogueConditionGroup();group.conditions=[condition];rule.groups=[group];d.set_editor_property('Rules',[rule])
    yield from f.open_f(evo);h.ck(str(s.get_line())=='그 검의 봉인을 한 겹 걷어낼게요.','실제 장착 무기 DA 조건으로 대사 선택')
    h.shot('NPCSaved02_Evolution');yield .15;yield from f.close()
    yield .7
    unreal.ARResourceBlueprintLibrary.try_consume_mana(p,20,unreal.ARSourceInfo())
    unreal.ARResourceBlueprintLibrary.try_consume_stamina(p,20,unreal.ARSourceInfo())
    shrine=spawn('BP_ServiceShrine_Example');yield from f.open_f(shrine);f.hurt(30);yield .1
    h.shot('NPCSaved03_Shrine');yield .15
    yield from f.close()
    cam=p.get_top_down_camera();cam.set_editor_property('constrain_aspect_ratio',True);cam.set_editor_property('aspect_ratio',1.0);yield .5
    yield from f.open_f(shrine)
    page=h.named(f.root(),'FacilityPage');outer=h.H.get_camera_rect(f.root());rect=h.H.get_widget_rect(page)
    h.ck(abs(outer.z/outer.w-1)<.03,'카메라가 실제1:1로 바뀐 것을 실측')
    h.ck(rect.x>=outer.x-.7 and rect.y>=outer.y-.7 and rect.x+rect.z<=outer.x+outer.z+.7 and rect.y+rect.w<=outer.y+outer.w+.7,'정사각 카메라 안에 NPC 페이지 배치')
    h.shot('NPCSaved04_ShrineSquare');yield .15
    yield from h.key('I');h.ck(f.root().is_inventory_page() and unreal.GameplayStatics.is_game_paused(w),'정사각 카메라에서도 NPC 인벤토리 정지 유지')
    yield from h.key('Escape');h.ck(not f.root().is_inventory_page(),'정사각 NPC로 복귀');yield from h.click(f.button('나가기'));h.ck(not p.get_ui_manager_component().is_screen_open() and not unreal.GameplayStatics.is_game_paused(w),'정사각 카메라의 나가기 버튼도 실제 클릭 가능')
h.suite=suite
