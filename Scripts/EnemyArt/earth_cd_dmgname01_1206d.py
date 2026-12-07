"""2026-12-06 user '오크로드 토속성 쿨타임이 너무 짧아 이거만 계속 써' -> Earth Cooldown 6 -> 12.
'같은 이름 데미지 안 받는 시간을 원래거로' -> enemy attack-named damage requests DamageNameInterval 0.2 -> 0.1 (user rule 0.1 s);
BP_EnemyProjectile NameInterval default 0.2 -> 0.1 (children with their own value kept)."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, need
import unreal as u
bb.TAG[0] = '[EarthCdDmg01]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/EarthCdDmg01Backup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
t = lambda n: bb.title(n).splitlines()[0] if bb.title(n) else ''
done = []
REL = ['Ch2/BP_Boss_OrkLord', 'Base/BP_EnemyBase', 'Base/BP_EnemyHitbox', 'Base/BP_EnemyProjectile', 'Ch2/BP_WaterBounceBall', 'Ch3/BP_CoreLaser', 'Final/BP_ArthurBeam']
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
def save(bp, r):
    bb.check_pending(); B.compile_blueprint(bp)
    need(not bb.errors(bp), r + ' errors'); need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + r)
ork = bb.load(BPS + REL[0]); c = u.get_default_object(B.generated_class(ork))
atk = list(c.get_editor_property('Attacks'))
for a in atk:
    if str(a.get_editor_property('AttackId')) == 'Earth':
        done.append(f"Earth Cooldown {a.get_editor_property('Cooldown')} -> 12"); a.set_editor_property('Cooldown', 12.0)
c.set_editor_property('Attacks', atk); save(ork, REL[0])
for r in REL[1:]:
    bp = bb.load(BPS + r)
    for gr in B.list_graphs(bp):
        ed = G.get_graph_editor(gr)
        if not ed: continue
        for n in ed.list_all_nodes():
            if t(n) != 'Make ARCombat Damage Request': continue
            if str(bb.pin(n, 'bIgnoreDamageNameInterval').get_pin_value()).lower() == 'true': continue
            iv = bb.pin(n, 'DamageNameInterval')
            if iv.list_connected_pins(): continue
            if abs(float(iv.get_pin_value() or 0) - 0.2) < 1e-4:
                bb.lit(n, 'DamageNameInterval', 0.1); done.append(f'{r}.{gr.get_name()} interval 0.2 -> 0.1')
    if r.endswith('BP_EnemyProjectile'):
        cd = u.get_default_object(B.generated_class(bp))
        done.append(f"Projectile NameInterval {cd.get_editor_property('NameInterval')} -> 0.1"); cd.set_editor_property('NameInterval', 0.1)
    save(bp, r)
done.append('backup ' + str(bk))
u.log_warning('[EarthCdDmg01] DONE\n' + '\n'.join(done))
