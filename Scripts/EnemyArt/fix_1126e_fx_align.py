"""Unreal Editor Python (editor closed), 2026-11-26 user '난도질 시전시 이펙트가 안보여', '연출 부분에 매끄럽지 않은 곳 … 이런거 안
맞잖아 (검의 비 경고 원) 크기도 그렇고 타이밍도'. PIE audit (test_boss_soak_pie.py fx_check):
 1 BP_ArthurBeam pictures sat at Origin z + 4 (measured z 8) while every other floor picture is at z 20..25 -> under the floor
   tiles, the slash storm was invisible. Tick: Origin + (0,0,4) -> Origin + (0,0,16).
 2 Sword rain warning ring: scale = (RainZoneRadius + RainSwordBlockRadius) x 0.0057 = (260 + 70) -> 1.89, much bigger than the
   one-object bundle now (pictures within ~105 cm) -> Excel RainZoneRadius 260 -> 70 (ring radius ~140 cm). Ring life had
   +0.12 s after the sword landed: that literal -> 0.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, lit  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Fix1126e]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Fix1126eBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_ArthurBeam', 'Final/BP_Boss_Arthur'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


bm = bb.load(BPS + 'Final/BP_ArthurBeam')
ev = G.get_graph_editor(B.find_event_graph(bm))
adds = [n for n in ev.list_all_nodes() if t(n) == 'vector+vector' and not bb.pin(n, 'B').list_connected_pins()
        and any('Origin' in bb.title(q.get_owning_node()) for q in bb.pin(n, 'A').list_connected_pins())]
need(len(adds) == 1, f'origin + lift node {len(adds)}')
old = str(bb.pin(adds[0], 'B').get_pin_value())
lit(adds[0], 'B', '0,0,16')
B.compile_blueprint(bm)
need(not bb.errors(bm) and A.save_loaded_asset(bm, False), 'save beam')
done.append(f'beam z offset {old} -> 0,0,16')

ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ed = bb.graph(ar, 'CastSwordRain')
c = [n for n in ed.list_all_nodes() if t(n) == 'float+float' and not bb.pin(n, 'A').list_connected_pins()
     and abs(float(str(bb.pin(n, 'A').get_pin_value()) or 0) - 0.12) < 1e-4]
need(len(c) == 1, f'0.12 literal {len(c)}')
lit(c[0], 'A', 0.0)
B.compile_blueprint(ar)
need(not bb.errors(ar) and A.save_loaded_asset(ar, False), 'save arthur')
done.append('rain ring life extra 0.12 -> 0')
u.log_warning('[Fix1126e] ' + ' | '.join(done) + f' backup {bk}')
