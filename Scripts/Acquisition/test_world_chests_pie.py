"""Rendered integration of saved chests, actual F/UI input, map snapshots and combat clear. No asset saves."""
import sys,unreal
from pathlib import Path
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Acquisition'))
import test_run_ui_pie as h

ROOT='/Game/Game/Maps/Rewards'
def valid(a):return a and unreal.SystemLibrary.is_valid(a)
def all_chests():return unreal.GameplayStatics.get_all_actors_of_class(h.state['world'],unreal.ARRewardChest)
def chest(kind):return next(a for a in all_chests() if kind in a.get_class().get_name())
def session(a):return a.get_editor_property('RewardSession')
def money():return h.state['player'].get_acquisition_component().get_money()
def signature(s):
    return (h.gid(s.session_id),s.luck,s.rerolls_remaining,s.skip_gold,
            [(h.gid(c.card_id),c.revision,str(c.group_id),c.gold,str(c.kind),str(c.stat.reward_id)) for c in s.cards])
def luck(value):
    p=h.state['player'];spec=unreal.ARStatModifierSpec()
    spec.stat_type=unreal.ARStatType.LUCK;spec.operation=unreal.ARStatModifierOperation.PERMANENT_FLAT
    spec.value=value-p.get_stats_component().get_final_stat(unreal.ARStatType.LUCK)
    _,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec);h.ck(ok,'일시 검사 행운 설정')
def settled():
    for _ in range(100):
        if not h.state['runtime'].is_busy():return
        yield .1
    raise TimeoutError('방 전환 미완료')
def go(direction):
    r=h.state['runtime'];h.ck(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'실제 연결 방 이동 요청')
    yield from settled();yield .3
def open_f(a):
    p=h.state['player'];w=h.state['world'];ui=p.get_component_by_class(unreal.ARRunUIComponent)
    v=a.get_actor_location();v.z=p.get_actor_location().z
    p.set_actor_location(v,False,False);h.Q.focus_viewport();h.Q.set_mouse_capture_mode(w,2)
    for _ in range(300):
        if a.is_reward_ready():break
        yield .05
    h.ck(a.is_reward_ready(),'카탈로그·아이콘 비동기 준비 완료')
    p.get_interaction_component().refresh_interaction_candidate();yield .3
    h.ck(p.get_interaction_component().get_current_candidate()==a,'실제 근접 상자 F 후보')
    h.ck(a.is_prompt_visible(),'월드 F 안내 표시')
    h.K.input_player_key(w,'F',True);yield .08;h.K.input_player_key(w,'F',False)
    for _ in range(40):
        if p.get_ui_manager_component().is_screen_open():break
        yield .03
    h.ck(p.get_ui_manager_component().is_screen_open() and ui.get_root() is not None,'실제 F로 보상 화면 열기')
    return ui
def hit(attacker,target):
    req=unreal.ARCombatDamageRequest()
    for k,v in [('Attacker',attacker),('Target',target),('BaseDamage',1e6),('bGuaranteedHit',True),('bApplyEvasion',False),
                ('bIgnoreDefense',True),('bIgnoreShield',True),('bCanCrit',False),('bApplyOnHitEffects',False),('bApplyGroggyDamage',False),('bApplyAmplification',False)]:req.set_editor_property(k,v)
    unreal.ARCombatBlueprintLibrary.apply_combat_damage(h.state['world'],req)
def clear():
    r=h.state['runtime'];p=h.state['player']
    for _ in range(150):
        enc=r.get_current_host().get_owner().get_component_by_class(unreal.ARMapEncounterComponent)
        if enc.get_encounter_state()==unreal.ARMapRoomState.CLEARED:return
        h.ck(enc.get_encounter_state()!=unreal.ARMapRoomState.ERROR,'전투 소환 오류 없음')
        for e in unreal.GameplayStatics.get_all_actors_of_class(h.state['world'],unreal.ARBaseEnemy):
            if not e.get_health_component().is_dead():hit(p,e)
        yield .1
    raise TimeoutError('실제 적 처치 후 클리어 실패')

