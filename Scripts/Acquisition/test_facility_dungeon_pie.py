"""Visit the saved dungeon's generated facility rooms; click actual NPC UI. No saves."""
from pathlib import Path
import sys,json,os,unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
results=[]
def note(label,**data):
    results.append(dict(label=label,**data));(h.O/(os.environ['AR_UI_RUN_NAME']+'-visits.json')).write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
def coord(c):return c.x,c.y
def encounter():return h.state['runtime'].get_current_host().get_owner().get_component_by_class(unreal.ARMapEncounterComponent)
def clear():
    for _ in range(100):
        if encounter().get_encounter_state()==unreal.ARMapRoomState.CLEARED:return
        for e in unreal.GameplayStatics.get_all_actors_of_class(h.state['world'],unreal.ARBaseEnemy):
            if not e.get_health_component().is_dead():
                q=unreal.ARCombatDamageRequest()
                for k,v in [('Attacker',h.state['player']),('Target',e),('BaseDamage',1e6),('bGuaranteedHit',True),('bApplyEvasion',False),('bIgnoreDefense',True),('bIgnoreShield',True),('bCanCrit',False),('bApplyOnHitEffects',False),('bApplyGroggyDamage',False),('bApplyAmplification',False)]:q.set_editor_property(k,v)
                unreal.ARCombatBlueprintLibrary.apply_combat_damage(h.state['world'],q)
        yield .1
    raise AssertionError('경로 전투 클리어 실패')
def visit(target):
    r=h.state['runtime'];start=coord(r.get_context().room_key.coord);g={coord(v.coord):[] for v in r.get_layout().rooms}
    for e in r.get_layout().edges:g[coord(e.a)].append(coord(e.b));g[coord(e.b)].append(coord(e.a))
    queue=[start];previous={start:None}
    for c in queue:
        for n in g[c]:
            if n not in previous:previous[n]=c;queue.append(n)
    path=[];c=coord(target)
    while c!=start:path.append(c);c=previous[c]
    for c in reversed(path):
        yield from clear();at=coord(r.get_context().room_key.coord)
        direction=[(0,1),(0,-1),(-1,0),(1,0)].index((c[0]-at[0],c[1]-at[1]))
        h.ck(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'저장 지도의 연결로 실제 방 이동')
        yield from f.settled();yield .3
def weapon():return next(i.definition.get_path_name() for i in h.state['player'].get_loadout_component().get_loadout_inventory() if i.kind==unreal.ARLoadoutItemKind.WEAPON)

def check_npc_placement(a,label):
    npcs=unreal.GameplayStatics.get_all_actors_of_class(h.state['world'],unreal.MapFacilityNPC)
    context=a.get_component_by_class(unreal.ARMapActorContextComponent)
    h.ck(len(npcs)==1,'현재 방에 NPC가 중복 없이 하나 '+label)
    h.ck(a.get_parent_actor() is None,'템플릿 ChildActor가 아닌 독립 NPC '+label)
    h.ck(context is not None and str(context.get_editor_property('LogicalId'))=='Facility_'+label,'방 배치 ID로 NPC 상태 등록 '+label)
