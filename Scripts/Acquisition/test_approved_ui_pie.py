"""Visual fixtures use real runtime inventory/rewards; no assets or maps are saved.

Reuses the functional suite's PIE lifecycle, screenshot geometry and real input.
Approved images are references only, never displayed inside the game.
"""
from pathlib import Path
import json,sys
import unreal

P=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(P/'Scripts/Acquisition'))

def suite():
    s=h.state;w=s['world'];p=s['player'];runtime=s['runtime'];ck=h.ck;H=h.H
    for _ in range(150):
        if runtime.get_current_host() and not runtime.is_busy():break
        yield .1
    c=p.get_component_by_class(unreal.ARRunUIComponent);loadout=p.get_loadout_component()
    def acquire(path):
        da=unreal.load_asset(path);ck(da is not None,'실제 정의 '+path.rsplit('/',1)[-1])
        pending=loadout.begin_loadout_acquisition(da)
        item,status=loadout.commit_loadout_acquisition(pending.token)
        ck(bool(item) and status.result==unreal.ARRequestResult.SUCCESS,'실제 획득 '+str(da.get_editor_property('display_name')))
        return item
    weapon=acquire('/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn')
    for kind,ids in [('Active',('N083','N084')),('Passive',('N036','N086'))]:
        for item_id in ids:acquire('/Game/Game/Objects/Items/Relics/'+kind+'/'+item_id+'/Data/DA_Relic_'+item_id)
    spec=unreal.ARStatModifierSpec();spec.stat_type=unreal.ARStatType.MONEY;spec.operation=unreal.ARStatModifierOperation.PERMANENT_FLAT
    spec.value=1250-p.get_acquisition_component().get_money();unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
    luck=unreal.ARStatModifierSpec();luck.stat_type=unreal.ARStatType.LUCK;luck.operation=unreal.ARStatModifierOperation.PERMANENT_FLAT
    luck.value=10-p.get_stats_component().get_final_stat(unreal.ARStatType.LUCK);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,luck)
    ck(p.get_ui_manager_component().open_screen(unreal.ARUIScreen.INVENTORY,p).result==unreal.ARRequestResult.SUCCESS,'인벤토리 실제 열기');yield .5
    root=c.get_root()
    preview=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunPlayerPreview,False)[0]
    aim=p.get_aim_direction()
    H.move_pointer(preview,unreal.Vector2D(20,48));yield .2;left=preview.get_preview_direction()
    H.move_pointer(preview,unreal.Vector2D(270,48));yield .2;right=preview.get_preview_direction()
    ck(left!=right,'미리보기는 포인터를 따라 방향 변경')
    ck(p.get_aim_direction().distance(aim)<.001,'미리보기가 실제 플레이어 조준을 변경하지 않음')
    H.move_pointer(preview,unreal.Vector2D(137,100));yield .25
    h.shot('Approved_Inventory3');yield .25
    rect=H.get_widget_rect(H.find_named_widget(root,'ScreenCanvas'))
    camera=H.get_camera_rect(root);fit=min(camera.z/640,camera.w/360)
    ck(abs(rect.z/640-fit)<.01,'카메라 출력 영역에 맞는 연속 배율')
    ck(abs(rect.z/rect.w-640/360)<.005,'시안 화면 종횡비 유지')
    H.move_pointer(H.find_named_widget(root,'ScreenCanvas'),unreal.Vector2D(80,185));yield 1.2
    h.shot('Approved_Tooltip');yield .25
    item_slot=next(x for x in h.slots(root) if h.gid(x.get_instance_id())==h.gid(weapon.get_instance_id()))
    yield from h.click(item_slot);h.shot('Approved_Detail');yield .25
    c.force_close();yield .2
    acquire('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur')
    yield .3
    for n,(icon,count,duration) in enumerate([('shield',3,12),('burn',1,9),('stun',1,7)]):
        for _ in range(count):
            buff=unreal.ARStatModifierSpec();buff.stack_only=True;buff.duration=duration
            buff.hud_display=unreal.ARStatEffectDisplay.BUFF;buff.hud_name=unreal.Text('시각 검사 '+icon)
            buff.hud_icon=unreal.load_asset('/Game/Game/UI/Art/T_state_sample_'+icon)
            source=unreal.ARSourceInfo();source.source_id='ApprovedVisual'+str(n);buff.source=source
            _,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,buff);ck(ok,'실제 시간·중첩 표시 효과 등록')
    p.get_mana_component().try_consume(35,unreal.ARSourceInfo())
    p.get_stamina_component().try_consume(19,unreal.ARSourceInfo())
    shield=unreal.ARShieldSpec(amount=12,duration=15);p.get_health_component().apply_shield(shield)
    yield .3
    hud=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunHUDWidget,False)[0]
    ck('+' not in str(H.find_named_widget(hud,'HealthValue').get_text()) and '+12' in str(H.find_named_widget(hud,'ShieldValue').get_text()),'보호막은 별도 숫자로 한 번만 표시')
    h.shot('Approved_HUD');yield .25
    view=c.get_mini_map();layout=runtime.get_layout();context=runtime.get_context()
    expected={(context.room_key.coord.x,context.room_key.coord.y)}
    for edge in layout.edges:
        a=(edge.a.x,edge.a.y);b=(edge.b.x,edge.b.y)
        if a in expected and a==(context.room_key.coord.x,context.room_key.coord.y):expected.add(b)
        if b==(context.room_key.coord.x,context.room_key.coord.y):expected.add(a)
    actual={(n.coordinate.x,n.coordinate.y) for n in view.nodes}
    ck(actual==expected,'첫 미니맵은 현재 방과 연결된 이웃만 공개')
    ck(all(n.definition is None for n in view.nodes if not n.visited),'미방문 방 종류·아이콘은 공개하지 않음')
    chest_settings=unreal.ARRewardChestSettings()
    relic=unreal.ARRewardGroupDefinition();relic.kind=unreal.ARRewardKind.RELIC
    relic.selection=unreal.ARWeightedChoice(id='Relics',weight=2)
    tag=unreal.GameplayTag();tag.import_text('(TagName="Item.Type.PassiveRelic")')
    reference=unreal.load_asset('/Game/Game/Objects/Items/Relics/Passive/N016/Data/DA_Relic_N016')
    tags=list(reference.get_editor_property('additional_tags'));ck(bool(tags),'실제 유물 검색 태그')
    relic.relic_filter=unreal.ARItemTagFilter(type_filter=tag,tags=[tags[0]],minimum_matches=1)
    relic.gold=unreal.ARMoneyRange(minimum=40,maximum=80)
    stat=unreal.ARRewardGroupDefinition();stat.kind=unreal.ARRewardKind.STAT
    stat.selection=unreal.ARWeightedChoice(id='Attack',weight=1)
    change=unreal.ARStatModifierSpec();change.stat_type=unreal.ARStatType.ATTACK_POWER
    change.operation=unreal.ARStatModifierOperation.PERMANENT_FLAT;change.value=8
    stat.stat=unreal.ARRewardStatDefinition(reward_id='Attack8',name=unreal.Text('공격력 +8'),
        description=unreal.Text('이번 판 동안 유지.\n유물 슬롯을\n사용하지 않습니다.'),
        icon=unreal.load_asset('/Game/Game/UI/Art/T_service_stat'),modifier=change)
    stat.gold=unreal.ARMoneyRange(minimum=100,maximum=120)
    chest_settings.groups=[relic,stat];chest_settings.skip_gold=unreal.ARMoneyRange(minimum=90,maximum=90)
    for seed in range(1,40):
        chest=unreal.new_object(unreal.ARRewardSessionComponent,outer=p);chest.set_editor_property('settings',chest_settings)
        ck(c.open_reward(chest,seed),'실제 보상 추첨 '+str(seed))
        cards=chest.get_session().cards
        if any(card.relic for card in cards) and any(card.kind==unreal.ARRewardKind.STAT for card in cards):break
        c.force_close();yield .1
    s['chest']=chest
    ck(c.get_root() is not None,'실제 유물·스탯 보상 열기');yield .5
    H.move_pointer(c.get_root(),unreal.Vector2D(0,0));yield .3
    h.shot('Approved_Reward');yield .25
    passive_ids={item.definition for item in loadout.get_loadout_inventory() if item.kind==unreal.ARLoadoutItemKind.PASSIVE_RELIC}
    ck(all(card.relic not in passive_ids for card in cards if card.relic),'시각 검사 보상도 보유 유물 제외')
    chosen=next(card for card in cards if card.kind==unreal.ARRewardKind.STAT)
    attack=p.get_stats_component().get_base_stat(unreal.ARStatType.ATTACK_POWER)
    button=H.find_reward_button(c.get_root(),cards.index(chosen),False)
    yield from h.click(button)
    ck(chest.get_session().completed,'시안 카드 버튼으로 실제 선택 완료')
    ck(p.get_stats_component().get_base_stat(unreal.ARStatType.ATTACK_POWER)==attack+8,'선택한 스탯 보상 실제 적용')

import test_run_ui_pie as h
h.suite=suite
