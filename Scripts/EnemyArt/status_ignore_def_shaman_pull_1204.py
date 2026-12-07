"""Unreal Editor Python (headless), 2026-12-04 user:
 1 '중독, 화상, 출혈 같은 상태이상은 다 방관으로': the damage request inside every damage-over-time spec -> bIgnoreDefense true:
   BP_Boss_Wolf Evt_Bleed (bleed), BP_EnemyProjectile burn (shaman / ork lord fireballs inherit it), BP_PoisonGauge (done in
   status_tick_coef_poison_1204.py, checked here). Projectile subclasses that override the burn are checked too.
 2 '오크 주술사 토네이도 끌어당기기 ... 토네이도 면적에 비례 ... 오크 로드의 크기에서 끌어당기는 수준으로': both pulled with
   TornadoPullSpeed 3500. Drawn body box (BP_Tornado contact test = Body* x flipbook world scale): shaman 128.125 half width x
   (112.5 + 50) height x scale 1.0, ork lord 193.75 x 218.75 x scale 1.561 -> area ratio 0.2016 -> shaman TornadoPullSpeed
   3500 x 0.2016 = 706 (ork lord unchanged; pull radius unchanged).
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

bb.TAG[0] = '[StatusDef]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/StatusDefBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
pins = lambda n: {str(x.get_pin_name()): x for x in n.list_all_pins()}
done = []
root = '/Game/Game/Objects/Characters/Enemies/Blueprints'
for path in A.list_assets(root, True, False):
    a = A.load_asset(path)
    if not isinstance(a, u.Blueprint):
        continue
    hits = 0
    for gr in B.list_graphs(a):
        ed = G.get_graph_editor(gr)
        for n in ed.list_all_nodes():
            if t(n) != 'MakeARDamageOverTimeSpec':
                continue
            src = [q.get_owning_node() for q in pins(n)['DamageRequest'].list_connected_pins()]
            need(len(src) == 1 and 'MakeARCombatDamageRequest' in t(src[0]), path + ' dot request ' + str([t(s) for s in src]))
            if str(pins(src[0])['bIgnoreDefense'].get_pin_value()).lower() != 'true':
                hits += 1
                bb.lit(src[0], 'bIgnoreDefense', True)
            done.append(f'{path.split("/")[-1].split(".")[0]}/{gr.get_name()} DoT {pins(n)["DotName"].get_pin_value() or "(var)"} ignore defense')
    if hits:
        rel = path.split('/Blueprints/')[1].split('.')[0]
        shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
        bb.check_pending()
        B.compile_blueprint(a)
        need(not bb.errors(a), path + ' errors ' + str(bb.errors(a)))
        need(A.save_loaded_asset(a, False), 'save ' + path)

shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Ork_Shaman.uasset', bk)
sh = bb.load(BPS + 'Ch2/BP_Ork_Shaman')
lord = u.get_default_object(B.generated_class(bb.load(BPS + 'Ch2/BP_Boss_OrkLord')))
lp = lord.get_editor_property('TornadoPullSpeed')
ratio = (128.125 * (112.5 + 50.0) * 1.0 ** 2) / (193.75 * 218.75 * 1.561 ** 2)
c = u.get_default_object(B.generated_class(sh))
old = c.get_editor_property('TornadoPullSpeed')
c.set_editor_property('TornadoPullSpeed', round(lp * ratio))
B.compile_blueprint(sh)
need(not bb.errors(sh), 'shaman errors')
need(A.save_loaded_asset(sh, False), 'save shaman')
done.append(f'Shaman TornadoPullSpeed {old} -> {round(lp * ratio)} (ork lord {lp} x area ratio {ratio:.4f})')
done.append('backup ' + str(bk))
u.log_warning('[StatusDef] DONE\n' + '\n'.join(done))
