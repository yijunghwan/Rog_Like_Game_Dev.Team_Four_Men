"""Unreal Editor Python (editor closed): wolf boss dash shows the new black afterimage body (2026-11-21, user '늑대 돌진도 새 그림
있어'; art ArtSource/.../WolfLeader/RushAfterimage, 8 frames 400 ms loop, R/L, 'switch the rushing visual to these afterimages').

Run after import_enemy_anim_flipbooks.py (ENEMY_ANIM_ONLY=WolfLeader:RushAfterimage).
BP_Boss_Wolf: after every StartDash call -> PlayAnim(FB_WolfLeader_RushAfterimage_R/L, loop, restart) -> AnimLockUntil = now +
DashDistance / DashSpeed + 0.05 (BP_EnemyBase.UpdateAnim keeps it for the dash, then the normal anims come back).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfRush]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/WolfRushBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
FB = '/Game/Game/Art/Characters/Enemies/Ch1/WolfLeader/Flipbooks/FB_WolfLeader_RushAfterimage_'
fr, fl = u.load_asset(FB + 'R'), u.load_asset(FB + 'L')
need(fr and fl, 'rush flipbooks')
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
n_done = 0
for gr in B.list_graphs(wolf) if hasattr(B, 'list_graphs') else []:
    ed = G.get_graph_editor(gr)
    if not ed:
        continue
    for sd in [n for n in ed.list_all_nodes() if bb.title(n).splitlines()[0].replace(' ', '') == 'StartDash']:
        nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sd, 'then', True).list_connected_pins()]
        need(not any('PlayAnim' in bb.title(n).replace(' ', '') for n, _ in nxt), 'already wired')
        bb.pin(sd, 'then', True).break_pin_links()
        p = sd.get_node_pos()
        g = GB(ed, p.x + 100, p.y + 350)
        pa = g.call(BASE + '.PlayAnim', Right=fr, Left=fl, Loop=True, Restart=True)
        chain(sd, pa)
        now = g.pure(KSL + 'GetGameTimeInSeconds')
        dt = g.pure(KML + 'SafeDivide')
        g.getv('DashDistance', dt, 'A')
        g.getv('DashSpeed', dt, 'B')
        a1 = g.pure(KML + 'Add_DoubleDouble', B=0.05)
        link(dt, 'ReturnValue', a1, 'A')
        a2 = g.pure(KML + 'Add_DoubleDouble')
        link(now, 'ReturnValue', a2, 'A')
        link(a1, 'ReturnValue', a2, 'B')
        s = g.set('AnimLockUntil')
        chain(pa, s)
        link(a2, 'ReturnValue', s, 'AnimLockUntil')
        for n, pn in nxt:
            link(s, 'then', n, pn)
        n_done += 1
need(n_done, 'no StartDash call found')
bb.check_pending()
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'wolf errors ' + str(bb.errors(wolf)))
need(A.save_loaded_asset(wolf, False), 'save wolf')
u.log_warning(f'[WolfRush] done StartDash calls wired={n_done} backup {bk}')
