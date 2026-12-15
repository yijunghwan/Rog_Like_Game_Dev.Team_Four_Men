"""2026-12-15 user: '데미지 감소한거는 되돌려주고' -> coef caps reverted by restoring Saved/BossCoefCapBackup_20261215_200451 (done before this
script, file copy with the editor closed). Then '늑대 우두머리 체력 2500으로 오크로드 체력 11000으로 던전 코어 방어력 130으로 맞춰주고 아서 회피 25%로'.
Core: physical + magic defense 130 (fire defense 0 kept). Max groggy etc. unchanged."""
import shutil, time
from pathlib import Path
import unreal as u
B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
S = u.ARStatType
SET = {'Ch1/BP_Boss_Wolf': {S.MAX_HEALTH: 2500.0},
       'Ch2/BP_Boss_OrkLord': {S.MAX_HEALTH: 11000.0},
       'Ch3/BP_Boss_DungeonCore': {S.PHYSICAL_DEFENSE: 130.0, S.MAGIC_DEFENSE: 130.0},
       'Final/BP_Boss_Arthur': {S.EVASION: 25.0}}
bk = P / ('Saved/BossStats1215Backup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
log = []
for rel, vals in SET.items():
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    name = rel.split('/')[-1]
    path = '/Game/Game/Objects/Characters/Enemies/Blueprints/' + rel + '.' + name
    bp = u.load_asset(path)
    sc = u.get_default_object(B.generated_class(bp)).get_editor_property('stats_component')
    base = dict(sc.get_editor_property('BaseStats'))
    old = {k: base.get(k) for k in vals}
    base.update(vals)
    sc.set_editor_property('BaseStats', base)
    B.compile_blueprint(bp)
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
    coefs = [(str(a.get_editor_property('AttackId')), round(float(a.get_editor_property('AttackPowerCoef')), 3))
             for a in u.get_default_object(B.generated_class(bp)).get_editor_property('Attacks')]
    log.append(f'{name} ' + str({str(k).split(".")[-1]: (old[k], v) for k, v in vals.items()}) + f' coefs {coefs}')
u.log_warning('[BossStats1215] DONE ' + ' | '.join(log) + f' backup {bk}')
