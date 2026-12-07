"""Unreal Editor Python (headless), 2026-12-04 user '일반 몹들도 공격 간 딜레이 1초 넣어주고 주술사는 1.5초로 넣어줘'.
Bosses wait between skills (BossBase SkillLocks); regular enemies picked the next attack as soon as its own cooldown was over.
 BP_EnemyBase (separate new functions, the boss gate is untouched):
  - var AttackGap (real, 0, editable, Attack): wait after an attack ends before any attack may start.
  - PushAttackReadyMob(Id, Cooldown, ReadyAt) = copy of BossBase PushAttackReady: LastAttackTimes[Id] = max(existing,
    ReadyAt - Cooldown) -> FindUsableAttack (Now - LastAttackTimes >= Cooldown) can pick it at ReadyAt at the earliest.
  - ApplyAttackGap: AttackGap > 0 -> ForEach Attacks: PushAttackReadyMob(Id, Cooldown, Now + AttackGap).
  - OnAttackCleanup (recovery end and cancel) entry -> ApplyAttackGap -> the old body. Bosses keep AttackGap 0.
 CDO AttackGap: 11 regular enemies 1.0, Ork Shaman 1.5.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[AttackGap]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/AttackGapBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
GAPS = {'Ch1/BP_Goblin': 1.0, 'Ch1/BP_Goblin_Archer': 1.0, 'Ch1/BP_Blue_Slime': 1.0, 'Ch1/BP_Wolf': 1.0, 'Ch2/BP_Ork': 1.0,
        'Ch2/BP_Ork_Archer': 1.0, 'Ch2/BP_Green_Slime': 1.0, 'Ch2/BP_Ork_Shaman': 1.5, 'Ch3/BP_StoneGolem': 1.0,
        'Ch3/BP_Golem_Archer': 1.0, 'Ch3/BP_purple_Slime': 1.0, 'Ch3/BP_GiantStoneGolem': 1.0}
for r in ['Base/BP_EnemyBase'] + list(GAPS):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
MAPLIB = '/Script/Engine.BlueprintMapLibrary.'
done = []

# every enemy BP that overrides OnAttackCleanup must call the parent
CHECK = list(GAPS) + ['Base/BP_Archer_Base', 'Base/BP_Melee_Base', 'Base/BP_Slime_Base', 'Base/BP_BossBase', 'Ch1/BP_Boss_Wolf',
                      'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur']
for rel in CHECK:
    if not A.does_asset_exist(BPS + rel):
        continue
    path = BPS + rel
    a = bb.load(path)
    names = [str(x.get_name()) for x in B.list_graphs(a)]
    ce = G.get_graph_editor_by_name(a, 'OnAttackCleanup') if 'OnAttackCleanup' in names else None
    if ce:
        par = [n for n in ce.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction']
        ok = bool(par and bb.pin(par[0], 'execute').list_connected_pins())
        done.append(f'{path.split(".")[-1]} overrides OnAttackCleanup, parent called: {ok}')
        need(ok, path + ' OnAttackCleanup without Parent call')

base = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base)
PHASE2 = 'AttackGap' in [str(v) for v in B.list_member_variable_names(base)]   # run twice: 1 = var + PushAttackReadyMob, 2 = rest
if not PHASE2:
    ev = G.get_graph_editor(B.find_event_graph(base))
    REAL, NAME = bb.T('real'), bb.T('name')
    bb.add_var(base, ev, 'AttackGap', REAL, 0.0, 'Attack', editable=True)
    bb.new_function(base, 'PushAttackReadyMob', (('Id', NAME), ('Cooldown', REAL), ('ReadyAt', REAL)))
    B.compile_blueprint(base)

    u.log_warning('[AttackGap] M1 functions made')
    ed = bb.graph(base, 'PushAttackReadyMob')
    g = GB(ed, 0, 0)
    e = g._place(bb.entry_of(ed), True)
    sub = g.pure(KML + 'Subtract_DoubleDouble')
    link(e, 'ReadyAt', sub, 'A')
    link(e, 'Cooldown', sub, 'B')
    mf = g.pure(MAPLIB + 'Map_Find')
    g.getv('LastAttackTimes', mf, 'TargetMap')
    link(e, 'Id', mf, 'Key')
    gt = g.pure(KML + 'Greater_DoubleDouble')
    link(sub, 'ReturnValue', gt, 'A')
    link(mf, 'Value', gt, 'B')
    nf = g.pure(KML + 'Not_PreBool')
    link(mf, 'ReturnValue', nf, 'A')
    orr = g.pure(KML + 'BooleanOR')
    link(nf, 'ReturnValue', orr, 'A')
    link(gt, 'ReturnValue', orr, 'B')
    br = g.branch()
    chain(e, br)
    link(orr, 'ReturnValue', br, 'Condition')
    ma = g.call(MAPLIB + 'Map_Add')
    link(br, 'then', ma, 'execute')
    g.getv('LastAttackTimes', ma, 'TargetMap')
    link(e, 'Id', ma, 'Key')
    link(sub, 'ReturnValue', ma, 'Value')
    B.compile_blueprint(base)
    need(not bb.errors(base), 'base errors ' + str(bb.errors(base)))
    need(A.save_loaded_asset(base, False), 'save base')
    u.log_warning('[AttackGap] PHASE1 saved - run again')
    raise SystemExit
u.log_warning('[AttackGap] M2 push built')
ed = bb.new_function(base, 'ApplyAttackGap')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
gt = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
g.getv('AttackGap', gt, 'A')
br = g.branch()
chain(e, br)
link(gt, 'ReturnValue', br, 'Condition')
fe = g.macro('ForEachLoop')
link(br, 'then', fe, 'Exec')
g.getv('Attacks', fe, 'Array')
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(fe, 'Array Element', brk, bb.input_pins(brk)[0])
outs = bb.output_pins(brk)
fid = [x for x in outs if x.startswith('AttackId')][0]
fcd = [x for x in outs if x.startswith('Cooldown')][0]
pr = g.call(BASE + '.PushAttackReadyMob')
link(fe, 'LoopBody', pr, 'execute')
link(brk, fid, pr, 'Id')
link(brk, fcd, pr, 'Cooldown')
ad = g.pure(KML + 'Add_DoubleDouble')
link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', ad, 'A')
g.getv('AttackGap', ad, 'B')
link(ad, 'ReturnValue', pr, 'ReadyAt')
bb.check_pending()
B.compile_blueprint(base)

u.log_warning('[AttackGap] M3 gap built')
oc = bb.graph(base, 'OnAttackCleanup')
en = bb.entry_of(oc)
outp = bb.pin(en, 'then', True)
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in outp.list_connected_pins()]
need(len(nxt) <= 1 and not any(t(o) == 'ApplyAttackGap' for o, _ in nxt), 'cleanup first ' + str([t(o) for o, _ in nxt]))
outp.break_pin_links()
p = en.get_node_pos()
g = GB(oc, p.x + 60, p.y - 300)
call = g.call(BASE + '.ApplyAttackGap')
link(en, 'then', call, 'execute')
if nxt:
    link(call, 'then', nxt[0][0], nxt[0][1])
done.append('EnemyBase OnAttackCleanup entry -> ApplyAttackGap -> ' + (t(nxt[0][0]) if nxt else '(end)'))
bb.check_pending()
B.compile_blueprint(base)
need(not bb.errors(base), 'base errors ' + str(bb.errors(base)))
need(A.save_loaded_asset(base, False), 'save base')

for r, v in GAPS.items():
    bp = bb.load(BPS + r)
    c = u.get_default_object(B.generated_class(bp))
    c.set_editor_property('AttackGap', v)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), r + ' errors')
    need(A.save_loaded_asset(bp, False), 'save ' + r)
    done.append(f'{r} AttackGap {v}')
done.append('backup ' + str(bk))
u.log_warning('[AttackGap] DONE\n' + '\n'.join(done))
