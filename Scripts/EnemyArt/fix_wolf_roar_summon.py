"""Unreal Editor Python (editor closed): werewolf roar summons wolves again together with the buff (2026-11-15, user
'늑대 버프를 늑대 소환이랑 버프 같이 하는 거로 되돌리기').

BP_Boss_Wolf only, in place (backup). CastRoar (called by OnPhase2Start = when the phase-2 groggy ends) was cut down to the
self buff on 2026-11-14; now after the buff it also calls BP_BossBase.SummonAround(Pattern RoarSummonPattern =
DA_WolfRoarSummon, RuleId WolfRoar_P2 in phase 2 / WolfRoar_P1, Radius RoarSummonRadius 300) - the map external-spawn path
(room clear count, removed when the summoner dies). Bosses placed directly in a test level have no encounter manager, so
nothing spawns there.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, log, need, link, lit, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfRoar]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfRoarBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
ev = G.get_graph_editor(B.find_event_graph(wolf))
names = [str(v) for v in B.list_member_variable_names(wolf)]
need('RoarSummonPattern' not in names, 'already built')
bb.add_var(wolf, ev, 'RoarSummonRadius', bb.T('real'), 300, 'Wolf', editable=True)
probe = ev.add_call_function_node(BOSS + '.SummonAround')
PAT_T = bb.pin(probe, 'Pattern').get_pin_type()
ev.remove_nodes([probe])
bb.add_var(wolf, ev, 'RoarSummonPattern', PAT_T, '', 'Wolf', editable=True)
B.compile_blueprint(wolf)
ed = bb.graph(wolf, 'CastRoar')
# last exec node of the chain from the entry
n = bb.entry_of(ed)
seen = set()
while True:
    nx = [q.get_owning_node() for q in bb.pin(n, 'then', True).list_connected_pins()] if 'then' in bb.output_pins(n) else []
    if not nx or nx[0].get_name() in seen:
        break
    seen.add(nx[0].get_name())
    n = nx[0]
need('then' in bb.output_pins(n) and n.get_class().get_name() != 'K2Node_FunctionEntry', 'tail with then pin: ' + bb.title(n))
p = n.get_node_pos()
g = GB(ed, p.x + 360, p.y)
sa = g.call(BOSS + '.SummonAround')
link(n, 'then', sa, 'execute')
g.getv('RoarSummonPattern', sa, 'Pattern')
rule = g.pure('/Script/Engine.KismetMathLibrary.SelectName', A='WolfRoar_P2', B='WolfRoar_P1')
g.getv('bPhase2', rule, 'bPickA')
link(rule, 'ReturnValue', sa, 'RuleId')
g.getv('RoarSummonRadius', sa, 'Radius')
bb.check_pending()
B.compile_blueprint(wolf)
u.get_default_object(B.generated_class(wolf)).set_editor_property('RoarSummonPattern',
    u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/DA_WolfRoarSummon.DA_WolfRoarSummon'))
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors: ' + str(bb.errors(wolf)))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
log('done after ' + bb.title(n))
