"""Author Merlin's X on the existing item, combat, action and map Blueprint APIs."""

import json
import os
import traceback

import unreal

from build_merlin_staff import (
    A, ART, B, EXCALIBUR, OUT, ROOT, Graph, V, actor_position, aim_direction,
    body, cmp_int, controlled_owner, need, obj, pin, put, save, save_blueprint,
    self_value, timed,
)
from build_merlin_spells import (
    actor_loop, call_on, can_damage, caster_alive, damage_request, end_action, get_owner,
    install_events, map_runtime, planar_point, register_fields, set_local,
    source, spell_hit, write_admission,
)
from build_merlin_prophecy import MARK, array_loop, external

COMET = 'PendragonComet'
RECOIL = 'CometRecoil'
IDLE, LIFT, STAR, FALL, SCAR = range(5)
LIFT_SECONDS, SLAM_SECONDS = .4, .25
STAR_SECONDS, IMPACT_SECONDS, END_SECONDS = 8., .4, 3.1   # v10: 6 -> 8 s
HUD_TAGS = {key: 'Item.State.MerlinStaff.Comet' + key for key in ('Gauge', 'Stage', 'Remaining', 'Charges')}
# 2026-11-26 v9 playtest: weaker but repeatable. Up to 3 stored uses, kill +4 / 1% max HP lost +1 (about 25 kills),
# impact damage x0.6 (coefficient 3 -> 1.8).
COMET_MAX_USES, COMET_KILL_CHARGE, COMET_LOSS_RATE, COMET_DAMAGE = 3, 4, 100, 1.8
# v10 (2026-11-27 playtest: charging cost damage, 3 stored uses meant nothing): one stored use, the star grows from
# your own hits on enemies inside its circle (stage 2 at 15, stage 3 at 35), auto-fall after 8 s, SP x3.0 base again
# with stage multipliers 1.0 / 1.5 / 2.2.
COMET_MAX_USES, COMET_DAMAGE = 1, 3.0
STAR_CHARGE_STAGES, STAR_RADIUS = (15, 35), 400
COMET_STAGE_MULTIPLIER = (1.0, 1.5, 2.2)


def same(g, a, b):
    return g.math('EqualEqual_ObjectObject', A=a, B=b)


def phase(g, value):
    return cmp_int(g, g.get('CometPhase'), value)


def comet_admission(g):
    other = g.branch(g.nameeq(g.input('SkillId'), COMET))
    recast = g.yes(phase(g, STAR), g.ge(g.sub(g.now(), g.get('CometBegan')), .5))
    initial = g.yes(phase(g, IDLE), g.gt(g.get('CometUses'), 0))
    g.result(ReturnValue=g.yes(cmp_int(g, g.get('Tier'), 3), g.either(initial, recast)))
    g.at(other)


def combat_events(g, bind):
    names = [name for name in g.ed.list_available_nodes([]) if name.endswith('|GetARCombatSubsystem')]
    need(len(names) == 1, 'Combat subsystem getter')
    subsystem = V(g.action(names[0]))
    g.branch(g.valid(subsystem))
    action = 'BindEventto' if bind else 'UnbindEventfrom'
    binding = g.action('AR|Combat|' + action + 'OnDamageReceived', self=subsystem)
    target = pin(binding, 'Delegate')
    names = [name for name in g.ed.list_available_nodes([target]) if name.startswith('EventDispatchers|')]
    need(len(names) == 1, 'Combat delegate node')
    delegate = g.ed.create_node_from_name(names[0], unreal.Vector2D(), [target])
    put(binding, 'Delegate', V(delegate, 'OutputDelegate'))
    B.set_create_delegate_function(delegate, 'ChargeCometFromDamage')
    need(str(B.get_create_delegate_function(delegate)) == 'ChargeCometFromDamage', 'Bind comet charge')


