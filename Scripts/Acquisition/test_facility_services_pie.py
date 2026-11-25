"""Actual NPC F/UI/trades/pause/persistence. Runtime fixtures only; never saves user assets."""
from pathlib import Path
import sys,json,unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Acquisition'))
import test_run_ui_pie as h
fixtures=[]
def money():return h.state['player'].get_acquisition_component().get_money()
def setstat(stat,value):
    p=h.state['player'];s=unreal.ARStatModifierSpec();s.stat_type=stat;s.operation=unreal.ARStatModifierOperation.PERMANENT_FLAT
    s.value=value-p.get_stats_component().get_base_stat(stat);_,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,s);h.ck(ok,'검사 전용 실제 스탯 설정')
def service(npc):return npc.get_editor_property('Services')
def root():return h.state['player'].get_component_by_class(unreal.ARRunUIComponent).get_root()
def button(prefix):
    page=h.named(root(),'FacilityPage')
    for b in h.descendants(page):
        if isinstance(b,unreal.Button):
            labels=[str(t.get_text()) for t in h.descendants(b) if isinstance(t,unreal.TextBlock)]
            if any(t.startswith(prefix) for t in labels):return b
    raise AssertionError('버튼 없음: '+prefix)
def spawn(kind):
    p=h.state['player'];r=h.state['runtime'];w=h.state['world']
    for old in fixtures:
        if unreal.SystemLibrary.is_valid(old):old.set_map_actor_active(False)
    asset={'Shop':'Fox','Evolution':'Lake','Shrine':'Stag'}[kind]
    cls=unreal.load_class(None,f'/Game/Game/Maps/Facilities/BP_{asset}Facility.BP_{asset}Facility_C')
    at=r.get_current_host().get_owner().get_actor_location()+unreal.Vector(0,160,p.get_actor_location().z)
    a=h.K.spawn_probe_actor(w,cls,unreal.Transform(location=at))
    h.ck(bool(a),'실제 NPC BP 생성 '+kind);a.set_owner(r.get_current_host().get_owner())
    accepted=r.register_room_actor(r.get_context(),a,'NPCProbe'+str(len(fixtures)),unreal.ARMapActorRole.NPC,True)
    h.ck(bool(accepted[0] if isinstance(accepted,tuple) else accepted),'NPC 원래 방 등록 '+kind);fixtures.append(a);return a
def open_f(a, *, advance_intro=True):
    p=h.state['player'];w=h.state['world'];ui=p.get_ui_manager_component()
    h.ck(not ui.is_screen_open(),'NPC 열기 전 화면 없음')
    service(a).prepare_assets()
    camera=unreal.GameplayStatics.get_player_camera_manager(w,0)
    pos=a.get_actor_location()+unreal.MathLibrary.get_up_vector(camera.get_camera_rotation())*85
    pos.z=p.get_actor_location().z;p.set_actor_location(pos,False,False)
    h.Q.focus_viewport();h.Q.set_mouse_capture_mode(w,2)
    trace=[]
    for _ in range(900):
        p.get_interaction_component().refresh_interaction_candidate()
        candidate=p.get_interaction_component().get_current_candidate()
        trace.append({'ready':service(a).is_ready(),'candidate':str(candidate)})
        if candidate==a and service(a).is_ready():break
        yield .05
    candidate=p.get_interaction_component().get_current_candidate()
    (h.O/'NPCServices-candidate.json').write_text(json.dumps({'candidate':str(candidate),'npc':str(a),'ready':service(a).is_ready(),'details':service(a).readiness_details(),'can_interact':str(a.can_interact(p)),'player':str(p.get_actor_location()),'at':str(a.get_actor_location()),'trace':trace},ensure_ascii=False,indent=2),encoding='utf-8')
    h.ck(candidate==a,'NPC 실제 F 후보')
    h.K.input_player_key(w,'F',True);yield .08;h.K.input_player_key(w,'F',False);yield .2
    h.ck(ui.is_screen_open() and root() is not None,'F로 새 NPC 화면 열기')
    h.ck(unreal.GameplayStatics.is_game_paused(w),'NPC 화면 세계 시간 정지')
    h.ck(ui.get_current_context()==service(a),'NPC 서비스 문맥 하나만 점유')
    intro = next((w for w in h.descendants(root()) if str(w.get_name()) == 'FacilityIntroPage'), None)
    if intro and advance_intro:
        portrait = h.named(root(), 'FacilityIntroPortrait')
        h.ck(isinstance(portrait, unreal.Image), '인사 화면에 큰 NPC 초상화 표시')
        for _ in range(6):
            if not any(str(w.get_name()) == 'FacilityIntroPage' for w in h.descendants(root())):
                break
            yield from h.key('F')
        h.ck(ui.get_current_context() == service(a) and unreal.GameplayStatics.is_game_paused(w),
             '인사 이후 같은 NPC 서비스 문맥과 게임 정지 유지')
        h.ck(not any(str(w.get_name()) == 'FacilityIntroPage' for w in h.descendants(root())),
             '인사를 넘긴 뒤 서비스 화면 표시')
