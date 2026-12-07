"""2026-12-06 user '선택 방식 쪽도 원인을 찾아 고칠지' (Earth picked whenever ready).
Cause: BP_BossBase BlockSkillsWhileBusy (push every SkillIds attack's ready time while a skill chain/timer is busy) and
ApplyFirstUseDelays only touch attacks listed in SkillIds; Earth (re-added 12-06) was missing -> it stayed ready during other
skills' chains and had no first-use delay -> chosen first. Fix: SkillIds += Earth, SkillFirstDelays += 5 (same as Fire/Wind)."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
bb.TAG[0] = '[OrkEarthSkillIds]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/OrkEarthSkillIdsBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Boss_OrkLord.uasset', bk)
ork = bb.load(BPS + 'Ch2/BP_Boss_OrkLord'); c = u.get_default_object(B.generated_class(ork))
ids = [str(x) for x in c.get_editor_property('SkillIds')]; fd = list(c.get_editor_property('SkillFirstDelays'))
need('Earth' not in ids and len(ids) == len(fd), 'state ' + str(ids))
c.set_editor_property('SkillIds', ids + ['Earth']); c.set_editor_property('SkillFirstDelays', fd + [5.0])
B.compile_blueprint(ork); need(not bb.errors(ork), 'errors'); need(u.EditorAssetLibrary.save_loaded_asset(ork, False), 'save')
c = u.get_default_object(B.generated_class(ork))
u.log_warning(f"[OrkEarthSkillIds] DONE {c.get_editor_property('SkillIds')} {c.get_editor_property('SkillFirstDelays')} backup {bk}")