def write_charge(runtime):
    g = Graph(runtime, 'GrantCometUses')
    granted = g.math('Add_IntInt', A=g.get('CometUses'), B=g.math('Max', A=g.input('Count'), B=0))
    g.set('CometUses', g.math('Min', A=granted, B=COMET_MAX_USES))
    no_use = g.branch(g.gt(g.get('CometUses'), 0))
    g.set('CometGauge', 0)
    g.set('CometLoss', 0)
    g.own('PublishCometHUD')
    g.result()
    g.at(no_use)
    g.own('PublishCometHUD')
    g.result()

    g = Graph(runtime, 'ChargeCometFromDamage')
    if B.find_graph(runtime, 'ChargeCometStar'):
        g.own('ChargeCometStar', Subject=g.input('Subject'), Result=g.input('Result'))
    mage = controlled_owner(g)
    not_charging = g.branch(g.yes(g.no(g.ge(g.get('CometUses'), COMET_MAX_USES)), caster_alive(g, self_value(g), mage)))
    hit = g.split('ARCombatDamageResult', g.input('Result'))
    context = g.split('ARDamageHitContext', hit('HitContext'))
    incoming = g.branch(same(g, g.input('Subject'), mage))
    max_health = V(g.api('ARStatsBlueprintLibrary.GetFinalStat', Target=mage, StatType='MaxHealth'))
    loss = set_local(g, 'PercentLoss', 'real', g.add(g.get('CometLoss'), g.div(
        g.mul(context('HealthDamageSnapshot'), COMET_LOSS_RATE), g.math('FMax', A=1, B=max_health))))
    credit = g.math('FFloor', A=loss)
    g.set('CometLoss', g.sub(loss, credit))
    g.own('IncreaseCometGauge', Amount=credit)
    g.result()
    g.at(incoming)
    wrong_attacker = g.branch(g.yes(hit('bKilledTarget'), same(g, context('Attacker'), mage)))
    g.own('IncreaseCometGauge', Amount=COMET_KILL_CHARGE)
    g.result()
    for failure in (not_charging, wrong_attacker):
        g.at(failure)
        g.result()

    g = Graph(runtime, 'IncreaseCometGauge')
    no_credit = g.branch(g.gt(g.input('Amount'), 0))
    g.set('CometGauge', g.math('Add_IntInt', A=g.get('CometGauge'), B=g.input('Amount')))
    below_cap = g.branch(g.ge(g.get('CometGauge'), 100))
    g.own('GrantCometUses', Count=1)
    g.result()
    g.at(below_cap)
    g.own('PublishCometHUD')
    g.result()
    g.at(no_credit)
    g.result()

    g = Graph(runtime, 'ApplyCometRecoil')
    mage = controlled_owner(g)
    g.api('ARStatsBlueprintLibrary.RemoveStatModifiersBySource', Target=mage, Category='Weapon',
          SourceId='MerlinStaff.' + RECOIL)
    modifier = V(g.action('Utilities|Struct|MakeARStatModifierSpec', StatType='ManaRecoveryPerSecond',
                          Operation='Multiplicative', Value=0, Duration=10, Source=source(g, RECOIL)),
                 'ARStatModifierSpec')
    g.api('ARStatsBlueprintLibrary.ApplyStatModifier', Target=mage, Spec=modifier)
    g.result()

    from build_merlin_staff import volley_blueprint, spell_source
    volley = volley_blueprint()
    g = Graph(volley, 'RewardFirstHit')
    spent = g.branch(g.no(g.get('Refunded')))
    g.set('Refunded', True)
    owner = get_owner(g)
    state = V(g.api('ARStatsBlueprintLibrary.GetStatModifiersBySource', Target=owner,
                    Category='Weapon', SourceId='MerlinStaff.' + RECOIL))
    suppressed = g.branch(g.no(g.split('ARStatModifierQueryResult', state)('bExists')))
    g.api('ARResourceBlueprintLibrary.RestoreMana', Target=owner, Amount=g.get('ManaReward'), Source=spell_source(g))
    g.result()
    for failure in (spent, suppressed):
        g.at(failure)
        g.result()
    return volley


