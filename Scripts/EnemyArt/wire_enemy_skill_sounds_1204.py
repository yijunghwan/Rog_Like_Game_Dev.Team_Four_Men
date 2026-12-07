"""Unreal Editor Python (editor closed), 2026-12-04 user '전투 스킬 소리 다 적용이 안됬잖아' (+ '늑대 보스 돌진 속도 4900으로').
Skill sounds = the CC0-foley edits in ArtSource/Audio/Enemies/Combat/WAV (93) + Arrow/ (3), mapping Combat/Enemy_Sound_Events.tsv.
 1 import -> /Game/Game/Audio/Enemies/Skills/SFX_Enemy_<cue> (SC_Monster, SA_Monster, SCon_Monster like the voice clips).
 2 BP_EnemyBase: SkillSndIds (Name[]), SkillSndWindup / SkillSndRelease (SoundBase[], same index), LastSndWindupT / LastSndReleaseT,
   SndGroggy (SoundBase). Function PlaySkillSound(Id, bRelease): index of Id -> (same game time already played -> skip, so a child
   override + its parent call play once) -> PlaySoundAtLocation(that array[index], actor, SndVolume).
   Called at the start of every OnAttackWindupStart (bRelease false) / OnAttackRelease (true) graph of the enemy BPs.
 3 per BP CDO arrays from the TSV: windup = WindupStart / BeamCharge / OrbCharge / GuardStart / HowlBegin; release = the first of
   AttackRelease, ProjectileSpawn, ProjectileVolley, VolleyFire, DashStart, LineRelease, MaterializeGroup, ExtendOrGrab, BeamStart,
   ComboHit, SlamImpact, BiteClose, WhirlHit (first cue of a '|' list).
 4 timed events: projectile End Play -> impact (arrows, golem bolt, fireballs, earth stone, water ball); totem / rain sword death ->
   shatter / break; BossBase groggy -> SndGroggy; core Evt_WaveSpawnGo -> WaveOpen, wave clear -> Crack, Evt_CoreDepleted -> Collapse;
   Arthur Evt_SafeBlast -> EnergyBurst, Evt_SpikeHit -> SpikeEmerge.
 5 BP_Boss_Wolf DashSpeed -> 4900.
Not yet: beam loop / stop, lightning strike, wolf landing / rings / shock waves, tornado loop, curse pool, guard block, rain sword
landing, core zone blast detonation, death landing.
"""
import csv
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SkillSnd]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
SRC = P / 'ArtSource/Audio/Enemies'
DST = '/Game/Game/Audio/Enemies/Skills'
GS = '/Script/Engine.GameplayStatics.'
W = lambda s: u.log_warning('[SkillSnd] ' + s)
ROWS = list(csv.DictReader(open(SRC / 'Combat/Enemy_Sound_Events.tsv', encoding='utf-8'), delimiter='\t'))
ACTORS = ['Base/BP_EnemyBase', 'Base/BP_BossBase', 'Base/BP_Archer_Base', 'Base/BP_Melee_Base', 'Base/BP_Slime_Base',
          'Ch1/BP_Goblin', 'Ch1/BP_Goblin_Archer', 'Ch1/BP_Blue_Slime', 'Ch1/BP_Wolf', 'Ch1/BP_Boss_Wolf',
          'Ch2/BP_Ork', 'Ch2/BP_Ork_Archer', 'Ch2/BP_Green_Slime', 'Ch2/BP_Ork_Shaman', 'Ch2/BP_Boss_OrkLord',
          'Ch3/BP_StoneGolem', 'Ch3/BP_Golem_Archer', 'Ch3/BP_purple_Slime', 'Ch3/BP_GiantStoneGolem', 'Ch3/BP_Boss_DungeonCore',
          'Final/BP_Boss_Arthur']
PROJ = {'Ch1/BP_GoblinArrow': 'Arrow_Impact', 'Ch2/BP_OrcArrow': 'Arrow_Impact', 'Ch3/BP_GolemBolt': 'Golem_BoltImpact',
        'Ch2/BP_ShamanFireball': 'Magic_FireBurst', 'Ch2/BP_LordFireball': 'Magic_FireBurst', 'Ch2/BP_LordEarthStone': 'OrcLord_EarthImpact',
        'Ch2/BP_WaterBounceBall': 'Magic_WaterSplash'}
