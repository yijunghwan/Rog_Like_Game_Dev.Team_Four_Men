"""Unreal Editor Python (editor closed): remove dead Blueprint code from the bosses (2026-11-21, user '보스들은 노드들 정리해서
최적화 하고'). Behaviour stays the same.

Custom events are NOT removed automatically: many are timer / bind targets through 'Create Event' nodes, whose target name is not
readable from Python (BossBase Evt_HealthChanged = the phase switch, wolf Evt_Bleed ...). Only explicitly retired ones go.
  1. attack dispatch branches of removed skills (OnAttackWindupStart / OnAttackRelease: Branch(AttackId == X) -> call) are cut out
     and the chain is re-linked to the branch's else: Arthur StunWave / EnergyBall, Core SplitOrb.
  2. retired functions / events (only if, after step 1, nothing calls them any more):
     Arthur: CastEnergyBall, old lane rain (Evt_RainWave, SpawnRainWave, SpawnRainLane, SpawnLaneAt, LaneOrigin, RainShapeWave)
     Core:   CastOrb (split orb), ZoneMark, ZoneLine, SpawnWaveEnemy (replaced by SpawnWaveKind)
  3. nodes with no link at all, then member variables with no get / set anywhere in the enemy Blueprints (repeated).
Env CLEAN_DRY=1 -> report only. Anything that does not compile -> nothing saved. Report: Saved/BossGraphClean_<time>/report.txt
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[GraphClean]'
DRY = os.environ.get('CLEAN_DRY') == '1'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
out_dir = P / ('Saved/BossGraphClean_' + time.strftime('%Y%m%d_%H%M%S'))
out_dir.mkdir(parents=True, exist_ok=True)
TARGETS = ['Base/BP_BossBase', 'Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur']
# 2026-11-24 '한번 싹 훑어서 문제 있을 만한거 싹 정리하고 최적화도': CLEAN_SCOPE=all -> every enemy Blueprint (stray nodes);
# variables of the shared BP_EnemyBase are never removed (other systems may read them).
KEEP_VARS = {'Base/BP_EnemyBase'}
KEEP_VAR_NAMES = {'ParryStunSeconds'}   # unused in the graph but a design value (reported to the user, not removed)
if os.environ.get('CLEAN_SCOPE') == 'all':
    TARGETS = sorted({p.split('/Blueprints/')[1].split('.')[0] for p in A.list_assets(BPS, recursive=True, include_folder=False)
                      if isinstance(u.load_asset(p), u.Blueprint)})
# 2026-11-21 + core LineLasers (no longer in the core's attack list; user '코어 가로지르는 레이저 이거는 없애라 했지 않나?')
DISPATCH = {'Final/BP_Boss_Arthur': ['StunWave', 'EnergyBall', 'Flurry'], 'Ch3/BP_Boss_DungeonCore': ['SplitOrb', 'LineLasers']}   # 11-24 Flurry ('난무 아예 없애고')
RETIRED_FN = {'Final/BP_Boss_Arthur': ['CastEnergyBall', 'SpawnRainWave', 'SpawnRainLane', 'SpawnLaneAt', 'LaneOrigin', 'RainShapeWave',
                                       'CastFlurry', 'StartBackstab', 'PrepBackstab'],   # 11-24 Backstab = whirl now (CastBackstab still used by the old blink events)
              'Ch3/BP_Boss_DungeonCore': ['CastOrb', 'ZoneMark', 'ZoneLine', 'SpawnWaveEnemy', 'CastLineLasers']}
# events: exact name, or any custom event whose own chain calls a retired function and nothing else that is still alive
RETIRED_EV = {'Final/BP_Boss_Arthur': ['Evt_RainWave', 'Evt_FlurryBurst', 'Evt_FlurryLunge', 'Evt_FlurryHit', 'Evt_Backstab', 'Evt_BackstabAgain']}
for rel in TARGETS:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', out_dir)
ALL = [b for b in (u.load_asset(p) for p in A.list_assets(BPS, recursive=True, include_folder=False)) if isinstance(b, u.Blueprint)]
report = []


def norm(s):
    return s.replace(' ', '').lower()


def calls_and_vars():
    calls, vars_ = {}, set()
    for b in ALL:
        for gr in B.list_graphs(b):
            for n in G.get_graph_editor(gr).list_all_nodes():
                c = n.get_class().get_name()
                t = bb.title(n)
                if c in ('K2Node_CallFunction', 'K2Node_CallParentFunction'):
                    calls.setdefault(norm(t.split('\n')[0]), []).append(f'{b.get_name()}.{gr.get_name()}')
                elif c in ('K2Node_VariableGet', 'K2Node_VariableSet'):
                    vars_.add(t.replace('Get ', '').replace('Set ', '').strip())
                elif c == 'K2Node_SpawnActorFromClass':   # exposed-on-spawn variables are set through the spawn node pins
                    vars_.update(str(p.get_pin_name()) for p in n.list_all_pins())
    vars_.update(KEEP_VAR_NAMES)
    return calls, vars_


def flood(start, stop=lambda n: False):
    seen, todo = {}, [start]
    while todo:
        x = todo.pop()
        if x.get_path_name() in seen or (x != start and stop(x)):
            continue
        seen[x.get_path_name()] = x
        for p in x.list_all_pins():
            todo += [q.get_owning_node() for q in p.list_connected_pins()]
    return list(seen.values())


# ---------------------------------------------------------------- 1. dispatch branches
for rel, ids in DISPATCH.items():
    bp = bb.load(BPS + rel)
    for fn in ('OnAttackWindupStart', 'OnAttackRelease'):
        ed = G.get_graph_editor_by_name(bp, fn)
        if not ed:
            continue
        for aid in ids:
            eqs = [n for n in ed.list_all_nodes() if n.find_input_pin('B').is_valid() and n.find_output_pin('ReturnValue').is_valid()
                   and str(n.find_input_pin('B').get_pin_value()) == aid]
            for eq in eqs:
                brs = [q.get_owning_node() for q in bb.pin(eq, 'ReturnValue', True).list_connected_pins()
                       if q.get_owning_node().get_class().get_name() == 'K2Node_IfThenElse']
                if len(brs) != 1:
                    report.append(f'{rel}.{fn} {aid}: branch not found, skipped')
                    continue
                br = brs[0]
                prevs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(br, 'execute').list_connected_pins()]
                nexts = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(br, 'else', True).list_connected_pins()]
                body = [q.get_owning_node() for q in bb.pin(br, 'then', True).list_connected_pins()]
                # the 'then' side = the skill's own call(s); keep only nodes not reached from elsewhere
                kill = [br, eq]
                for b0 in body:
                    if len(bb.pin(b0, 'execute').list_connected_pins()) == 1 and not any(
                            q.list_connected_pins() for q in [b0.find_output_pin('then')] if q.is_valid()):
                        kill.append(b0)
                report.append(f'{rel}.{fn}: dispatch branch {aid} removed ({len(kill)} nodes)')
                if DRY:
                    continue
                for n in kill:
                    for p in n.list_all_pins():
                        p.break_pin_links()
                ed.remove_nodes(kill)
                for pn, pp in prevs:
                    for tn, tp in nexts:
                        link(pn, pp, tn, tp)
    if not DRY:
        B.compile_blueprint(bp)

# ---------------------------------------------------------------- 2. retired events / functions
for rel in TARGETS:
    bp = bb.load(BPS + rel)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    retired = {norm(f) for f in RETIRED_FN.get(rel, [])}
    for ce0 in [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent']:
        name = bb.title(ce0).split('\n')[0].strip()
        nodes = flood(ce0)
        own_calls = {norm(bb.title(x).split('\n')[0]) for x in nodes if x.get_class().get_name() == 'K2Node_CallFunction'}
        explicit = any(name.startswith(x) for x in RETIRED_EV.get(rel, []))
        feeds_retired = bool(own_calls & retired)
        if not (explicit or feeds_retired):
            continue
        ce = [ce0]
        bad = [bb.title(x) for x in nodes if x.get_class().get_name() in ('K2Node_Event', 'K2Node_CallParentFunction')
               or (x.get_class().get_name() == 'K2Node_CustomEvent' and x != ce[0])]
        if bad:
            report.append(f'{rel} event {name}: shares nodes with {bad[:3]} - kept')
            continue
        why = 'retired name' if explicit else f'calls retired {sorted(own_calls & retired)}; other calls {sorted(own_calls - retired)[:6]}'
        report.append(f'{rel} event {name}: removed ({len(nodes)} nodes, {why})')
        if not DRY:
            ev.remove_nodes(nodes)
    if not DRY:
        B.compile_blueprint(bp)
# retired functions: repeat so ones only called by other retired functions go too
for it in range(6):
    calls, _ = calls_and_vars()
    gone = 0
    for rel, fns in RETIRED_FN.items():
        bp = bb.load(BPS + rel)
        for fn in fns:
            if not G.get_graph_editor_by_name(bp, fn):
                continue
            callers = sorted({c for c in calls.get(norm(fn), []) if c.split('.')[-1] not in fns or DRY})
            live = [c for c in callers if c.split('.')[-1] not in fns]
            if live and not DRY:
                if it == 5:
                    report.append(f'{rel} function {fn}: still called from {live[:4]} - kept')
                continue
            if DRY and it > 0:
                continue
            report.append(f'{rel} function {fn}: removed' + (f' (dry, callers now {callers[:4]})' if DRY else ''))
            gone += 1
            if not DRY:
                B.remove_function_graph(bp, fn)
        if not DRY:
            B.compile_blueprint(bp)
    if not gone and not DRY:
        break

# ---------------------------------------------------------------- 2b. 'Create Event' nodes left pointing at removed events
#   -> remove them and the timer / bind node they feed; that node's exec input is re-linked to its 'then'
def fix_dangling(bp, rel):
    fixed = 0
    for gr in B.list_graphs(bp):
        ed = G.get_graph_editor(gr)
        for n in ed.list_nodes_with_errors():
            msg = str(n.get_editor_property('ErrorMsg'))
            if 'Unable to find the selected function' not in msg:
                continue
            users = [q.get_owning_node() for p in n.list_all_pins() for q in p.list_connected_pins()]
            kill = [n]
            for x in users:
                if x.find_input_pin('execute').is_valid():
                    prevs = [(q.get_owning_node(), str(q.get_pin_name())) for q in x.find_input_pin('execute').list_connected_pins()]
                    nexts = [(q.get_owning_node(), str(q.get_pin_name())) for q in x.find_output_pin('then').list_connected_pins()] \
                        if x.find_output_pin('then').is_valid() else []
                    for p in x.list_all_pins():
                        p.break_pin_links()
                    for pn, pp in prevs:
                        for tn, tp in nexts:
                            link(pn, pp, tn, tp)
                    kill.append(x)
            report.append(f'{rel} [{gr.get_name()}] dangling Create Event removed with {[bb.title(k)[:28] for k in kill[1:]]}: {msg[:90]}')
            ed.remove_nodes(kill)
            fixed += 1
    return fixed


if not DRY:
    for rel in TARGETS:
        bp = bb.load(BPS + rel)
        for _ in range(3):
            B.compile_blueprint(bp)
            if not fix_dangling(bp, rel):
                break
        B.compile_blueprint(bp)

# ---------------------------------------------------------------- 3. stray nodes + unused variables (repeat)
for round_ in range(4):
    found = 0
    for rel in TARGETS:
        bp = bb.load(BPS + rel)
        for gr in B.list_graphs(bp):
            ed = G.get_graph_editor(gr)
            stray = [n for n in ed.list_all_nodes()
                     if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult', 'K2Node_Event',
                                                         'K2Node_CustomEvent', 'EdGraphNode_Comment', 'K2Node_Tunnel')
                     and not any(p.list_connected_pins() for p in n.list_all_pins())]
            if stray:
                report.append(f'[r{round_}] {rel} [{gr.get_name()}] {len(stray)} stray: ' + ', '.join(sorted({bb.title(s)[:22] for s in stray}))[:240])
                found += len(stray)
                if not DRY:
                    ed.remove_nodes(stray)
        if not DRY:
            B.compile_blueprint(bp)
    _, vars_ = calls_and_vars()
    for rel in TARGETS:
        if rel in KEEP_VARS:
            continue
        bp = bb.load(BPS + rel)
        for v in [str(x) for x in B.list_member_variable_names(bp)]:
            if v in vars_ or '/' in v or '.' in v:
                continue
            report.append(f'[r{round_}] {rel} variable {v}: never read or written')
            found += 1
            if not DRY:
                try:
                    G.get_graph_editor(B.find_event_graph(bp)).remove_member_variable(v)
                except Exception as ex:
                    report.append(f'      remove failed: {ex}')
        if not DRY:
            B.compile_blueprint(bp)
    if found == 0 or DRY:
        break

errs = {}
for b in ALL:
    B.compile_blueprint(b)
    if bb.errors(b):
        errs[b.get_path_name()] = bb.errors(b)
saved = False
if not DRY and not errs:
    for rel in TARGETS:
        A.save_loaded_asset(bb.load(BPS + rel), False)
    saved = True
(out_dir / 'report.txt').write_text('\n'.join(report + [f'errors={errs}', f'dry={DRY} saved={saved}']), encoding='utf-8')
u.log_warning(f'[GraphClean] {"DRY " if DRY else ""}done items={len(report)} errors={len(errs)} saved={saved} -> {out_dir}')
