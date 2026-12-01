"""Unreal Editor Python (editor closed), 2026-12-01 user:
 - '몬스터 버프시에 이펙트 빼줘' (answer: 가속·강화 표식, 코어 보호 표식): the ShowStatusMark calls with FB_WolfLeader_HasteStatus
   (BP_Boss_Wolf CastRoar), FB_DungeonCore_WaveStatus (BP_Boss_DungeonCore SpawnWaveKind, 2 calls) and FB_DungeonCore_WardStatus
   (core EventGraph) are removed and their exec in -> out reconnected. Golem super-armour / guard marks stay.
 - '아서 2페이즈 레이저 추적 속도 조금 느리게': BP_Boss_Arthur BeamTurnRate 35 -> 28 deg/s (x0.8).
 - '늑대 보스 대쉬 속도 빠르게': BP_Boss_Wolf DashSpeed 5500 -> 6600 (x1.2); DashMaxSeconds 3.0 stays (> 1500/6600 + 0.3).
 Excel (ENEMY_BALANCE.xlsx) is updated separately with the same numbers.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BuffMarkOff]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/BuffMarkOffBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Ch1/BP_Boss_Wolf', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
DROP = ('FB_WolfLeader_HasteStatus', 'FB_DungeonCore_WaveStatus', 'FB_DungeonCore_WardStatus')
done = []


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + bp.get_name())


for rel, expect in (('Ch1/BP_Boss_Wolf', 1), ('Ch3/BP_Boss_DungeonCore', 3)):
    bp = bb.load(BPS + rel)
    n_ = 0
    for gr in B.list_graphs(bp):
        ed = G.get_graph_editor(gr)
        for n in list(ed.list_all_nodes()):
            if n.get_class().get_name() != 'K2Node_CallFunction' or bb.title(n).splitlines()[0].replace(' ', '') != 'ShowStatusMark':
                continue
            if not any(d in str(bb.pin(n, 'FB').get_pin_value()) for d in DROP):
                continue
            src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'execute').list_connected_pins()]
            dst = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'then', True).list_connected_pins()]
            ed.remove_nodes([n])
            for o, op in src:
                for d, dp in dst:
                    link(o, op, d, dp)
            n_ += 1
    need(n_ == expect, f'{rel} marks {n_}/{expect}')
    if rel.endswith('Wolf'):
        c = u.get_default_object(B.generated_class(bp))
        v = c.get_editor_property('DashSpeed')
        c.set_editor_property('DashSpeed', 6600.0)
        done.append(f'Wolf DashSpeed {v}->6600')
    save(bp)
    done.append(f'{rel} marks removed {n_}')
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
c = u.get_default_object(B.generated_class(ar))
v = c.get_editor_property('BeamTurnRate')
c.set_editor_property('BeamTurnRate', 28.0)
save(ar)
done.append(f'Arthur BeamTurnRate {v}->28')
u.log_warning('[BuffMarkOff] ' + ' | '.join(done) + f' backup {bk}')