def write_cast(runtime):
    g = Graph(runtime, 'ExecuteComet')
    mage = controlled_owner(g)
    initial = g.branch(phase(g, STAR))
    g.set('CometHandle', g.input('Handle'))
    g.own('BeginCometFall')
    g.own('PlayCometPose', Motion='Plant', Duration=SLAM_SECONDS)
    timed(g, 'FinishCometPose', SLAM_SECONDS)
    g.result()
    g.at(initial)
    rt = set_local(g, 'CastRuntime', obj(unreal.ARMapRuntimeComponent), map_runtime(g))
    invalid = g.branch(g.yes(g.valid(rt), g.valid(V(g.api('ARMapRuntimeComponent.GetCurrentHost', self=rt)))))
    no_room = g.branch(g.no(V(g.api('ARMapRuntimeComponent.IsBusy', self=rt))))
    g.set('CometUses', g.math('Max', A=g.math('Subtract_IntInt', A=g.get('CometUses'), B=1), B=0))
    g.set('CometMap', rt)
    g.set('CometRoom', V(g.api('ARMapRuntimeComponent.GetContext', self=rt)))
    g.set('CometHandle', g.input('Handle'))
    g.set('CometBegan', g.now())
    g.set('CometPhase', LIFT)
    g.own('PublishCometHUD')
    g.own('PlayCometPose', Motion='Charge', Duration=LIFT_SECONDS)
    g.own('QueueCometTick')
    g.result()
    for failure in (invalid, no_room):
        g.at(failure)
        end_action(g, mage, g.input('Handle'))
        g.result()

    g = Graph(runtime, 'PlayCometPose')
    mage = controlled_owner(g)
    actions = V(g.api('ARBaseCharacter.GetActionComponent', self=mage))
    armor = V(g.action('Utilities|Struct|MakeARSuperArmorSpec', Duration=g.input('Duration'), Source=source(g, COMET)),
              'ARSuperArmorSpec')
    g.api('ARActionComponent.ApplyActionSuperArmor', self=actions, Handle=g.get('CometHandle'), Spec=armor)
    _, failed = body(g, 'RequestWeaponBodyAnimation', mage, SourceWeapon=self_value(g),
                     Profile=g.get('BodyProfile'), Motion=g.input('Motion'), Direction=aim_direction(g, mage),
                     Duration=g.input('Duration'), ActionHandle=g.get('CometHandle'), Loop=False)
    g.result()
    g.at(failed)
    g.result()

    g = Graph(runtime, 'FinishCometPose')
    end_action(g, controlled_owner(g), g.get('CometHandle'))
    g.result()

    g = Graph(runtime, 'CancelCometPose')
    released = g.branch(phase(g, LIFT))
    g.own('CleanupComet')
    g.own('PublishCometHUD')
    g.result()
    g.at(released)
    g.result()

    g = Graph(runtime, 'BeginCometStar')
    mage = controlled_owner(g)
    g.set('CometPoint', actor_position(g, mage))
    target = g.own('CheckRockTarget')
    use_feet = g.branch(V(target, 'Valid'))
    aimed = g.set('CometPoint', V(target, 'Point'))
    g.at(use_feet)
    start = g.set('CometBegan', g.now())
    need(V(aimed, 'then').handle().try_create_connection(pin(start, 'execute')), 'Choose star point')
    g.set('CometLastTick', g.get('CometBegan'))
    g.set('CometNextMark', 1)
    g.set('CometStage', 1)
    if 'CometCharge' in [str(n) for n in B.list_member_variable_names(runtime)]:
        g.set('CometCharge', 0)  # v10: the new star starts uncharged
    g.set('CometPhase', STAR)
    g.own('ShowCometStar')
    g.own('FinishCometPose')
    g.result()

    g = Graph(runtime, 'BeginCometFall')
    now = g.now()
    g.set('CometBegan', now)
    g.set('CometPhase', FALL)
    g.own('PublishCometHUD')
    g.set('CometOmenShown', False)
    g.own('ShowCometFall')
    g.result()


