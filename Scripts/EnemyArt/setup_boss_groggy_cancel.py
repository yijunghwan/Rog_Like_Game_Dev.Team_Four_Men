"""Unreal Editor Python (editor closed): boss skill effects keep running after recovery and alongside other skills,
but stop when the boss goes groggy (2026-11-15, user '후딜이 끝난 뒤에도 계속 실행되게, 그로기에서는 취소되게',
'다른 스킬이 시전돼도 그냥 같이 되게').

Boss BPs only (backup first). No BP_EnemyBase / C++ / AI loop changes.
  BP_BossBase: GroggyCancelEvents (Name[], per boss), EffectEpoch (int, +1 on every cancel),
    CancelBossEffects = EffectEpoch += 1 -> for each name: ClearTimer by function name (self).
    Called right after the groggy stun in EnterPhase2 (phase groggy) and in On Groggy Gauge Depleted (gauge groggy).
  Per boss GroggyCancelEvents = the repeating skill timers (not bleed / curse zones / core waves):
  BP_Boss_OrkLord: Evt_ComboCast uses Delay (not a timer) -> remember EffectEpoch before the Delay and only cast
    when it is unchanged after it.
Spawned projectiles / lasers already in the world are left as they are.
Re-run after setup_ork_lord.py / setup_dungeon_core.py / setup_arthur.py rebuild those BPs (after setup_boss_addons.py:
the lists include the addon events, so on a rebuild run setup_boss_addons.py first).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[GroggyCancel]'
P = Path(u.Paths.project_dir()).resolve()
CANCEL = {
    'Ch1/BP_Boss_Wolf': ['Evt_GroundSlam', 'Evt_Frenzy', 'Evt_LeapAgain', 'Evt_LeapPrep', 'Evt_LeapGo', 'Evt_LeapRing', 'Evt_DashSlash'],
    'Ch2/BP_Boss_OrkLord': ['Evt_FireVolley', 'Evt_LightningAgain', 'Evt_LightningPrep', 'Evt_LightningStrike',
                            'Evt_EarthAgain', 'Evt_EarthPrep', 'Evt_EarthStrike'],
    'Ch3/BP_Boss_DungeonCore': ['Evt_ConcRing', 'Evt_SpiralShot', 'Evt_ZoneWave', 'Evt_ZoneHit', 'Evt_ConvergeWave', 'Evt_RadialWave',
                                'Evt_OrbAgain', 'Evt_OrbFire'],
    'Final/BP_Boss_Arthur': ['Evt_AfterImage', 'Evt_Backstab', 'Evt_CrescentVolley', 'Evt_FeatherAim', 'Evt_FeatherFire',
                             'Evt_RainWave', 'Evt_FlurryBurst', 'Evt_FlurryLunge', 'Evt_FlurryHit', 'Evt_SlashLine',
                             'Evt_SpikeStart', 'Evt_SpikeMark', 'Evt_SpikeHit', 'Evt_SlashRound', 'Evt_BackstabAgain', 'Evt_BlinkSlashHit', 'Evt_BlinkSlashAgain', 'Evt_ZoneWave'],
}
bk = P / ('Saved/GroggyCancelBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ['Base/BP_BossBase'] + list(CANCEL):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
log('backup ' + str(bk))

# ---------------------------------------------------------------- BP_BossBase
boss = bb.load(BPS + 'Base/BP_BossBase')
BOSS = bb.cls_path(boss)
ev = G.get_graph_editor(B.find_event_graph(boss))
if not G.get_graph_editor_by_name(boss, 'CancelBossEffects'):
    bb.add_var(boss, ev, 'GroggyCancelEvents', B.get_array_type(bb.T('name')), '', 'Boss', editable=True)
    bb.add_var(boss, ev, 'EffectEpoch', bb.T('int'), 0, 'Boss', editable=False)
    ed = bb.new_function(boss, 'CancelBossEffects')
    B.compile_blueprint(boss)
    ed = bb.graph(boss, 'CancelBossEffects')
    g = GB(ed, 0, 0)
    e = g._place(bb.entry_of(ed), True)
    se = g.set('EffectEpoch')
    chain(e, se)
    ad = g.pure(KML + 'Add_IntInt', B=1)
    g.getv('EffectEpoch', ad, 'A')
    link(ad, 'ReturnValue', se, 'EffectEpoch')
    fe = g.macro('ForEachLoop')
    chain(se, fe, 'then', 'Exec')
    g.getv('GroggyCancelEvents', fe, 'Array')
    ct = g.call(KSL + 'K2_ClearTimer')
    link(fe, 'LoopBody', ct, 'execute')
    link(g.self_(), 'self', ct, 'Object')
    cs = g.pure('/Script/Engine.KismetStringLibrary.Conv_NameToString')
    link(fe, 'Array Element', cs, 'InName')
    link(cs, 'ReturnValue', ct, 'FunctionName')
    bb.check_pending()

    # call it right after both groggy stuns (EnterPhase2 + gauge depleted): CC.then -> Cancel -> (old next)
    ev = G.get_graph_editor(B.find_event_graph(boss))
    ccs = [n for n in ev.list_all_nodes() if 'CrowdControl' in bb.title(n).replace(' ', '')]
    need(len(ccs) == 2, 'two groggy ApplyCrowdControl nodes: ' + str(len(ccs)))
    for cc in ccs:
        nxt = list(bb.pin(cc, 'then', True).list_connected_pins())
        pos = cc.get_node_pos()
        g = GB(ev, pos.x + 120, pos.y - 260)
        c = g.call(BOSS + '.CancelBossEffects')
        bb.pin(cc, 'then', True).break_pin_links()
        link(cc, 'then', c, 'execute')
        for q in nxt:
            link(c, 'then', q.get_owning_node(), str(q.get_pin_name()))
    B.compile_blueprint(boss)
    need(not bb.errors(boss), 'BossBase errors: ' + str(bb.errors(boss)))
    need(u.EditorAssetLibrary.save_loaded_asset(boss, False), 'save BossBase')
    log('BossBase CancelBossEffects')

# ---------------------------------------------------------------- per boss lists (+ Ork combo Delay guard)
for rel, names in CANCEL.items():
    bp = bb.load(BPS + rel)
    evg = G.get_graph_editor(B.find_event_graph(bp))
    have = {bb.title(n).split('\n')[0] for n in evg.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent'}
    missing = [n for n in names if n not in have]
    need(not missing, rel + ' missing events ' + str(missing))
    if rel.endswith('OrkLord') and 'ComboEpoch' not in [str(v) for v in B.list_member_variable_names(bp)]:
        bb.add_var(bp, evg, 'ComboEpoch', bb.T('int'), 0, 'OrkLord', editable=False)
        B.compile_blueprint(bp)
        evg = G.get_graph_editor(B.find_event_graph(bp))
        dl = [n for n in evg.list_all_nodes() if bb.title(n).startswith('Delay')]
        need(len(dl) == 1, 'ork Delay')
        dl = dl[0]
        before = list(bb.pin(dl, 'execute').list_connected_pins())
        after = list(bb.pin(dl, 'then', True).list_connected_pins())
        pos = dl.get_node_pos()
        g = GB(evg, pos.x, pos.y - 300)
        sv = g.set('ComboEpoch')
        g.getv('EffectEpoch', sv, 'ComboEpoch')
        bb.pin(dl, 'execute').break_pin_links()
        for q in before:
            link(q.get_owning_node(), str(q.get_pin_name()), sv, 'execute')
        link(sv, 'then', dl, 'execute')
        g.row(pos.x + 200, pos.y + 300)
        eq = g.pure(KML + 'EqualEqual_IntInt')
        g.getv('ComboEpoch', eq, 'A')
        g.getv('EffectEpoch', eq, 'B')
        br = g.branch()
        bb.pin(dl, 'then', True).break_pin_links()
        link(dl, 'then', br, 'execute')
        link(eq, 'ReturnValue', br, 'Condition')
        for q in after:
            link(br, 'then', q.get_owning_node(), str(q.get_pin_name()))
        bb.check_pending()
        log('ork combo Delay guarded')
    B.compile_blueprint(bp)
    cdo = u.get_default_object(B.generated_class(bp))
    cdo.set_editor_property('GroggyCancelEvents', [u.Name(n) for n in names])
    B.compile_blueprint(bp)
    err = bb.errors(bp)
    need(not err, rel + ' errors: ' + str(err))
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
    log(f'{rel}: {names}')
log('all done')
