"""Unreal Editor Python (editor closed): Arthur sword rain = the dungeon core zone blast style (2026-11-17, user '아서의 검의 비를
코어의 폭발 같은 느낌으로'): lines made of chained circles (BP_CoreBlast), each circle fires at its own time, patterns shape /
sweep / safe / pinch / march picked at random every wave.

BP_Boss_Arthur only, in place (backup). Uses core_zone_lines.build_zone_lines on Arthur (ZoneLineEx, ZoneShapeWave,
Evt_ZoneWave + Zone* vars), values taken from the old rain: ZoneGrid = RainLaneCount, ZoneWaves = RainWaves, ZoneWaveInterval =
RainWaveInterval, ZoneWarn = RainWarn, ZoneSafeWaves = RainSafeWaves, ZoneHalf = ArenaHalf, ZoneRadius 110, ZoneDots 12.
CastSwordRain rebuilt: RandomArenaPoint (arena centre) -> ZoneAttack = Attack -> ZoneWave 0 -> random ZonePattern 0..4 /
ZoneOrient / bZoneReverse -> ZoneCenter = HomeLocation -> Evt_ZoneWave. The old Evt_RainWave nodes stay unused.
Groggy cancel list += Evt_ZoneWave.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
from core_zone_lines import build_zone_lines, set_zone_shapes  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurRainBlast]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurRainBlastBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
VEC = bb.types()
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
ATTACK_T = bb.pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
names = [str(v) for v in B.list_member_variable_names(art)]
need('ZoneGrid' not in names, 'already built')
need('HomeLocation' in names, 'HomeLocation var: ' + str([n for n in names if 'Home' in n]))
cdo0 = u.get_default_object(B.generated_class(art))
old = {k: cdo0.get_editor_property(k) for k in ('RainLaneCount', 'RainWaves', 'RainWaveInterval', 'RainWarn', 'RainSafeWaves', 'ArenaHalf')}


def evg(bp):
    return G.get_graph_editor(B.find_event_graph(bp))


def event(bp, name, y):
    n = [x for x in evg(bp).list_all_nodes() if bb.title(x).startswith(name)][0]
    g = GB(evg(bp), 0, y)
    g._place(n, True)
    return g, n


def body(bp, name):
    ed = bb.graph(bp, name)
    g = GB(ed, 0, 0)
    return ed, g, g._place(bb.entry_of(ed), True)


def repeat_timer(g, after, index_var, limit, event_node, interval_var, after_pin='then'):
    inc = g.set(index_var)
    chain(after, inc, after_pin)
    ai = g.pure(KML + 'Add_IntInt', B=1)
    g.getv(index_var, ai, 'A')
    link(ai, 'ReturnValue', inc, index_var)
    lt = g.pure(KML + 'Less_IntInt')
    g.getv(index_var, lt, 'A')
    if isinstance(limit, str):
        g.getv(limit, lt, 'B')
    else:
        link(limit[0], limit[1], lt, 'B')
    br = g.branch()
    chain(inc, br)
    link(lt, 'ReturnValue', br, 'Condition')
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(br, 'then', tm, 'execute')
    link(event_node, 'OutputDelegate', tm, 'Delegate')
    g.getv(interval_var, tm, 'Time')
    return br


ev = evg(art)
INT, REAL, BOOL = bb.T('int'), bb.T('real'), bb.T('bool')
for name, t, d, ed_ in (('ZoneGrid', INT, int(old['RainLaneCount']), True), ('ZoneHalf', REAL, float(old['ArenaHalf']), True),
                        ('ZoneRadius', REAL, 110, True), ('ZoneWarn', REAL, float(old['RainWarn']), True),
                        ('ZoneWaveInterval', REAL, float(old['RainWaveInterval']), True), ('ZoneWaves', INT, int(old['RainWaves']), True),
                        ('ZoneSafeWaves', INT, int(old['RainSafeWaves']), True), ('ZonePattern', INT, 0, False), ('ZoneWave', INT, 0, False),
                        ('ZoneOrient', INT, 0, False), ('bZoneReverse', BOOL, 'false', False), ('ZoneSafeI', INT, 0, False),
                        ('ZoneSafeJ', INT, 0, False), ('ZoneAttack', ATTACK_T, '', False), ('ZoneCenter', VEC, '', False)):
    bb.add_var(art, ev, name, t, d, 'Arthur', editable=ed_)
ev.add_custom_event_node('Evt_ZoneWave')
B.compile_blueprint(art)
build_zone_lines(art, ART, BASE, evg, event, body, repeat_timer, ATTACK_T)
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'zone build errors ' + str(bb.errors(art)))

# CastSwordRain -> zone blast
ed = bb.graph(art, 'CastSwordRain')
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
rp = g.call(ART + '.RandomArenaPoint')
chain(e, rp)
s1 = g.set('ZoneAttack')
chain(rp, s1)
link(e, 'Attack', s1, 'ZoneAttack')
s2 = g.set('ZoneWave')
lit(s2, 'ZoneWave', 0)
chain(s1, s2)
s3 = g.set('ZonePattern')
chain(s2, s3)
link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=4), 'ReturnValue', s3, 'ZonePattern')
s4 = g.set('ZoneOrient')
chain(s3, s4)
link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=1), 'ReturnValue', s4, 'ZoneOrient')
s5 = g.set('bZoneReverse')
chain(s4, s5)
link(g.pure(KML + 'RandomBool'), 'ReturnValue', s5, 'bZoneReverse')
s6 = g.set('ZoneCenter')
chain(s5, s6)
g.getv('HomeLocation', s6, 'ZoneCenter')
chain(s6, g.call(ART + '.Evt_ZoneWave'))
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
set_zone_shapes(art)
cdo = u.get_default_object(B.generated_class(art))
names = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
if 'Evt_ZoneWave' not in names:
    cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in names + ['Evt_ZoneWave']])
B.compile_blueprint(art)
need(not bb.errors(art), 'errors 2')
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[ArthurRainBlast] done old={old} shapes={len(cdo.get_editor_property("ZoneShapeRows"))} backup {bk}')
