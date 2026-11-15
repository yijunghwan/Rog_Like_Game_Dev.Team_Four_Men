"""Unreal Editor Python (editor closed): BP_Boss_Wolf ClawFrenzy = projectile only (2026-11-14, user '발톱 난타의 근접 공격 판정은 없애고 투사체 발사만').

Evt_Frenzy: AimAtTarget -> SpawnMeleeHitbox -> FireSlash  ==>  AimAtTarget -> FireSlash. Hitbox node and its
FrenzyLifetime getter removed (variable kept, now unused). ClawFrenzy MaxRange 200 -> 800 (user '사거리 늘리고'). Backup first.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, log, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Frenzy]'
FRENZY_RANGE = 800.0
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfFrenzyBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
log('backup ' + str(bk))

wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
ev = G.get_graph_editor(B.find_event_graph(wolf))
nodes = ev.list_all_nodes()
start = [n for n in nodes if bb.title(n).startswith('Evt_Frenzy')]
need(len(start) == 1, 'Evt_Frenzy')


def next_exec(n, out='then'):
    c = bb.pin(n, out, True).list_connected_pins()
    return c[0].get_owning_node() if c else None


aim = next_exec(start[0])
need(aim and 'AimAtTarget' in bb.title(aim).replace(' ', ''), 'AimAtTarget after Evt_Frenzy: ' + (bb.title(aim) if aim else 'none'))
hb = next_exec(aim)
need(hb and 'MeleeHitbox' in bb.title(hb).replace(' ', ''), 'SpawnMeleeHitbox after AimAtTarget: ' + (bb.title(hb) if hb else 'none'))
fs = next_exec(hb)
need(fs and 'FireSlash' in bb.title(fs).replace(' ', ''), 'FireSlash after hitbox: ' + (bb.title(fs) if fs else 'none'))

getters = []
for p in hb.list_all_pins():
    if hb.find_input_pin(str(p.get_pin_name())).is_valid():
        for q in p.list_connected_pins():
            o = q.get_owning_node()
            if o.get_class().get_name() == 'K2Node_VariableGet' and len([x for pp in o.list_all_pins() for x in pp.list_connected_pins()]) == 1:
                getters.append(o)
ev.remove_nodes([hb] + getters)
link(aim, 'then', fs, 'execute')
B.compile_blueprint(wolf)

# user '사거리 늘리고': projectile-only skill can be used from farther away (placeholder 800 cm, edit in ENEMY_BALANCE.xlsx)
cdo = u.get_default_object(B.generated_class(wolf))
attacks = list(cdo.get_editor_property('Attacks'))
hit = [a for a in attacks if str(a.get_editor_property('AttackId')) == 'ClawFrenzy']
need(len(hit) == 1, 'ClawFrenzy attack row')
hit[0].set_editor_property('MaxRange', FRENZY_RANGE)
cdo.set_editor_property('Attacks', attacks)
B.compile_blueprint(wolf)
err = bb.errors(wolf)
need(not err, 'compile errors: ' + str(err))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
log('done; Evt_Frenzy = AimAtTarget -> FireSlash')
