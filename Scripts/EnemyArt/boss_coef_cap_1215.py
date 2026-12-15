"""2026-12-15 user '늑대는 0.23까지를 계수 상한으로', '오크로드는 0.35': clamp Attacks[].AttackPowerCoef to the cap
(only values above the cap change). Extra coef vars (BleedCoef 0.02, CurseDamageCoef 0.042, ...) are already below the caps."""
import shutil, time
from pathlib import Path
import unreal as u
B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
CAPS = {'Ch1/BP_Boss_Wolf': 0.23, 'Ch2/BP_Boss_OrkLord': 0.35}
bk = P / ('Saved/BossCoefCapBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
log = []
for rel, cap in CAPS.items():
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    name = rel.split('/')[-1]
    bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/' + rel + '.' + name)
    cdo = u.get_default_object(B.generated_class(bp))
    attacks = list(cdo.get_editor_property('Attacks'))
    for a in attacks:
        c = float(a.get_editor_property('AttackPowerCoef'))
        if c > cap + 1e-6:
            a.set_editor_property('AttackPowerCoef', cap)
            log.append(f"{name} {a.get_editor_property('AttackId')} {c:.3f}->{cap}")
    cdo.set_editor_property('Attacks', attacks)
    B.compile_blueprint(bp)
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
    re = u.get_default_object(B.generated_class(u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/' + rel + '.' + name)))
    log.append(name + ' now ' + str([(str(a.get_editor_property('AttackId')), round(float(a.get_editor_property('AttackPowerCoef')), 3)) for a in re.get_editor_property('Attacks')]))
u.log_warning('[CoefCap] DONE ' + ' | '.join(log) + f' backup {bk}')
