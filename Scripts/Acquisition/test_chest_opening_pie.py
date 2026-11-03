"""Real F/opening/UI, cancellation and cold-load regression. Runtime-only fixtures; no asset saves."""
from pathlib import Path
import json,sys,time,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/ChestOpening_20261103';O.mkdir(exist_ok=True)
sys.path.insert(0,str(P/'Scripts/Acquisition'));import test_run_ui_pie as h
metrics={'ui_delay_seconds':[],'warm_open_seconds':[]}
def session(a):return a.get_editor_property('RewardSession')
def money():return h.state['player'].get_acquisition_component().get_money()
def valid(a):return a and unreal.SystemLibrary.is_valid(a)
def spawn(relic=True):
    p=h.state['player'];v=p.get_actor_location();v.z=15
    cls=unreal.load_class(None,'/Game/Game/Maps/Rewards/BP_RewardChest_Wood.BP_RewardChest_Wood_C')
    a=h.K.spawn_probe_actor(h.state['world'],cls,unreal.Transform(location=v));h.ck(bool(a),'검사용 실제 상자 생성')
    settings=session(a).get_editor_property('Settings');groups=list(settings.groups)
    for g in groups:
        choice=g.selection;choice.weight=1 if (g.kind==unreal.ARRewardKind.RELIC)==relic else 0;g.selection=choice
        if g.kind==unreal.ARRewardKind.RELIC:
            f=g.relic_filter;f.tags=['T3'];g.relic_filter=f
    settings.groups=groups;session(a).set_editor_property('Settings',settings)
    return a
def ready(a):
    p=h.state['player'];w=h.state['world'];v=a.get_actor_location();v.z=p.get_actor_location().z
    p.set_actor_location(v,False,False)
    for _ in range(400):
        if a.is_reward_ready():break
        h.ck(not unreal.GameplayStatics.is_game_paused(w) and not p.is_gameplay_input_blocked(),'보상 자료 준비 중 세계/입력 잠금 없음')
        yield .05
    h.ck(a.is_reward_ready(),'보상 비동기 준비 완료')
    h.Q.focus_viewport();h.Q.set_mouse_capture_mode(w,2);p.get_interaction_component().refresh_interaction_candidate();yield .15
    h.ck(p.get_interaction_component().get_current_candidate()==a,'실제 F 후보는 상자')
def begin(a):
    yield from ready(a)
    p=h.state['player'];w=h.state['world']
    h.state['opening_start']=unreal.GameplayStatics.get_time_seconds(w)
    h.K.input_player_key(w,'F',True);yield .06;h.K.input_player_key(w,'F',False)
    h.ck(a.is_opening() and not p.get_ui_manager_component().is_screen_open(),'F 직후 개봉 연출만 재생')
    h.ck(not a.is_prompt_visible(),'개봉 중 F 안내 숨김')
    h.ck(not unreal.GameplayStatics.is_game_paused(w) and not p.is_gameplay_input_blocked(),'개봉 연출에서 세계 시간/입력 차단을 소유하지 않음')
def wait_ui():
    p=h.state['player'];w=h.state['world']
    for _ in range(80):
        if p.get_ui_manager_component().is_screen_open():break
        yield .01
    h.ck(p.get_ui_manager_component().is_screen_open(),'개봉 완료 뒤 보상 UI 열림')
    elapsed=unreal.GameplayStatics.get_time_seconds(w)-h.state['opening_start'];metrics['ui_delay_seconds'].append(elapsed)
    h.ck(.43<=elapsed<=.85,'개봉부터 UI까지 약0.5초')
def settle():
    for _ in range(150):
        if not h.state['runtime'].is_busy():return
        yield .1
    raise TimeoutError('방 전환 미완료')
def hit(attacker,target):
    req=unreal.ARCombatDamageRequest()
    for k,v in [('Attacker',attacker),('Target',target),('BaseDamage',1e6),('bGuaranteedHit',True),('bApplyEvasion',False),('bIgnoreDefense',True),('bIgnoreShield',True),('bCanCrit',False),('bApplyOnHitEffects',False),('bApplyGroggyDamage',False),('bApplyAmplification',False)]:req.set_editor_property(k,v)
    unreal.ARCombatBlueprintLibrary.apply_combat_damage(h.state['world'],req)
