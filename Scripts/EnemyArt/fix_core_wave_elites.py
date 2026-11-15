"""Unreal Editor Python (editor closed): core waves - floor elites (2026-11-15, user '늑대랑 주술사 있잖아' = the wolf is the
floor-1 elite and the ork shaman the floor-2 elite).

BP_Boss_DungeonCore only, in place (backup). SpawnWaveKind is rebuilt for 6 kinds:
  0 floor-1 normal (goblin, goblin archer, blue slime)        boosted
  1 floor-2 normal (ork, ork archer, green slime)             boosted
  2 floor-3 normal (stone golem, golem archer, purple slime)
  3 floor-1 elite  (wolf)                                     boosted
  4 floor-2 elite  (ork shaman)                               boosted
  5 floor-3 elite  (giant stone golem)
Pools: WaveFloor1Classes / WaveFloor2Classes / WaveFloor3Classes / WaveElite1Classes / WaveElite2Classes / WaveEliteClasses.
Boosts per kind (AdditivePercent, Float arrays WaveKindHpBoost / WaveKindAtkBoost, index = kind):
  normals -> 'floor 2.5' normal = middle of floor-2 avg (HP 350 / ATK 12.3 without the shaman) and floor-3 normal avg
             (666.7 / 17.7) = HP 508.3 / ATK 15
             floor 1 avg (goblin, archer, slime) HP 183.3 / ATK 10 -> +177 % / +50 %
             floor 2 avg (ork, archer, slime)    HP 350 / ATK 12.3 -> +45 % / +22 %
  elites  -> 'floor 2.5' elite = middle of shaman (500 / 15) and giant golem (1200 / 22) = HP 850 / ATK 18.5
             wolf (300 / 12) -> +183 % / +54 %, shaman -> +70 % / +23 %
Evt_NextWave elite loop: Kind = random 3..5. Floor1/2 HpBoost/AtkBoost vars are no longer read.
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

bb.TAG[0] = '[CoreElites]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreElitesBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
ev = G.get_graph_editor(B.find_event_graph(core))
need('WaveKindHpBoost' not in [str(v) for v in B.list_member_variable_names(core)], 'already built')
CLS_T = B.get_class_reference_type(B.generated_class(base_bp))
for name, t in (('WaveElite1Classes', B.get_array_type(CLS_T)), ('WaveElite2Classes', B.get_array_type(CLS_T)),
                ('WaveKindHpBoost', B.get_array_type(bb.T('real'))), ('WaveKindAtkBoost', B.get_array_type(bb.T('real')))):
    bb.add_var(core, ev, name, t, '', 'Core', editable=True)
B.compile_blueprint(core)

POOLS = ('WaveFloor1Classes', 'WaveFloor2Classes', 'WaveFloor3Classes', 'WaveElite1Classes', 'WaveElite2Classes',
         'WaveEliteClasses')
ed = bb.graph(core, 'SpawnWaveKind')
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
sets, prev = [], None
for k, pool in enumerate(POOLS):
    eq = g.pure(KML + 'EqualEqual_IntInt', B=k)
    link(e, 'Kind', eq, 'A')
    br = g.branch()
    link(eq, 'ReturnValue', br, 'Condition')
    link(*((e, 'then') if prev is None else (prev, 'else')), br, 'execute')
    spc = g.set('PendingClass')
    link(br, 'then', spc, 'execute')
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
    prev = br
g.row(2200, 0)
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
prev = (reg, 'then')
for stat, arr in (('MaxHealth', 'WaveKindHpBoost'), ('AttackPower', 'WaveKindAtkBoost')):
    gb_ = g.pure(ARR + 'Array_Get')
    g.getv(arr, gb_, 'TargetArray')
    link(e, 'Kind', gb_, 'Index')
    gt0 = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
    link(gb_, bb.output_pins(gb_)[0], gt0, 'A')
    br = g.branch()
    link(prev[0], prev[1], br, 'execute')
    link(gt0, 'ReturnValue', br, 'Condition')
    ap = g.call(STATS + 'ApplyStatModifier')
    link(br, 'then', ap, 'execute')
    spec = g.node('Utilities|Struct|MakeARStatModifierSpec', False)
    lit(spec, 'StatType', stat)
    lit(spec, 'Operation', 'AdditivePercent')
    link(gb_, bb.output_pins(gb_)[0], spec, 'Value')
    link(spec, 'ARStatModifierSpec', ap, 'Spec')
    link(s, 'ReturnValue', ap, 'Target')
    j = g.branch()
    lit(j, 'Condition', True)
    link(ap, 'then', j, 'execute')
    link(br, 'else', j, 'execute')
    prev = (j, 'then')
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

# elite loop: Kind 3 -> random 3..5
ev = G.get_graph_editor(B.find_event_graph(core))
elite = [n for n in ev.list_all_nodes() if 'SpawnWaveKind' in bb.title(n).replace(' ', '')
         and not n.find_input_pin('Kind').list_connected_pins() and str(n.find_input_pin('Kind').get_pin_value()) == '3']
need(len(elite) == 1, 'elite SpawnWaveKind call')
p = elite[0].get_node_pos()
g = GB(ev, p.x, p.y + 200)
r = g.pure(KML + 'RandomIntegerInRange', Min=3, Max=5)
link(r, 'ReturnValue', elite[0], 'Kind')
bb.check_pending()
B.compile_blueprint(core)

cdo = u.get_default_object(B.generated_class(core))
cls = lambda rels: [B.generated_class(bb.load(BPS + r_)) for r_ in rels]  # noqa: E731
cdo.set_editor_property('WaveFloor1Classes', cls(['Ch1/BP_Goblin', 'Ch1/BP_Goblin_Archer', 'Ch1/BP_Blue_Slime']))
cdo.set_editor_property('WaveFloor2Classes', cls(['Ch2/BP_Ork', 'Ch2/BP_Ork_Archer', 'Ch2/BP_Green_Slime']))
cdo.set_editor_property('WaveElite1Classes', cls(['Ch1/BP_Wolf']))
cdo.set_editor_property('WaveElite2Classes', cls(['Ch2/BP_Ork_Shaman']))
cdo.set_editor_property('WaveEliteClasses', cls(['Ch3/BP_GiantStoneGolem']))
#                                     F1     F2    F3   E1     E2    E3
cdo.set_editor_property('WaveKindHpBoost', [177.0, 45.0, 0.0, 183.0, 70.0, 0.0])
cdo.set_editor_property('WaveKindAtkBoost', [50.0, 22.0, 0.0, 54.0, 23.0, 0.0])
B.compile_blueprint(core)
need(not bb.errors(core), 'errors: ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
log('done')