DEATH = {'Ch2/BP_OrkTotem': 'OrcLord_TotemShatter', 'Final/BP_ArthurRainSword': 'Arthur_RainSwordBreak'}
bk = P / ('Saved/SkillSndBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ACTORS + list(PROJ) + list(DEATH):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


def ppin(node, word, output):
    m = [x for x in node.list_all_pins() if str(x.get_pin_name()).split('_')[0] == word
         and (node.find_input_pin(str(x.get_pin_name())).is_valid() != output)]
    need(len(m) == 1, f'pin {word} on {t(node)}')
    return m[0]


# ---------------------------------------------------------------- 1 import
sc = u.load_asset('/Game/Game/Audio/Enemies/SC_Monster')
sa = u.load_asset('/Game/Game/Audio/Enemies/SA_Monster')
con = u.load_asset('/Game/Game/Audio/Enemies/SCon_Monster')
need(sc and sa and con, 'mix objects')
WAVE = {}
files = sorted((SRC / 'Combat/WAV').glob('SFX_Enemy_*.wav')) + sorted((SRC / 'Arrow').glob('SFX_Enemy_*.wav'))
for f in files:
    task = u.AssetImportTask()
    for k, v in (('filename', str(f)), ('destination_path', DST), ('destination_name', f.stem), ('automated', True),
                 ('replace_existing', True), ('save', False)):
        task.set_editor_property(k, v)
    T.import_asset_tasks([task])
    w = u.load_asset(f'{DST}/{f.stem}')
    need(w, f.stem)
    w.set_editor_property('sound_class_object', sc)
    w.set_editor_property('attenuation_settings', sa)
    w.set_editor_property('concurrency_set', [con])
    A.save_loaded_asset(w, False)
    WAVE[f.stem[len('SFX_Enemy_'):]] = w
done.append(f'{len(WAVE)} waves')
W('import ok')

# ---------------------------------------------------------------- 2 EnemyBase function
eb = bb.load(BPS + 'Base/BP_EnemyBase')
EB = bb.cls_path(eb)
ev = G.get_graph_editor(B.find_event_graph(eb))
SB = B.get_object_reference_type(u.SoundBase.static_class())
SARR = B.get_array_type(SB)
if 'SkillSndIds' not in [str(v) for v in B.list_member_variable_names(eb)]:
    bb.add_var(eb, ev, 'SkillSndIds', B.get_array_type(bb.T('name')), '', 'Sound', editable=True)
    bb.add_var(eb, ev, 'SkillSndWindup', SARR, '', 'Sound', editable=True)
    bb.add_var(eb, ev, 'SkillSndRelease', SARR, '', 'Sound', editable=True)
    bb.add_var(eb, ev, 'SndGroggy', SB, '', 'Sound', editable=True)
    bb.add_var(eb, ev, 'LastSndWindupT', bb.T('real'), -1.0, 'Sound', editable=False)
    bb.add_var(eb, ev, 'LastSndReleaseT', bb.T('real'), -1.0, 'Sound', editable=False)
    B.compile_blueprint(eb)
    ed = bb.new_function(eb, 'PlaySkillSound', inputs=(('Id', bb.T('name')), ('bRelease', bb.T('bool'))))
    en, res = bb.entry_of(ed), bb.result_of(ed)
    g = GB(ed, en.get_node_pos().x + 300, en.get_node_pos().y)
    fi = g.pure(ARR + 'Array_Find')
    g.getv('SkillSndIds', fi, 'TargetArray')
    link(en, 'Id', fi, 'ItemToFind')
    ge = g.pure(KML + 'GreaterEqual_IntInt', B=0)
    link(fi, 'ReturnValue', ge, 'A')
    b0 = g.branch()
    link(en, 'then', b0, 'execute')
    link(ge, 'ReturnValue', b0, 'Condition')
    link(b0, 'else', res, 'execute')
    b1 = g.branch()
    link(b0, 'then', b1, 'execute')
    link(en, 'bRelease', b1, 'Condition')
    now = g.pure(GS + 'GetTimeSeconds')
    loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', loc, 'self')
    for pin_, tvar, arr in (('then', 'LastSndReleaseT', 'SkillSndRelease'), ('else', 'LastSndWindupT', 'SkillSndWindup')):
        ne = g.pure(KML + 'NotEqual_DoubleDouble')
        link(now, 'ReturnValue', ne, 'A')
        g.getv(tvar, ne, 'B')
        b2 = g.branch()
        link(b1, pin_, b2, 'execute')
        link(ne, 'ReturnValue', b2, 'Condition')
        link(b2, 'else', res, 'execute')
        st = g.set(tvar)
        link(now, 'ReturnValue', st, tvar)
        link(b2, 'then', st, 'execute')
        ag = g.pure(ARR + 'Array_Get')
        g.getv(arr, ag, 'TargetArray')
        link(fi, 'ReturnValue', ag, 'Index')
        ps = g.call(GS + 'PlaySoundAtLocation')
        chain(st, ps)
        link(ag, bb.output_pins(ag)[0], ps, 'Sound')
        link(loc, 'ReturnValue', ps, 'Location')
        g.getv('SndVolume', ps, 'VolumeMultiplier')
        if bb.has_pin(ps, 'OwningActor'):
            link(g.self_(), 'self', ps, 'OwningActor')
        link(ps, 'then', res, 'execute')
    save(eb)
    done.append('EnemyBase.PlaySkillSound')
EBF = EB + '.PlaySkillSound'
W('enemybase ok')


def insert_after(ed_, node, pin, build):
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(node, pin, True).list_connected_pins()]
    bb.pin(node, pin, True).break_pin_links()
    p = node.get_node_pos()
    g_ = GB(ed_, p.x + 150, p.y - 520)
    ends = build(g_, node, pin)
    for o, op in nxt:
        for e, ep in ends:
            link(e, ep, o, op)