def write_update(runtime):
    g = Graph(runtime, 'QueueCometTick')
    pending = g.branch(g.no(g.get('CometTickQueued')))
    g.set('CometTickQueued', True)
    timed(g, 'AdvanceComet', 1 / 30)
    g.result()
    g.at(pending)
    g.result()

    g = Graph(runtime, 'AdvanceComet')
    g.set('CometTickQueued', False)
    idle = g.branch(g.no(phase(g, IDLE)))
    alive = caster_alive(g, self_value(g), controlled_owner(g))
    dead = g.branch(alive)
    current = V(g.api('ARMapRuntimeComponent.CanUseMapContext', self=g.get('CometMap'), Context=g.get('CometRoom')))
    match = g.branch(current)
    g.own('UpdateCometPhase')
    g.own('PublishCometHUD')
    needs_tick = g.branch(g.no(phase(g, IDLE)))
    g.own('QueueCometTick')
    g.result()
    g.at(match)
    end_after_exit = g.branch(phase(g, STAR))
    recoil = g.own('ApplyCometRecoil')
    g.at(end_after_exit)
    cleanup = g.own('CleanupComet')
    need(V(recoil, 'then').handle().try_create_connection(pin(cleanup, 'execute')), 'Recoil before cleanup')
    need(dead.handle().try_create_connection(pin(cleanup, 'execute')), 'Cleanup on death')
    g.own('FinishCometPose')
    g.own('PublishCometHUD')
    g.result()
    for stopped in (idle, needs_tick):
        g.at(stopped)
        g.result()

    g = Graph(runtime, 'UpdateCometPhase')
    elapsed = g.sub(g.now(), g.get('CometBegan'))
    not_lift = g.branch(phase(g, LIFT))
    lift_pending = g.branch(g.ge(elapsed, LIFT_SECONDS))
    g.own('BeginCometStar')
    g.result()
    g.at(not_lift)
    not_star = g.branch(phase(g, STAR))
    g.own('AdvanceCometStar', Elapsed=elapsed)
    g.result()
    g.at(not_star)
    not_fall = g.branch(phase(g, FALL))
    g.own('AdvanceCometFall', Elapsed=elapsed)
    g.result()
    g.at(not_fall)
    still_scorched = g.branch(g.ge(elapsed, END_SECONDS))
    g.own('CleanupComet')
    g.result()
    g.at(still_scorched)
    burning = g.branch(g.yes(g.ge(elapsed, .8), g.lt(elapsed, 2.8)))
    g.own('ApplyCometArea', Mode=SCAR)
    g.result()
    for failure in (lift_pending, burning):
        g.at(failure)
        g.result()

    g = Graph(runtime, 'AdvanceCometStar')
    elapsed = g.input('Elapsed')
    delta = set_local(g, 'TrackingDt', 'real', g.sub(g.now(), g.get('CometLastTick')))
    g.set('CometLastTick', g.now())
    aim = g.own('CheckRockTarget')
    skip_follow = g.branch(V(aim, 'Valid'))
    travel = g.math('Subtract_VectorVector', A=V(aim, 'Point'), B=g.get('CometPoint'))
    direction = g.math('Vector_Normal2D', A=travel)
    speed = g.math('FMin', A=g.math('VSizeXY', A=travel), B=g.mul(delta, 400))
    point = g.math('Add_VectorVector', A=g.get('CometPoint'), B=g.math('Multiply_VectorFloat', A=direction, B=speed))
    moved = g.set('CometPoint', point)
    g.at(skip_follow)
    draw = g.own('UpdateCometStarArt', Elapsed=elapsed)
    need(V(moved, 'then').handle().try_create_connection(pin(draw, 'execute')), 'Draw moving star')
    tick = g.get('CometNextMark')
    skip_mark = g.branch(g.yes(g.ge(elapsed, tick), g.ge(6, tick)))
    g.own('ApplyCometArea', Mode=STAR)
    marked = g.set('CometNextMark', g.math('Add_IntInt', A=tick, B=1))
    g.at(skip_mark)
    auto = g.branch(g.yes(g.ge(elapsed, STAR_SECONDS), g.gt(g.get('CometNextMark'), 6)))
    need(V(marked, 'then').handle().try_create_connection(pin(auto.node, 'execute')), 'Complete sixth mark before fall')
    g.own('BeginCometFall')
    mage = controlled_owner(g)
    actions = V(g.api('ARBaseCharacter.GetActionComponent', self=mage))
    occupied = g.branch(g.no(g.gt(V(g.api('ARActionComponent.GetActiveActionCount', self=actions)), 0)))
    request = V(g.action('Utilities|Struct|MakeARActionRequest', TimeGroup='Player',
                         bBlockRollWhileActive=True, bBlockBasicMovementWhileActive=True), 'ARActionRequest')
    started = g.api('ARActionComponent.TryStartAction', self=actions, Request=request)
    could_not_pose = g.branch(V(g.api('ARActionComponent.IsActionActive', self=actions, Handle=V(started))))
    g.set('CometHandle', V(started))
    g.own('PlayCometPose', Motion='Plant', Duration=SLAM_SECONDS)
    timed(g, 'FinishCometPose', SLAM_SECONDS)
    g.result()
    for skipped in (auto, occupied, could_not_pose):
        g.at(skipped)
        g.result()

    g = Graph(runtime, 'AdvanceCometFall')
    elapsed = g.input('Elapsed')
    not_omen = g.branch(g.yes(g.ge(elapsed, .15), g.no(g.get('CometOmenShown'))))
    g.set('CometOmenShown', True)
    omen = g.own('ShowCometOmen')
    g.at(not_omen)
    still_falling = g.branch(g.ge(elapsed, IMPACT_SECONDS))
    need(V(omen, 'then').handle().try_create_connection(pin(still_falling.node, 'execute')), 'Strike after meteor warning')
    g.set('CometPhase', SCAR)
    g.own('ShowCometSilhouettes')
    g.own('ApplyCometArea', Mode=FALL)
    g.own('PopCometRoomMarks')
    g.own('ApplyCometRecoil')
    g.own('ShowCometImpact')
    g.result()
    g.at(still_falling)
    g.result()