def close():
    yield from h.key('Escape')
    h.ck(not h.state['player'].get_ui_manager_component().is_screen_open(),'Esc NPC 닫기')
    h.ck(not unreal.GameplayStatics.is_game_paused(h.state['world']),'NPC 닫은 뒤 원래 시간 복원')
def group(name,kind,count=1):
    g=unreal.ARShopGroup();g.id=name;g.name=name;g.kind=kind;g.minimum=count;g.maximum=count;g.weight=1
    g.price=unreal.ARMoneyRange(minimum=10,maximum=20);g.description='검사 상품의 설명입니다.'
    g.icon=unreal.load_asset('/Game/Game/UI/Art/T_service_stat')
    return g
def offer(s,kind):
    settings=s.get_editor_property('Settings')
    ids=[str(g.id) for g in settings.groups if g.kind==kind]
    return next(o for o in s.get_record().offers if str(o.group_id) in ids and not o.sold and not o.empty)
def success(r,label):h.ck(r.status.result==unreal.ARRequestResult.SUCCESS,label)
def settled():
    for _ in range(150):
        if not h.state['runtime'].is_busy():return
        yield .1
    raise TimeoutError('맵 전환 검사 시간 초과')
def suite():
    p=h.state['player'];w=h.state['world'];r=h.state['runtime'];load=p.get_loadout_component()
    yield from settled();setstat(unreal.ARStatType.MONEY,5000)
    shop=spawn('Shop');s=service(shop);settings=s.get_editor_property('Settings')
    g=group('Relic',unreal.ARShopProduct.RELIC,2);f=g.relic_filter
    t=unreal.GameplayTag();t.import_text('(TagName="Item.Type.PassiveRelic")');f.type_filter=t;f.tags=['T3'];g.relic_filter=f
    stat=group('Stat',unreal.ARShopProduct.RANDOM_STAT);st=unreal.ARRewardStatDefinition();st.reward_id='NPCStat';st.name='주문력 강화'
    mod=st.modifier;mod.stat_type=unreal.ARStatType.SPELL_POWER;mod.value=5;st.modifier=mod;stat.stats=[st]
    removal=group('Remove',unreal.ARShopProduct.REMOVAL)
    chest=group('Chest',unreal.ARShopProduct.CHEST);chest.chest_class=unreal.load_class(None,'/Game/Game/Maps/Rewards/BP_RewardChest_Wood.BP_RewardChest_Wood_C')
    gold=group('Gold',unreal.ARShopProduct.RANDOM_GOLD);gold.gold=unreal.ARMoneyRange(minimum=31,maximum=31)
    settings.groups=[g,stat,removal,chest,gold];settings.offer_count=6;settings.reroll_base=7;settings.reroll_step=3;s.set_editor_property('Settings',settings)
    d=shop.get_editor_property('Dialogue');d.set_editor_property('DefaultLine','기본 대사')
    rule=unreal.ARDialogueRule();rule.id='Poor';rule.event='열기';rule.priority=10;rule.lines=['조건 대사 성공']
    cond=unreal.ARDialogueCondition();cond.value=unreal.ARDialogueValue.STAT;cond.stat=unreal.ARStatType.MONEY;cond.compare=unreal.ARDialogueCompare.AT_LEAST;cond.number=100
    cg=unreal.ARDialogueConditionGroup();cg.conditions=[cond];rule.groups=[cg];d.set_editor_property('Rules',[rule])
    yield from open_f(shop);h.ck(str(s.get_line())=='조건 대사 성공','수치 조건·우선순위 대사 선택')
    rec=s.get_record();h.ck(len(rec.offers)==6,'그룹 최소·최대에 따른6칸 진열')
    relics=[o.reward.relic for o in rec.offers if o.reward.relic];h.ck(len(relics)==len(set(relics)),'상점 유물 중복 제외')
    h.shot('NPC01_Shop');yield .1
    yield from h.key('I');h.ck(root().is_inventory_page() and unreal.GameplayStatics.is_game_paused(w),'NPC 인벤토리 열람 중 정지 유지')
    yield from h.key('Escape');h.ck(not root().is_inventory_page() and unreal.GameplayStatics.is_game_paused(w),'Esc 원래 NPC 페이지·정지 유지')
    o=offer(s,unreal.ARShopProduct.RELIC);before=money();success(s.buy(o.id,o.revision,unreal.Guid()),'실제 유물 구매');yield .15
    h.ck(money()==before-o.price and any(i.definition==o.reward.relic for i in load.get_loadout_inventory()),'실제 결제와 유물 획득')
    h.ck(s.buy(o.id,o.revision,unreal.Guid()).status.result!=unreal.ARRequestResult.SUCCESS and money()==before-o.price,'같은 상품 연속 구매 차단')
    sold=next(a for a in s.get_record().offers if h.gid(a.id)==h.gid(o.id))
    before=money();success(s.reroll(s.get_record().rerolls),'유료 리롤');yield .15
    h.ck(money()==before-7 and s.reroll_price()==10,'리롤 정액 증가')
    h.ck(next(a for a in s.get_record().offers if h.gid(a.id)==h.gid(o.id)).sold,'품절 칸 리롤 미재생성')
    h.ck(all(a.group_id==b.group_id for a,b in zip(rec.offers,s.get_record().offers)),'리롤 그룹·칸 식별자 유지')
    h.ck(all(a.reward.relic!=o.reward.relic for a in s.get_record().offers if not a.sold and a.reward.relic),'리롤 보유 유물 제외')
    gstat=offer(s,unreal.ARShopProduct.RANDOM_STAT);sp=p.get_stats_component().get_base_stat(unreal.ARStatType.SPELL_POWER)
    success(s.buy(gstat.id,gstat.revision,unreal.Guid()),'강화 상품 즉시 적용');h.ck(p.get_stats_component().get_base_stat(unreal.ARStatType.SPELL_POWER)==sp+5,'실제 영구 스탯 강화')
    og=offer(s,unreal.ARShopProduct.RANDOM_GOLD);before=money();success(s.buy(og.id,og.revision,unreal.Guid()),'무작위 골드 상품');h.ck(money()==before-og.price+31,'골드 추첨과 비용 함께 처리')
    oc=offer(s,unreal.ARShopProduct.CHEST);count=len(unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARRewardChest))
    success(s.buy(oc.id,oc.revision,unreal.Guid()),'상자 상품 생성·원래 방 등록');h.ck(len(unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARRewardChest))==count+1,'월드 상자 추가')
    # Removal selection is a separate page, and cancellation never charges.
    ore=offer(s,unreal.ARShopProduct.REMOVAL);yield from h.click(button('Remove'))
    yield from h.click(button('구매'));before=money();yield from h.key('Escape');h.ck(money()==before,'제거 대상 선택 취소는 무료')
    passive=next(i for i in load.get_loadout_inventory() if i.kind==unreal.ARLoadoutItemKind.PASSIVE_RELIC)
    success(s.buy(ore.id,ore.revision,passive.instance_id),'상점 제거 최종 확정');h.ck(all(h.gid(i.instance_id)!=h.gid(passive.instance_id) for i in load.get_loadout_inventory()),'패시브 실제 파괴')
    yield from close();yield from open_f(shop);h.ck(s.get_record().rerolls==1 and sum(o.sold for o in s.get_record().offers)==5,'상점 닫기/재열기 재고·리롤 유지');yield from close()
    # Native map snapshots must restore stock after a real room unload/reload.
    context=shop.get_component_by_class(unreal.ARMapActorContextComponent);logical=str(context.get_editor_property('LogicalId'));saved=s.get_record()
    start=r.get_context().room_key.coord;edge=next(e for e in r.get_layout().edges if e.a==start or e.b==start);other=edge.b if edge.a==start else edge.a
    direction=[(0,1),(0,-1),(-1,0),(1,0)].index((other.x-start.x,other.y-start.y))
    h.ck(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'NPC 방 이탈');yield from settled()
    h.ck(r.request_safe_return(r.get_context().room_instance_id).accepted,'NPC 시작방 재방문');yield from settled()
    restored=[a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.MapFacilityNPC) if (c:=a.get_component_by_class(unreal.ARMapActorContextComponent)) and str(c.get_editor_property('LogicalId'))==logical]
    h.ck(len(restored)==1,'같은 상점 한 개 복원');shop=restored[0];s=service(shop);yield from open_f(shop)
    h.ck(s.get_record().rerolls==saved.rerolls and [o.sold for o in s.get_record().offers]==[o.sold for o in saved.offers],'재방문 품절/리롤 기록 복원')
    yield from close()
    # Free evolution remains read-only until the explicit UI button.
    for old in [shop]:old.set_map_actor_active(False)
    sealed=unreal.load_asset('/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn')
    pending=load.begin_loadout_acquisition(sealed);equipped,status=load.commit_loadout_acquisition(pending.token);h.ck(bool(equipped),'검사 봉인된 칼리번 장착')
    evo=spawn('Evolution');s=service(evo);before=money();yield from open_f(evo)
    h.ck(any(i.definition==sealed for i in load.get_loadout_inventory()),'진화 미리보기는 무기 유지')
    h.shot('NPC02_Evolution');yield .1
    yield from h.click(button('무료로 진화'));h.ck(s.get_record().used and money()==before,'무료 진화 성공 시1회 이용')
    h.ck(any(i.definition and str(i.definition.get_path_name()).endswith('DA_Caliburn.DA_Caliburn') for i in load.get_loadout_inventory()),'실제 칼리번 진화')
    h.ck(s.evolve(sealed).status.result!=unreal.ARRequestResult.SUCCESS,'진화 NPC 재사용 차단');yield from close()
    # Shrine: missing MP/ST permits both recovery and conditional gift, but only one succeeds.
    for item in list(load.get_loadout_inventory()):
        if item.kind==unreal.ARLoadoutItemKind.PASSIVE_RELIC:p.get_acquisition_component().execute_relic_removal(item.instance_id,item.kind,0,unreal.GuidLibrary.new_guid())
    unreal.ARResourceBlueprintLibrary.restore_health(p,1e6,unreal.ARSourceInfo())
    unreal.ARResourceBlueprintLibrary.try_consume_mana(p,20,unreal.ARSourceInfo())
    shrine=spawn('Shrine');s=service(shrine);yield from open_f(shrine)
    h.ck(s.can_gift() and s.needs_healing(),'HP 최대·패시브 없음·MP 부족이면 회복/선물 동시 제공')
    h.shot('NPC03_Shrine');yield .1;before=money();mp=p.get_mana_component().get_current()
    yield from h.click(button('축복의 선물'));h.ck(s.get_record().used and money()==before+s.get_editor_property('Settings').gift_gold,'성소 골드 선물 실제 지급')
    h.ck(p.get_mana_component().get_current()==mp and s.heal().status.result!=unreal.ARRequestResult.SUCCESS,'선물은 회복하지 않으며 나머지 이용 차단');yield from close()
    shrine=spawn('Shrine');s=service(shrine);yield from open_f(shrine);before=money()
    yield from h.click(button('회복'));h.ck(s.get_record().used and money()==before-s.get_editor_property('Settings').heal_price,'성소 회복 결제·1회 이용')
    h.ck(p.get_mana_component().get_current()==p.get_mana_component().get_max(),'성소 마나 완충');yield from close()
    h.ck(not p.is_gameplay_input_blocked(),'NPC 모두 닫은 뒤 입력 잠금 없음')
    yield from guards()