def hook_attack(bp, fname, release):
    ed_ = bb.graph(bp, fname)
    if any(t(n) == 'PlaySkillSound' for n in ed_.list_all_nodes()):
        return False
    en_ = bb.entry_of(ed_)

    def build(g_, prev, pin):
        c = g_.call(EBF)
        link(prev, pin, c, 'execute')
        brk = g_.node(g_.find_action('BreakSEnemyAttack'), False)
        link(en_, 'Attack', brk, [str(x.get_pin_name()) for x in brk.list_all_pins() if brk.find_input_pin(str(x.get_pin_name())).is_valid()][0])
        link(brk, str(ppin(brk, 'AttackId', True).get_pin_name()), c, 'Id')
        lit(c, 'bRelease', release)
        return [(c, 'then')]
    insert_after(ed_, en_, 'then', build)
    return True


def sound_at_self(g_, prev, pin, wave):
    loc = g_.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g_.self_(), 'self', loc, 'self')
    ps = g_.call(GS + 'PlaySoundAtLocation', Sound=wave)
    link(prev, pin, ps, 'execute')
    link(loc, 'ReturnValue', ps, 'Location')
    return [(ps, 'then')]


def hook_node(bp, ed_, node, pin, wave, tag):
    if any(t(n) == 'PlaySoundatLocation' and tag in str(bb.pin(n, 'Sound').get_pin_value()) for n in ed_.list_all_nodes()):
        return
    insert_after(ed_, node, pin, lambda g_, pr, pn: sound_at_self(g_, pr, pn, wave))
    done.append(f'{bp.get_name()} {tag}')


def ev_node(ed_, word, cls='K2Node_Event'):
    m = [n for n in ed_.list_all_nodes() if n.get_class().get_name() == cls and word in t(n)]
    need(len(m) == 1, f'event {word}: {len(m)}')
    return m[0]


# ---------------------------------------------------------------- 3 hooks + per-BP arrays
WIN = ('WindupStart', 'BeamCharge', 'OrbCharge', 'GuardStart', 'HowlBegin')
REL = ('AttackRelease', 'ProjectileSpawn', 'ProjectileVolley', 'VolleyFire', 'DashStart', 'LineRelease', 'MaterializeGroup',
       'ExtendOrGrab', 'BeamStartLoopStop', 'ComboHit', 'SlamImpact', 'BiteClose', 'WhirlHit')
table = {}
for r in ROWS:
    if r['AttackId'] in ('-', '') or '/' not in r['Actor']:
        continue
    cue = r['CueIds'].split('|')[0]
    d = table.setdefault(r['Actor'], {}).setdefault(r['AttackId'], {})
    if r['Event'] in WIN and 'w' not in d:
        d['w'] = cue
    if r['Event'] in REL and ('r' not in d or REL.index(r['Event']) < REL.index(d['rk'])):
        d['r'], d['rk'] = cue, r['Event']
