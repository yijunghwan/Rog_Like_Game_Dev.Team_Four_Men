"""2026-12-06 user '오크 로드 다른 스킬들도 다 10초로 맞추자': BP_Boss_OrkLord Attacks Cooldown -> 10 for every attack except
Earth (12, raised just before because it was used too often)."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
bb.TAG[0] = '[OrkCd10]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/OrkCd10Backup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Boss_OrkLord.uasset', bk)
ork = bb.load(BPS + 'Ch2/BP_Boss_OrkLord'); c = u.get_default_object(B.generated_class(ork))
atk = list(c.get_editor_property('Attacks')); done = []
for a in atk:
    i = str(a.get_editor_property('AttackId'))
    if i != 'Earth':
        done.append(f"{i} {a.get_editor_property('Cooldown')} -> 10"); a.set_editor_property('Cooldown', 10.0)
c.set_editor_property('Attacks', atk)
B.compile_blueprint(ork); need(not bb.errors(ork), 'errors'); need(u.EditorAssetLibrary.save_loaded_asset(ork, False), 'save')
u.log_warning('[OrkCd10] DONE ' + ', '.join(done) + ' backup ' + str(bk))
