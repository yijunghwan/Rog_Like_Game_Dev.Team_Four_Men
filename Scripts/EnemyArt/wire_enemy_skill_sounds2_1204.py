"""Unreal Editor Python (editor closed), 2026-12-04 user '애초에 소리 다 넣으라 했는데 안넣은거는 또 뭐야': second pass of
wire_enemy_skill_sounds_1204.py - every remaining timed event of ArtSource/Audio/Enemies/Combat/Enemy_Sound_Events.tsv.
 BP_EnemyBase: SndEvKeys (Name[]) / SndEvSounds (SoundBase[]), LastEvKey / LastEvT, SndGroggyP2.
   PlayEventSound(Key, Cooldown): index of Key -> skip when the same key played less than Cooldown s ago -> PlaySoundAtLocation(self).
   Shared hooks: ComboLand start -> 'ComboFinal' when ComboHitsLeft <= 0 else 'ComboHit'; LandLeap start -> 'Landing' + 'Landing2';
   SpawnGroundZone start -> 'Pool' (1 s cooldown = first pool of a dash); SpawnTornado start -> 'Tornado'; On Character Death (EnemyBase
   and BossBase) -> 'Death'.
 BP-specific starts: wolf leader Evt_LeapRing 'Ring', FireShockwave 'Shockwave' (0.3 s), Evt_GroundSlam 'Slam', CastRoar 'Summon';
   ork lord SpawnTotemSlot 'TotemRise' (0.3 s), Evt_LightningStrike 'Strike', CastCurse 'CursePool', CastWind 'Tornado';
   shaman Evt_ShamanBoltHit 'Strike'; giant golem Evt_GuardBlocked 'Block', DoParry 'Parry';
   arthur Evt_SlashLine 'LineCut', Evt_VolleySpawn / Evt_FeatherAim 'Form' (0.08 s), Evt_VolleyFire / Evt_FeatherShot 'Launch' (0.08 s),
   Evt_PullDo 'Grab', Evt_PullStun 'Stun', Evt_WhirlHit 'Whirl', OnPhase2Start 'Awaken'.
 Actors: arrows / golem bolt BeginPlay -> flight, BP_CoreBlast Evt_Blast -> Core_ZoneBlast, BP_CoreLaser / BP_ArthurBeam BeginPlay ->
   beam loop, BP_ArthurRainSword BeginPlay -> Magic_SwordLand.
 Boss groggy sound = bPhase2 ? SndGroggyP2 : SndGroggy (Arthur winged groggy).
 Release sounds that the new timed hooks replace are cleared (wolf Leap, leader Bite / GroundSlam, ork Combo, arthur SlashStorm /
 SwordVolley / Feathers / ShadowHand / Backstab) so nothing plays twice.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SkillSnd2]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
GS = '/Script/Engine.GameplayStatics.'
DST = '/Game/Game/Audio/Enemies/Skills/SFX_Enemy_'
W = lambda s: u.log_warning('[SkillSnd2] ' + s)
WV = lambda cue: need(u.load_asset(DST + cue), cue) or u.load_asset(DST + cue)
KEYS = {
    'Ch1/BP_Goblin': {'Death': 'Ground_Impact'},
    'Ch1/BP_Goblin_Archer': {'Death': 'Ground_Impact'},
    'Ch1/BP_Blue_Slime': {'Death': 'Slime_Collapse'},
    'Ch1/BP_Wolf': {'Landing': 'Wolf_Bite', 'Landing2': 'Wolf_ForepawLand', 'Death': 'Wolf_DeathLand'},
    'Ch1/BP_Boss_Wolf': {'ComboHit': 'WolfLeader_ComboBite', 'ComboFinal': 'WolfLeader_FinalBite', 'Landing': 'WolfLeader_LeapLanding',
                         'Ring': 'WolfLeader_LeapRing', 'Shockwave': 'WolfLeader_FloorWave', 'Slam': 'WolfLeader_Slam',
                         'Summon': 'WolfLeader_PackArrival', 'Death': 'WolfLeader_DeathLand'},
    'Ch2/BP_Ork': {'ComboHit': 'Weapon_HeavySwing', 'ComboFinal': 'Weapon_HeavySwing', 'Death': 'Ground_Impact'},
    'Ch2/BP_Ork_Archer': {'Death': 'Ground_Impact'},
    'Ch2/BP_Green_Slime': {'Pool': 'Slime_AcidPool', 'Death': 'Slime_Collapse'},
    'Ch2/BP_Ork_Shaman': {'Strike': 'Magic_LightningStrike', 'Tornado': 'Magic_WindLoop', 'Death': 'Ground_Impact'},
    'Ch2/BP_Boss_OrkLord': {'TotemRise': 'OrcLord_TotemRise', 'Strike': 'OrcLord_ThunderVolley', 'CursePool': 'Magic_CursePoolOpen',
                            'Tornado': 'OrcLord_TornadoLoop', 'Death': 'OrcLord_DeathLand'},
    'Ch3/BP_StoneGolem': {'Death': 'Ground_StoneBreak'},
    'Ch3/BP_Golem_Archer': {'Death': 'Ground_StoneBreak'},
    'Ch3/BP_purple_Slime': {'Pool': 'Slime_PoisonPool', 'Death': 'Slime_Collapse'},
    'Ch3/BP_GiantStoneGolem': {'Block': 'Shield_Block', 'Parry': 'GiantGolem_ShieldBash', 'Death': 'Ground_StoneBreak'},
    'Ch3/BP_Boss_DungeonCore': {},
    'Final/BP_Boss_Arthur': {'LineCut': 'Arthur_SlashStormCut', 'Form': 'Magic_SwordForm', 'Launch': 'Magic_SwordLaunch',
                             'Grab': 'Arthur_ShadowGrab', 'Stun': 'Arthur_ShadowStun', 'Whirl': 'Arthur_WhirlSweep',
                             'Awaken': 'Arthur_Phase2Awaken', 'Death': 'Arthur_DeathLand'},
}
CLEAR_REL = {'Ch1/BP_Wolf': ['Leap'], 'Ch1/BP_Boss_Wolf': ['Bite', 'GroundSlam'], 'Ch2/BP_Ork': ['Combo'],
             'Final/BP_Boss_Arthur': ['SlashStorm', 'SwordVolley', 'Feathers', 'ShadowHand', 'Backstab']}
GROGGY2 = {'Ch1/BP_Boss_Wolf': 'WolfLeader_Groggy', 'Ch2/BP_Boss_OrkLord': 'OrcLord_Groggy', 'Final/BP_Boss_Arthur': 'Arthur_WingGroggy'}
# (bp, kind, name, key, cooldown) kind: 'f' function entry, 'e' custom event, 'n' native event
HOOKS = [('Ch1/BP_Boss_Wolf', 'e', 'Evt_LeapRing', 'Ring', 0.1), ('Ch1/BP_Boss_Wolf', 'f', 'FireShockwave', 'Shockwave', 0.3),
         ('Ch1/BP_Boss_Wolf', 'e', 'Evt_GroundSlam', 'Slam', 0.1), ('Ch1/BP_Boss_Wolf', 'f', 'CastRoar', 'Summon', 0.5),
         ('Ch2/BP_Boss_OrkLord', 'f', 'SpawnTotemSlot', 'TotemRise', 0.3), ('Ch2/BP_Boss_OrkLord', 'e', 'Evt_LightningStrike', 'Strike', 0.1),
         ('Ch2/BP_Boss_OrkLord', 'f', 'CastCurse', 'CursePool', 0.5), ('Ch2/BP_Boss_OrkLord', 'f', 'CastWind', 'Tornado', 0.5),
         ('Ch2/BP_Ork_Shaman', 'e', 'Evt_ShamanBoltHit', 'Strike', 0.1),
         ('Ch3/BP_GiantStoneGolem', 'e', 'Evt_GuardBlocked', 'Block', 0.1), ('Ch3/BP_GiantStoneGolem', 'f', 'DoParry', 'Parry', 0.3),
         ('Final/BP_Boss_Arthur', 'e', 'Evt_SlashLine', 'LineCut', 0.05), ('Final/BP_Boss_Arthur', 'e', 'Evt_VolleySpawn', 'Form', 0.08),
         ('Final/BP_Boss_Arthur', 'e', 'Evt_FeatherAim', 'Form', 0.08), ('Final/BP_Boss_Arthur', 'e', 'Evt_VolleyFire', 'Launch', 0.08),
         ('Final/BP_Boss_Arthur', 'e', 'Evt_FeatherShot', 'Launch', 0.08), ('Final/BP_Boss_Arthur', 'e', 'Evt_PullDo', 'Grab', 0.3),
         ('Final/BP_Boss_Arthur', 'e', 'Evt_PullStun', 'Stun', 0.3), ('Final/BP_Boss_Arthur', 'e', 'Evt_WhirlHit', 'Whirl', 0.1),
         ('Final/BP_Boss_Arthur', 'f', 'OnPhase2Start', 'Awaken', 1.0),
         ('Base/BP_EnemyBase', 'f', 'SpawnGroundZone', 'Pool', 1.0), ('Base/BP_EnemyBase', 'f', 'SpawnTornado', 'Tornado', 0.5),
         ('Base/BP_EnemyBase', 'n', 'OnCharacterDeath', 'Death', 1.0), ('Base/BP_BossBase', 'n', 'OnCharacterDeath', 'Death', 1.0)]
ACTOR_SND = [('Ch1/BP_GoblinArrow', 'BeginPlay', 'Arrow_FlightAir'), ('Ch2/BP_OrcArrow', 'BeginPlay', 'Arrow_FlightAir'),
             ('Ch3/BP_GolemBolt', 'BeginPlay', 'Golem_BoltFlight'), ('Ch3/BP_CoreBlast', 'Evt_Blast', 'Core_ZoneBlast'),
             ('Ch3/BP_CoreLaser', 'BeginPlay', 'Magic_BeamLoop'), ('Final/BP_ArthurBeam', 'BeginPlay', 'Arthur_BeamLoop'),
             ('Final/BP_ArthurRainSword', 'BeginPlay', 'Magic_SwordLand')]
bk = P / ('Saved/SkillSnd2Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in set(list(KEYS) + [h[0] for h in HOOKS] + [a[0] for a in ACTOR_SND] + ['Base/BP_EnemyBase', 'Base/BP_BossBase']):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


def insert_after(ed_, node, pin, build):
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(node, pin, True).list_connected_pins()]
    bb.pin(node, pin, True).break_pin_links()
    p = node.get_node_pos()
    g_ = GB(ed_, p.x + 150, p.y - 560)
    ends = build(g_, node, pin)
    for o, op in nxt:
        for e, ep in ends:
            link(e, ep, o, op)


def start_node(bp, kind, name):
    if kind == 'f':
        ed_ = bb.graph(bp, name)
        return ed_, bb.entry_of(ed_)
    ed_ = G.get_graph_editor(B.find_event_graph(bp))
    cls = 'K2Node_CustomEvent' if kind == 'e' else 'K2Node_Event'
    m = [n for n in ed_.list_all_nodes() if n.get_class().get_name() == cls and (t(n) == name if kind == 'e' else name in t(n))]
    need(len(m) == 1, f'{bp.get_name()} {name}: {len(m)}')
    return ed_, m[0]


# ---------------------------------------------------------------- EnemyBase function
eb = bb.load(BPS + 'Base/BP_EnemyBase')
EB = bb.cls_path(eb)
ev = G.get_graph_editor(B.find_event_graph(eb))
SB = B.get_object_reference_type(u.SoundBase.static_class())
if 'SndEvKeys' not in [str(v) for v in B.list_member_variable_names(eb)]:
    bb.add_var(eb, ev, 'SndEvKeys', B.get_array_type(bb.T('name')), '', 'Sound', editable=True)
    bb.add_var(eb, ev, 'SndEvSounds', B.get_array_type(SB), '', 'Sound', editable=True)
    bb.add_var(eb, ev, 'SndGroggyP2', SB, '', 'Sound', editable=True)
    bb.add_var(eb, ev, 'LastEvKey', bb.T('name'), '', 'Sound', editable=False)
    bb.add_var(eb, ev, 'LastEvT', bb.T('real'), -10.0, 'Sound', editable=False)
    B.compile_blueprint(eb)
    ed = bb.new_function(eb, 'PlayEventSound', inputs=(('Key', bb.T('name')), ('Cooldown', bb.T('real'))))
    en, res = bb.entry_of(ed), bb.result_of(ed)
    g = GB(ed, en.get_node_pos().x + 300, en.get_node_pos().y)
    fi = g.pure(ARR + 'Array_Find')
    g.getv('SndEvKeys', fi, 'TargetArray')
    link(en, 'Key', fi, 'ItemToFind')
    ge = g.pure(KML + 'GreaterEqual_IntInt', B=0)
    link(fi, 'ReturnValue', ge, 'A')
    now = g.pure(GS + 'GetTimeSeconds')
    sub = g.pure(KML + 'Subtract_DoubleDouble')
    link(now, 'ReturnValue', sub, 'A')
    g.getv('LastEvT', sub, 'B')
    lt = g.pure(KML + 'Less_DoubleDouble')
    link(sub, 'ReturnValue', lt, 'A')
    link(en, 'Cooldown', lt, 'B')
    eqk = g.pure(KML + 'EqualEqual_NameName')
    link(en, 'Key', eqk, 'A')
    g.getv('LastEvKey', eqk, 'B')
    blocked = g.pure(KML + 'BooleanAND')
    link(eqk, 'ReturnValue', blocked, 'A')
    link(lt, 'ReturnValue', blocked, 'B')
    nb = g.pure(KML + 'Not_PreBool')
    link(blocked, 'ReturnValue', nb, 'A')
    ok = g.pure(KML + 'BooleanAND')
    link(ge, 'ReturnValue', ok, 'A')
    link(nb, 'ReturnValue', ok, 'B')
    br = g.branch()
    link(en, 'then', br, 'execute')
    link(ok, 'ReturnValue', br, 'Condition')
    link(br, 'else', res, 'execute')
    s1 = g.set('LastEvKey')
    link(en, 'Key', s1, 'LastEvKey')
    link(br, 'then', s1, 'execute')
    s2 = g.set('LastEvT')
    link(now, 'ReturnValue', s2, 'LastEvT')
    chain(s1, s2)
    ag = g.pure(ARR + 'Array_Get')
    g.getv('SndEvSounds', ag, 'TargetArray')
    link(fi, 'ReturnValue', ag, 'Index')
    loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', loc, 'self')
    ps = g.call(GS + 'PlaySoundAtLocation')
    chain(s2, ps)
    link(ag, bb.output_pins(ag)[0], ps, 'Sound')
    link(loc, 'ReturnValue', ps, 'Location')
    g.getv('SndVolume', ps, 'VolumeMultiplier')
    link(ps, 'then', res, 'execute')
    save(eb)
    done.append('EnemyBase.PlayEventSound')
EVF = EB + '.PlayEventSound'


def ev_call(g_, prev, pin, key, cd):
    c = g_.call(EVF)
    link(prev, pin, c, 'execute')
    if isinstance(key, str):
        lit(c, 'Key', key)
    else:
        link(key[0], key[1], c, 'Key')
    lit(c, 'Cooldown', cd)
    return c


def has_ev(ed_, key):
    return any(t(n) == 'PlayEventSound' and str(bb.pin(n, 'Key').get_pin_value()) == key for n in ed_.list_all_nodes())


def hook(bp, kind, name, key, cd):
    ed_, st = start_node(bp, kind, name)
    if has_ev(ed_, key):
        return
    insert_after(ed_, st, 'then', lambda g_, pr, pn: [(ev_call(g_, pr, pn, key, cd), 'then')])
    done.append(f'{bp.get_name()} {name} -> {key}')


# shared EnemyBase hooks
ed_, st = start_node(eb, 'f', 'ComboLand')
if not any(t(n) == 'PlayEventSound' for n in ed_.list_all_nodes()):
    def cbuild(g_, pr, pn):
        le = g_.pure(KML + 'LessEqual_IntInt', B=0)
        g_.getv('ComboHitsLeft', le, 'A')
        sel = g_.pure(KML + 'SelectName', A='ComboFinal', B='ComboHit')
        link(le, 'ReturnValue', sel, 'bPickA')
        return [(ev_call(g_, pr, pn, (sel, 'ReturnValue'), 0.05), 'then')]
    insert_after(ed_, st, 'then', cbuild)
    done.append('EnemyBase ComboLand -> ComboHit / ComboFinal')
ed_, st = start_node(eb, 'f', 'LandLeap')
if not has_ev(ed_, 'Landing'):
    def lbuild(g_, pr, pn):
        a = ev_call(g_, pr, pn, 'Landing', 0.2)
        b = ev_call(g_, a, 'then', 'Landing2', 0.2)
        return [(b, 'then')]
    insert_after(ed_, st, 'then', lbuild)
    done.append('EnemyBase LandLeap -> Landing, Landing2')
save(eb)
for rel, kind, name, key, cd in HOOKS:
    bp = bb.load(BPS + rel)
    hook(bp, kind, name, key, cd)
    save(bp)
W('hooks ok')

# groggy: bPhase2 ? SndGroggyP2 : SndGroggy
bossb = bb.load(BPS + 'Base/BP_BossBase')
ed_ = G.get_graph_editor(B.find_event_graph(bossb))
ps = [n for n in ed_.list_all_nodes() if 'PlaySound' in t(n)
      and any('GroggyGaugeDepleted' in t(q.get_owning_node()) for q in bb.pin(n, 'execute').list_connected_pins())]
if not ps:
    W('groggy candidates ' + str([(t(n), [t(q.get_owning_node()) for q in bb.pin(n, 'execute').list_connected_pins()]) for n in ed_.list_all_nodes() if 'PlaySound' in t(n)]))
need(len(ps) == 1, f'groggy PlaySound {len(ps)}')
ps = ps[0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ps, 'execute').list_connected_pins()]
locsrc = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ps, 'Location').list_connected_pins()]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ps, 'then', True).list_connected_pins()]
bb.pin(ps, 'execute').break_pin_links()
p = ps.get_node_pos()
g = GB(ed_, p.x, p.y + 400)
br = g.branch()
g.getv('bPhase2', br, 'Condition')
for o, op in src:
    link(o, op, br, 'execute')
link(br, 'else', ps, 'execute')
ps2 = g.call(GS + 'PlaySoundAtLocation')
g.getv('SndGroggyP2', ps2, 'Sound')
link(locsrc[0][0], locsrc[0][1], ps2, 'Location')
link(br, 'then', ps2, 'execute')
for o, op in nxt:
    link(ps2, 'then', o, op)
save(bossb)
done.append('BossBase groggy -> P2 sound')

# per-BP arrays
for rel, keys in KEYS.items():
    bp = bb.load(BPS + rel)
    c = u.get_default_object(B.generated_class(bp))
    ks = sorted(keys)
    c.set_editor_property('SndEvKeys', [u.Name(k) for k in ks])
    c.set_editor_property('SndEvSounds', [WV(keys[k]) for k in ks])
    if rel in GROGGY2:
        c.set_editor_property('SndGroggyP2', WV(GROGGY2[rel]))
    if rel in CLEAR_REL:
        ids = [str(x) for x in c.get_editor_property('SkillSndIds')]
        rs = list(c.get_editor_property('SkillSndRelease'))
        for a in CLEAR_REL[rel]:
            rs[ids.index(a)] = None
        c.set_editor_property('SkillSndRelease', rs)
    save(bp)
    done.append(f'{rel} keys {ks}')

# plain actors
for rel, evn, cue in ACTOR_SND:
    bp = bb.load(BPS + rel)
    ed_ = G.get_graph_editor(B.find_event_graph(bp))
    kind = 'e' if evn.startswith('Evt_') else 'n'
    _, st = start_node(bp, kind, evn)
    if any(t(n) == 'PlaySoundatLocation' and cue in str(bb.pin(n, 'Sound').get_pin_value()) for n in ed_.list_all_nodes()):
        continue

    def abuild(g_, pr, pn, cue=cue):
        loc = g_.pure('/Script/Engine.Actor.K2_GetActorLocation')
        link(g_.self_(), 'self', loc, 'self')
        s = g_.call(GS + 'PlaySoundAtLocation', Sound=WV(cue))
        link(pr, pn, s, 'execute')
        link(loc, 'ReturnValue', s, 'Location')
        return [(s, 'then')]
    insert_after(ed_, st, 'then', abuild)
    save(bp)
    done.append(f'{rel} {evn} -> {cue}')
W('DONE\n' + '\n'.join(done) + f'\nbackup {bk}')