def write_damage(runtime, mark):
    g = Graph(runtime, 'ApplyCometArea')
    mage = controlled_owner(g)
    mode = g.input('Mode')
    point = g.get('CometPoint')
    radius = g.math('SelectFloat', A=250, B=400, bPickA=cmp_int(g, mode, SCAR))
    target, finished = actor_loop(g, unreal.ARBaseEnemy.static_class())
    distance = g.math('VSizeXY', A=g.math('Subtract_VectorVector', A=actor_position(g, target), B=point))
    g.branch(g.yes(can_damage(g, mage, target), g.ge(radius, distance)))
    g.branch(V(g.own('IsInProphecyRoom', Runtime=g.get('CometMap'), Target=target), 'InRoom'))
    not_mark = g.branch(cmp_int(g, mode, STAR))
    g.own('ApplyProphecyMark', Target=target, Item=self_value(g), Cap=5, Amount=1)
    g.at(not_mark)
    not_burn = g.branch(cmp_int(g, mode, SCAR))
    request = damage_request(g, mage, target, 'DragonBurn', .1, 'Fire', False, True)
    fire = V(g.action('Utilities|Struct|MakeARDamageOverTimeSpec', DamageRequest=request, Duration=3,
                      TickInterval=1, DotName='MerlinStaff.CometCraterBurn', bApplyStaggerAndGroggyEachTick=False),
             'ARDamageOverTimeSpec')
    options = V(g.action('Utilities|Struct|MakeARDotApplyOptions',
                         ReapplyPolicy='RefreshDuration', bResetTickOnRefresh=False), 'ARDotApplyOptions')
    g.api('ARCombatBlueprintLibrary.ApplyDamageOverTimeWithOptions', Spec=fire, Options=options)
    g.at(not_burn)
    stage = g.get('CometStage')
    multiplier = g.math('SelectFloat', A=COMET_STAGE_MULTIPLIER[2], B=g.math('SelectFloat', A=COMET_STAGE_MULTIPLIER[1],
                        B=COMET_STAGE_MULTIPLIER[0], bPickA=cmp_int(g, stage, 2)), bPickA=cmp_int(g, stage, 3))
    direct = g.math('SelectFloat', A=1.3, B=1, bPickA=g.ge(150, distance))
    spell_hit(g, mage, target, COMET, g.mul(COMET_DAMAGE, g.mul(multiplier, direct)), stagger=3, base=1)
    g.at(finished)
    g.result()

    g = Graph(runtime, 'PopCometRoomMarks')
    marks = V(g.own('CollectRoomProphecyMarks', Runtime=g.get('CometMap')), 'Marks')
    rune, finished = array_loop(g, marks)
    g.branch(g.valid(rune))
    g.own('ShowCometMarkHit', Target=get_owner(g, rune), Count=external(g, rune, mark, 'Count'))
    call_on(g, mark, 'PopMark', rune, Multiplier=1)
    g.at(finished)
    g.result()


