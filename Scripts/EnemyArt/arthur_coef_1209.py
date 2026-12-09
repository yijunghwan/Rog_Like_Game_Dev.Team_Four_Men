"""2026-12-09 user '공격 계수도 적절히 분배해줘' (after Arthur HP 22000 / def 60, slightly above the core).
All Arthur damage coefficients x2.6, keeping the existing ratio between skills (12-04 PIE max damage in 0.1 s: core 106,
Arthur 44 -> ~114, slightly above the core). Attacks[].AttackPowerCoef (non-zero) + SlashCoef + BeamCoef.
Rain sword contact (BP_ArthurRainSword 0.1), zero coefs (EnergyBeam/ShadowHand) unchanged."""
import shutil, time
from pathlib import Path
import unreal as u
B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
rel = 'Final/BP_Boss_Arthur'
bk = P / ('Saved/ArthurCoefBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/' + rel + '.BP_Boss_Arthur')
cdo = u.get_default_object(B.generated_class(bp))
K = 2.6
log = []
attacks = list(cdo.get_editor_property('Attacks'))
for a in attacks:
    c = float(a.get_editor_property('AttackPowerCoef'))
    if c > 0:
        n = round(c * K, 4)
        a.set_editor_property('AttackPowerCoef', n)
        log.append(f"{a.get_editor_property('AttackId')} {c}->{n}")
cdo.set_editor_property('Attacks', attacks)
for v in ('SlashCoef', 'BeamCoef'):
    c = float(cdo.get_editor_property(v))
    n = round(c * K, 4)
    cdo.set_editor_property(v, n)
    log.append(f'{v} {c}->{n}')
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log_warning('[ArthurCoef] DONE ' + ' | '.join(log) + f' backup {bk}')
