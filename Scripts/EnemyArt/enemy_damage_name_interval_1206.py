"""Unreal Editor Python (headless), 2026-12-06 user '같은이름의 피해는 0.1초 동안 다시 받지 않는거 작동 안하는거 같은데' + '다른 스킬들도'.
Common rule (ARCombatSubsystem, friend code, unchanged): same target + same DamageName -> ignored for DamageNameInterval
(default 0.2 s) unless the request has bIgnoreDamageNameInterval. Survey (Saved/Probe/dmgname.txt): the attack-named requests of
BP_EnemyHitbox (melee), BP_EnemyProjectile (every enemy projectile, interval = NameInterval) and BP_WaterBounceBall had
bIgnoreDamageNameInterval = true -> the rule never applied (also the 12-04 earth stone 0.5 s). Now false on those three
(DamageName from the attack). Kept true on purpose: Shaman_Burn (burn ticks), wolf bleed, Boss_SummonCleanup, Core_WaveClear.
Intervals unchanged (0.2 s, projectiles NameInterval)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[DmgNameInterval]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/DmgNameIntervalBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
t = lambda n: bb.title(n).splitlines()[0] if bb.title(n) else ''
done = []
for rel in ('Base/BP_EnemyHitbox', 'Base/BP_EnemyProjectile', 'Ch2/BP_WaterBounceBall'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = bb.load(BPS + rel)
    hit = 0
    for gr in B.list_graphs(bp):
        ed = G.get_graph_editor(gr)
        if not ed:
            continue
        for n in ed.list_all_nodes():
            if t(n) != 'Make ARCombat Damage Request':
                continue
            dn = bb.pin(n, 'DamageName').list_connected_pins()
            if not dn or 'Break S Enemy Attack' not in t(dn[0].get_owning_node()):
                continue   # fixed names (burn etc.) stay as they are
            ig = bb.pin(n, 'bIgnoreDamageNameInterval')
            need(not ig.list_connected_pins(), rel + ' ignore pin wired')
            bb.lit(n, 'bIgnoreDamageNameInterval', False)
            iv = bb.pin(n, 'DamageNameInterval')
            ivs = t(iv.list_connected_pins()[0].get_owning_node()) if iv.list_connected_pins() else str(iv.get_pin_value())
            done.append(f'{rel} {gr.get_name()}: bIgnoreDamageNameInterval -> False (interval {ivs})')
            hit += 1
    need(hit == 1, rel + ' attack-named requests ' + str(hit))
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
# children of the projectile recompile (no graph change)
AR = u.AssetRegistryHelpers.get_asset_registry()
done.append('backup ' + str(bk))
u.log_warning('[DmgNameInterval] DONE\n' + '\n'.join(done))