def suite():
    p=h.state['player'];w=h.state['world'];r=h.state['runtime'];ui=p.get_component_by_class(unreal.ARRunUIComponent)
    for _ in range(150):
        if r.get_current_host() and not r.is_busy():break
        yield .1
    a=spawn();h.ck(abs(a.get_editor_property('OpeningSeconds')-.5)<.001,'저장 BP의 기본 개봉 시간0.5초')
    yield from begin(a);s=session(a);value=s.get_session();baseline=money()
    h.ck(len(value.cards)==3 and all(c.kind==unreal.ARRewardKind.RELIC for c in value.cards),'실제 T3 유물3개 선택지')
    h.ck(len({c.relic.get_path_name() for c in value.cards})==3,'유물 카드 중복 없음')
    first=h.gid(value.session_id);card=value.cards[0]
    h.ck(s.choose(value.session_id,card.card_id,card.revision).status.result!=unreal.ARRequestResult.SUCCESS and money()==baseline,'개봉 도중 조기 지급 거절')
    yield .14
    h.ck(a.get_editor_property('OpeningSprite').is_visible() and not p.get_ui_manager_component().is_screen_open(),'중간 프레임에서도 상자 연출이 UI보다 먼저 표시')
    h.shot('ChestOpening01_Animation');yield .01
    h.K.input_player_key(w,'F',True);yield .03;h.K.input_player_key(w,'F',False)
    h.ck(h.gid(s.get_session().session_id)==first,'연속 F가 선택지를 다시 추첨하지 않음')
    yield from wait_ui();h.ck(not a.is_opening(),'UI 열림 뒤 개봉 대기 해제')
    h.shot('ChestOpening02_Reward');yield .1
    h.ck(not unreal.GameplayStatics.is_game_paused(w),'보상 UI에서도 세계 시간 진행')
    owned=len(p.get_loadout_component().get_loadout_inventory())
    yield from h.click(h.H.find_reward_button(ui.get_root(),0,False))
    h.ck(len(p.get_loadout_component().get_loadout_inventory())==owned+1 and money()==baseline+card.gold,'실제 유물 선택·장착·동반 골드 지급')
    h.ck(s.get_session().completed and not p.get_ui_manager_component().is_screen_open(),'지급 후 UI 정상 닫기');yield .7
    h.ck(not valid(a) and not p.is_gameplay_input_blocked(),'지급 후 상자 제거·입력 복원')
    # Another screen, including an externally owned pause, must cancel the delayed open.
    a=spawn(False);yield from begin(a);baseline=money();sid=h.gid(session(a).get_session().session_id)
    h.ck(p.get_ui_manager_component().open_screen(unreal.ARUIScreen.INVENTORY,p).result==unreal.ARRequestResult.SUCCESS,'개봉 중 다른 화면 열기')
    unreal.GameplayStatics.set_game_paused(w,True);yield .65
    h.ck(not a.is_opening() and unreal.GameplayStatics.is_game_paused(w),'개봉 취소가 다른 화면의 정지를 해제하지 않음')
    h.ck(ui.get_root().is_inventory_page() and money()==baseline,'취소 후 다른 화면을 덮지 않고 무지급')
    unreal.GameplayStatics.set_game_paused(w,False);ui.force_close();yield .2
    yield from ready(a);h.K.input_player_key(w,'F',True);yield .08;h.K.input_player_key(w,'F',False);yield .12
    h.ck(p.get_ui_manager_component().is_screen_open() and not a.is_opening(),'이미 개봉한 상자는 재연출 없이 이어 열기')
    h.ck(h.gid(session(a).get_session().session_id)==sid,'취소 후 선택지 그대로');ui.force_close();a.destroy_actor();yield .15
    # Walk away during opening, then return to the same frozen cards.
    a=spawn();yield from begin(a);baseline=money();sid=h.gid(session(a).get_session().session_id)
    p.set_actor_location(p.get_actor_location()+unreal.Vector(300,0,0),False,False);yield .65
    h.ck(not a.is_opening() and not p.get_ui_manager_component().is_screen_open() and money()==baseline,'개봉 중 거리 이탈은 지연 UI와 지급 취소')
    yield from ready(a);h.K.input_player_key(w,'F',True);yield .1;h.K.input_player_key(w,'F',False);yield .1
    h.ck(p.get_ui_manager_component().is_screen_open() and h.gid(session(a).get_session().session_id)==sid,'돌아오면 고정 선택지 이어 열기')
    ui.force_close();a.destroy_actor();yield .1
    a=spawn();yield from begin(a);baseline=money();a.destroy_actor();yield .65
    h.ck(not p.get_ui_manager_component().is_screen_open() and money()==baseline and not p.is_gameplay_input_blocked(),'개봉 액터 제거 후 지연 UI/입력 잠금 없음')
    # Map-owned chest cleanup during a real transition.
    a=spawn();a.set_owner(r.get_current_host().get_owner())
    result=r.register_room_actor(r.get_context(),a,'OpeningExitProbe',unreal.ARMapActorRole.ENVIRONMENT,True)
    h.ck(bool(result[0] if isinstance(result,tuple) else result),'시험 상자 원래 방에 귀속')
    yield from begin(a);baseline=money();saved=session(a).get_session();start=r.get_context().room_key.coord;edge=next(e for e in r.get_layout().edges if e.a==start or e.b==start);other=edge.b if edge.a==start else edge.a
    direction=[(0,1),(0,-1),(-1,0),(1,0)].index((other.x-start.x,other.y-start.y))
    h.ck(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'개봉 중 실제 방 이동 요청');yield from settle();yield .65
    h.ck(not valid(a) and not p.get_ui_manager_component().is_screen_open() and money()==baseline,'방 정리 후 이전 상자의 UI/지급 없음')
    h.ck(r.request_safe_return(r.get_context().room_instance_id).accepted,'시험 후 안전 복귀');yield from settle();yield .2
    restored=[]
    for candidate in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARRewardChest):
        context=candidate.get_component_by_class(unreal.ARMapActorContextComponent)
        if context and str(context.get_editor_property('LogicalId'))=='OpeningExitProbe':restored.append(candidate)
    h.ck(len(restored)==1,'개봉 중 이탈한 상자는 저장 상태에서 하나만 복원')
    a=restored[0];value=session(a).get_session()
    h.ck(h.gid(value.session_id)==h.gid(saved.session_id) and [h.gid(c.card_id) for c in value.cards]==[h.gid(c.card_id) for c in saved.cards],'재방문에도 첫 F의 선택지 유지')
    yield from ready(a);h.K.input_player_key(w,'F',True);yield .08;h.K.input_player_key(w,'F',False);yield .1
    h.ck(p.get_ui_manager_component().is_screen_open() and not a.is_opening(),'복원된 개봉 상자는 지연 중복 없이 이어 열기')
    ui.force_close();a.destroy_actor();yield .15
    # The same session path that blocked for seconds before the patch, including GC between attempts.
    settings=unreal.ARRewardChestSettings();g=unreal.ARRewardGroupDefinition();g.kind=unreal.ARRewardKind.RELIC
    wt=unreal.ARWeightedChoice();wt.id='Relic';g.selection=wt
    f=unreal.ARItemTagFilter();tag=unreal.GameplayTag();tag.import_text('(TagName="Item.Type.PassiveRelic")');f.type_filter=tag;f.tags=['T3'];g.relic_filter=f
    settings.groups=[g]
    for i in range(10):
        comp=unreal.new_object(unreal.ARRewardSessionComponent,outer=p);comp.set_editor_property('Settings',settings)
        t=time.perf_counter();ok=ui.open_reward(comp,812+i);elapsed=time.perf_counter()-t;metrics['warm_open_seconds'].append(elapsed)
        h.ck(ok,'반복 유물 UI 열기');h.ck(elapsed<.25,'GC 이후에도 보상 열기에서 장시간 동기 로드 없음')
        yield .05;ui.force_close();yield .05
        if i%2==0:unreal.SystemLibrary.collect_garbage();yield .1
    # Actual death during the animation must cancel immediately, before a delayed UI can appear.
    for item in p.get_loadout_component().get_loadout_inventory():
        if item.definition==card.relic:
            removal=p.get_acquisition_component().execute_relic_removal(item.instance_id,unreal.ARLoadoutItemKind.PASSIVE_RELIC,0,unreal.GuidLibrary.new_guid())
            h.ck(removal.status.result==unreal.ARRequestResult.SUCCESS,'사망 검사 전 시험 유물 효과만 정리')
    a=spawn();yield from begin(a);baseline=money();s=session(a)
    enemy_cls=unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin.BP_Goblin_C')
    enemy=h.K.spawn_probe_actor(w,enemy_cls,unreal.Transform(location=p.get_actor_location()+unreal.Vector(700,0,0)))
    hit(enemy,p)
    h.ck(p.get_health_component().is_dead() and not a.is_opening(),'실제 사망 이벤트에서 즉시 개봉 취소');yield .65
    h.ck(not p.get_ui_manager_component().is_screen_open() and not s.get_session().completed and money()==baseline,'사망 후 지연 UI/스킵 골드 없음')
    (O/'final-metrics.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
h.suite=suite
