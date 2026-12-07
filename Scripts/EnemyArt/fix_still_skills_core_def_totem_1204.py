"""Unreal Editor Python (headless), 2026-12-04 user:
 1 '다른거도 원래는 가만히 있으라했던게 스킬 사용중에도 움직이는게 있는거 같은데': the chase loop moves a boss again as soon as the
   attack recovery ends (Scaled = sec x 100 / AttackSpeed, Arthur phase 2 +20 %, wolf roar +100 %), while timer-driven skill parts
   are still running. Same fix as the crescent (fix_arthur_crescent_still_noorb_1204.py): ApplyCrowdControl(Self, Root, the skill
   part's length, no tenacity) - no basic movement, the action is not cancelled; SetActorLocation moves (whirl, teleports) still work.
     Arthur CastEnergyBeam  : BeamWarn + BeamActive + 0.1
     Arthur CastShadowHand  : PullStunDelay + 0.2 (pull -> stun warning)
     Arthur CastBackstab    : BackstabDelay + BackstabGap + 0.2 (each of the BackstabCount teleports refreshes it)
     Arthur Evt_WhirlStart  : WhirlHits x WhirlInterval + 0.2
     Arthur CastSlash       : ArthurSlashTele + BlinkSlashGap + 0.2 (each blink refreshes it)
     Wolf   CastGroundSlam  : SlamHits x SlamInterval + 0.2
 2 '던전 코어 웨이브 끝나고 기절할 때 물리 마법 방어력 40으로 세팅하고 기절에서 깨면 다시 100으로': core base Physical / Magic defense
   100; after the wave-clear Stun: ApplyStatModifier Flat -60 Physical and Magic defense, Duration = GroggyStunTime (same as the stun).
 3 '오크로드 토템 체력 1000으로': BP_OrkTotem MaxHealth 1200 -> 1000.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, COMBAT, STATS, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[StillSkills]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/StillSkillsBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_Boss_Arthur', 'Ch1/BP_Boss_Wolf', 'Ch3/BP_Boss_DungeonCore', 'Ch2/BP_OrkTotem'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
done = []


def float_of(g, var, is_int=False):
    if not is_int:
        return g.get(var), var
    c = g.pure(KML + 'Conv_IntToDouble')
    g.getv(var, c, 'InInt')
    return c, 'ReturnValue'


def add(g, a, b):
    n = g.pure(KML + 'Add_DoubleDouble')
    link(a[0], a[1], n, 'A')
    link(b[0], b[1], n, 'B')
    return n, 'ReturnValue'


def mul(g, a, b):
    n = g.pure(KML + 'Multiply_DoubleDouble')
    link(a[0], a[1], n, 'A')
    link(b[0], b[1], n, 'B')
    return n, 'ReturnValue'


def plus_const(g, a, c):
    n = g.pure(KML + 'Add_DoubleDouble', B=c)
    link(a[0], a[1], n, 'A')
    return n, 'ReturnValue'


def root_after(ed, node, build_duration, label):
    """node.then -> Root(duration) -> whatever node.then went to."""
    outp = bb.pin(node, 'then', True)
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in outp.list_connected_pins()]
    need(not any(t(o) == 'ApplyCrowdControl' for o, _ in nxt), label + ' already done')
    need(len(nxt) == 1, label + ' next ' + str([t(o) for o, _ in nxt]))
    outp.break_pin_links()
    p = node.get_node_pos()
    g = GB(ed, p.x + 40, p.y - 520)
    cc = g.call(COMBAT + 'ApplyCrowdControl', CCType='Root', bAffectedByTenacity=False)
    link(g.self_(), 'self', cc, 'Target')
    d = build_duration(g)
    link(d[0], d[1], cc, 'Duration')
    link(node, 'then', cc, 'execute')
    link(cc, 'then', nxt[0][0], nxt[0][1])
    done.append(label + ' -> Root')


def fn_entry(bp, name):
    ed = bb.graph(bp, name)
    e = [n for n in ed.list_all_nodes() if t(n) == name]
    need(len(e) == 1, 'entry ' + name)
    return ed, e[0]


# ---- Arthur
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ed, e = fn_entry(art, 'CastEnergyBeam')
root_after(ed, e, lambda g: plus_const(g, add(g, float_of(g, 'BeamWarn'), float_of(g, 'BeamActive')), 0.1), 'Arthur CastEnergyBeam')
ed, e = fn_entry(art, 'CastShadowHand')
root_after(ed, e, lambda g: plus_const(g, float_of(g, 'PullStunDelay'), 0.2), 'Arthur CastShadowHand')
ed, e = fn_entry(art, 'CastBackstab')
root_after(ed, e, lambda g: plus_const(g, add(g, float_of(g, 'BackstabDelay'), float_of(g, 'BackstabGap')), 0.2), 'Arthur CastBackstab')
ed, e = fn_entry(art, 'CastSlash')
root_after(ed, e, lambda g: plus_const(g, add(g, float_of(g, 'ArthurSlashTele'), float_of(g, 'BlinkSlashGap')), 0.2), 'Arthur CastSlash')
ev = G.get_graph_editor(B.find_event_graph(art))
ws = [n for n in ev.list_all_nodes() if t(n) == 'Evt_WhirlStart' and bb.pin(n, 'then', True).list_connected_pins()]
need(len(ws) == 1, 'Evt_WhirlStart event ' + str(len(ws)))
root_after(ev, ws[0], lambda g: plus_const(g, mul(g, float_of(g, 'WhirlHits', True), float_of(g, 'WhirlInterval')), 0.2), 'Arthur Evt_WhirlStart')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')

# ---- Wolf
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
ed, e = fn_entry(wolf, 'CastGroundSlam')
root_after(ed, e, lambda g: plus_const(g, mul(g, float_of(g, 'SlamHits', True), float_of(g, 'SlamInterval')), 0.2), 'Wolf CastGroundSlam')
bb.check_pending()
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'wolf errors ' + str(bb.errors(wolf)))
need(A.save_loaded_asset(wolf, False), 'save wolf')

# ---- Core: defense 100, -60 during the wave-clear stun
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
sc = u.get_default_object(B.generated_class(core)).get_editor_property('stats_component')
base = dict(sc.get_editor_property('BaseStats'))
old = (base.get(u.ARStatType.PHYSICAL_DEFENSE), base.get(u.ARStatType.MAGIC_DEFENSE))
base[u.ARStatType.PHYSICAL_DEFENSE] = 100.0
base[u.ARStatType.MAGIC_DEFENSE] = 100.0
sc.set_editor_property('BaseStats', base)
done.append(f'Core base defense {old} -> 100 / 100')
ev = G.get_graph_editor(B.find_event_graph(core))
ccs = [n for n in ev.list_all_nodes() if t(n) == 'ApplyCrowdControl' and 'Stun' in str(bb.pin(n, 'CCType').get_pin_value())]
need(len(ccs) == 1, 'core stun node ' + str(len(ccs)))
cc = ccs[0]
outp = bb.pin(cc, 'then', True)
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in outp.list_connected_pins()]
need(len(nxt) == 1 and t(nxt[0][0]) != 'ApplyStatModifier', 'core stun next ' + str([t(o) for o, _ in nxt]))
outp.break_pin_links()
p = cc.get_node_pos()
g = GB(ev, p.x + 40, p.y - 640)
prev = cc
for stat in ('PhysicalDefense', 'MagicDefense'):
    ap = g.call(STATS + 'ApplyStatModifier')
    link(g.self_(), 'self', ap, 'Target')
    spec = g.node('Utilities|Struct|MakeARStatModifierSpec', False)
    lit(spec, 'StatType', stat)
    lit(spec, 'Operation', 'Flat')
    lit(spec, 'Value', -60.0)
    g.getv('GroggyStunTime', spec, 'Duration')
    link(spec, 'ARStatModifierSpec', ap, 'Spec')
    chain(prev, ap)
    prev = ap
link(prev, 'then', nxt[0][0], nxt[0][1])
done.append('Core wave-clear stun -> Physical / Magic defense -60 for GroggyStunTime')
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(A.save_loaded_asset(core, False), 'save core')

# ---- Totem HP
tot = bb.load(BPS + 'Ch2/BP_OrkTotem')
sc = u.get_default_object(B.generated_class(tot)).get_editor_property('stats_component')
base = dict(sc.get_editor_property('BaseStats'))
old = base.get(u.ARStatType.MAX_HEALTH)
base[u.ARStatType.MAX_HEALTH] = 1000.0
sc.set_editor_property('BaseStats', base)
B.compile_blueprint(tot)
need(not bb.errors(tot), 'totem errors')
need(A.save_loaded_asset(tot, False), 'save totem')
done.append(f'Totem MaxHealth {old} -> 1000')
done.append('backup ' + str(bk))
u.log_warning('[StillSkills] DONE\n' + '\n'.join(done))
