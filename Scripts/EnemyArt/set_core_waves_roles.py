"""Unreal Editor Python (editor closed), 2026-12-03 user '코어의 웨이브를 근접 2 원거리 1 슬라임 2 엘리트 1~2로 랜덤 소환 … 웨이브 클리어시 12 %'.
The floor pools are already ordered by role: WaveFloor{1,2,3}Classes = [melee, ranged, slime] (Goblin / Goblin_Archer / Blue_Slime,
Ork / Ork_Archer / Green_Slime, StoneGolem / Golem_Archer / purple_Slime); elites = Wolf / Ork_Shaman / GiantStoneGolem (kinds 3..5).
 - new var WaveSlot (-1 = random). SpawnWaveKind: the three floor-pool Get indexes = WaveSlot >= 0 ? WaveSlot : the old random.
 - Evt_WaveSpawnGo -> melee x2 (WaveSlot 0), ranged x1 (1), slime x2 (2), each kind = random floor 0..2 (the per-floor HP / attack
   boost stays) -> WaveSlot -1 -> WaveEliteNow = random 1..2 -> elites x WaveEliteNow (kind random 3..5) -> the old three loops,
   whose count arrays are set to 0 (they pass straight through to the rest of the wave chain).
 - WaveClearDamageRatio 0.08 -> 0.12 (Excel too).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreRoles]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreRolesBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
c = u.get_default_object(B.generated_class(core))
for k, want in (('WaveFloor1Classes', ['BP_Goblin_C', 'BP_Goblin_Archer_C', 'BP_Blue_Slime_C']),
                ('WaveFloor2Classes', ['BP_Ork_C', 'BP_Ork_Archer_C', 'BP_Green_Slime_C']),
                ('WaveFloor3Classes', ['BP_StoneGolem_C', 'BP_Golem_Archer_C', 'BP_purple_Slime_C'])):
    have = [x.get_name() for x in c.get_editor_property(k)]
    need(have == want, f'{k} order {have}')
ev = G.get_graph_editor(B.find_event_graph(core))
need('WaveSlot' not in [str(v) for v in B.list_member_variable_names(core)], 'already built')
bb.add_var(core, ev, 'WaveSlot', bb.T('int'), -1, 'Core', editable=False)
bb.add_var(core, ev, 'WaveEliteNow', bb.T('int'), 1, 'Core', editable=False)
B.compile_blueprint(core)

# SpawnWaveKind: slot pick for the floor pools
ed = bb.graph(core, 'SpawnWaveKind')
gets = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallArrayFunction' and t(n) == 'Get'
        and any(t(q.get_owning_node()).replace('Get', '') in ('WaveFloor1Classes', 'WaveFloor2Classes', 'WaveFloor3Classes')
                for q in bb.pin(n, 'TargetArray').list_connected_pins())]
need(len(gets) == 3, f'floor gets {len(gets)}')
for gn in gets:
    rq = bb.pin(gn, 'Index').list_connected_pins()[0]
    p = gn.get_node_pos()
    g = GB(ed, p.x - 200, p.y + 200)
    ge = g.pure(KML + 'GreaterEqual_IntInt', B=0)
    g.getv('WaveSlot', ge, 'A')
    se = g.pure(KML + 'SelectInt')
    g.getv('WaveSlot', se, 'A')
    link(rq.get_owning_node(), str(rq.get_pin_name()), se, 'B')
    link(ge, 'ReturnValue', se, 'bPickA')
    bb.pin(gn, 'Index').break_pin_links()
    link(se, 'ReturnValue', gn, 'Index')
bb.check_pending()
B.compile_blueprint(core)

# Evt_WaveSpawnGo -> role loops -> old loops
ev = G.get_graph_editor(B.find_event_graph(core))
go = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_WaveSpawnGo']
need(len(go) == 1, 'Evt_WaveSpawnGo')
go = go[0]
old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(go, 'then', True).list_connected_pins()]
need(old, 'old spawn loops')
bb.pin(go, 'then', True).break_pin_links()
p = go.get_node_pos()
g = GB(ev, p.x + 300, p.y - 900)
SWK = CORE + '.SpawnWaveKind'


def role_loop(prev, prev_pin, slot, count):
    s = g.set('WaveSlot')
    lit(s, 'WaveSlot', slot)
    link(prev, prev_pin, s, 'execute')
    lp = g.macro('ForLoop')
    lit(lp, 'FirstIndex', 0)
    lit(lp, 'LastIndex', count - 1)
    chain(s, lp, 'then', 'execute')
    sp = g.call(SWK)
    r = g.pure(KML + 'RandomIntegerInRange', Min=0, Max=2)
    link(r, 'ReturnValue', sp, 'Kind')
    link(lp, 'LoopBody', sp, 'execute')
    return lp, 'Completed'


last = (go, 'then')
for slot, cnt in ((0, 2), (1, 1), (2, 2)):
    last = role_loop(last[0], last[1], slot, cnt)
s = g.set('WaveSlot')
lit(s, 'WaveSlot', -1)
link(last[0], last[1], s, 'execute')
en = g.set('WaveEliteNow')
r = g.pure(KML + 'RandomIntegerInRange', Min=1, Max=2)
link(r, 'ReturnValue', en, 'WaveEliteNow')
chain(s, en)
lp = g.macro('ForLoop')
lit(lp, 'FirstIndex', 0)
sub = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('WaveEliteNow', sub, 'A')
link(sub, 'ReturnValue', lp, 'LastIndex')
chain(en, lp, 'then', 'execute')
sp = g.call(SWK)
r = g.pure(KML + 'RandomIntegerInRange', Min=3, Max=5)
link(r, 'ReturnValue', sp, 'Kind')
link(lp, 'LoopBody', sp, 'execute')
for o, op in old:
    link(lp, 'Completed', o, op)
bb.check_pending()
B.compile_blueprint(core)
c = u.get_default_object(B.generated_class(core))
for k in ('WaveLowCounts', 'WaveHighCounts', 'WaveEliteCounts'):
    c.set_editor_property(k, [0] * 10)
c.set_editor_property('WaveClearDamageRatio', 0.12)
B.compile_blueprint(core)
need(not bb.errors(core), 'errors ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
u.log_warning(f'[CoreRoles] melee 2 / ranged 1 / slime 2 / elite 1-2, clear 12 %, backup {bk}')
