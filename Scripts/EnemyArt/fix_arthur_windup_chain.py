"""Unreal Editor Python (editor closed), 2026-11-28 animation audit (Saved/BossSoak/anim1): every Arthur skill played the basic
slash body (Crescent held its last frame ~5 s). BP_Boss_Arthur OnAttackWindupStart: the Arthur prefix (Set bAimLocked -> Branch
bTransforming -> else Branch(Whirl) -> SpawnBodyFX) never continued, so SkillAnimByAttack (skill body anim), PrepCrescent /
PrepShadowHand / the whirl ground warning and the Parent call (windup telegraph) were cut off. Broken already in the committed
0.7.1 asset. Fix: Branch(bTransforming).then, Branch(Whirl).else and SpawnBodyFX.then -> SkillAnimByAttack.execute (the original
chain behind it is unchanged).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurWindup]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurWindupBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
gr = bb.graph(ar, 'OnAttackWindupStart')
nodes = gr.list_all_nodes()


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


sk = [n for n in nodes if t(n) == 'SkillAnimByAttack']
need(len(sk) == 1, 'SkillAnimByAttack')
sk = sk[0]
need(not bb.pin(sk, 'execute').list_connected_pins(), 'already linked')
aim = [n for n in nodes if t(n) == 'SetbAimLocked']
need(len(aim) == 1, 'Set bAimLocked')
tr = [q.get_owning_node() for q in bb.pin(aim[0], 'then', True).list_connected_pins()]
need(len(tr) == 1 and t(tr[0]) == 'Branch', 'transform branch')
tr = tr[0]
wb = [q.get_owning_node() for q in bb.pin(tr, 'else', True).list_connected_pins()]
need(len(wb) == 1 and t(wb[0]) == 'Branch', 'whirl branch')
wb = wb[0]
fx = [q.get_owning_node() for q in bb.pin(wb, 'then', True).list_connected_pins()]
need(len(fx) == 1 and t(fx[0]) == 'SpawnBodyFX', 'whirl body fx')
fx = fx[0]
for node, pn in ((tr, 'then'), (wb, 'else'), (fx, 'then')):
    need(not bb.pin(node, pn, True).list_connected_pins(), f'{t(node)}.{pn} already linked')
    link(node, pn, sk, 'execute')
B.compile_blueprint(ar)
need(not bb.errors(ar), 'errors ' + str(bb.errors(ar)))
need(u.EditorAssetLibrary.save_loaded_asset(ar, False), 'save')
u.log_warning(f'[ArthurWindup] windup chain reconnected to SkillAnimByAttack, backup {bk}')