def skill_row():
    sword = A.load_asset(EXCALIBUR + '/DA/DA_Excalibur')
    template = next(row for row in sword.get_editor_property('skill_definitions')
                    if str(row.get_editor_property('skill_id')) == 'Liberation')
    action = unreal.ARActionRequest()
    action.set_editor_property('time_group', unreal.ARTimeGroup.PLAYER)
    action.set_editor_property('bBlockRollWhileActive', True)
    action.set_editor_property('bBlockBasicMovementWhileActive', True)
    row = unreal.ARSkillDefinition()
    values = dict(skill_id=COMET, input_tag=template.get_editor_property('input_tag'), bShowOnHUD=True,
                  hud_sort_order=4, skill_display_name='펜드래건의 혜성',
                  skill_description='별의 범위 안에 예언을 새깁니다. X를 다시 눌러 혜성을 떨어뜨리고 방 안의 표식을 기폭합니다.',
                  skill_icon=A.load_asset(ART + '/HUD/T_PendragonComet_Icon_32'),
                  resource_cost=unreal.ARResourceCost(mana=0, stamina=0), action_request=action,
                  base_cooldown=0., minimum_cooldown=0., bApplyCooldownReduction=False,
                  cooldown_time_group=unreal.ARTimeGroup.PLAYER)
    for name, value in values.items():
        row.set_editor_property(name, value)
    return row


def write_hud_readout(runtime):
    g = Graph(runtime, 'GetCometHUDState')
    holding = phase(g, STAR)
    elapsed = g.sub(g.now(), g.get('CometBegan'))
    remaining = g.math('FClamp', Value=g.sub(STAR_SECONDS, elapsed), Min=0, Max=STAR_SECONDS)
    g.result(Uses=g.get('CometUses'), Gauge=g.get('CometGauge'), Holding=holding,
             Remaining=g.math('SelectFloat', A=g.div(g.math('FCeil', A=g.mul(remaining, 10)), 10), B=0, bPickA=holding),
             Stage=g.math('SelectInt', A=g.get('CometStage'), B=0, bPickA=holding))

    g = Graph(runtime, 'PublishCometHUD')
    state = g.own('GetCometHUDState')
    for key in ('Stage', 'Remaining'):
        g.own('PublishComet' + key, Value=V(state, key))
    # Stored uses as pips while idle; the star's own stage pips take the slot while it is up.
    uses = g.math('Conv_IntToDouble', InInt=V(state, 'Uses'))
    g.own('PublishCometCharges', Value=g.math('SelectFloat', A=0, B=uses, bPickA=V(state, 'Holding')))
    active = g.branch(phase(g, IDLE))
    power = g.math('SelectFloat', A=100, B=V(state, 'Gauge'), bPickA=g.ge(V(state, 'Uses'), COMET_MAX_USES))
    g.own('PublishCometGauge', Value=power)
    g.result()
    g.at(active)
    already_hidden = g.branch(g.ge(g.get('HUDGauge'), 0))
    g.set('HUDGauge', -1)
    g.api('ARLoadoutItemInstance.RemoveItemUIState', StateId=f'(TagName="{HUD_TAGS["Gauge"]}")')
    g.result()
    g.at(already_hidden)
    g.result()

    for key, total in (('Stage', 3), ('Remaining', STAR_SECONDS), ('Gauge', 100), ('Charges', COMET_MAX_USES)):
        g = Graph(runtime, 'PublishComet' + key)
        value = g.input('Value')
        same_value = g.branch(g.gt(g.math('Abs', A=g.sub(g.get('HUD' + key), value)), .001))
        g.set('HUD' + key, value)
        g.api('ARLoadoutItemInstance.SetItemUIState', StateId=f'(TagName="{HUD_TAGS[key]}")',
              CurrentValue=value, MaximumValue=total)
        g.result()
        g.at(same_value)
        g.result()


