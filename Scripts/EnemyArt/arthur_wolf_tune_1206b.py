"""Unreal Editor Python (headless), 2026-12-06 user:
  '레이저 추적 속도 조금 감소'   -> BP_ArthurBeam TrackLinearSpeed 570 -> 541.5 (-5 %, same step as the earlier '조금')
  '늑대 돌진 돌진간 딜레이 2배 증가' -> BP_Boss_Wolf DashPause 0.105 -> 0.21
  '아서 이기어검 반복 4번으로'      -> BP_Boss_Arthur FeatherVolleys 6 -> 4 (phase 2 count multiplier is reported, not changed)
CDO values only; Arthur's beam spawn node must not override TrackLinearSpeed (checked)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Tune1206b]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Tune1206bBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_ArthurBeam', 'Final/BP_Boss_Arthur', 'Ch1/BP_Boss_Wolf'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []
t = lambda n: (bb.title(n) or '').splitlines()[0] if bb.title(n) else ''


def setv(rel, var, val):
    bp = bb.load(BPS + rel)
    c = u.get_default_object(B.generated_class(bp))
    old = c.get_editor_property(var)
    c.set_editor_property(var, val)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors')
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
    done.append(f'{rel} {var} {old} -> {u.get_default_object(B.generated_class(bp)).get_editor_property(var)}')
    return bp


arthur = bb.load(BPS + 'Final/BP_Boss_Arthur')
for gr in B.list_graphs(arthur):
    for n in G.get_graph_editor(gr).list_all_nodes():
        if n.get_class().get_name() == 'K2Node_SpawnActorFromClass':
            for q in n.list_all_pins():
                if str(q.get_pin_name()) == 'TrackLinearSpeed':
                    need(False, 'Arthur sets TrackLinearSpeed in ' + str(gr.get_name()))
# phase 2 multiplier on FeatherVolleys (read only)
for gr in B.list_graphs(arthur):
    if gr.get_name() != 'OnPhase2Start':
        continue
    for n in G.get_graph_editor(gr).list_all_nodes():
        if t(n) == 'Set FeatherVolleys':
            rnd = bb.pin(n, 'FeatherVolleys').list_connected_pins()[0].get_owning_node()
            mul = bb.pin(rnd, 'A').list_connected_pins()[0].get_owning_node()
            src = [t(q.get_owning_node()) for p in mul.list_all_pins() if not p.get_pin_name() == 'ReturnValue'
                   for q in p.list_connected_pins()]
            done.append('P2 FeatherVolleys = Round(' + ' * '.join(src) + ')')
c = u.get_default_object(B.generated_class(arthur))
for v in ('P2CountScale', 'P2TimeScale', 'P2SpeedScale'):
    try:
        done.append(f'Arthur {v} = {c.get_editor_property(v)}')
    except Exception:
        pass

setv('Final/BP_ArthurBeam', 'TrackLinearSpeed', 541.5)
setv('Ch1/BP_Boss_Wolf', 'DashPause', 0.21)
setv('Final/BP_Boss_Arthur', 'FeatherVolleys', 4)
done.append('backup ' + str(bk))
u.log_warning('[Tune1206b] DONE\n' + '\n'.join(done))
