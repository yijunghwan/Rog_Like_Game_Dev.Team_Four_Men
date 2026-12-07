"""2026-12-07 user '피했는데 중간에 이상하게 맞는게 ...'. PIE wb1207: BP_Boss_Wolf Leap/Dash/Bite attacks had DamageName None ->
name interval never applied; leap landing + 8 shockwaves hit 9x11 at the same instant. Give names: Bite Wolf_Bite, Dash Wolf_Dash,
Leap Wolf_BossLeap (landing + shockwaves share LeapAttack, so one name)."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
bb.TAG[0] = '[WolfDmgNames]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfDmgNamesBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
NAMES = {'Bite': 'Wolf_Bite', 'Dash': 'Wolf_Dash', 'Leap': 'Wolf_BossLeap'}
w = bb.load(BPS + 'Ch1/BP_Boss_Wolf'); c = u.get_default_object(B.generated_class(w))
atk = list(c.get_editor_property('Attacks')); done = []
for a in atk:
    i = str(a.get_editor_property('AttackId'))
    if i in NAMES:
        done.append(f"{i} {a.get_editor_property('DamageName')} -> {NAMES[i]}"); a.set_editor_property('DamageName', NAMES[i])
need(len(done) == 3, str(done))
c.set_editor_property('Attacks', atk)
B.compile_blueprint(w); need(not bb.errors(w), 'err'); need(u.EditorAssetLibrary.save_loaded_asset(w, False), 'save')
u.log_warning('[WolfDmgNames] DONE ' + ' | '.join(done) + f' backup {bk}')