GROGGY = {'Ch1/BP_Boss_Wolf': 'WolfLeader_Groggy', 'Ch2/BP_Boss_OrkLord': 'OrcLord_Groggy', 'Final/BP_Boss_Arthur': 'Arthur_Groggy'}
for rel in ACTORS:
    bp = bb.load(BPS + rel)
    names = [str(gr.get_name()) for gr in B.list_graphs(bp)]
    hooked = []
    for fname, rl in (('OnAttackWindupStart', False), ('OnAttackRelease', True)):
        if fname in names and hook_attack(bp, fname, rl):
            hooked.append(fname)
    save(bp)
    c = u.get_default_object(B.generated_class(bp))
    rows = table.get(rel, {})
    if rows:
        ids = sorted(rows)
        c.set_editor_property('SkillSndIds', [u.Name(i) for i in ids])
        c.set_editor_property('SkillSndWindup', [WAVE.get(rows[i].get('w')) for i in ids])
        c.set_editor_property('SkillSndRelease', [WAVE.get(rows[i].get('r')) for i in ids])
    if rel in GROGGY:
        c.set_editor_property('SndGroggy', WAVE[GROGGY[rel]])
    if rel == 'Ch1/BP_Boss_Wolf':
        old = c.get_editor_property('DashSpeed')
        c.set_editor_property('DashSpeed', 4900.0)
        done.append(f'wolf DashSpeed {old} -> 4900')
    save(bp)
    done.append(f'{rel} hooks {hooked} ids {[(i, rows[i].get("w"), rows[i].get("r")) for i in sorted(rows)]}')
W('attack hooks ok')

# ---------------------------------------------------------------- 4 timed events
for rel, cue in PROJ.items():
    bp = bb.load(BPS + rel)
    ed_ = G.get_graph_editor(B.find_event_graph(bp))
    hook_node(bp, ed_, ev_node(ed_, 'EndPlay'), 'then', WAVE[cue], cue)
    save(bp)
for rel, cue in DEATH.items():
    bp = bb.load(BPS + rel)
    ed_ = G.get_graph_editor(B.find_event_graph(bp))
    hook_node(bp, ed_, ev_node(ed_, 'OnCharacterDeath'), 'then', WAVE[cue], cue)
    save(bp)
# boss groggy (gauge break) -> SndGroggy
bossb = bb.load(BPS + 'Base/BP_BossBase')
ed_ = G.get_graph_editor(B.find_event_graph(bossb))
gd = ev_node(ed_, 'OnGroggyGaugeDepleted')
if not any(t(n) == 'PlaySoundatLocation' for n in ed_.list_all_nodes() if n.get_node_pos().y > gd.get_node_pos().y - 700
           and n.get_node_pos().y < gd.get_node_pos().y and abs(n.get_node_pos().x - gd.get_node_pos().x) < 400):
    def gbuild(g_, prev, pin):
        loc = g_.pure('/Script/Engine.Actor.K2_GetActorLocation')
        link(g_.self_(), 'self', loc, 'self')
        ps = g_.call(GS + 'PlaySoundAtLocation')
        link(prev, pin, ps, 'execute')
        g_.getv('SndGroggy', ps, 'Sound')
        link(loc, 'ReturnValue', ps, 'Location')
        return [(ps, 'then')]
    insert_after(ed_, gd, 'then', gbuild)
    done.append('BossBase groggy sound')
save(bossb)
# core
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ed_ = G.get_graph_editor(B.find_event_graph(core))
hook_node(core, ed_, ev_node(ed_, 'Evt_WaveSpawnGo', 'K2Node_CustomEvent'), 'then', WAVE['Core_WaveOpen'], 'Core_WaveOpen')
hook_node(core, ed_, ev_node(ed_, 'Evt_CoreDepleted', 'K2Node_CustomEvent'), 'then', WAVE['Core_Collapse'], 'Core_Collapse')
sw = [n for n in ed_.list_all_nodes() if t(n) == 'SetSavedGroggyTime']
need(len(sw) == 1, 'core clear chain')
hook_node(core, ed_, sw[0], 'then', WAVE['Core_Crack'], 'Core_Crack')
save(core)
# arthur
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ed_ = G.get_graph_editor(B.find_event_graph(art))
hook_node(art, ed_, ev_node(ed_, 'Evt_SafeBlast', 'K2Node_CustomEvent'), 'then', WAVE['Arthur_EnergyBurst'], 'Arthur_EnergyBurst')
hook_node(art, ed_, ev_node(ed_, 'Evt_SpikeHit', 'K2Node_CustomEvent'), 'then', WAVE['Arthur_SwordSpikeEmerge'], 'Arthur_SwordSpikeEmerge')
save(art)
W('DONE\n' + '\n'.join(done) + f'\nbackup {bk}')
