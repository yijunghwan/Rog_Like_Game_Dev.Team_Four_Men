"""Unreal Editor Python (editor closed), 2026-12-04.
 1 '아서 기본 배기할 때 전조표시하고 배고 전조사라지는 느낌': the slash body anim reached its swing frame at the blink (windup end),
   the hit + warning end came ArthurSlashTele (0.35 s) later. Arrival path: after the warning ground FX -> PlayAnim(AnimAttackR/L,
   Loop false, Restart true) = the slash body restarts at arrival; its swing frame is timed to the windup (0.32 s) -> lands with the
   hit timer (0.35 s).
 2 '늑대 연속 물기 한번 물고 딜레이 있고 다시 물고 … 텀을 좀 추가': BP_Boss_Wolf OnAttackRelease StartCombo Interval 0.35 -> 0.6.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, lit, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SlashAnimBiteGap]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SlashAnimBiteGapBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_Boss_Arthur', 'Ch1/BP_Boss_Wolf'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '')
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
warn = []
for n in ev.list_all_nodes():
    if t(n) != 'SpawnGroundFX':
        continue
    src = list(bb.pin(n, 'LoopFB').list_connected_pins())
    if src and t(src[0].get_owning_node()) == 'PhaseFB':
        pf = src[0].get_owning_node()
        if 'BasicWarningWorld' in str(bb.pin(pf, 'P1').get_pin_value()):
            warn.append(n)
need(len(warn) == 1, f'basic warning spawn {len(warn)}')
w = warn[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(w, 'then', True).list_connected_pins()]
need(len(nxt) == 1 and t(nxt[0][0]) == 'SetTimerbyEvent', 'warning -> hit timer')
bb.pin(w, 'then', True).break_pin_links()
p = w.get_node_pos()
g = GB(ev, p.x + 100, p.y - 380)
pa = g.call(BASE + '.PlayAnim', Loop=False, Restart=True)
link(w, 'then', pa, 'execute')
g.getv('AnimAttackR', pa, 'Right')
g.getv('AnimAttackL', pa, 'Left')
link(pa, 'then', nxt[0][0], nxt[0][1])
B.compile_blueprint(art)
need(not bb.errors(art), 'arthur errors')
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save arthur')

wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
hit = 0
for gr in B.list_graphs(wolf):
    for n in G.get_graph_editor(gr).list_all_nodes():
        if t(n) == 'StartCombo' and n.get_class().get_name() == 'K2Node_CallFunction':
            old = bb.pin(n, 'Interval').get_pin_value()
            lit(n, 'Interval', 0.6)
            hit += 1
need(hit == 1, f'wolf StartCombo {hit}')
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'wolf errors')
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save wolf')
u.log_warning(f'[SlashAnimBiteGap] arthur arrival PlayAnim ok | wolf bite Interval {old} -> 0.6 | backup {bk}')
