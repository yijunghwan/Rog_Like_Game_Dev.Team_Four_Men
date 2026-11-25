"""Unreal Editor Python (editor closed): Arthur (2026-11-25, user '아서 검의 비를 스킬로 놓지 말고 3~4초마다 2,3개씩 자동으로
떨어지게', '순간이동 할 때 맵 밖으로 나가는거 같아').
1) Sword rain passive: SwordRain is no longer picked as a skill (Excel: Cooldown 9999, first use 9999). New Evt_RainAuto:
   IsValid(TargetActor) and not bTransforming -> RainZoneSwords = random 2..3 -> CastSwordRain(Attacks[SwordRain]) (one zone,
   RainZoneCount 1 in Excel) -> timer Evt_RainAuto after random RainAutoMin..RainAutoMax (3..4 s, Excel-free vars).
   Started by Evt_RainAutoStart, called from the ApplyFirstUseDelays override (BeginPlay and when the fight starts).
2) CastSlash teleport: DestLocation -> BP_BossBase.ClampToRoom(Point, Fallback = actor location, Margin 120) before Teleport.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[AutoRain]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/AutoRainBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ARTC = bb.cls_path(art)
BOSS = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
ACT = '/Script/Engine.Actor.'
REAL = bb.T('real')
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def evx(name):
    m = [n for n in G.get_graph_editor(B.find_event_graph(art)).list_all_nodes()
         if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name]
    need(len(m) == 1, name)
    return m[0]


cdo = u.get_default_object(B.generated_class(art))
ids = [str(a.get_editor_property('AttackId')) for a in cdo.get_editor_property('Attacks')]
need('SwordRain' in ids, 'SwordRain attack')
idx = ids.index('SwordRain')
ev = G.get_graph_editor(B.find_event_graph(art))
names = [str(v) for v in B.list_member_variable_names(art)]
need('RainAutoMin' not in names, 'already built')
bb.add_var(art, ev, 'RainAutoMin', REAL, 3.0, 'Arthur', editable=True)
bb.add_var(art, ev, 'RainAutoMax', REAL, 4.0, 'Arthur', editable=True)
ev.add_custom_event_node('Evt_RainAuto')
ev.add_custom_event_node('Evt_RainAutoStart')
B.compile_blueprint(art)
ev = G.get_graph_editor(B.find_event_graph(art))


def timer(g, prev, prev_pin):
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(prev, prev_pin, tm, 'execute')
    link(evx('Evt_RainAuto'), 'OutputDelegate', tm, 'Delegate')
    rnd = g.pure(KML + 'RandomFloatInRange')
    g.getv('RainAutoMin', rnd, 'Min')
    g.getv('RainAutoMax', rnd, 'Max')
    link(rnd, 'ReturnValue', tm, 'Time')
    return tm


st = evx('Evt_RainAutoStart')
g = GB(ev, 0, 90000)
g._place(st, True)
timer(g, st, 'then')
ra = evx('Evt_RainAuto')
g = GB(ev, 0, 90600)
g._place(ra, True)
iv = g.pure(KSL + 'IsValid')
g.getv('TargetActor', iv, 'Object')
nt = g.pure(KML + 'Not_PreBool')
g.getv('bTransforming', nt, 'A')
an = g.pure(KML + 'BooleanAND')
link(iv, 'ReturnValue', an, 'A')
link(nt, 'ReturnValue', an, 'B')
br = g.branch()
link(an, 'ReturnValue', br, 'Condition')
chain(ra, br)
sz = g.set('RainZoneSwords')
link(g.pure(KML + 'RandomIntegerInRange', Min=2, Max=3), 'ReturnValue', sz, 'RainZoneSwords')
link(br, 'then', sz, 'execute')
cs = g.call(ARTC + '.CastSwordRain')
ag = g.pure(ARR + 'Array_Get')
g.getv('Attacks', ag, 'TargetArray')
lit(ag, 'Index', idx)
link(ag, bb.output_pins(ag)[0], cs, 'Attack')
chain(sz, cs)
j = g.branch()
lit(j, 'Condition', True)
link(cs, 'then', j, 'execute')
link(br, 'else', j, 'execute')
timer(g, j, 'then')
# start from ApplyFirstUseDelays
ed, en, par = bb.override(art, 'ApplyFirstUseDelays')
if not bb.pin(par, 'execute').list_connected_pins():
    chain(en, par)
g = GB(ed, par.get_node_pos().x + 320, par.get_node_pos().y)
c = g.call(ARTC + '.Evt_RainAutoStart')
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(par, 'then', True).list_connected_pins()]
bb.pin(par, 'then', True).break_pin_links()
chain(par, c)
for n, pn in nxt:
    link(c, 'then', n, pn)
done.append(f'auto rain (SwordRain index {idx})')

# teleport clamp
ed = bb.graph(art, 'CastSlash')
tp = [n for n in ed.list_all_nodes() if t(n) == 'Teleport']
need(len(tp) == 1, 'teleport')
tp = tp[0]
dsrc = bb.pin(tp, 'DestLocation').list_connected_pins()
need(dsrc, 'dest source')
ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tp, 'execute').list_connected_pins()]
bb.pin(tp, 'execute').break_pin_links()
p0 = tp.get_node_pos()
g = GB(ed, p0.x - 300, p0.y + 300)
cl = g.call(BOSS + '.ClampToRoom', Margin=120.0)
link(dsrc[0].get_owning_node(), str(dsrc[0].get_pin_name()), cl, 'Point')
al = g.pure(ACT + 'K2_GetActorLocation')
link(g.self_(), 'self', al, 'self')
link(al, 'ReturnValue', cl, 'Fallback')
for n, pn in ins:
    link(n, pn, cl, 'execute')
chain(cl, tp)
bb.pin(tp, 'DestLocation').break_pin_links()
link(cl, 'Clamped', tp, 'DestLocation')
done.append('teleport clamped to the room')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save')
u.log_warning('[AutoRain] ' + ' | '.join(done) + f' backup {bk}')
