"""2026-12-06 user '오크 로드 다른 스킬들도 다 12초로 맞추자' -> BP_Boss_OrkLord every Attacks Cooldown -> 12."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
bb.TAG[0] = '[OrkCd12]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/OrkCd12Backup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Boss_OrkLord.uasset', bk)
ork = bb.load(BPS + 'Ch2/BP_Boss_OrkLord'); c = u.get_default_object(B.generated_class(ork))
atk = list(c.get_editor_property('Attacks')); done = []
for a in atk:
    done.append(f"{a.get_editor_property('AttackId')} {a.get_editor_property('Cooldown')} -> 12")
    a.set_editor_property('Cooldown', 12.0)
c.set_editor_property('Attacks', atk)
B.compile_blueprint(ork); need(not bb.errors(ork), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(ork, False), 'save')
done.append('check ' + str([a.get_editor_property('Cooldown') for a in u.get_default_object(B.generated_class(ork)).get_editor_property('Attacks')]))
u.log_warning('[OrkCd12] DONE\n' + '\n'.join(done) + '\nbackup ' + str(bk))