def hurt(amount):
    p=h.state['player'];w=h.state['world'];cls=unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin.BP_Goblin_C')
    enemy=h.K.spawn_probe_actor(w,cls,unreal.Transform(location=p.get_actor_location()+unreal.Vector(180,0,0)))
    enemy.set_actor_tick_enabled(False)
    req=unreal.ARCombatDamageRequest()
    for k,v in [('Attacker',enemy),('Target',p),('BaseDamage',amount),('bGuaranteedHit',True),('bApplyEvasion',False),('bIgnoreDefense',True),('bIgnoreShield',True),('bCanCrit',False),('bApplyOnHitEffects',False),('bApplyGroggyDamage',False),('bApplyAmplification',False)]:req.set_editor_property(k,v)
    unreal.ARCombatBlueprintLibrary.apply_combat_damage(w,req);enemy.destroy_actor()
def guards():
    p=h.state['player'];w=h.state['world'];load=p.get_loadout_component();ui=p.get_component_by_class(unreal.ARRunUIComponent)
    shop=spawn('Shop');s=service(shop);cfg=s.get_editor_property('Settings')
    g=group('OnlyRelics',unreal.ARShopProduct.RELIC,1);f=g.relic_filter;tag=unreal.GameplayTag();tag.import_text('(TagName="Item.Type.PassiveRelic")');f.type_filter=tag;f.tags=['T3'];g.relic_filter=f
    cfg.groups=[g];cfg.offer_count=1;cfg.reroll_base=7;cfg.reroll_step=3;s.set_editor_property('Settings',cfg)
    yield from open_f(shop);o=s.get_record().offers[0];before=money();oldcap=p.get_max_passive_relic_count()
    p.set_max_passive_relic_count(0)
    h.ck(s.buy(o.id,o.revision,unreal.Guid()).status.result!=unreal.ARRequestResult.SUCCESS and money()==before,'슬롯 가득 참은 진열 유지·구매만 차단')
    p.set_max_passive_relic_count(oldcap)
    setstat(unreal.ARStatType.MONEY,0);old=s.get_record()
    h.ck(s.buy(o.id,o.revision,unreal.Guid()).status.result!=unreal.ARRequestResult.SUCCESS and not s.get_record().offers[0].sold,'골드 부족 구매는 비용·품절 없음')
    h.ck(s.get_last_result().reason=='NotEnoughMoney','골드 부족 대사 사유')
    h.ck(s.reroll(old.rerolls).status.result!=unreal.ARRequestResult.SUCCESS and s.get_record().rerolls==old.rerolls,'골드 부족 리롤은 난수·횟수·결과 유지')
    setstat(unreal.ARStatType.MONEY,5000)
    success(s.reroll(old.rerolls),'유효 리롤1회');before=money()
    h.ck(s.reroll(old.rerolls).status.result!=unreal.ARRequestResult.SUCCESS and money()==before,'오래된 리롤 버튼 중복 결제 거절')
    h.ck(s.buy(o.id,o.revision,unreal.Guid()).status.result!=unreal.ARRequestResult.SUCCESS and money()==before,'리롤 전 상품 버전 구매 거절')
    yield from close()
    # A missing pool is an empty slot, and an OR/once-only rule falls back on the next visit.
    empty=spawn('Shop');s=service(empty);cfg=s.get_editor_property('Settings');bad=group('Empty',unreal.ARShopProduct.RELIC)
    f=bad.relic_filter;f.type_filter=tag;f.tags=['NoSuchNPCReward'];bad.relic_filter=f;cfg.groups=[bad];cfg.offer_count=1;s.set_editor_property('Settings',cfg)
    d=empty.get_editor_property('Dialogue');d.set_editor_property('Definition',None);d.set_editor_property('DefaultLine','재방문 기본 대사')
    rule=unreal.ARDialogueRule();rule.id='OnceOR';rule.event='열기';rule.once=True;rule.priority=10;rule.lines=['OR 조건 최초 대사']
    c1=unreal.ARDialogueCondition();c1.value=unreal.ARDialogueValue.STAT;c1.stat=unreal.ARStatType.MONEY;c1.compare=unreal.ARDialogueCompare.AT_LEAST;c1.number=0
    c2=unreal.ARDialogueCondition();c2.value=unreal.ARDialogueValue.HEALTH_PERCENT;c2.number=-1
    cg=unreal.ARDialogueConditionGroup();cg.all=False;cg.conditions=[c1,c2];rule.groups=[cg];d.set_editor_property('Rules',[rule])
    yield from open_f(empty);h.ck(s.get_record().offers[0].empty,'유물 후보 부족은 돈 대체 없이 빈 칸')
    h.ck(str(s.get_line())=='OR 조건 최초 대사','OR 조건과 한 번만 출력')
    yield from close();yield from open_f(empty);h.ck(str(s.get_line())=='재방문 기본 대사','대사 한 번 출력 이력·기본 대사 복귀');yield from close()
    d.set_editor_property('DefaultLine','');yield from open_f(empty);h.ck(str(s.get_line())=='','무출력 설정은 지난1회 대사를 반복하지 않음');yield from close()
    # Invalid minimum counts never create a charge or occupy a UI.
    invalid=spawn('Shop');s=service(invalid);cfg=s.get_editor_property('Settings');bad.minimum=2;bad.maximum=2;cfg.groups=[bad];cfg.offer_count=1;s.set_editor_property('Settings',cfg);before=money()
    h.ck(invalid.interact(p).result!=unreal.ARRequestResult.SUCCESS and not p.get_ui_manager_component().is_screen_open() and money()==before,'잘못된 최소 배정은 열기 거절·무결제')
    for mode,amount in [(unreal.ARHealthRestoreMode.FIXED,10),(unreal.ARHealthRestoreMode.MAXIMUM_PERCENT,20),(unreal.ARHealthRestoreMode.MISSING_PERCENT,50)]:
        shrine=spawn('Shrine');s=service(shrine);cfg=s.get_editor_property('Settings');cfg.heal_mode=mode;cfg.heal_amount=amount;cfg.heal_price=3;s.set_editor_property('Settings',cfg)
        unreal.ARResourceBlueprintLibrary.restore_health(p,1e6,unreal.ARSourceInfo());yield .7;yield from open_f(shrine);hurt(60)
        hp=p.get_health_component().get_current_health();maximum=p.get_health_component().get_max_health();gain=amount if mode==unreal.ARHealthRestoreMode.FIXED else maximum*amount/100 if mode==unreal.ARHealthRestoreMode.MAXIMUM_PERCENT else (maximum-hp)*amount/100
        before=money();success(s.heal(),'체력 회복 방식 '+str(mode));h.ck(abs(p.get_health_component().get_current_health()-min(maximum,hp+gain))<.01 and money()==before-3,'회복 공식·실제 비용 '+str(mode));yield from close()
    shrine=spawn('Shrine');s=service(shrine);item=h.give(p,7601);target=item.get_instance_id()
    item_name=str(next(i.definition for i in load.get_loadout_inventory() if h.gid(i.instance_id)==h.gid(target)).get_editor_property('DisplayName'))
    yield from open_f(shrine);before=money()
    yield from h.click(button('대상 선택'));yield from h.click(button(item_name));yield from h.key('Escape');yield from h.key('Escape')
    h.ck(money()==before and not s.get_record().used,'성소 대상·확인 취소는 비용/이용 유지')
    yield from h.click(button('대상 선택'));yield from h.click(button(item_name));yield from h.click(button('이 유물 제거'))
    h.ck(s.get_record().used and all(h.gid(i.instance_id)!=h.gid(target) for i in load.get_loadout_inventory()) and money()==before-s.get_editor_property('Settings').removal_price,'성소 제거 UI 최종 결제·파괴·1회 이용');yield from close()
    # Existing external pause ownership is preserved on close.
    shrine=spawn('Shrine');s=service(shrine);s.prepare_assets();yield .2
    unreal.GameplayStatics.set_game_paused(w,True);success_status=shrine.interact(p);yield .2
    h.ck(success_status.result==unreal.ARRequestResult.SUCCESS and p.get_ui_manager_component().is_screen_open(),'외부 정지 상태 NPC 열기')
    ui.force_close();yield .2;h.ck(unreal.GameplayStatics.is_game_paused(w),'NPC 종료가 외부 정지를 해제하지 않음')
    unreal.GameplayStatics.set_game_paused(w,False)
    shrine=spawn('Shrine');s=service(shrine);yield from open_f(shrine);before=money();shrine.destroy_actor();yield .3
    h.ck(not p.get_ui_manager_component().is_screen_open() and not unreal.GameplayStatics.is_game_paused(w) and money()==before,'NPC 삭제는 화면·정지 정리하고 무지급')
    h.Q.focus_viewport();h.K.input_player_key(w,'LeftMouseButton',True);yield .06
    h.ck(p.get_action_component().get_active_action_count()>0,'NPC 이용 후 RMB 없이 LMB 공격 시작');h.K.input_player_key(w,'LeftMouseButton',False);yield .8
    shrine=spawn('Shrine');s=service(shrine);yield from open_f(shrine);before=money();hurt(1e6);yield .35
    h.ck(p.get_health_component().is_dead() and not p.get_ui_manager_component().is_screen_open() and money()==before and not s.get_record().used,'NPC 중 실제 사망은 무결제·화면 정리')
h.suite=suite
