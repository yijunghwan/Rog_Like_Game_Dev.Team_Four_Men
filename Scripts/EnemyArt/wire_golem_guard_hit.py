"""Unreal Editor Python (editor closed): giant stone golem GuardHit drawing (2026-11-18, user '거대 골렘 연결').
BP_GiantStoneGolem.DoParry (= a hit was blocked by the shield while guarding) starts with
SetAttackAnim(FB_GiantGolemKnight_GuardHit_R / _L) -> the shield-shake reaction (12 frames, 0.42 s), then the parry as before.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need, link, lit, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[GuardHit]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/GuardHitBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_GiantStoneGolem.uasset', bk)
FBD = '/Game/Game/Art/Characters/Enemies/Ch3/GiantGolemKnight/Flipbooks/FB_GiantGolemKnight_GuardHit_'
r, l = u.load_asset(FBD + 'R'), u.load_asset(FBD + 'L')
need(r and l, 'GuardHit flipbooks')
golem = bb.load(BPS + 'Ch3/BP_GiantStoneGolem')
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
ed = bb.graph(golem, 'DoParry')
need(not [n for n in ed.list_all_nodes() if 'setattackanim' in bb.title(n).replace(' ', '').lower()], 'already wired')
e = bb.entry_of(ed)
g = GB(ed, 0, -500)
sa = g.call(BASE + '.SetAttackAnim')
fps = [p for p in bb.input_pins(sa) if p not in ('execute', 'self')]
need(len(fps) == 2, 'SetAttackAnim pins ' + str(fps))
rp = [p for p in fps if p.upper().endswith('R')] or [fps[0]]
lp = [p for p in fps if p not in rp]
lit(sa, rp[0], r)
lit(sa, lp[0], l)
old = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(e, 'then', True).list_connected_pins()]
link(e, 'then', sa, 'execute')
for tn, tp in old:
    link(sa, 'then', tn, tp)
B.compile_blueprint(golem)
need(not bb.errors(golem), 'errors ' + str(bb.errors(golem)))
need(u.EditorAssetLibrary.save_loaded_asset(golem, False), 'save')
u.log_warning(f'[GuardHit] DoParry -> SetAttackAnim({rp[0]}=R, {lp[0]}=L) then {[bb.title(t) for t, _ in old]}, backup {bk}')
