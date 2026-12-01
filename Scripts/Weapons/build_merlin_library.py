"""Merlin passive 1 (수정 동굴의 서고) and the right-click spell HUD on the existing item/stat/HUD APIs.

Run twice in fresh editors: the first run declares fields/functions (MERLIN_LIBRARY_DECLARE=1, or automatically when
they are missing); the second writes the graphs, rebuilds the spell admission/cast cost and updates the three DAs.

서고: every kill by the player while a Merlin staff is registered adds one permanent, stack-only player modifier
(MerlinStaff.Library.Count, max 100) and hidden growth modifiers (SP+1, MaxMana+1, MagicDefense+0.5 per kill).
Like Excalibur's Avalon growth it lives on the player, so evolution keeps it. At 100 stacks the spell costs become
16/20/28 (build_merlin_spells.spell_mana).

HUD: the runtime publishes SpellCurrent / SpellNext (and SpellProgress on tier 3) every 0.1 Player-second, only when a
value changes. The run HUD swaps the spellbook slot icon and draws the next-turn slot (FARUIStateDisplayDefinition::
HUDSkillIcons / bHUDNextSkillSlot); SpellProgress uses the existing skill charge pips.
"""

import json
import os
import traceback

import unreal

from build_merlin_staff import (
    A, ART, B, OUT, ROOT, Graph, V, cmp_int, controlled_owner, need, obj, pin, put, save, save_blueprint,
    self_value, visual_blueprint,
)
from build_merlin_spells import (
    LIBRARY_MAX, SPELL, caster_alive, install_events, library_stacks, pick, register_fields, source,
    write_admission, write_cast,
)

LIBRARY_GROWTH = 'Library.Growth'
GROWTH = (('SpellPower', 1.), ('MaxMana', 1.), ('MagicDefense', .5))
HUD_TAGS = {key: 'Item.State.MerlinStaff.Spell' + key for key in ('Current', 'Next', 'Progress', 'Resonant')}
HUD_MAX = {'Current': 0, 'Next': 0, 'Progress': 3, 'Resonant': 1}
ICONS = ('ArcaneBeam', 'RedDragonBreath', 'PropheticRockfall')


def same(g, a, b):
    return g.math('EqualEqual_ObjectObject', A=a, B=b)


def library_events(g, bind):
    """Bind/unbind the kill counter to the combat subsystem; on registration start the spell HUD first."""
    if bind:
        if B.find_graph(g.bp, 'InitHand'):
            g.own('InitHand')  # v9: deal a fresh random hand on equip / evolution
        g.own('StartSpellHUD')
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
    B.set_create_delegate_function(delegate, 'RecordLibraryFromDamage')
    need(str(B.get_create_delegate_function(delegate)) == 'RecordLibraryFromDamage', 'Bind library kills')


def stat_spec(g, stat, value, name, *, stack_only=False, display='Hidden', hud_name='', icon=None):
    values = dict(StatType=stat, Operation='Flat', Value=value, Duration=-1, Source=source(g, name), bStackOnly=stack_only,
                  HUDDisplay=display, HUDName=hud_name)
    if icon:
        values['HUDIcon'] = icon
    return V(g.action('Utilities|Struct|MakeARStatModifierSpec', **values), 'ARStatModifierSpec')


def write_library(runtime):
    g = Graph(runtime, 'RecordLibraryFromDamage')
    mage = controlled_owner(g)
    hit = g.split('ARCombatDamageResult', g.input('Result'))
    context = g.split('ARDamageHitContext', hit('HitContext'))
    # A kill credited to the player (any attack, DOT included) while this staff is registered and its owner alive.
    killed = g.yes(hit('bKilledTarget'), same(g, context('Attacker'), mage))
    credited = g.yes(g.yes(killed, g.no(same(g, g.input('Subject'), mage))), caster_alive(g, self_value(g), mage))
    skip = g.branch(credited)
    g.own('RecordLibraryKill')
    g.result()
    g.at(skip)
    g.result()

    g = Graph(runtime, 'RecordLibraryKill')
    mage = controlled_owner(g)
    full = g.branch(g.math('Less_IntInt', A=library_stacks(g, mage), B=LIBRARY_MAX))
    icon = A.load_asset(ART + '/CrystalCave/Textures/T_Icon')
    g.api('ARStatsBlueprintLibrary.ApplyStatModifier', Target=mage,
          Spec=stat_spec(g, 'SpellPower', 0, 'Library.Count', stack_only=True, display='Buff', hud_name='별지기의 서고', icon=icon))
    for stat, value in GROWTH:
        g.api('ARStatsBlueprintLibrary.ApplyStatModifier', Target=mage, Spec=stat_spec(g, stat, value, LIBRARY_GROWTH))
    g.result()
    g.at(full)
    g.result()


