"""Unreal Editor Python (editor closed): set Blueprint default values.
Usage: -script="set_boss_defaults.py Final/BP_Boss_Arthur CrescentShots=6 CrescentInterval=0.4 ..."
Numbers become int if they have no '.', else float. Also patches an Attacks entry field: Attack.<Id>.<Field>=<value>.
"""
import shutil
import sys
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
P = Path(u.Paths.project_dir()).resolve()
rel, pairs = sys.argv[1], sys.argv[2:]
bk = P / ('Saved/DefaultsBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
bp = u.load_asset(R + rel + '.' + rel.split('/')[-1])
cdo = u.get_default_object(B.generated_class(bp))


def val(s):
    try:
        return int(s) if '.' not in s else float(s)
    except ValueError:
        return s


for kv in pairs:
    k, v = kv.split('=', 1)
    if k.startswith('Attack.'):
        _, aid, field = k.split('.')
        attacks = list(cdo.get_editor_property('Attacks'))
        for a in attacks:
            if str(a.get_editor_property('AttackId')) == aid:
                a.set_editor_property(field, val(v))
        cdo.set_editor_property('Attacks', attacks)
    else:
        cdo.set_editor_property(k, val(v))
    u.log(f'[Defaults] {rel} {k} = {v}')
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log(f'[Defaults] saved {rel} (backup {bk})')
