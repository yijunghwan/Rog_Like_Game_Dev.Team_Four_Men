"""Unreal Editor Python (headless), 2026-12-06 user '오크 로드 토속성 연결다시 해주고 그 스킬 전조시간을 2배로 하고 1회 반복으로해서
연출 시간도 조정하고'. Undo of part 3 of wolf_bite_dash_ork_earth_windup_1206.py plus new timing:
  * Attacks += Earth (last entry, as before; MinRange 0, MaxRange 5000, Cooldown 6, Recovery see below, bAimOnRelease false,
    DamageName OrkLord_Earth, coef 0.21, StaggerPower 0, bShowTelegraph true, HalfAngle 0, Magic)
  * WindupSeconds 1.0 -> 2.0 (x2; Earth was removed before the 1.5x of the other skills)
  * EarthRepeats 5 -> 1, EarthRepeatWarn 0.48 -> 0.96 (x2, only used by repeats / kept consistent)
  * Recovery 3.4 -> 0.28: 3.4 covered 4 extra repeats x (Gap 0.3 + Warn 0.48) = 3.12 -> same tail after the last cast
  * ElementIds += Earth, ComboStep next element Random(1..3) % 4 -> Random(1..4) % 5 (index 4 = Earth, StartComboCast Element=4)
  * presentation: cast body FB_OrcLord_CastEarth_R/L and chant FX (Floor, FloorWorld, Hand, Staff, LordEarthAura) fps so the
    release frame (t_key 1.4286 s at fps 100) lands at 2.0 s: fps = 100 x 1.4286 / 2.0. Hold loop unchanged
    (its life = (EarthRepeats - 1) x (Gap + Warn) + 0.3 -> 0.3 s now).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[OrkEarthBack]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/OrkEarthBackBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Boss_OrkLord.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
done = []
WIND = 2.0

ork = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
c = u.get_default_object(B.generated_class(ork))
atk = list(c.get_editor_property('Attacks'))
need(not any(str(a.get_editor_property('AttackId')) == 'Earth' for a in atk), 'Earth already in Attacks')
e = list(c.get_editor_property('Attacks'))[-1]   # independent copy of an existing entry, every field set below
mag = [a.get_editor_property('DamageAttribute') for a in atk if 'MAGIC' in str(a.get_editor_property('DamageAttribute')).upper()]
need(mag, 'no Magic attack to copy the attribute from')
for k, v in (('AttackId', 'Earth'), ('MinRange', 0.0), ('MaxRange', 5000.0), ('Cooldown', 6.0), ('WindupSeconds', WIND),
             ('RecoverySeconds', 0.28), ('bAimOnRelease', False), ('DamageName', 'OrkLord_Earth'), ('AttackPowerCoef', 0.21),
             ('StaggerPower', 0.0), ('bShowTelegraph', True), ('HalfAngle', 0.0)):
    e.set_editor_property(k, v)
e.set_editor_property('DamageAttribute', mag[0])
atk.append(e)
c.set_editor_property('Attacks', atk)
done.append('Attacks += ' + c.get_editor_property('Attacks')[-1].export_text())
el = [str(x) for x in c.get_editor_property('ElementIds')]
need(el == ['Fire', 'Water', 'Wind', 'Lightning'], 'ElementIds ' + str(el))
c.set_editor_property('ElementIds', el + ['Earth'])
for v, val in (('EarthRepeats', 1), ('EarthRepeatWarn', 0.96)):
    done.append(f'{v} {c.get_editor_property(v)} -> {val}')
    c.set_editor_property(v, val)
cs = bb.graph(ork, 'ComboStep')
ri = [n for n in cs.list_all_nodes() if t(n).lower() == 'randomintegerinrange']
md = [n for n in cs.list_all_nodes() if t(n) == '%(Integer)']
need(len(ri) == 1 and len(md) == 1, 'ComboStep nodes')
need(str(bb.pin(ri[0], 'Max').get_pin_value()) == '3' and str(bb.pin(md[0], 'B').get_pin_value()) == '4', 'ComboStep values')
bb.lit(ri[0], 'Max', 4)
bb.lit(md[0], 'B', 5)
done.append('ComboStep Random(1..3)%4 -> Random(1..4)%5, ElementIds + Earth')
bb.check_pending()
B.compile_blueprint(ork)
need(not bb.errors(ork), 'ork errors ' + str(bb.errors(ork)))
need(A.save_loaded_asset(ork, False), 'save ork')

R = '/Game/Game/Art/Characters/Enemies/Ch2/OrcLord/'
body = u.load_asset(R + 'Flipbooks/FB_OrcLord_CastEarth_R')
old = body.get_editor_property('frames_per_second')
need(140.0 < old < 145.0, f'earth body fps {old}')
fps = 100.0 * (old / 100.0) / WIND
for n in ('Flipbooks/FB_OrcLord_CastEarth_R', 'Flipbooks/FB_OrcLord_CastEarth_L', 'FX/Chant/FB_OrcLord_ChantEarthFloor',
          'FX/Chant/FB_OrcLord_ChantEarthFloorWorld', 'FX/Chant/FB_OrcLord_ChantEarthHand', 'FX/Chant/FB_OrcLord_ChantEarthStaff',
          'FX/Chant/FB_OrcLord_LordEarthAura'):
    f = u.load_asset(R + n)
    need(f, n)
    f.set_editor_property('frames_per_second', fps)
    need(A.save_loaded_asset(f, False), n)
    done.append(f"{n.split('/')[-1]} fps -> {fps:.2f} dur {f.get_total_duration():.2f}s")
done.append('backup ' + str(bk))
u.log_warning('[OrkEarthBack] DONE\n' + '\n'.join(done))
