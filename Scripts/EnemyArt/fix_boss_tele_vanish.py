"""Unreal Editor Python (editor closed): boss telegraphs disappear when the skill starts (2026-11-14, user
'전조는 스킬 시작하면 사라지게끔 시간 조절도 다 해줘').

Boss BPs only (BP_BossBase + 4 bosses, backup first). No BP_EnemyBase / C++ / AI loop changes.
  * BP_BossBase: new function ClearWindupTelegraph = IsValid(ActiveTelegraph) -> DestroyActor.
    (BP_EnemyBase registers the windup telegraph as an action hitbox, so it otherwise lives until the recovery ends.)
  * every boss OnAttackRelease override: Entry -> ClearWindupTelegraph -> (existing routing).
  * every boss ShowBossTele: Hold forced to 0 -> the blinking boss telegraph is gone at the hit moment
    (Duration already = Scaled(WindupSeconds) / hit interval). BP_CoreLaser lasers keep their own Hold (= the laser).
Re-run after setup_ork_lord.py / setup_dungeon_core.py / setup_arthur.py rebuild those BPs.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[TeleVanish]'
P = Path(u.Paths.project_dir()).resolve()
BOSSES = ('Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur')
bk = P / ('Saved/TeleVanishBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Base/BP_BossBase',) + BOSSES:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
log('backup ' + str(bk))

boss = bb.load(BPS + 'Base/BP_BossBase')
BOSS = bb.cls_path(boss)
if not G.get_graph_editor_by_name(boss, 'ClearWindupTelegraph'):
    ed = bb.new_function(boss, 'ClearWindupTelegraph')
    g = GB(ed, 0, 0)
    e = g._place(bb.entry_of(ed), True)
    iv = g.macro('IsValid')
    chain(e, iv, 'then', 'exec')
    g.getv('ActiveTelegraph', iv, 'InputObject')
    d = g.call('/Script/Engine.Actor.K2_DestroyActor')
    link(iv, 'Is Valid', d, 'execute')
    g.getv('ActiveTelegraph', d, 'self')
    bb.check_pending()
    B.compile_blueprint(boss)
    need(not bb.errors(boss), 'BossBase errors: ' + str(bb.errors(boss)))
    need(u.EditorAssetLibrary.save_loaded_asset(boss, False), 'save BossBase')
    log('BossBase ClearWindupTelegraph')

for rel in BOSSES:
    bp = bb.load(BPS + rel)
    # release: clear the windup telegraph first
    ed = G.get_graph_editor_by_name(bp, 'OnAttackRelease')
    need(ed, rel + ' OnAttackRelease override')
    entry = bb.entry_of(ed)
    if not [n for n in ed.list_all_nodes() if 'ClearWindupTelegraph' in bb.title(n).replace(' ', '')]:
        nxt = [q for q in bb.pin(entry, 'then', True).list_connected_pins()]
        g = GB(ed, entry.get_node_pos().x + 160, entry.get_node_pos().y - 220)
        c = g.call(BOSS + '.ClearWindupTelegraph')
        bb.pin(entry, 'then', True).break_pin_links()
        link(entry, 'then', c, 'execute')
        for q in nxt:
            link(c, 'then', q.get_owning_node(), str(q.get_pin_name()))
    # ShowBossTele: Hold -> 0
    st = G.get_graph_editor_by_name(bp, 'ShowBossTele')
    if st:
        se = bb.entry_of(st)
        for q in list(bb.pin(se, 'Hold', True).list_connected_pins()):
            n, pn = q.get_owning_node(), str(q.get_pin_name())
            bb.pin(se, 'Hold', True).break_pin_links()
            lit(n, pn, 0.0)
    B.compile_blueprint(bp)
    err = bb.errors(bp)
    need(not err, rel + ' errors: ' + str(err))
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
    log(rel + ' done')
log('all done')
