"""Unreal Editor Python (editor closed): dungeon core waves rework (2026-11-15, user
'코어 소환은 총 10웨이브, 각 웨이브 몬스터를 다 처치해야 다음 웨이브, 저층 몬스터는 스탯을 2.5층 수준으로,
초반엔 일반만·저층 위주 → 점점 고층·엘리트 섞기 → 후반엔 엘리트만').

BP_Boss_DungeonCore only, in place (backup). Clear-to-advance was already the rule (Evt_CheckWave: no living wave enemy
-> next wave after WaveInterval); unchanged.
New per-wave composition (index = wave - 1, Int arrays, Instance Editable):
  WaveLowCounts   floor 1/2 normals (random floor), boosted to 'floor 2.5'
  WaveHighCounts  floor 3 normals
  WaveEliteCounts elites (floor 3 elite)
Pools (class arrays): WaveFloor1Classes, WaveFloor2Classes, WaveFloor3Classes, WaveEliteClasses.
Boost (AdditivePercent on spawn) = floor 2.5 target / that floor's average (2026-11-15 sheet values):
  floor 1 avg HP 212.5 / ATK 10.5, floor 2 avg 387.5 / 13.0, floor 3 normals avg 666.7 / 17.7
  floor 2.5 = middle of floor 2 and 3 = HP 527 / ATK 15.3
  -> Floor1HpBoost +148 %, Floor1AtkBoost +46 %, Floor2HpBoost +36 %, Floor2AtkBoost +18 %
New function SpawnWaveKind(Kind 0 floor1, 1 floor2, 2 floor3, 3 elite) = copy of SpawnWaveEnemy with pools and boosts.
Evt_NextWave: the old WaveSize loop (SpawnWaveEnemy, alternating boost) is replaced by three loops (low / high / elite).
WaveCount 10. Old vars WaveSize / WaveBoostPercent / WaveNativeClasses / WaveBoostedClasses are left unused.
Re-run after setup_dungeon_core.py rebuilds the core.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, STATS, BPS, log, need, link, lit, chain, pin, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreWaves]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreWavesBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
boss_bp = bb.load(BPS + 'Base/BP_BossBase')
BOSS = bb.cls_path(boss_bp)
ev = G.get_graph_editor(B.find_event_graph(core))
need('WaveLowCounts' not in [str(v) for v in B.list_member_variable_names(core)], 'already built')

INT, REAL = bb.T('int'), bb.T('real')
CLS_T = B.get_class_reference_type(B.generated_class(base_bp))
for name, t, d in (('WaveFloor1Classes', B.get_array_type(CLS_T), ''), ('WaveFloor2Classes', B.get_array_type(CLS_T), ''),
                   ('WaveFloor3Classes', B.get_array_type(CLS_T), ''), ('WaveEliteClasses', B.get_array_type(CLS_T), ''),
                   ('WaveLowCounts', B.get_array_type(INT), ''), ('WaveHighCounts', B.get_array_type(INT), ''),
                   ('WaveEliteCounts', B.get_array_type(INT), ''),
                   ('Floor1HpBoost', REAL, 148), ('Floor1AtkBoost', REAL, 46),
                   ('Floor2HpBoost', REAL, 36), ('Floor2AtkBoost', REAL, 18)):
    bb.add_var(core, ev, name, t, d, 'Core', editable=True)
bb.new_function(core, 'SpawnWaveKind', (('Kind', INT),))
B.compile_blueprint(core)

# ---------------------------------------------------------------- SpawnWaveKind
ed = bb.graph(core, 'SpawnWaveKind')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
sets = []


def pick(pool):
    def build(br, out):
        spc = g.set('PendingClass')
        link(br, out, spc, 'execute')
        gt = g.pure(ARR + 'Array_Get')
        g.getv(pool, gt, 'TargetArray')
        ln = g.pure(ARR + 'Array_Length')
        g.getv(pool, ln, 'TargetArray')
        mx = g.pure(KML + 'Subtract_IntInt', B=1)
        link(ln, 'ReturnValue', mx, 'A')
        ri = g.pure(KML + 'RandomIntegerInRange', Min=0)
        link(mx, 'ReturnValue', ri, 'Max')
        link(ri, 'ReturnValue', gt, 'Index')
        link(gt, bb.output_pins(gt)[0], spc, 'PendingClass')
        sets.append(spc)
    return build


# int_dispatch needs an index getter; Kind is a function input, so build the chain by hand
prev = None
for k, pool in enumerate(('WaveFloor1Classes', 'WaveFloor2Classes', 'WaveFloor3Classes', 'WaveEliteClasses')):
    eq = g.pure(KML + 'EqualEqual_IntInt', B=k)
    link(e, 'Kind', eq, 'A')
    br = g.branch()
    link(eq, 'ReturnValue', br, 'Condition')
    if prev is None:
        link(e, 'then', br, 'execute')
    else:
        link(prev, 'else', br, 'execute')
    pick(pool)(br, 'then')
    prev = br
g.row(1600, 0)
rp = g.call(CORE + '.RandomArenaPoint')
for s_ in sets:
    link(s_, 'then', rp, 'execute')
s = g.spawn(B.generated_class(base_bp))
pin(s, 'Class').break_pin_links()
chain(rp, s)
g.getv('PendingClass', s, 'Class')
lit(s, 'CollisionHandlingOverride', 'AdjustIfPossibleButAlwaysSpawn')
pbv = g.pure(KML + 'BreakVector')
link(rp, 'Point', pbv, 'InVec')
hbv = g.pure(KML + 'BreakVector')
g.getv('HomeLocation', hbv, 'InVec')
sv = g.pure(KML + 'MakeVector')
link(pbv, 'X', sv, 'X')
link(pbv, 'Y', sv, 'Y')
link(hbv, 'Z', sv, 'Z')
mt = g.pure(KML + 'MakeTransform')
link(sv, 'ReturnValue', mt, 'Location')
link(mt, 'ReturnValue', s, 'SpawnTransform')
ctrl = g.call('/Script/Engine.Pawn.SpawnDefaultController')
chain(s, ctrl)
link(s, 'ReturnValue', ctrl, 'self')
add = g.call(ARR + 'Array_Add')
chain(ctrl, add)
g.getv('WaveAlive', add, 'TargetArray')
link(s, 'ReturnValue', add, 'NewItem')
reg = g.call(BOSS + '.RegisterSummon')
chain(add, reg)
link(s, 'ReturnValue', reg, 'Summon')
low = g.pure(KML + 'Less_IntInt', B=2)
link(e, 'Kind', low, 'A')
lb = g.branch()
chain(reg, lb)
link(low, 'ReturnValue', lb, 'Condition')
is0 = g.pure(KML + 'EqualEqual_IntInt', B=0)
link(e, 'Kind', is0, 'A')
prev = (lb, 'then')
for stat, v1, v2 in (('MaxHealth', 'Floor1HpBoost', 'Floor2HpBoost'), ('AttackPower', 'Floor1AtkBoost', 'Floor2AtkBoost')):
    ap = g.call(STATS + 'ApplyStatModifier')
    link(prev[0], prev[1], ap, 'execute')
    spec = g.node('Utilities|Struct|MakeARStatModifierSpec', False)
    lit(spec, 'StatType', stat)
    lit(spec, 'Operation', 'AdditivePercent')
    sel = g.pure(KML + 'SelectFloat')
    g.getv(v1, sel, 'A')
    g.getv(v2, sel, 'B')
    link(is0, 'ReturnValue', sel, 'bPickA')
    link(sel, 'ReturnValue', spec, 'Value')
    link(spec, 'ARStatModifierSpec', ap, 'Spec')
    link(s, 'ReturnValue', ap, 'Target')
    prev = (ap, 'then')
# MaxHealth up does not refill current health: heal to full after the boost
hc = g.pure('/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent')
link(s, 'ReturnValue', hc, 'self')
heal = g.call('/Script/Action_RogueLike.ARHealthComponent.RestoreHealth')
link(prev[0], prev[1], heal, 'execute')
link(hc, 'ReturnValue', heal, 'self')
lit(heal, 'Amount', 99999.0)
src = g.node('Utilities|Struct|MakeARSourceInfo', False)
if bb.has_pin(src, 'SourceId'):
    lit(src, 'SourceId', 'Core_WaveBoost')
link(src, bb.output_pins(src)[0], heal, 'Source')

# ---------------------------------------------------------------- Evt_NextWave: replace the WaveSize loop
ev = G.get_graph_editor(B.find_event_graph(core))
calls = [n for n in ev.list_all_nodes() if 'SpawnWaveEnemy' in bb.title(n).replace(' ', '')]
need(len(calls) == 1, 'SpawnWaveEnemy call in Evt_NextWave')
sw = calls[0]
lp = bb.pin(sw, 'execute').list_connected_pins()[0].get_owning_node()
need('ForLoop' in bb.title(lp).replace(' ', ''), 'loop node: ' + bb.title(lp))
done_src = bb.pin(lp, 'execute').list_connected_pins()[0]
act = bb.pin(lp, 'Completed', True).list_connected_pins()[0].get_owning_node()
dead = {sw.get_name(), lp.get_name()}
todo = [sw, lp]
while todo:
    n = todo.pop()
    for p in n.list_all_pins():
        if n.find_input_pin(str(p.get_pin_name())).is_valid():
            for q in p.list_connected_pins():
                o = q.get_owning_node()
                is_pure = not any(str(x.get_pin_name()) in ('execute', 'then', 'exec') for x in o.list_all_pins())
                if is_pure and o.get_name() not in dead:
                    dead.add(o.get_name())
                    todo.append(o)
ev.remove_nodes([n for n in ev.list_all_nodes() if n.get_name() in dead])
p = act.get_node_pos()
g = GB(ev, p.x - 1400, p.y + 500)
wi = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('WaveIndex', wi, 'A')
prev = (done_src.get_owning_node(), str(done_src.get_pin_name()))
for counts, kind in (('WaveLowCounts', None), ('WaveHighCounts', 2), ('WaveEliteCounts', 3)):
    gc = g.pure(ARR + 'Array_Get')
    g.getv(counts, gc, 'TargetArray')
    link(wi, 'ReturnValue', gc, 'Index')
    last = g.pure(KML + 'Subtract_IntInt', B=1)
    link(gc, bb.output_pins(gc)[0], last, 'A')
    loop = g.macro('ForLoop')
    link(prev[0], prev[1], loop, 'execute')
    lit(loop, 'FirstIndex', 0)
    link(last, 'ReturnValue', loop, 'LastIndex')
    c = g.call(CORE + '.SpawnWaveKind')
    link(loop, 'LoopBody', c, 'execute')
    if kind is None:
        rb = g.pure(KML + 'RandomIntegerInRange', Min=0, Max=1)
        link(rb, 'ReturnValue', c, 'Kind')
    else:
        lit(c, 'Kind', kind)
    prev = (loop, 'Completed')
link(prev[0], prev[1], act, 'execute')
bb.check_pending()
B.compile_blueprint(core)

cdo = u.get_default_object(B.generated_class(core))
cls = lambda rels: [B.generated_class(bb.load(BPS + r)) for r in rels]  # noqa: E731
cdo.set_editor_property('WaveFloor1Classes', cls(['Ch1/BP_Goblin', 'Ch1/BP_Goblin_Archer', 'Ch1/BP_Blue_Slime', 'Ch1/BP_Wolf']))
cdo.set_editor_property('WaveFloor2Classes', cls(['Ch2/BP_Ork', 'Ch2/BP_Ork_Archer', 'Ch2/BP_Ork_Shaman', 'Ch2/BP_Green_Slime']))
cdo.set_editor_property('WaveFloor3Classes', cls(['Ch3/BP_StoneGolem', 'Ch3/BP_Golem_Archer', 'Ch3/BP_purple_Slime']))
cdo.set_editor_property('WaveEliteClasses', cls(['Ch3/BP_GiantStoneGolem']))
#                      W1 W2 W3 W4 W5 W6 W7 W8 W9 W10
cdo.set_editor_property('WaveLowCounts',   [4, 5, 5, 4, 3, 2, 1, 0, 0, 0])
cdo.set_editor_property('WaveHighCounts',  [0, 0, 1, 2, 2, 3, 3, 2, 0, 0])
cdo.set_editor_property('WaveEliteCounts', [0, 0, 0, 0, 1, 1, 2, 2, 3, 4])
cdo.set_editor_property('WaveCount', 10)
B.compile_blueprint(core)
need(not bb.errors(core), 'errors: ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
log('done')
