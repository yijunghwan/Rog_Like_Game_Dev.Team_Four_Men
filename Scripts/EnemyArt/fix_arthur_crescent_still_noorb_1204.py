"""Unreal Editor Python (headless), 2026-12-04 user:
 1 '아서 검기 날리기 스킬 쓸 때 움직이는데 가만히 있게해': the crescent volley (CrescentShots x CrescentInterval, phase 2 x1.2 shots)
   keeps firing after the attack recovery ends (recovery shrinks with attack speed, phase 2 +20 %), so the chase loop moves Arthur.
   CastCrescent: Set CrescentIndex -> ApplyCrowdControl(Self, Root, CrescentShots * CrescentInterval + 0.1, no tenacity)
   -> Evt_CrescentVolley. Root = no basic movement, does not cancel the action. 'Crescent' also added to NoMoveAttacks.
 2 '원기옥은 스킬에서 일단 제외': SafeBlast removed from Attacks and from the SkillIds / SkillFirstDelays / SkillLocks gate (same index).
   Graph (CastSafeBlast, Evt_SafeRound ...) left as is. The BP file is backed up to Saved/ArthurNoOrbBackup_<time> for restoring.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, COMBAT, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CrescentStill]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurNoOrbBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
done = []

bp = bb.load(BPS + 'Final/BP_Boss_Arthur')
ed = bb.graph(bp, 'CastCrescent')
nodes = ed.list_all_nodes()
need(not any(t(n) == 'ApplyCrowdControl' for n in nodes), 'already done')
si = [n for n in nodes if t(n) == 'SetCrescentIndex']
need(len(si) == 1, 'Set CrescentIndex ' + str(len(si)))
si = si[0]
nx = [q.get_owning_node() for q in bb.pin(si, 'then', True).list_connected_pins()]
need(len(nx) == 1 and 'CrescentVolley' in t(nx[0]), 'next ' + str([t(o) for o in nx]))
vol = nx[0]
bb.pin(si, 'then', True).break_pin_links()
p = si.get_node_pos()
g = GB(ed, p.x + 40, p.y + 420)
cc = g.call(COMBAT + 'ApplyCrowdControl', CCType='Root', bAffectedByTenacity=False)
link(g.self_(), 'self', cc, 'Target')
fi = g.pure(KML + 'Conv_IntToDouble')
g.getv('CrescentShots', fi, 'InInt')
mu = g.pure(KML + 'Multiply_DoubleDouble')
link(fi, 'ReturnValue', mu, 'A')
g.getv('CrescentInterval', mu, 'B')
ad = g.pure(KML + 'Add_DoubleDouble', B=0.1)
link(mu, 'ReturnValue', ad, 'A')
link(ad, 'ReturnValue', cc, 'Duration')
chain(si, cc)
chain(cc, vol)
done.append('CastCrescent: Root(CrescentShots * CrescentInterval + 0.1) before Evt_CrescentVolley')

c = u.get_default_object(B.generated_class(bp))
nm = list(c.get_editor_property('NoMoveAttacks'))
if 'Crescent' not in [str(x) for x in nm]:
    nm.append(u.Name('Crescent'))
    c.set_editor_property('NoMoveAttacks', nm)
done.append('NoMoveAttacks ' + str([str(x) for x in nm]))

atk = list(c.get_editor_property('Attacks'))
keep = [a for a in atk if str(a.get_editor_property('AttackId')) != 'SafeBlast']
need(len(keep) == len(atk) - 1, 'SafeBlast in Attacks ' + str(len(atk) - len(keep)))
c.set_editor_property('Attacks', keep)
ids = [str(x) for x in c.get_editor_property('SkillIds')]
fd = list(c.get_editor_property('SkillFirstDelays'))
lk = list(c.get_editor_property('SkillLocks'))
need('SafeBlast' in ids and len(ids) == len(fd) == len(lk), 'gate arrays')
i = ids.index('SafeBlast')
for arr in (ids, fd, lk):
    del arr[i]
c.set_editor_property('SkillIds', ids)
c.set_editor_property('SkillFirstDelays', fd)
c.set_editor_property('SkillLocks', lk)
done.append('SafeBlast removed: Attacks ' + str([str(a.get_editor_property('AttackId')) for a in keep]) + ' gate ' + str(ids))

bb.check_pending()
B.compile_blueprint(bp)
need(not bb.errors(bp), 'Arthur errors ' + str(bb.errors(bp)))
need(A.save_loaded_asset(bp, False), 'save Arthur')
done.append('backup ' + str(bk))
u.log_warning('[CrescentStill] DONE\n' + '\n'.join(done))
