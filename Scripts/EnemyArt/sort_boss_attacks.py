"""Unreal Editor Python (editor closed): sort each boss Attacks array by Cooldown, longest first.

FindUsableAttack (BP_EnemyBase, AI loop untouched) returns the FIRST attack in array order that is in range and off
cooldown, so long-cooldown signature skills at the end of the array never got picked (Ork Lord totem). Sorting by
cooldown (stable) lets each long skill fire as soon as it is ready and short skills fill the gaps.
Usage: -script="sort_boss_attacks.py Ch2/BP_Boss_OrkLord Ch1/BP_Boss_Wolf ..."
"""
import shutil
import sys
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SortAttacksBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in sys.argv[1:]:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = u.load_asset(R + rel + '.' + rel.split('/')[-1])
    cdo = u.get_default_object(B.generated_class(bp))
    attacks = list(cdo.get_editor_property('Attacks'))
    before = [str(a.get_editor_property('AttackId')) for a in attacks]
    attacks.sort(key=lambda a: -float(a.get_editor_property('Cooldown')))
    cdo.set_editor_property('Attacks', attacks)
    B.compile_blueprint(bp)
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False), rel
    after = [(str(a.get_editor_property('AttackId')), a.get_editor_property('Cooldown')) for a in cdo.get_editor_property('Attacks')]
    u.log(f'[SortAtk] {rel}: {before} -> {after}')
u.log(f'[SortAtk] backup {bk}')