def write_hud(runtime):
    g = Graph(runtime, 'StartSpellHUD')
    for key in HUD_TAGS:
        g.set('HUDSpell' + key, -1)
    g.own('PublishSpellHUD')
    node = g.api('ARLoadoutItemInstance.SetGroupedItemTimerByEvent', Time=.1, TimeGroup='Player', bLooping=True)
    names = [name for name in g.ed.list_available_nodes([pin(node, 'Event')]) if name.startswith('EventDispatchers|')]
    need(len(names) == 1, 'Create spell HUD timer delegate')
    create = g.ed.create_node_from_name(names[0], unreal.Vector2D(), [pin(node, 'Event')])
    put(node, 'Event', V(create, 'OutputDelegate'))
    B.set_create_delegate_function(create, 'PublishSpellHUD')
    need(str(B.get_create_delegate_function(create)) == 'PublishSpellHUD', 'Spell HUD timer')
    g.result()

    g = Graph(runtime, 'PublishSpellHUD')
    order = g.get('SpellOrder')
    g.own('PublishSpellCurrent', Value=g.math('Conv_IntToDouble', InInt=order))
    # v9 hand: the next card is drawn at random (build_merlin_hand.py) and may have merged into the current one.
    g.own('PublishSpellNext', Value=g.math('Conv_IntToDouble', InInt=g.get('NextSpell')))
    g.own('PublishSpellResonant', Value=pick(g, 'Float', 1, 0, g.get('CurrentResonant')))
    lower = g.branch(cmp_int(g, g.get('Tier'), 3))
    running = pick(g, 'Int', g.get('ProphecyProgress'), 0, g.lt(g.now(), g.get('ProphecyUntil')))
    progress = pick(g, 'Int', 3, running, g.get('ProphecyReady'))
    g.own('PublishSpellProgress', Value=g.math('Conv_IntToDouble', InInt=progress))
    g.result()
    g.at(lower)
    g.result()

    for key in HUD_TAGS:
        g = Graph(runtime, 'PublishSpell' + key)
        value = g.input('Value')
        same_value = g.branch(g.gt(g.math('Abs', A=g.sub(g.get('HUDSpell' + key), value)), .001))
        g.set('HUDSpell' + key, value)
        g.api('ARLoadoutItemInstance.SetItemUIState', StateId=f'(TagName="{HUD_TAGS[key]}")',
              CurrentValue=value, MaximumValue=HUD_MAX[key])
        g.result()
        g.at(same_value)
        g.result()


def assign_hud(definition, tier):
    states = [value for value in definition.get_editor_property('ui_state_display_definitions')
              if str(unreal.GameplayTagLibrary.get_tag_name(value.state_id)) not in HUD_TAGS.values()]
    count = 2 if tier == 1 else 3
    big = [A.load_asset(f'{ART}/HUD/T_{name}_Icon_32') for name in ICONS[:count]]
    small = [A.load_asset(f'{ART}/HUD/T_{name}_Next_18') for name in ICONS[:count]]
    need(all(big) and all(small), 'Spell HUD icons')
    rows = [('Current', '현재 주문', dict(hud_skill_icons=big)),
            ('Next', '다음 주문', dict(hud_skill_icons=small, bHUDNextSkillSlot=True,
                                    hud_next_slot_frame=A.load_asset(ART + '/HUD/T_Slot_Next_18')))]
    rows.append(('Resonant', '공명한 주문', dict(bHUDSkillGlow=True)))
    # v10: the prophecy progress pips under the right-click slot read as noise; the staff orbs show it instead.
    for key, title, extra in rows:
        tag = unreal.GameplayTag()
        need(tag.import_text(f'(TagName="{HUD_TAGS[key]}")'), 'Spell HUD tag ' + key)
        entry = unreal.ARUIStateDisplayDefinition()
        for name, value in dict(state_id=tag, display_name=title, placement=unreal.ARItemUIStatePlacement.HUD,
                                hud_line=0, hud_skill_id=SPELL, **extra).items():
            entry.set_editor_property(name, value)
        states.append(entry)
    definition.set_editor_property('ui_state_display_definitions', states)


def main():
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    need(runtime and B.find_graph(runtime, 'StartSpell'), 'Existing Merlin spellbook runtime')
    declare_only = os.getenv('MERLIN_LIBRARY_DECLARE') == '1' or not B.find_graph(runtime, 'RecordLibraryFromDamage')
    register_fields(runtime, [('HUDSpell' + key, 'real', '-1', False) for key in HUD_TAGS], {
        'RecordLibraryFromDamage': ({'Subject': obj(unreal.Actor), 'Result': 'ARCombatDamageResult'}, {}),
        'RecordLibraryKill': ({}, {}), 'StartSpellHUD': ({}, {}), 'PublishSpellHUD': ({}, {}),
        **{'PublishSpell' + key: ({'Value': 'real'}, {}) for key in HUD_TAGS},
    })
    if declare_only:
        save(runtime)
        return dict(success=True, phase='declarations')
    if os.getenv('MERLIN_LIBRARY_ONLY') == 'kill':        # 2026-11-28: only the kill graph (HUD buff name)
        write_library(runtime)
        save_blueprint(runtime)
        return dict(success=True, phase='kill')
    write_library(runtime)
    write_hud(runtime)
    # Cost now depends on the library stacks: rebuild the admission predicate and the cast payment.
    write_admission(runtime)
    write_cast(runtime, visual_blueprint(), A.load_asset(ROOT + '/Actors/BP_MerlinRockfall'))
    install_events(runtime)
    save_blueprint(runtime)
    saved = []
    for tier, stage in enumerate(('OakStaff', 'CrystalCaveStaff', 'MerlinStaff'), start=1):
        definition = A.load_asset(f'/Game/Game/Objects/Items/Weapons/{stage}/DA/DA_{stage}')
        assign_hud(definition, tier)
        save(definition)
        saved.append(definition.get_path_name())
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    need(errors is not None and not errors, str(errors))
    return dict(success=True, phase='graphs', runtime=runtime.get_path_name(), definitions=saved)


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / 'MerlinLibrary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
