"""Unreal Editor Python (headless), 2026-12-06 user:
 1 '늑대 보스 물기 공격이 공격 직전 다시 타겟팅하는건지 전조칸에서 벗어나도 공격을 받아': BP_Boss_Wolf OnAttackRelease
   StartCombo(Bite) bReAim true -> ComboHit ran AimAtTarget before every bite (the first one too) -> bites follow the player out of
   the windup sector. bReAim -> false: every bite goes in the telegraphed direction.
 2 '돌진 반복 수 3번으로 줄이고 돌진 간 대기시간 1.5배': DashChainCount 4 -> 3, DashPause 0.07 -> 0.105.
 3 '오크로드 토속성은 일단 빼줘': BP_Boss_OrkLord Attacks entry Earth removed (values logged for putting it back), ElementIds
   without Earth, ComboStep next element = (ComboLast + Random(1..3)) % 4 (was Random(1..4) % 5; index 4 = Earth).
   PrepEarth / CastEarth functions and the Earth branches stay (unused).
 4 '오크 로드 스킬 전조 시간 1.5배': every OrkLord attack WindupSeconds x1.5 (1.0 -> 1.5), in-skill warnings x1.5:
   ComboCastDelay (combo cast telegraph TeleTime) 0.6 -> 0.9, LightningRepeatWarn 0.96 -> 1.44.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfOrk1206]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfOrk1206Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
done = []

# ---- wolf
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
ed = bb.graph(wolf, 'OnAttackRelease')
sc = [n for n in ed.list_all_nodes() if t(n) == 'StartCombo']
need(len(sc) == 1, 'wolf StartCombo ' + str(len(sc)))
done.append('wolf StartCombo bReAim ' + str(bb.pin(sc[0], 'bReAim').get_pin_value()) + ' -> false')
bb.lit(sc[0], 'bReAim', False)
c = u.get_default_object(B.generated_class(wolf))
done.append(f"wolf DashChainCount {c.get_editor_property('DashChainCount')} -> 3, DashPause {c.get_editor_property('DashPause')} -> 0.105")
c.set_editor_property('DashChainCount', 3)
c.set_editor_property('DashPause', 0.105)
bb.check_pending()
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'wolf errors ' + str(bb.errors(wolf)))
need(A.save_loaded_asset(wolf, False), 'save wolf')

# ---- ork lord
ork = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
c = u.get_default_object(B.generated_class(ork))
atk = []
for a in c.get_editor_property('Attacks'):
    aid = str(a.get_editor_property('AttackId'))
    if aid == 'Earth':
        done.append('ork removed Attacks Earth: ' + a.export_text())
        continue
    w = a.get_editor_property('WindupSeconds')
    a.set_editor_property('WindupSeconds', round(w * 1.5, 4))
    done.append(f'ork {aid} windup {w} -> {round(w * 1.5, 4)}')
    atk.append(a)
need(len(atk) == 6, 'ork attacks left ' + str(len(atk)))
c.set_editor_property('Attacks', atk)
el = [str(x) for x in c.get_editor_property('ElementIds')]
need(el == ['Fire', 'Water', 'Wind', 'Lightning', 'Earth'], 'ElementIds ' + str(el))
c.set_editor_property('ElementIds', ['Fire', 'Water', 'Wind', 'Lightning'])
done.append('ork ElementIds -> Fire Water Wind Lightning')
for v in ('ComboCastDelay', 'LightningRepeatWarn'):
    o = c.get_editor_property(v)
    c.set_editor_property(v, round(o * 1.5, 4))
    done.append(f'ork {v} {o} -> {round(o * 1.5, 4)}')
cs = bb.graph(ork, 'ComboStep')
ri = [n for n in cs.list_all_nodes() if t(n) == 'RandomIntegerinRange' or t(n).lower() == 'randomintegerinrange']
md = [n for n in cs.list_all_nodes() if t(n) == '%(Integer)']
need(len(ri) == 1 and len(md) == 1, f'ComboStep nodes ri {len(ri)} mod {len(md)}')
need(str(bb.pin(ri[0], 'Max').get_pin_value()) == '4' and str(bb.pin(md[0], 'B').get_pin_value()) == '5', 'ComboStep values changed?')
bb.lit(ri[0], 'Max', 3)
bb.lit(md[0], 'B', 4)
done.append('ork ComboStep Random(1..4)%5 -> Random(1..3)%4')
bb.check_pending()
B.compile_blueprint(ork)
need(not bb.errors(ork), 'ork errors ' + str(bb.errors(ork)))
need(A.save_loaded_asset(ork, False), 'save ork')
done.append('backup ' + str(bk))
u.log_warning('[WolfOrk1206] DONE\n' + '\n'.join(done))
