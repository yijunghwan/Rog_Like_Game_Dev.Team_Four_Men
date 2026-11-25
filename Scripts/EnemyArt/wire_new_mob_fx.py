"""Unreal Editor Python (editor closed): connect the 2026-11-25 combat readability art to the monsters (user '다 해줘').
Art: import_enemy_fx_folder.py -> <Enemy>/FX. Needs setup_enemy_fx_slots_marks.py (attack FX slots 3 / 4, StatusMark).

Pivots: windup glints / bow flashes / melee bands are drawn around their own centre, BP_EnemyFX puts the clip pivot on the body
pivot (feet) -> the sprite pivots are moved here (from the manifest pivot, so re-running does not add up): PIVOT_SHIFT.
Slots (defaults; timing = attack windup from Saved/EnemyAnimRun/balance_apply.json, re-run after windup changes):
  goblin      slot3 DaggerWindup (glint, end of windup)
  orc         slot3 AxeSlash R/L at release, slot4 AxeWindup glint
  stone golem slot3 KnightThrust R/L at release (spear thrust)
  giant golem slot3 GiantSlash R/L, slot4 GreatSwordWindup (both only for 'Slash')
  wolf boss   slot3 BossBite R/L (only 'Bite', first bite of the combo)
  slimes      slot3 LaunchDust at release (not attached), slot4 StopDust at release + dash time (DashDistance / DashSpeed)
Direct calls:
  archers OnAttackRelease start: PlayAttackFX(ShotFlash R/L, not attached) (the orc archer windup does not call its parent)
  arrows / bolt EndPlay: player within 140 cm -> ShotImpact, else goblin arrow -> ArrowEmbed (wall), facing the flight
  giant golem: StartGuard -> GuardStatus mark, EndGuard -> hide, Evt_GuardBlocked -> ShieldBlockFlash on the shield,
     DoParry -> ShieldShock R/L at the body; Slash super armour (after ApplyActionSuperArmor) -> ArmourStatus for the attack
  stone golem: after ApplyActionSuperArmor -> ArmourStatus for windup + recovery
  wolf boss CastRoar: HowlPulse on the floor + HasteStatus mark for RoarBuffDuration
  dungeon core: wave starts (Set bWaveActive true) -> WardStatus mark, wave cleared (Set bWaveActive false) -> hide;
     SpawnWaveKind boosted spawn (after each ApplyStatModifier) -> spawned enemy WaveStatus mark
StatusMarkHeadZ (BP_EnemyBase, per enemy CDO) = head height in sprite space (body image height + margin).
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[MobFX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
AS = P / 'ArtSource/Characters/Enemies'
ART = '/Game/Game/Art/Characters/Enemies/'
D = json.loads((P / 'Saved/EnemyAnimRun/balance_apply.json').read_text(encoding='utf-8'))
REL = ['Base/BP_EnemyBase', 'Ch1/BP_Goblin', 'Ch2/BP_Ork', 'Ch3/BP_StoneGolem', 'Ch3/BP_GiantStoneGolem', 'Ch1/BP_Boss_Wolf',
       'Ch1/BP_Blue_Slime', 'Ch2/BP_Green_Slime', 'Ch3/BP_purple_Slime', 'Ch1/BP_Goblin_Archer', 'Ch2/BP_Ork_Archer',
       'Ch3/BP_Golem_Archer', 'Ch1/BP_GoblinArrow', 'Ch2/BP_OrcArrow', 'Ch3/BP_GolemBolt', 'Ch3/BP_Boss_DungeonCore',
       'Ch1/BP_Wolf', 'Ch2/BP_Ork_Shaman']
bk = P / ('Saved/MobFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
BASE_BP = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(BASE_BP)
FXC = B.generated_class(bb.load(BPS + 'Base/BP_EnemyLoopFX'))
ACT = '/Script/Engine.Actor.'
done = []


def fb(path):
    a = u.load_asset(ART + path)
    need(a, 'flipbook ' + path)
    return a


def title(n):
    return bb.title(n).splitlines()[0].strip()


def find(ed, name):
    return [n for n in ed.list_all_nodes() if title(n).replace(' ', '') == name.replace(' ', '')]


def insert_after(ed, node, pin, build, dy=-420):
    old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(node, pin, True).list_connected_pins()]
    bb.pin(node, pin, True).break_pin_links()
    p = node.get_node_pos()
    g = GB(ed, p.x + 120, p.y + dy)
    first, last = build(g)
    link(node, pin, first, 'execute')
    for n, pn in old:
        link(last, 'then', n, pn)


def finish(bp, rel):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)


def windup(rel, aid):
    return float(D['attacks'][rel][aid]['WindupSeconds'])


# ---------------------------------------------------------------- 1. sprite pivots
PIVOT_SHIFT = {   # flipbook (under ART) : (art folder under ArtSource, forward px, up px)
    'Ch1/GoblinWarrior/FX/FB_GoblinWarrior_DaggerWindup': ('Ch1/GoblinWarrior/Effects/Melee/Windup', 0, 18),
    'Ch2/OrcWarrior/FX/FB_OrcWarrior_AxeWindup': ('Ch2/OrcWarrior/Effects/Melee/Windup', 0, 44),
    'Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_GreatSwordWindup': ('Ch3/GiantGolemKnight/Effects/Melee/Windup', 0, 64),
    'Ch1/GoblinArcher/FX/FB_GoblinArcher_ShotFlash': ('Ch1/GoblinArcher/Effects/Shot/Release', 10, 14),
    'Ch2/OrcArcher/FX/FB_OrcArcher_ShotFlash': ('Ch2/OrcArcher/Effects/Shot/Release', 14, 28),
    'Ch3/GolemArcher/FX/FB_GolemArcher_ShotFlash': ('Ch3/GolemArcher/Effects/Shot/Release', 20, 28),
    'Ch2/OrcWarrior/FX/FB_OrcWarrior_AxeSlash': ('Ch2/OrcWarrior/Effects/Melee/Slash', 0, 25),
    'Ch3/GolemKnight/FX/FB_GolemKnight_KnightThrust': ('Ch3/GolemKnight/Effects/Melee/Thrust', 0, 27),
    'Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_GiantSlash': ('Ch3/GiantGolemKnight/Effects/Melee/Slash', 0, 36),
    'Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_ShieldShock': ('Ch3/GiantGolemKnight/Effects/Guard/ParryShock', 0, 30),
    'Ch1/WolfLeader/FX/FB_WolfLeader_BossBite': ('Ch1/WolfLeader/Effects/Melee/Bite', 0, 40),
}
for path, (src, fwd, up) in PIVOT_SHIFT.items():
    m = json.loads((AS / src / 'Current_Manifest.json').read_text(encoding='utf-8'))
    for d in ('R', 'L', ''):
        f = u.load_asset(ART + path + ('_' + d if d else ''))
        if not f:
            continue
        base = (m.get('pivot_by_direction') or {}).get(d) if d else None
        base = base or m.get('pivot')
        dx = -fwd if d != 'L' else fwd
        for k in f.get_editor_property('key_frames'):
            s = k.get_editor_property('sprite')
            s.set_editor_property('custom_pivot_point', u.Vector2D(base[0] + dx, base[1] + up))
            need(A.save_loaded_asset(s, False), 'sprite ' + s.get_name())
done.append(f'pivots {len(PIVOT_SHIFT)}')

# ---------------------------------------------------------------- 2. StatusMarkHeadZ
ev = G.get_graph_editor(B.find_event_graph(BASE_BP))
if 'StatusMarkHeadZ' not in [str(v) for v in B.list_member_variable_names(BASE_BP)]:
    bb.add_var(BASE_BP, ev, 'StatusMarkHeadZ', bb.T('real'), 120.0, 'FX', editable=True)
# ShowStatusMark: HeadZ <= 0 -> this enemy's StatusMarkHeadZ
ed = bb.graph(BASE_BP, 'ShowStatusMark')
mv = [n for n in ed.list_all_nodes() if title(n).replace(' ', '') == 'MakeVector']
need(len(mv) == 1, 'ShowStatusMark MakeVector')
if not [n for n in ed.list_all_nodes() if 'SelectFloat' in title(n).replace(' ', '') or title(n) == 'Select Float']:
    zp = bb.pin(mv[0], 'Z')
    zp.break_pin_links()
    g = GB(ed, mv[0].get_node_pos().x - 300, mv[0].get_node_pos().y + 200)
    en = bb.entry_of(ed)
    sel = g.pure(KML + 'SelectFloat')
    link(en, 'HeadZ', sel, 'A')
    g.getv('StatusMarkHeadZ', sel, 'B')
    pos = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
    link(en, 'HeadZ', pos, 'A')
    link(pos, 'ReturnValue', sel, 'bPickA')
    link(sel, 'ReturnValue', mv[0], 'Z')
finish(BASE_BP, 'enemy base')
HEADZ = {'Ch1/BP_Goblin': 90, 'Ch1/BP_Goblin_Archer': 90, 'Ch1/BP_Blue_Slime': 80, 'Ch1/BP_Wolf': 125, 'Ch2/BP_Ork': 175,
         'Ch2/BP_Ork_Archer': 175, 'Ch2/BP_Ork_Shaman': 190, 'Ch2/BP_Green_Slime': 80, 'Ch3/BP_StoneGolem': 185,
         'Ch3/BP_Golem_Archer': 180, 'Ch3/BP_purple_Slime': 80, 'Ch3/BP_GiantStoneGolem': 240, 'Ch1/BP_Boss_Wolf': 300,
         'Ch3/BP_Boss_DungeonCore': 700}


def mark_call(g, owner, flip, seconds=0.0):
    """owner.ShowStatusMark(flip, HeadZ 0 = owner's StatusMarkHeadZ, seconds). owner None = self; seconds literal / (node, pin) / 'Var'."""
    c = g.call(BASE + '.ShowStatusMark', FB=flip, HeadZ=0.0)
    if owner:
        link(owner[0], owner[1], c, 'self')
    if isinstance(seconds, tuple):
        link(seconds[0], seconds[1], c, 'Seconds')
    elif isinstance(seconds, str):
        g.getv(seconds, c, 'Seconds')
    else:
        lit(c, 'Seconds', seconds)
    return c


def play_fx(g, right, left, depth, attach):
    return g.call(BASE + '.PlayAttackFX', Right=right, Left=left, Depth=depth, bAttach=attach)


# ---------------------------------------------------------------- 3. slot defaults
def slots(rel, values):
    bp = bb.load(BPS + rel)
    B.compile_blueprint(bp)
    cdo = u.get_default_object(B.generated_class(bp))
    for k, v in values.items():
        cdo.set_editor_property(k, v)
    if rel in HEADZ:
        cdo.set_editor_property('StatusMarkHeadZ', float(HEADZ[rel]))
    return bp


def lr(path):
    return fb(path + '_R'), fb(path + '_L')


SAVE = {}
w = windup('Ch1/BP_Goblin', 'Slash')
f = fb('Ch1/GoblinWarrior/FX/FB_GoblinWarrior_DaggerWindup')
SAVE['Ch1/BP_Goblin'] = slots('Ch1/BP_Goblin', {'AttackFX3R': f, 'AttackFX3L': f, 'AttackFX3Delay': max(0.0, w - 0.23),
                                                'AttackFX3Depth': 0.4, 'AttackFX3Attach': True})
w = windup('Ch2/BP_Ork', 'Combo')
r, l = lr('Ch2/OrcWarrior/FX/FB_OrcWarrior_AxeSlash')
f = fb('Ch2/OrcWarrior/FX/FB_OrcWarrior_AxeWindup')
SAVE['Ch2/BP_Ork'] = slots('Ch2/BP_Ork', {'AttackFX3R': r, 'AttackFX3L': l, 'AttackFX3Delay': max(0.0, w - 0.07), 'AttackFX3Depth': 0.4,
                                          'AttackFX3Attach': True, 'AttackFX4R': f, 'AttackFX4L': f,
                                          'AttackFX4Delay': max(0.0, w - 0.23), 'AttackFX4Depth': 0.5, 'AttackFX4Attach': True})
w = windup('Ch3/BP_StoneGolem', 'Slash')
r, l = lr('Ch3/GolemKnight/FX/FB_GolemKnight_KnightThrust')
SAVE['Ch3/BP_StoneGolem'] = slots('Ch3/BP_StoneGolem', {'AttackFX3R': r, 'AttackFX3L': l, 'AttackFX3Delay': max(0.0, w - 0.06),
                                                        'AttackFX3Depth': 0.4, 'AttackFX3Attach': True})
w = windup('Ch3/BP_GiantStoneGolem', 'Slash')
r, l = lr('Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_GiantSlash')
f = fb('Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_GreatSwordWindup')
SAVE['Ch3/BP_GiantStoneGolem'] = slots('Ch3/BP_GiantStoneGolem', {
    'AttackFX3R': r, 'AttackFX3L': l, 'AttackFX3Delay': max(0.0, w - 0.08), 'AttackFX3Depth': 0.4, 'AttackFX3Attach': True,
    'AttackFX3OnlyId': 'Slash', 'AttackFX4R': f, 'AttackFX4L': f, 'AttackFX4Delay': max(0.0, w - 0.23), 'AttackFX4Depth': 0.5,
    'AttackFX4Attach': True, 'AttackFX4OnlyId': 'Slash'})
w = windup('Ch1/BP_Boss_Wolf', 'Bite')
r, l = lr('Ch1/WolfLeader/FX/FB_WolfLeader_BossBite')
SAVE['Ch1/BP_Boss_Wolf'] = slots('Ch1/BP_Boss_Wolf', {'AttackFX3R': r, 'AttackFX3L': l, 'AttackFX3Delay': max(0.0, w - 0.07),
                                                      'AttackFX3Depth': 0.4, 'AttackFX3Attach': True, 'AttackFX3OnlyId': 'Bite'})
for rel, art in (('Ch1/BP_Blue_Slime', 'Ch1/BlueSlime/FX/FB_BlueSlime_'), ('Ch2/BP_Green_Slime', 'Ch2/GreenSlime/FX/FB_GreenSlime_'),
                 ('Ch3/BP_purple_Slime', 'Ch3/PurpleSlime/FX/FB_PurpleSlime_')):
    w = windup(rel, 'Dash')
    v = D['vars'][rel]
    dash = min(v['DashDistance'] / max(v['DashSpeed'], 1.0), v['DashMaxSeconds'])
    r, l = lr(art + 'LaunchDust')
    r2, l2 = lr(art + 'StopDust')
    SAVE[rel] = slots(rel, {'AttackFX3R': r, 'AttackFX3L': l, 'AttackFX3Delay': w, 'AttackFX3Depth': -0.5, 'AttackFX3Attach': False,
                            'AttackFX4R': r2, 'AttackFX4L': l2, 'AttackFX4Delay': w + dash, 'AttackFX4Depth': -0.5,
                            'AttackFX4Attach': False})
for rel in ('Ch1/BP_Goblin_Archer', 'Ch2/BP_Ork_Archer', 'Ch3/BP_Golem_Archer', 'Ch1/BP_Wolf', 'Ch2/BP_Ork_Shaman', 'Ch3/BP_Boss_DungeonCore'):
    SAVE[rel] = slots(rel, {})
done.append('slots ' + str(len(SAVE)))

# check the windup chain reaches BP_EnemyBase for the slot users
for rel in ('Ch1/BP_Goblin', 'Ch2/BP_Ork', 'Ch3/BP_StoneGolem', 'Ch3/BP_GiantStoneGolem', 'Ch1/BP_Boss_Wolf', 'Ch1/BP_Blue_Slime',
            'Ch2/BP_Green_Slime', 'Ch3/BP_purple_Slime'):
    bp = SAVE[rel]
    ed = G.get_graph_editor_by_name(bp, 'OnAttackWindupStart')
    if ed and not [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction']:
        done.append('WARN no parent windup ' + rel)

# ---------------------------------------------------------------- 4. archers: shot flash at release
for rel, art in (('Ch1/BP_Goblin_Archer', 'Ch1/GoblinArcher/FX/FB_GoblinArcher_ShotFlash'), ('Ch2/BP_Ork_Archer', 'Ch2/OrcArcher/FX/FB_OrcArcher_ShotFlash'),
                 ('Ch3/BP_Golem_Archer', 'Ch3/GolemArcher/FX/FB_GolemArcher_ShotFlash')):
    bp = SAVE[rel]
    ed = bb.graph(bp, 'OnAttackRelease')
    e = bb.entry_of(ed)
    r, l = lr(art)
    insert_after(ed, e, 'then', lambda g, r=r, l=l: (lambda n: (n, n))(play_fx(g, r, l, 0.4, False)))
    done.append('flash ' + rel)

# ---------------------------------------------------------------- 5. arrows: impact / wall embed at EndPlay
for rel, imp, emb in (('Ch1/BP_GoblinArrow', 'Ch1/GoblinArcher/FX/FB_GoblinArcher_ShotImpact_R', 'Ch1/GoblinArcher/FX/FB_GoblinArcher_ArrowEmbed_R'),
                      ('Ch2/BP_OrcArrow', 'Ch2/OrcArcher/FX/FB_OrcArcher_ShotImpact_R', None),
                      ('Ch3/BP_GolemBolt', 'Ch3/GolemArcher/FX/FB_GolemArcher_ShotImpact_R', None)):
    bp = bb.load(BPS + rel)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    need(not [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'EndPlay' in title(n).replace(' ', '')], rel + ' EndPlay exists')
    B.add_event_override(bp, 'ReceiveEndPlay', u.IntPoint(0, 3000))
    B.compile_blueprint(bp)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    ep = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'EndPlay' in title(n).replace(' ', '')][0]
    g = GB(ev, 0, 3000)
    g._place(ep, True)
    me = g.pure(ACT + 'K2_GetActorLocation')
    link(g.self_(), 'self', me, 'self')
    pc = g.pure('/Script/Engine.GameplayStatics.GetPlayerCharacter', PlayerIndex=0)
    iv = g.macro('IsValid')
    chain(ep, iv, 'then', 'exec')
    link(pc, 'ReturnValue', iv, 'InputObject')
    pl = g.pure(ACT + 'K2_GetActorLocation')
    link(pc, 'ReturnValue', pl, 'self')
    dist = g.pure(KML + 'Vector_Distance2D')
    link(me, 'ReturnValue', dist, 'v1')
    link(pl, 'ReturnValue', dist, 'v2')
    near = g.pure(KML + 'Less_DoubleDouble', B=140.0)
    link(dist, 'ReturnValue', near, 'A')
    br = g.branch()
    link(near, 'ReturnValue', br, 'Condition')
    link(iv, 'Is Valid', br, 'execute')

    def spawn(prev, pin_, flip):
        sp = g.spawn(FXC)
        link(prev, pin_, sp, 'execute')
        mt = g.pure(KML + 'MakeTransform')
        link(me, 'ReturnValue', mt, 'Location')
        link(mt, 'ReturnValue', sp, 'SpawnTransform')
        lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
        lit(sp, 'StartFB', flip)
        dv = g.pure(ACT + 'GetVelocity')
        link(g.self_(), 'self', dv, 'self')
        try:
            link(dv, 'ReturnValue', sp, 'Direction')
        except RuntimeError:
            pass
        return sp
    spawn(br, 'then', fb(imp))
    if emb:
        spawn(br, 'else', fb(emb))
    finish(bp, rel)
    done.append('impact ' + rel)

# ---------------------------------------------------------------- 6. giant golem guard / parry / armour
gg = SAVE['Ch3/BP_GiantStoneGolem']
GIANT = 'Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_'
ed = bb.graph(gg, 'StartGuard')
binds = [n for n in ed.list_all_nodes() if 'Bind' in title(n) and 'Blocked' in title(n).replace(' ', '')]
need(len(binds) == 1, 'StartGuard bind')
insert_after(ed, binds[0], 'then', lambda g: (lambda n: (n, n))(mark_call(g, None, fb(GIANT + 'GuardStatus'))))
ed = bb.graph(gg, 'EndGuard')
sg = [n for n in ed.list_all_nodes() if title(n).replace(' ', '') == 'SetbGuarding']
need(len(sg) == 1, 'EndGuard set')
insert_after(ed, sg[0], 'then', lambda g: (lambda n: (n, n))(g.call(BASE + '.HideStatusMark')))
ev = G.get_graph_editor(B.find_event_graph(gg))
gb_ = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and title(n) == 'Evt_GuardBlocked']
need(len(gb_) == 1, 'Evt_GuardBlocked')
insert_after(ev, gb_[0], 'then', lambda g: (lambda n: (n, n))(
    g.call(BASE + '.SpawnBodyFX', StartFB=fb(GIANT + 'ShieldBlockFlash'), Scale=1.3, OffsetX=40.0, OffsetY=120.0, Depth=0.6, Life=0.0)))
