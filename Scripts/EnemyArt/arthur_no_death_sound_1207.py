"""2026-12-07 user '아서 죽는 사운드 없애줘'. BP_Boss_Arthur only: SndDeath (death voice array) -> empty,
SndEvKeys/SndEvSounds 'Death' entry (Arthur_DeathLand) removed at the same index. Parents and other enemies unchanged."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurNoDeathSndBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
ar = bb.load(BPS + 'Final/BP_Boss_Arthur'); c = u.get_default_object(B.generated_class(ar))
done = [f"SndDeath {[s.get_name() for s in c.get_editor_property('SndDeath') if s]} -> []"]
c.set_editor_property('SndDeath', [])
keys = list(c.get_editor_property('SndEvKeys')); snds = list(c.get_editor_property('SndEvSounds'))
idx = [i for i, k in enumerate(keys) if str(k) == 'Death']
for i in reversed(idx):
    done.append(f"SndEv Death -> {snds[i].get_name() if i < len(snds) and snds[i] else None} removed")
    keys.pop(i)
    if i < len(snds): snds.pop(i)
c.set_editor_property('SndEvKeys', keys); c.set_editor_property('SndEvSounds', snds)
B.compile_blueprint(ar); need(not bb.errors(ar), 'err'); need(u.EditorAssetLibrary.save_loaded_asset(ar, False), 'save')
u.log_warning('[ArthurNoDeathSnd] DONE ' + ' | '.join(done) + f' backup {bk}')
