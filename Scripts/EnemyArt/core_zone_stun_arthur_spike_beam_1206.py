"""Unreal Editor Python (headless), 2026-12-06 user:
 1 '코어 폭발 한 패턴 끝나고 다음 패턴 나오기 까지 시간 간격 늘려주고' (answer 2.5 s): BP_Boss_DungeonCore ZoneWaveInterval 2.0 -> 2.5.
 2 '웨이브 끝나고 기절 시간 1초 증가': wave-clear Set GroggyStunTime = WaveInterval + WavePrePause (+ 1.0 new) -> the Stun and the
   defense -60 (same GroggyStunTime) last 6 s instead of 5 s. SavedGroggyTime restore after the stun is unchanged.
 3 '던전 코어 폭발에 몇몇 패턴이 플레이어가 피할 곳이 너무 적은게 ... 줄을 한 두 줄 지우고 간격을 다시 잡는 식으로':
   shape k = ZoneShapeRows[k] (7 lines along Y, 586 cm apart) + ZoneShapeCols[k] (7 lines along X, 329 cm apart) + ZoneShapeDiag[k],
   blast radius 110 -> two neighbour cols leave a 109 cm gap (a wall). Safe floor (player radius 40, room 23 x 41 m) measured:
     1  rows 1100001 cols 1110001       40.4 % -> rows 1000001 cols 1010001       54.8 %
     10 rows 1000101 cols 0111010       39.2 % -> rows 1000101 cols 0100010       59.2 %
     11 rows 0111000 cols 1000111       40.1 % -> rows 0101000 cols 1000101       54.6 %
     12 rows 1010010 cols 0101100       49.2 % -> rows 1010010 cols 0101000       59.2 %
     16 rows 1000001 cols 1000001 diag 11  44.7 % -> rows 1000001 cols 0000000 diag 11  62.7 %
 4 '아서 +자 x자 공격 원 생기고 검 솟기 까지의 시간도 늘리고' (answer 1.5x): BP_Boss_Arthur SpikeWarn 0.564 -> 0.85.
 5 '아서 레이저 회전 속도도 조금만 낮추고' (answer -5 %): BP_ArthurBeam TrackLinearSpeed 600 -> 570.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreArt1206]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreArt1206Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur', 'Final/BP_ArthurBeam'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
done = []

core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
c = u.get_default_object(B.generated_class(core))
done.append(f"core ZoneWaveInterval {c.get_editor_property('ZoneWaveInterval')} -> 2.5")
c.set_editor_property('ZoneWaveInterval', 2.5)
NEW = {1: (('1100001', '1110001', '00'), ('1000001', '1010001', '00')),
       10: (('1000101', '0111010', '00'), ('1000101', '0100010', '00')),
       11: (('0111000', '1000111', '00'), ('0101000', '1000101', '00')),
       12: (('1010010', '0101100', '00'), ('1010010', '0101000', '00')),
       16: (('1000001', '1000001', '11'), ('1000001', '0000000', '11'))}
arrs = {v: [str(x) for x in c.get_editor_property(v)] for v in ('ZoneShapeRows', 'ZoneShapeCols', 'ZoneShapeDiag')}
for k, (old, new) in NEW.items():
    cur = (arrs['ZoneShapeRows'][k], arrs['ZoneShapeCols'][k], arrs['ZoneShapeDiag'][k])
    need(cur == old, f'shape {k} is {cur}')
    arrs['ZoneShapeRows'][k], arrs['ZoneShapeCols'][k], arrs['ZoneShapeDiag'][k] = new
    done.append(f'core shape {k} {old} -> {new}')
for v, a in arrs.items():
    c.set_editor_property(v, a)
ev = G.get_graph_editor(B.find_event_graph(core))
sets = []
for n in ev.list_all_nodes():
    if t(n) != 'SetGroggyStunTime':
        continue
    src = [q.get_owning_node() for q in bb.pin(n, 'GroggyStunTime').list_connected_pins()]
    if len(src) == 1 and t(src[0]) == 'float+float':
        ins = [t(q.get_owning_node()) for p in ('A', 'B') for q in bb.pin(src[0], p).list_connected_pins()]
        if ins == ['GetWaveInterval', 'GetWavePrePause']:
            sets.append((n, src[0]))
need(len(sets) == 1, 'wave-clear stun set ' + str(len(sets)))
sn, sumn = sets[0]
bb.pin(sn, 'GroggyStunTime').break_pin_links()
p = sn.get_node_pos()
g = GB(ev, p.x - 220, p.y + 160)
plus = g.pure(KML + 'Add_DoubleDouble', B=1.0)
link(sumn, 'ReturnValue', plus, 'A')
link(plus, 'ReturnValue', sn, 'GroggyStunTime')
done.append('core wave-clear GroggyStunTime = WaveInterval + WavePrePause + 1.0')
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(A.save_loaded_asset(core, False), 'save core')

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
c = u.get_default_object(B.generated_class(art))
done.append(f"Arthur SpikeWarn {c.get_editor_property('SpikeWarn')} -> 0.85")
c.set_editor_property('SpikeWarn', 0.85)
# the beam actor's TrackLinearSpeed must not be set by Arthur's spawn node (else the CDO value is not used)
for gr in B.list_graphs(art):
    for n in G.get_graph_editor(gr).list_all_nodes():
        for q in n.list_all_pins():
            if str(q.get_pin_name()) == 'TrackLinearSpeed':
                need(False, 'Arthur sets TrackLinearSpeed in ' + str(gr.get_name()))
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')

beam = bb.load(BPS + 'Final/BP_ArthurBeam')
c = u.get_default_object(B.generated_class(beam))
done.append(f"ArthurBeam TrackLinearSpeed {c.get_editor_property('TrackLinearSpeed')} -> 570")
c.set_editor_property('TrackLinearSpeed', 570.0)
B.compile_blueprint(beam)
need(not bb.errors(beam), 'beam errors ' + str(bb.errors(beam)))
need(A.save_loaded_asset(beam, False), 'save beam')
done.append('backup ' + str(bk))
u.log_warning('[CoreArt1206] DONE\n' + '\n'.join(done))