ed = bb.graph(gg, 'DoParry')
hb = [n for n in ed.list_all_nodes() if 'SpawnMeleeHitbox' in title(n).replace(' ', '')]
need(len(hb) == 1, 'DoParry hitbox')
r, l = lr(GIANT + 'ShieldShock')
insert_after(ed, hb[0], 'then', lambda g: (lambda n: (n, n))(play_fx(g, r, l, 0.4, False)))


def armour_after(bp, rel, flip):
    ed = bb.graph(bp, 'OnAttackWindupStart')
    sa = [n for n in ed.list_all_nodes() if 'ApplyActionSuperArmor' in title(n).replace(' ', '')]
    need(len(sa) == 1, rel + ' super armour')
    e = bb.entry_of(ed)
    apin = [x for x in bb.output_pins(e) if x != 'then'][0]

    def build(g):
        brk = g.node(g.find_action('break', 'enemyattack'), False)
        link(e, apin, brk, bb.input_pins(brk)[0])
        outs = bb.output_pins(brk)
        wsec = [x for x in outs if x.startswith('WindupSeconds')][0]
        rsec = [x for x in outs if x.startswith('RecoverySeconds')][0]
        add = g.pure(KML + 'Add_DoubleDouble')
        link(brk, wsec, add, 'A')
        link(brk, rsec, add, 'B')
        c = mark_call(g, None, flip, seconds=(add, 'ReturnValue'))
        return c, c
    insert_after(ed, sa[0], 'then', build)