def suite():
    w=h.state['world'];p=h.state['player'];r=h.state['runtime'];ui=p.get_component_by_class(unreal.ARRunUIComponent)
    for _ in range(150):
        if r.get_current_host() and not r.is_busy():break
        yield .1
    h.ck(r.get_layout().success and len(r.get_layout().rooms)==2,'저장된 전용 예제 층 2방 생성')
    h.ck(len(all_chests())==3,'저장 에셋에서 실제 상자 3종 배치')
    for kind in ['Wood','Silver','Gold']:
        a=chest(kind);sprite=a.get_editor_property('ClosedSprite')
        h.ck(sprite.get_editor_property('source_dimension')==unreal.Vector2D(32,32),'원본 32×32 '+kind)
        h.ck(abs(sprite.get_editor_property('pixels_per_unreal_unit')-.32)<.001,'32도트당 1m '+kind)
        h.ck(len(session(a).get_editor_property('Settings').groups)==3,'보상 그룹 BP 디폴트 저장 '+kind)
    h.Q.focus_viewport();yield .5
    h.shot('Chest01_ThreeKinds');yield .1
    luck(10);wood=chest('Wood');old=session(wood)
    yield from open_f(wood);first=old.get_session();baseline=money()
    h.ck(len(first.cards)==3 and first.rerolls_remaining==2 and first.luck==10,'첫 F에서 카드·행운·리롤 고정')
    h.ck(not unreal.GameplayStatics.is_game_paused(w),'보상 중 세계 시간 진행')
    t=unreal.GameplayStatics.get_time_seconds(w);at=p.get_actor_location()
    h.K.input_player_key(w,'W',True);yield .3;h.K.input_player_key(w,'W',False)
    h.ck(at.distance(p.get_actor_location())<1 and unreal.GameplayStatics.get_time_seconds(w)>t+.1,'시간 진행·이동 차단')
    h.shot('Chest02_RewardUI');yield .1
    yield from h.click(h.H.find_reward_button(ui.get_root(),0,True));rolled=old.get_session()
    h.ck(rolled.rerolls_remaining==1 and rolled.cards[0].revision==1,'실제 한 칸 리롤')
    h.ck(signature(rolled)[4][1:]==signature(first)[4][1:] and rolled.skip_gold==first.skip_gold,'다른 카드·스킵 골드 보존')
    yield from h.key('I');h.ck(ui.get_root().is_inventory_page(),'상자 중 인벤토리 열람')
    yield from h.key('Escape');h.ck(not ui.get_root().is_inventory_page() and not old.get_session().completed,'인벤토리 복귀 무소비')
    ui.force_close();yield .2
    h.ck(money()==baseline and not old.get_session().completed,'강제 닫기 무지급')
    saved=signature(old.get_session());start=r.get_context().room_key.coord;edge=r.get_layout().edges[0]
    other=edge.b if edge.a==start else edge.a
    direction=[(0,1),(0,-1),(-1,0),(1,0)].index((other.x-start.x,other.y-start.y))
    seed=r.get_room_random_seed(r.get_context(),'ChestPreview_Wood/Cards')
    h.ck(seed==r.get_room_random_seed(r.get_context(),'ChestPreview_Wood/Cards'),'용도별 방 난수 시드 고정')
    yield from go(direction)
    h.ck(not valid(wood) and len(all_chests())==0,'방 이탈 시 월드 상자 정리')
    stale=old.skip(rolled.session_id);h.ck(stale.status.result!=unreal.ARRequestResult.SUCCESS and money()==baseline,'삭제된 상자의 지연 요청 거절')
    yield from clear();yield .5
    selectors=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARChestSelector)
    h.ck(len(selectors)==1 and len(all_chests())==1,'실제 웨이브 클리어→선택 BP→상자 하나')
    selected=selectors[0];selected_kind=selected.get_chest().get_class().get_name();selection_luck=selected.get_selection_luck()
    h.ck(selection_luck==10,'상자 종류 생성 시 행운 확정')
    h.shot('Chest03_ClearReward');yield .1
    yield from go(direction^1);luck(15)
    wood=chest('Wood');yield from open_f(wood);restored=session(wood).get_session()
    h.ck(signature(restored)==saved,'재방문 카드·리롤·행운·스킵 복원')
    h.ck(seed==r.get_room_random_seed(r.get_context(),'ChestPreview_Wood/Cards'),'방 인스턴스 교체 후 시드 유지')
    index=next(i for i,c in enumerate(restored.cards) if c.kind==unreal.ARRewardKind.STAT)
    before=money();card=restored.cards[index];component=session(wood)
    stat_before=p.get_stats_component().get_final_stat(card.stat.modifier.stat_type)
    yield from h.click(h.H.find_reward_button(ui.get_root(),index,False))
    h.ck(component.get_session().completed and money()==before+card.gold,'실제 카드 선택→동반 골드 한 번 지급')
    h.ck(p.get_stats_component().get_final_stat(card.stat.modifier.stat_type)==stat_before+card.stat.modifier.value,'선택한 영구 스탯 강화 실제 적용')
    h.ck(h.K.saved_consumed(r,'ChestPreview_Wood'),'사라지기 전 완료 상태 맵에 기록')
    result=component.choose(restored.session_id,card.card_id,card.revision)
    h.ck(result.status.result!=unreal.ARRequestResult.SUCCESS and money()==before+card.gold,'연속 선택 중복 지급 차단')
    yield .7;h.ck(not valid(wood),'지급 완료 연출 후 상자 제거')
    silver=chest('Silver');yield from open_f(silver);ss=session(silver);skip=ss.get_session();before=money()
    yield from h.key('Escape')
    h.ck(ss.get_session().completed and money()==before+skip.skip_gold,'정상 Esc 넘기기 골드 1회')
    yield .7
    yield from go(direction)
    selectors=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARChestSelector)
    h.ck(len(selectors)==1 and len(all_chests())==1,'클리어 재방문 보상 중복 생성 없음')
    selected=selectors[0]
    h.ck(selected.get_chest().get_class().get_name()==selected_kind and selected.get_selection_luck()==selection_luck,'미개봉 상자 종류·생성 행운 유지')
    target=selected.get_chest();yield from open_f(target)
    cs=session(target);before=money();value=cs.get_session();ui.force_close();yield .1
    h.ck(money()==before and not cs.get_session().completed,'선택 BP 자식 강제 닫기 무지급')
    yield from go(direction^1)
    h.ck(len(all_chests())==1 and 'Gold' in all_chests()[0].get_class().get_name(),'소비한 배치 상자는 재생성하지 않음')
    yield from go(direction)
    selector=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARChestSelector)[0];target=selector.get_chest()
    yield from open_f(target);cs=session(target)
    h.ck(signature(cs.get_session())==signature(value),'클리어 보상 자식의 선택지도 재방문 복원')
    before=money();yield from h.key('Escape')
    h.ck(money()==before+value.skip_gold and h.K.saved_consumed(r,'ClearReward'),'클리어 보상 지급·선택 BP 소비 기록')
    yield .7
    h.ck(not valid(target) and selector.get_chest() is None,'클리어 상자 완료 후 자식 제거')
    yield from go(direction^1);yield from go(direction)
    h.ck(not all_chests() and not unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARChestSelector),'소비한 클리어 보상은 재생성하지 않음')
    yield from go(direction^1)
    # Death through the public combat pipeline while a real chest is open.
    gold=chest('Gold');yield from open_f(gold);gs=session(gold);before=money();value=gs.get_session()
    enemy_class=unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin.BP_Goblin_C')
    if not enemy_class:
        enemy_class=unreal.MapRuntimeProbeEnemy
    enemy=h.K.spawn_probe_actor(w,enemy_class,unreal.Transform(location=p.get_actor_location()+unreal.Vector(500,0,0)))
    h.ck(bool(enemy),'사망 검사 공격자 생성');hit(enemy,p);yield .4
    h.ck(p.get_health_component().is_dead(),'실제 피해로 플레이어 사망')
    h.ck(not p.get_ui_manager_component().is_screen_open() and not gs.get_session().completed and money()==before,'사망은 보상 무지급·화면 정리')
    h.ck(gs.skip(value.session_id).status.result!=unreal.ARRequestResult.SUCCESS,'사망 후 오래된 선택 거절')
    h.shot('Chest04_DeathClosed');yield .1

h.suite=suite
