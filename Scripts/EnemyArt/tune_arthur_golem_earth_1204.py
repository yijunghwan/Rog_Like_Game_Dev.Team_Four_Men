"""Unreal Editor Python (editor closed), 2026-12-04 user requests (backups in Saved/Tune1204Backup_*; Excel updated with the same numbers):
 1 '아서는 전조를 조금씩 시간 늘리고' (answer x1.2): every Arthur attack WindupSeconds x1.2 and the warning-time variables
   FeatherWarn, SlashFinalWarn, SpikeWarn, ArthurSlashTele, RainSwordWarn, SafeWarn, BeamWarn, PullDelay, BackstabDelay, PullStunDelay x1.2.
   '회전베기는 이속을 더 느리게' (answer 315 = 60 % of 525): WhirlSpeed 420 -> 315.
 2 '골렘 궁수 5연발로': BP_Golem_Archer OnAttackRelease StartBurst Shots -> 5 (was 10).
 3 '오크로드 토속성 ... 스킬 간 데미지 받는 시간을 이거만 늘릴 수 있나': BP_EnemyProjectile new variable NameInterval (default 0.2 =
   the request's own default, so nothing else changes) -> Make ARCombatDamageRequest.DamageNameInterval; BP_LordEarthStone NameInterval 0.5
   (stones named OrkLord_Earth hit the same target at most once per 0.5 s; repeat gap is 0.3 s).
"""
import os
import re
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, lit, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Tune1204]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Tune1204Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_Boss_Arthur', 'Ch3/BP_Golem_Archer', 'Base/BP_EnemyProjectile', 'Ch2/BP_LordEarthStone'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


# 1 Arthur
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
c = u.get_default_object(B.generated_class(art))
atk = list(c.get_editor_property('Attacks'))
wl = []
for a in atk:
    w = a.get_editor_property('WindupSeconds')
    nw = round(w * 1.2, 3)
    a.set_editor_property('WindupSeconds', nw)
    wl.append(f"{a.get_editor_property('AttackId')} {w:.2f}->{nw:.3f}")
c.set_editor_property('Attacks', atk)
vl = []
for v in ('FeatherWarn', 'SlashFinalWarn', 'SpikeWarn', 'ArthurSlashTele', 'RainSwordWarn', 'SafeWarn', 'BeamWarn', 'PullDelay',
          'BackstabDelay', 'PullStunDelay'):
    old = c.get_editor_property(v)
    c.set_editor_property(v, round(old * 1.2, 3))
    vl.append(f'{v} {old:.3f}->{old * 1.2:.3f}')
old = c.get_editor_property('WhirlSpeed')
c.set_editor_property('WhirlSpeed', 315.0)
vl.append(f'WhirlSpeed {old}->315')
save(art)
done.append('Arthur windup ' + ', '.join(wl) + ' | ' + ', '.join(vl))

# 2 Golem archer
ga = bb.load(BPS + 'Ch3/BP_Golem_Archer')
ed = bb.graph(ga, 'OnAttackRelease')
sb = [n for n in ed.list_all_nodes() if t(n) == 'StartBurst']
need(len(sb) == 1, 'golem StartBurst')
p = bb.pin(sb[0], 'Shots')
old = p.get_default_value() if hasattr(p, 'get_default_value') else '?'
lit(sb[0], 'Shots', 5)
save(ga)
done.append(f'Golem archer StartBurst Shots {old} -> 5')

# 3 projectile name interval
pj = bb.load(BPS + 'Base/BP_EnemyProjectile')
ev = G.get_graph_editor(B.find_event_graph(pj))
need('NameInterval' not in [str(v) for v in B.list_member_variable_names(pj)], 'already built')
bb.add_var(pj, ev, 'NameInterval', bb.T('real'), 0.2, 'Damage', editable=True)
B.compile_blueprint(pj)
ev = G.get_graph_editor(B.find_event_graph(pj))
mk = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_MakeStruct' and 'ARCombatDamageRequest' in t(n)
      and bb.pin(n, 'DamageName').list_connected_pins()]
need(len(mk) == 1, f'named damage request {len(mk)}')
g = GB(ev, mk[0].get_node_pos().x - 300, mk[0].get_node_pos().y + 200)
g.getv('NameInterval', mk[0], 'DamageNameInterval')
save(pj)
es = bb.load(BPS + 'Ch2/BP_LordEarthStone')
ec = u.get_default_object(B.generated_class(es))
ec.set_editor_property('NameInterval', 0.5)
save(es)
done.append('BP_EnemyProjectile NameInterval (0.2) -> DamageNameInterval, BP_LordEarthStone 0.5')
u.log_warning('[Tune1204] ' + ' || '.join(done) + f' | backup {bk}')