armour_after(gg, 'giant', fb(GIANT + 'ArmourStatus'))
finish(gg, 'giant golem')
sgol = SAVE['Ch3/BP_StoneGolem']
armour_after(sgol, 'stone golem', fb('Ch3/GolemKnight/FX/FB_GolemKnight_ArmourStatus'))
finish(sgol, 'stone golem')
done.append('giant guard / parry / armour, golem armour')

# ---------------------------------------------------------------- 7. wolf boss roar
wolf = SAVE['Ch1/BP_Boss_Wolf']
ed = bb.graph(wolf, 'CastRoar')
e = bb.entry_of(ed)


def roar(g):
    al = g.pure(ACT + 'K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    gf = g.call(BASE + '.SpawnGroundFX', StartFB=fb('Ch1/WolfLeader/FX/FB_WolfLeader_HowlPulse'), Scale=2.0, StretchY=2.0, Life=0.0)
    link(al, 'ReturnValue', gf, 'Location')
    c = mark_call(g, None, fb('Ch1/WolfLeader/FX/FB_WolfLeader_HasteStatus'), seconds='RoarBuffDuration')
    chain(gf, c)
    return gf, c


insert_after(ed, e, 'then', roar)
finish(wolf, 'wolf boss')
done.append('wolf roar')

# ---------------------------------------------------------------- 8. dungeon core
core = SAVE['Ch3/BP_Boss_DungeonCore']
ev = G.get_graph_editor(B.find_event_graph(core))
wave_sets = [n for n in ev.list_all_nodes() if title(n).replace(' ', '') == 'SetbWaveActive']
n_on = n_off = 0
for s in wave_sets:
    v = str(s.find_input_pin('bWaveActive').get_pin_value()).lower()
    if s.find_input_pin('bWaveActive').list_connected_pins():
        continue
    if v == 'true':
        insert_after(ev, s, 'then', lambda g: (lambda n: (n, n))(mark_call(g, None, fb('Ch3/DungeonCore/FX/FB_DungeonCore_WardStatus'))))
        n_on += 1
    else:
        insert_after(ev, s, 'then', lambda g: (lambda n: (n, n))(g.call(BASE + '.HideStatusMark')))
        n_off += 1
ed = bb.graph(core, 'SpawnWaveKind')
spn = [n for n in ed.list_all_nodes() if 'SpawnActor' in title(n).replace(' ', '')]
need(len(spn) == 1, 'wave spawn')
mods = [n for n in ed.list_all_nodes() if 'ApplyStatModifier' in title(n).replace(' ', '')]
for m in mods:
    insert_after(ed, m, 'then', lambda g: (lambda n: (n, n))(
        mark_call(g, (spn[0], 'ReturnValue'), fb('Ch3/DungeonCore/FX/FB_DungeonCore_WaveStatus'))))
finish(core, 'core')
done.append(f'core ward on {n_on} off {n_off}, boosted marks {len(mods)}')

# ---------------------------------------------------------------- save slot-only BPs
for rel, bp in SAVE.items():
    if rel not in ('Ch3/BP_GiantStoneGolem', 'Ch3/BP_StoneGolem', 'Ch1/BP_Boss_Wolf', 'Ch3/BP_Boss_DungeonCore'):
        finish(bp, rel)
u.log_warning('[MobFX] ' + ' | '.join(done) + f' backup {bk}')
