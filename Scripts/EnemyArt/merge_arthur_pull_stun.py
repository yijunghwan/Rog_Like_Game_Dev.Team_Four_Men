"""Unreal Editor Python (editor closed): Arthur pull + stun in one skill (2026-11-21, user '끌어당기기랑 기절을 합쳐서 끌어당기고
바로 기절 시도 ... 끌어당기기 거리 증가 ... 기절은 범위 줄이기 ... 합친거 후 다른 스킬까지의 딜레이는 줄여서 바로 공격',
'끌어당기기는 가까이 있을때는 시전 x').

BP_Boss_Arthur only:
  CastShadowHand: after the pull (K2_TeleportTo) and on the 'not in range' path -> CastStunWave(Attack) (stun if within StunRadius).
  PrepShadowHand: + purple circle telegraph StunRadius around Arthur for the same windup.
  CDO: the StunWave attack is removed from Attacks and from the skill gate arrays (SkillIds / SkillFirstDelays / SkillLocks),
  so it is no longer picked on its own (its functions stay, CastStunWave is reused).
Numbers (Excel, applied afterwards with apply_enemy_balance.py): ShadowHand MinRange 0 -> 400 (= StunRadius, no pull when close),
  MaxRange = PullRange 1200 -> 1600, RecoverySeconds 0.6 -> 0.2, skill lock 1.5 -> 0; StunRadius 700 -> 400.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[PullStun]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ArthurPullStunBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))

# ---- CastShadowHand: pull -> stun
ed = bb.graph(art, 'CastShadowHand')
need(not any('CastStunWave' in bb.title(n).replace(' ', '') for n in ed.list_all_nodes()), 'already merged')
e = bb.entry_of(ed)
# graph today: IsValid -> Branch(in PullRange) -> Teleport -> Cast/StopMovement/SetMovementMode -> join Branch (then/else free)
brs = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_IfThenElse']
need(len(brs) == 2, 'branches: ' + str(len(brs)))
rng = [b for b in brs if any('Teleport' in bb.title(q.get_owning_node()) for q in bb.pin(b, 'then', True).list_connected_pins())]
need(len(rng) == 1, 'pull range branch')
rng = rng[0]
join = [b for b in brs if b != rng][0]
ends = [(rng, 'else'), (join, 'then'), (join, 'else')]
need(all(not bb.pin(n, pn, True).list_connected_pins() for n, pn in ends), 'pull ends are free')
p = join.get_node_pos()
g = GB(ed, p.x + 360, p.y)
st = g.call(ART + '.CastStunWave')
for n, pn in ends:
    link(n, pn, st, 'execute')
link(e, 'Attack', st, 'Attack')

# ---- PrepShadowHand: + stun circle
ed = bb.graph(art, 'PrepShadowHand')
e = bb.entry_of(ed)
tele = [n for n in ed.list_all_nodes() if 'ShowBossTele' in bb.title(n).replace(' ', '')]
need(len(tele) == 1, 'pull telegraph')
p = tele[0].get_node_pos()
g = GB(ed, p.x + 360, p.y)
al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', al, 'self')
bb.show_tele(g, tele[0], 'then', ART, 0, location=(al, 'ReturnValue'), radius='StunRadius',
             duration=(bb.windup_time(g, e, 'Attack', BASE), 'Result'), color='purple')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))

# ---- StunWave out of the attack list and the gates
cdo = u.get_default_object(B.generated_class(art))
atks = list(cdo.get_editor_property('Attacks'))
keep = [a for a in atks if str(a.get_editor_property('AttackId')) != 'StunWave']
need(len(keep) == len(atks) - 1, 'StunWave attack entry')
cdo.set_editor_property('Attacks', keep)
ids = [str(x) for x in cdo.get_editor_property('SkillIds')]
if 'StunWave' in ids:
    i = ids.index('StunWave')
    for k in ('SkillIds', 'SkillFirstDelays', 'SkillLocks'):
        arr = list(cdo.get_editor_property(k))
        del arr[i]
        cdo.set_editor_property(k, arr)
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors 2 ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f"[PullStun] done attacks={[str(a.get_editor_property('AttackId')) for a in cdo.get_editor_property('Attacks')]} "
              f"gates={[str(x) for x in cdo.get_editor_property('SkillIds')]} backup {bk}")
