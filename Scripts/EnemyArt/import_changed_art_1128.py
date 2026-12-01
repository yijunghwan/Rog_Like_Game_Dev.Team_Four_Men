"""Unreal Editor Python (editor closed), 2026-11-28 user '그림 바뀐 것들 있고 그거 고치면서 … 애니메이션 전수조사'.
Re-imports only the art whose ArtSource is newer than the imported texture (find_stale_enemy_art.py + compare_stale_enemy_art.py,
Saved/EnemyArtAudit/stale.json), through the importers that made them (same asset names, same settings):
 1 Arthur P1/P2 Effects/{BasicSlash, SlashGrid, SwordSpike, Whirl} -> import_enemy_fx_folder.py (FX/P1, FX/P2)
 2 slash storm sword mark crops (WorldPlane/RuntimeCut) -> import_grid_active_cut.py (FB_..._GridActiveWorldOne keeps its timing)
 3 projectiles GoblinArrow, Shaman fire/water, Lord fire/water/earth -> import_enemy_projectiles.py (PROJ_ONLY)
 4 shaman / lord wind start-loop-end -> import_enemy_fx_art.py (FX_ONLY)
 5 orc lord totems Red/Blue/Purple x Inactive/Active/Destroyed (same clip code as import_enemy_fx_art.py)
Body animations: source frames unchanged (compare_body_anim_sources.py), not re-imported.
"""
import json
import os
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
D = P / 'Scripts/EnemyArt'
FX = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'


def run(script, **env):
    for k, v in env.items():
        os.environ[k] = v
    try:
        exec(compile((D / script).read_text(encoding='utf-8'), script, 'exec'), {'__name__': '__main__'})
    except SystemExit:
        pass
    for k in env:
        os.environ.pop(k, None)


for ph in ('1', '2'):
    for part in ('BasicSlash', 'SlashGrid', 'SwordSpike', 'Whirl'):
        run('import_enemy_fx_folder.py', FX_SRC=f'Final/Arthur/Phase{ph}/Effects/{part}', FX_DEST=FX + 'P' + ph)
run('import_grid_active_cut.py')
run('import_enemy_projectiles.py', PROJ_ONLY='GoblinArrow,ShamanFireball,ShamanWaterOrb,LordFireball,LordWaterOrb,LordEarth')
run('import_enemy_fx_art.py', FX_ONLY='WindStart,WindLoop,WindEnd,LordWindStart,LordWindLoop,LordWindEnd')
# totems: the clip() helper of import_enemy_fx_art.py without running its catalog part
src = (D / 'import_enemy_fx_art.py').read_text(encoding='utf-8')
ns = {'__name__': 'totems'}
exec(compile(src[:src.index('# ---------------------------------------------------------------- shaman / lord magic')], 'fx_art_head', 'exec'), ns)
tb = P / 'ArtSource/Characters/Enemies/Ch2/OrcLord/Totems'
for color in ('Red', 'Blue', 'Purple'):
    for state in ('Inactive', 'Active', 'Destroyed'):
        d = tb / color / state
        m = json.loads((d / 'Current_Manifest.json').read_text(encoding='utf-8'))
        ms = m['frame_ms']
        ns['clip']('/Game/Game/Art/Characters/Enemies/Ch2/OrcLord/Totems', f'Totem{color}{state}',
                   [d / f'OrcLord_Totem{color}{state}_{i:02}.png' for i in range(len(ms))], m['canvas'], m['pivot'], ms)
u.log_warning('[ChangedArt1128] done: ' + ' '.join(ns['made']))
