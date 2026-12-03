"""Unreal Editor Python (editor closed), 2026-12-01 user batch:
 1 '코어 죽을 때 소환한 몬스터 다 죽게': PIE showed BP_BossBase KillSummons' Destroy Actor had no target (self) -> on death every
   boss with summons destroyed ITSELF in the loop and the summons stayed (the rest of the death chain never ran). Now per summon:
   IsValid -> Cast To ARBaseCharacter -> ApplyCombatDamage (attacker = player 0, Void, huge, guaranteed, no on-hit) ->
   still not dead (invulnerable) -> Destroy that summon; cast failed -> Destroy that summon.
   Core OnBossDeathCleanup: the pooled blast loop (ZAll) was left unlinked after the barrier removal -> linked again.
 2 '던전코어 한 웨이브 소환하기 전에 3초정도는 아무것도 안하게': core WavePrePause 3 s. Evt_NextWave (not depleted) ->
   LockUntil = now + WavePrePause, every attack PushAttackReady(LockUntil) (all skills wait) -> timer Evt_WaveSpawnGo -> the old
   wave spawn loops.
 3 '늑대 보스 돌진 이전에서 조금 올린 버전': DashSpeed 6600 -> 5800 (was 5500).
 4 '아서 검기 투사체 속도 조금 올리고' + '아서 전체 속도 5% 빠르게': CrescentSpeed 1120 x 1.1 x 1.05 -> 1295, FeatherSpeed / VolleySpeed /
   WhirlLungeSpeed x 1.05, MOVE_SPEED 500 -> 525.
 5 '아서가 끌고오는 스킬이 시전 전에 다시 타겟팅하는거 같아': CastShadowHand computed 'player inside the purple pull line' and
   'within PullRange' but its Branch only tested IsValid(target) -> pulled even after a dodge. Branch = in line AND in range.
 6 '검 소환해서 벽 만드는거(검의 비) 더 자주, 묶음끼리 붙게': RainAutoMin/Max 3 -> 2 s, RainGridCols 12 -> 26, RainGridRows 6 -> 13
   (cells ~1.38 m = the 1.4 m bundle block width), position inside a cell 0.35..0.65 -> 0.5 (no jitter) -> neighbours touch.
 7 '오크 로드 불·돌 마법 지속 시전 때 마법진이 있는 채로': new hold loops FB_OrcLord_Chant{Fire,Earth}FloorWorldHold from the existing
   floor-world frames 12..18..13 (the full circle before the release flash, no new drawing). CastFire start -> SpawnGroundFX(hold,
   FireVolleys x FireVolleyInterval + 0.2). CastEarth when EarthIndex = 0 -> SpawnGroundFX(hold, (EarthRepeats-1) x (gap + warn)
   + 0.3).
Excel values for 3, 4, 6 are written separately.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, COMBAT, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Batch1201]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Batch1201Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Base/BP_BossBase', 'Ch3/BP_Boss_DungeonCore', 'Ch1/BP_Boss_Wolf', 'Final/BP_Boss_Arthur', 'Ch2/BP_Boss_OrkLord'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
GETHC = '/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent'
ISDEAD = '/Script/Action_RogueLike.ARHealthComponent.IsDead'
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


def ppin(node, prefix, output=False):
    m = [x for x in node.list_all_pins() if str(x.get_pin_name()).startswith(prefix)
         and (node.find_input_pin(str(x.get_pin_name())).is_valid() != output)]
    need(len(m) == 1, f'pin {prefix} on {t(node)}')
    return m[0]


def lethal(g, prev, prev_pin, target_node, target_pin):
    dmg = g.call(COMBAT + 'ApplyCombatDamage')
    link(prev, prev_pin, dmg, 'execute')
    req = g.node('Utilities|Struct|MakeARCombatDamageRequest', False)
    pl = g.pure('/Script/Engine.GameplayStatics.GetPlayerCharacter', PlayerIndex=0)
    link(pl, 'ReturnValue', req, 'Attacker')
    link(target_node, target_pin, req, 'Target')
    for k, v in (('BaseDamage', 100000000.0), ('Attribute', 'Void'), ('bGuaranteedHit', True), ('bApplyEvasion', False),
                 ('bCanCrit', False), ('bApplyAmplification', False), ('bIgnoreDefense', True), ('bIgnoreShield', True),
                 ('bApplyOnHitEffects', False), ('bApplyGroggyDamage', False), ('bApplyAbsorption', False),
                 ('DamageName', 'Boss_SummonCleanup'), ('bIgnoreDamageNameInterval', True)):
        if bb.has_pin(req, k):
            lit(req, k, v)
    link(req, 'ARCombatDamageRequest', dmg, 'Request')
    return dmg


# ================================================================ 1a BossBase KillSummons
bbp = bb.load(BPS + 'Base/BP_BossBase')
ed = bb.graph(bbp, 'KillSummons')
nodes = ed.list_all_nodes()
fe = [n for n in nodes if t(n) == 'ForEachLoop'][0]
iv = [n for n in nodes if t(n) == 'IsValid' and n.get_class().get_name() == 'K2Node_MacroInstance'][0]
de = [n for n in nodes if t(n) == 'DestroyActor']
need(len(de) == 1, 'KillSummons destroy')
need(not bb.pin(de[0], 'self').list_connected_pins(), 'destroy already targeted')
ed.remove_nodes(de)
p = iv.get_node_pos()
g = GB(ed, p.x + 300, p.y)
cast = g.node(g.find_action('Casting', 'CasttoARBaseCharacter'), True)
link(iv, 'Is Valid', cast, 'execute')
link(fe, 'Array Element', cast, 'Object')
dmg = lethal(g, cast, 'then', fe, 'Array Element')
hc = g.pure(GETHC)
link(cast, [x for x in bb.output_pins(cast) if x.startswith('As')][0], hc, 'self')
dd = g.pure(ISDEAD)
link(hc, 'ReturnValue', dd, 'self')
br = g.branch()
link(dmg, 'then', br, 'execute')
link(dd, 'ReturnValue', br, 'Condition')
d1 = g.call('/Script/Engine.Actor.K2_DestroyActor')
link(fe, 'Array Element', d1, 'self')
link(br, 'else', d1, 'execute')
d2 = g.call('/Script/Engine.Actor.K2_DestroyActor')
link(fe, 'Array Element', d2, 'self')
link(cast, 'CastFailed', d2, 'execute')
bb.check_pending()
save(bbp)
done.append('KillSummons: lethal damage per summon (was destroying the boss itself)')

# ================================================================ 1b + 2 core
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
ed = bb.graph(core, 'OnBossDeathCleanup')
nodes = ed.list_all_nodes()
fz = [n for n in nodes if t(n) == 'ForEachLoop']
need(len(fz) == 1 and not bb.pin(fz[0], 'Exec').list_connected_pins(), 'ZAll loop unlinked')
ivb = [n for n in nodes if t(n) == 'IsValid' and n.get_class().get_name() == 'K2Node_MacroInstance'
       and any('CoreBarrier' in t(q.get_owning_node()) for q in bb.pin(n, 'InputObject').list_connected_pins())][0]
dsb = [q.get_owning_node() for q in bb.pin(ivb, 'Is Valid', True).list_connected_pins()][0]
for o, op in ((ivb, 'Is Not Valid'), (dsb, 'then')):
    bb.pin(o, op, True).break_pin_links()
    link(o, op, fz[0], 'Exec')
ev = G.get_graph_editor(B.find_event_graph(core))
need('WavePrePause' not in [str(v) for v in B.list_member_variable_names(core)], 'already built')
bb.add_var(core, ev, 'WavePrePause', bb.T('real'), 3.0, 'Core', editable=True)
ev.add_custom_event_node('Evt_WaveSpawnGo')
B.compile_blueprint(core)
ev = G.get_graph_editor(B.find_event_graph(core))
nw = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_NextWave'][0]
x = [q.get_owning_node() for q in bb.pin(nw, 'then', True).list_connected_pins()][0]          # Set WaveIndex
brw = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()][0]
need(t(brw) == 'Branch', 'Evt_NextWave branch')
spawn_in = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(brw, 'else', True).list_connected_pins()]
need(spawn_in, 'wave spawn start')
bb.pin(brw, 'else', True).break_pin_links()
go = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_WaveSpawnGo'][0]
for o, op in spawn_in:
    link(go, 'then', o, op)
p = brw.get_node_pos()
g = GB(ev, p.x + 200, p.y + 500)
g._place(go, True)
g = GB(ev, p.x + 200, p.y + 900)
now = g.pure('/Script/Engine.GameplayStatics.GetTimeSeconds')
add = g.pure(KML + 'Add_DoubleDouble')
link(now, 'ReturnValue', add, 'A')
g.getv('WavePrePause', add, 'B')
sl = g.set('LockUntil')
link(add, 'ReturnValue', sl, 'LockUntil')
link(brw, 'else', sl, 'execute')
fa = g.macro('ForEachLoop')
g.getv('Attacks', fa, 'Array')
chain(sl, fa, 'then', 'Exec')
brk = g.node(g.find_action('BreakSEnemyAttack'), False)
link(fa, 'Array Element', brk, [str(x.get_pin_name()) for x in brk.list_all_pins() if brk.find_input_pin(str(x.get_pin_name())).is_valid()][0])
pr = g.call(bb.cls_path(bbp) + '.PushAttackReady')
link(fa, 'LoopBody', pr, 'execute')
link(brk, str(ppin(brk, 'AttackId', True).get_pin_name()), pr, 'Id')
link(brk, str(ppin(brk, 'Cooldown', True).get_pin_name()), pr, 'Cooldown')
g.getv('LockUntil', pr, 'ReadyAt')
tm = g.call(KSL + 'K2_SetTimerDelegate')
link(go, 'OutputDelegate', tm, 'Delegate')
g.getv('WavePrePause', tm, 'Time')
link(fa, 'Completed', tm, 'execute')
bb.check_pending()
save(core)
done.append('core: summons cleanup chain + ZAll loop linked, WavePrePause 3 s before each wave')

# ================================================================ 3 wolf
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
c = u.get_default_object(B.generated_class(wolf))
v = c.get_editor_property('DashSpeed')
c.set_editor_property('DashSpeed', 5800.0)
save(wolf)
done.append(f'wolf DashSpeed {v}->5800')

# ================================================================ 4 5 6 Arthur
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
c = u.get_default_object(B.generated_class(ar))
for k, nv in (('CrescentSpeed', 1295.0), ('FeatherSpeed', round(c.get_editor_property('FeatherSpeed') * 1.05)),
              ('VolleySpeed', round(c.get_editor_property('VolleySpeed') * 1.05)),
              ('WhirlLungeSpeed', round(c.get_editor_property('WhirlLungeSpeed') * 1.05)),
              ('RainAutoMin', 2.0), ('RainAutoMax', 2.0), ('RainGridCols', 26), ('RainGridRows', 13)):
    v = c.get_editor_property(k)
    c.set_editor_property(k, type(v)(nv))
    done.append(f'Arthur {k} {v}->{nv}')
sc = c.get_editor_property('stats_component')
base = dict(sc.get_editor_property('BaseStats'))
v = base.get(u.ARStatType.MOVE_SPEED)
base[u.ARStatType.MOVE_SPEED] = 525.0
sc.set_editor_property('BaseStats', base)
done.append(f'Arthur MOVE_SPEED {v}->525')
# shadow hand pull only when the player is inside the line and in range
ed = bb.graph(ar, 'CastShadowHand')
nodes = ed.list_all_nodes()
brs = [n for n in nodes if t(n) == 'Branch' and any(t(q.get_owning_node()) == 'IsValid' for q in bb.pin(n, 'Condition').list_connected_pins())]
need(len(brs) == 1, 'pull branch')
le = [n for n in nodes if t(n) == 'float<=float']
seg = [n for n in le if any('GetPointDistanceToSegment' in t(q.get_owning_node()) for q in bb.pin(n, 'A').list_connected_pins())]
rng = [n for n in le if any('Distance2D' in t(q.get_owning_node()) for q in bb.pin(n, 'A').list_connected_pins())]
need(len(seg) == 1 and len(rng) == 1, 'pull tests')
p = brs[0].get_node_pos()
g = GB(ed, p.x - 300, p.y + 250)
an = g.pure(KML + 'BooleanAND')
link(seg[0], 'ReturnValue', an, 'A')
link(rng[0], 'ReturnValue', an, 'B')
bb.pin(brs[0], 'Condition').break_pin_links()
link(an, 'ReturnValue', brs[0], 'Condition')
# rain: no jitter inside a cell
ed = bb.graph(ar, 'CastSwordRain')
rj = [n for n in ed.list_all_nodes() if 'RandomFloatInRange' in t(n) and str(bb.pin(n, 'Min').get_pin_value()) == '0.35']
need(len(rj) == 2, f'rain cell jitter {len(rj)}')
for n in rj:
    lit(n, 'Min', 0.5)
    lit(n, 'Max', 0.5)
bb.check_pending()
save(ar)
done.append('Arthur pull = in line AND in range, rain cell centre')

# ================================================================ 7 ork lord hold circles
T = u.AssetToolsHelpers.get_asset_tools()
CH = '/Game/Game/Art/Characters/Enemies/Ch2/OrcLord/FX/Chant'
hold = {}
for el in ('Fire', 'Earth'):
    src = u.load_asset(f'{CH}/FB_OrcLord_Chant{el}FloorWorld')
    need(src, el + ' floor world')
    keys = list(src.get_editor_property('key_frames'))
    need(len(keys) >= 19, f'{el} keys {len(keys)}')
    name = f'FB_OrcLord_Chant{el}FloorWorldHold'
    path = f'{CH}/{name}'
    fb = u.load_asset(path) if A.does_asset_exist(path) else T.create_asset(name, CH, u.PaperFlipbook, u.PaperFlipbookFactory())
    fb.set_editor_property('frames_per_second', src.get_editor_property('frames_per_second'))
    for kk in ('default_material',):
        try:
            fb.set_editor_property(kk, src.get_editor_property(kk))
        except Exception:
            pass
    nk = []
    for i in list(range(12, 19)) + list(range(17, 12, -1)):
        k = u.PaperFlipbookKeyFrame()
        k.set_editor_property('sprite', keys[i].get_editor_property('sprite'))
        k.set_editor_property('frame_run', max(1, keys[i].get_editor_property('frame_run')))
        nk.append(k)
    fb.set_editor_property('key_frames', nk)
    need(A.save_loaded_asset(fb, False), 'save ' + name)
    hold[el] = fb
    done.append(f'{name} {len(nk)} frames {fb.get_total_duration():.2f}s')
lord = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
owner = None
for rel in ('Ch2/BP_Boss_OrkLord', 'Base/BP_BossBase', 'Base/BP_EnemyBase'):
    b_ = bb.load(BPS + rel)
    if any(gr.get_name() == 'SpawnGroundFX' for gr in B.list_graphs(b_)):
        owner = b_
        break
need(owner, 'SpawnGroundFX owner')
SGF = bb.cls_path(owner) + '.SpawnGroundFX'


def ground_hold(g, prev, prev_pin, fb, life_node):
    s = g.call(SGF)
    link(prev, prev_pin, s, 'execute')
    lit(s, 'LoopFB', fb)
    link(life_node, 'ReturnValue', s, 'Life')
    lit(s, 'Scale', 1.0)
    lit(s, 'StretchY', 1.0)
    loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', loc, 'self')
    link(loc, 'ReturnValue', s, 'Location')
    return s


ed = bb.graph(lord, 'CastFire')
en = bb.entry_of(ed)
nx = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(en, 'then', True).list_connected_pins()]
bb.pin(en, 'then', True).break_pin_links()
g = GB(ed, en.get_node_pos().x + 100, en.get_node_pos().y + 500)
mul = g.pure(KML + 'Multiply_DoubleDouble')
cv = g.pure(KML + 'Conv_IntToDouble')
g.getv('FireVolleys', cv, 'InInt')
link(cv, 'ReturnValue', mul, 'A')
g.getv('FireVolleyInterval', mul, 'B')
lf = g.pure(KML + 'Add_DoubleDouble')
link(mul, 'ReturnValue', lf, 'A')
bb.lit_later(lf, 'B', 0.2)
s = ground_hold(g, en, 'then', hold['Fire'], lf)
for o, op in nx:
    link(s, 'then', o, op)
bb.check_pending()
ed = bb.graph(lord, 'CastEarth')
en = bb.entry_of(ed)
nx = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(en, 'then', True).list_connected_pins()]
bb.pin(en, 'then', True).break_pin_links()
g = GB(ed, en.get_node_pos().x + 100, en.get_node_pos().y + 500)
eq = g.pure(KML + 'EqualEqual_IntInt', B=0)
g.getv('EarthIndex', eq, 'A')
b0 = g.branch()
link(en, 'then', b0, 'execute')
link(eq, 'ReturnValue', b0, 'Condition')
cnt = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('EarthRepeats', cnt, 'A')
cv = g.pure(KML + 'Conv_IntToDouble')
link(cnt, 'ReturnValue', cv, 'InInt')
gw = g.pure(KML + 'Add_DoubleDouble')
g.getv('EarthRepeatGap', gw, 'A')
g.getv('EarthRepeatWarn', gw, 'B')
mul = g.pure(KML + 'Multiply_DoubleDouble')
link(cv, 'ReturnValue', mul, 'A')
link(gw, 'ReturnValue', mul, 'B')
lf = g.pure(KML + 'Add_DoubleDouble')
link(mul, 'ReturnValue', lf, 'A')
bb.lit_later(lf, 'B', 0.3)
s = ground_hold(g, b0, 'then', hold['Earth'], lf)
for o, op in nx:
    link(s, 'then', o, op)
    link(b0, 'else', o, op)
bb.check_pending()
save(lord)
done.append('Ork lord fire/earth hold circle')
u.log_warning('[Batch1201] ' + ' | '.join(done) + f' backup {bk}')
