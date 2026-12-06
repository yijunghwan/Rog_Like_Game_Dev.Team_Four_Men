"""Unreal Editor Python (editor closed), 2026-12-04 user '번개 사거리 12m로 바꿔줘': BP_Ork_Shaman Lightning MaxRange 422 -> 1200
(the bolt now drops on the player position; same range as the shaman's other spells)."""
import os
import re
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ShamanRangeBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Ork_Shaman.uasset', bk)
bp = bb.load(BPS + 'Ch2/BP_Ork_Shaman')
cd = u.get_default_object(B.generated_class(bp))
new, hit = [], []
for a in cd.get_editor_property('Attacks'):
    tx = a.export_text()
    m = re.search(r'AttackId_[^=]*="?([^",)]+)', tx)
    if m and m.group(1) == 'Lightning':
        old = re.search(r'MaxRange_[0-9A-F_]*=([\d.]+)', tx).group(1)
        tx2 = re.sub(r'(MaxRange_[0-9A-F_]*=)[\d.]+', r'\g<1>1200.000000', tx)
        need(a.import_text(tx2), 'import')
        hit.append(old)
    new.append(a)
need(len(hit) == 1, 'Lightning attack')
cd.set_editor_property('Attacks', new)
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
chk = [re.search(r'MaxRange_[0-9A-F_]*=([\d.]+)', a.export_text()).group(1) for a in cd.get_editor_property('Attacks')
       if 'Lightning' in a.export_text()]
u.log_warning(f'[ShamanRange] Lightning MaxRange {hit[0]} -> {chk} backup {bk}')