def assign_hud(definition):
    states = [value for value in definition.get_editor_property('ui_state_display_definitions')
              if str(unreal.GameplayTagLibrary.get_tag_name(value.state_id)) not in HUD_TAGS.values()]
    for state, title, display, timed in (
        ('Gauge', '혜성 사용권 충전', unreal.ARItemUIStateDisplayType.GAUGE, False),
        ('Stage', '혜성 충전 단계', unreal.ARItemUIStateDisplayType.SMALL_STACK, False),
        ('Remaining', '별 유지 시간', unreal.ARItemUIStateDisplayType.GAUGE, True),
    ):
        tag = unreal.GameplayTag()
        need(tag.import_text(f'(TagName="{HUD_TAGS[state]}")'), 'Comet HUD tag ' + state)
        entry = unreal.ARUIStateDisplayDefinition()
        for key, value in dict(state_id=tag, display_name=title, display_type=display,
                               placement=unreal.ARItemUIStatePlacement.HUD, hud_line=0, hud_skill_id=COMET,
                               bHUDTimeSeconds=timed, bHUDHideWhenZero=state != 'Gauge', max_display_slots=3).items():
            entry.set_editor_property(key, value)
        states.append(entry)
    definition.set_editor_property('ui_state_display_definitions', states)


def main():
    from build_merlin_comet_fx import prepare_art, write_art
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    mark = A.load_asset(MARK)
    need(runtime and mark and B.find_graph(runtime, 'CollectRoomProphecyMarks'), 'Existing Q and mark assets')
    declare_only = os.getenv('MERLIN_COMET_DECLARE') == '1' or not B.find_graph(runtime, 'ExecuteComet')
    art, fields, functions = prepare_art(author=declare_only)
    state_fields = (
        ('CometUses', 'int', '0'), ('CometGauge', 'int', '0'), ('CometLoss', 'real', '0'),
        ('CometPhase', 'int', '0'), ('CometStage', 'int', '1'), ('CometNextMark', 'int', '1'),
        ('CometBegan', 'real', '0'), ('CometLastTick', 'real', '0'), ('CometPoint', 'vector', ''),
        ('CometTickQueued', 'bool', 'false'), ('CometOmenShown', 'bool', 'false'),
        ('CometMap', obj(unreal.ARMapRuntimeComponent), ''), ('CometRoom', 'ARMapContext', ''),
        ('CometHandle', 'ARActionHandle', ''),
    )
    methods = {
        'GrantCometUses': {'Count': 'int'},
        'ChargeCometFromDamage': {'Subject': obj(unreal.Actor), 'Result': 'ARCombatDamageResult'},
        'IncreaseCometGauge': {'Amount': 'int'},
        'ExecuteComet': {'Handle': 'ARActionHandle'}, 'PlayCometPose': {'Motion': 'name', 'Duration': 'real'},
        'AdvanceCometStar': {'Elapsed': 'real'}, 'AdvanceCometFall': {'Elapsed': 'real'},
        'ApplyCometArea': {'Mode': 'int'},
    }
    methods.update({name: {} for name in (
        'ApplyCometRecoil', 'FinishCometPose', 'CancelCometPose', 'BeginCometStar', 'BeginCometFall', 'PublishCometHUD',
        'QueueCometTick', 'AdvanceComet', 'UpdateCometPhase', 'PopCometRoomMarks',
    )})
    functions.update({name: (inputs, {}) for name, inputs in methods.items()})
    functions['GetCometHUDState'] = ({}, {'Uses': 'int', 'Gauge': 'int', 'Holding': 'bool', 'Remaining': 'real', 'Stage': 'int'})
    functions.update({'PublishComet' + key: ({'Value': 'real'}, {}) for key in HUD_TAGS})
    fields += [('HUD' + key, 'real', '-1', False) for key in HUD_TAGS]
    register_fields(runtime, fields + [(*field, False) for field in state_fields], functions)
    if declare_only:
        save(runtime)
        return dict(success=True, phase='declarations')
    volley = write_charge(runtime)
    write_cast(runtime)
    write_update(runtime)
    write_damage(runtime, mark)
    write_hud_readout(runtime)
    write_art(runtime, mark, art)
    write_admission(runtime)
    install_events(runtime)
    row = skill_row()
    save_blueprint(runtime)
    save_blueprint(volley)
    definition = A.load_asset(ROOT + '/DA/DA_MerlinStaff')
    prior = [item for item in definition.get_editor_property('skill_definitions')
             if str(item.get_editor_property('skill_id')) != COMET]
    definition.set_editor_property('skill_definitions', prior + [row])
    assign_hud(definition)
    save(definition)
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    need(errors is not None and not errors, str(errors))
    return dict(success=True, runtime=runtime.get_path_name(), definition=definition.get_path_name())


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / 'PendragonComet.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