def suite():
    p=h.state['player'];w=h.state['world'];r=h.state['runtime'];load=p.get_loadout_component()
    yield from f.settled()
    da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn');q=load.begin_loadout_acquisition(da);load.commit_loadout_acquisition(q.token)
    rooms=[(room.coord,r.get_room_definition_at(room.coord)) for room in r.get_layout().rooms]
    note('rooms',rooms=[(coord(c),d.get_path_name(),str(d.room_kind)) for c,d in rooms])
    for label,kind in [('Shop',unreal.ARMapRoomKind.SHOP),('Evolution',unreal.ARMapRoomKind.EVOLUTION),('Shrine',unreal.ARMapRoomKind.SHRINE)]:
        target=next((c for c,d in rooms if d.room_kind==kind),None)
        fixture=label=='Evolution' and target is None
        if fixture:
            a=f.spawn(label)
            note('evolution_fixture',path=a.get_path_name())
        else:
            h.ck(target is not None,'생성 층에 '+label+' 방이 있음')
            yield from visit(target)
            npcs=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.MapFacilityNPC)
            a=next(a for a in npcs if str(a.get_editor_property('Kind')).split('.')[1].split(':')[0]==label.upper())
        s=f.service(a);context=a.get_component_by_class(unreal.ARMapActorContextComponent)
        h.ck(context is not None,'방별 배치 NPC 문맥 등록 '+label)
        if not fixture:check_npc_placement(a,label)
        f.setstat(unreal.ARStatType.MONEY,0)
        yield from f.open_f(a);h.shot(os.environ['AR_UI_RUN_NAME']+'_'+label);yield .15
        if label=='Shop' and 'After' in os.environ['AR_UI_RUN_NAME']:
            h.ck(len(s.get_record().offers)==6,'원래 생성된 상점의 저장 상품6개')
            yield from f.close();f.setstat(unreal.ARStatType.MONEY,500);yield from f.open_f(a)
            o=next(o for o in s.get_record().offers if o.reward.relic and not o.empty);before=f.money()
            yield from h.click(f.button(str(o.reward.relic.get_editor_property('DisplayName'))));yield from h.click(f.button('구매 '))
            h.ck(f.money()==before-o.price and any(i.definition==o.reward.relic for i in load.get_loadout_inventory()),'던전 상점의 실제 버튼 결제·유물 획득')
            before=f.money();yield from h.click(f.button('상품 리롤'))
            h.ck(f.money()==before-s.get_editor_property('Settings').reroll_base and s.get_record().rerolls==1,'던전 상점 리롤 버튼 결제·재고 변경')
        if label=='Evolution':
            before=weapon();yield from h.click(f.button('무료로 진화'));note('evolution_click',before=before,after=weapon(),result=str(s.get_last_result()));h.ck(weapon()!=before and s.get_record().used,'원래 생성된 NPC에서 버튼 진화 성공')
        elif label=='Shrine':
            yield from f.close();f.hurt(30);yield .1;yield from f.open_f(a)
            before=p.get_ui_manager_component().get_hud_snapshot().health.current
            yield from h.click(f.button('회복 · 무료'))
            h.ck(s.get_record().used and f.money()==0 and p.get_ui_manager_component().get_hud_snapshot().health.current>before,'원래 생성된 성소에서 첫 회복 무료')
            yield from f.close()
            unreal.ARResourceBlueprintLibrary.try_consume_mana(p,20,unreal.ARSourceInfo())
            yield from f.open_f(a)
            h.ck(not f.button('회복 · 100 골드').get_is_enabled(),'골드 부족으로 유료 버튼 비활성')
            h.ck(s.heal().status.result!=unreal.ARRequestResult.SUCCESS and f.money()==0,'유료 회복 결제 실패')
            h.shot(os.environ['AR_UI_RUN_NAME']+'_NoGold');yield .1
            note('poor_heal',result=str(s.get_last_result()),hp=p.get_ui_manager_component().get_hud_snapshot().health.current)
            yield from f.close();f.setstat(unreal.ARStatType.MONEY,100);yield from f.open_f(a)
            yield from h.click(f.button('회복 · 100 골드'))
            h.ck(s.get_record().used and f.money()==0 and p.get_mana_component().get_current()==p.get_mana_component().get_max(),'원래 생성된 성소 버튼으로 100골드 결제·회복')
        note(label,path=a.get_path_name(),owner=str(a.get_owner()),context=str(context),groups=len(s.get_editor_property('Settings').groups),last=str(s.get_last_result()),used=s.get_record().used)
        yield from f.close()
        if fixture:a.set_map_actor_active(False)
    if 'After' in os.environ['AR_UI_RUN_NAME']:
        for label,kind in [('Shop',unreal.ARMapRoomKind.SHOP),('Evolution',unreal.ARMapRoomKind.EVOLUTION),('Shrine',unreal.ARMapRoomKind.SHRINE)]:
            target=next((c for c,d in rooms if d.room_kind==kind),None)
            if target is None:continue
            yield from visit(target)
            a=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.MapFacilityNPC) if str(a.get_editor_property('Kind')).split('.')[1].split(':')[0]==label.upper())
            check_npc_placement(a,label)
            s=f.service(a);yield from f.open_f(a)
            h.ck(s.get_record().rerolls==1 and sum(o.sold for o in s.get_record().offers)==1 if label=='Shop' else s.get_record().used,'원래 던전 재방문 시 재고·이용 기록 보존 '+label)
            yield from h.key('I');h.ck(f.root().is_inventory_page(),'던전 NPC에서 실제 인벤토리 열람 '+label)
            yield from h.key('Escape');h.ck(not f.root().is_inventory_page(),'인벤토리에서 원래 NPC로 복귀 '+label)
            yield from h.click(f.button('나가기'));h.ck(not p.get_ui_manager_component().is_screen_open() and not unreal.GameplayStatics.is_game_paused(w),'실제 나가기 버튼으로 닫기·정지 해제 '+label)
            yield .25
h.suite=suite
