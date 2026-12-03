"""Unreal Editor Python (editor closed), 2026-12-03 user '적당히해서 적용까지 시켜봐, 몬스터 쪽에만, 소리 설정이 가능하도록 몬스터 사운드는 뭉쳐
놓고 마스터 사운드에 연결'. Clips + map: ArtSource/Audio/Enemies/Game_20261203 (Build_Game_Audio.py; CC0 OpenGameArt + Sonniss GDC 2026).
 1 /Game/Game/Audio/Enemies: SC_Monster (SoundClass, parent = engine Master = the menu's default class -> menu Master x Effects volume
   reaches it; its own Volume = monster-only level), SA_Monster (attenuation: 6 m full, fades out by 26 m, panned), SCon_Monster
   (max 6 of the same sound, stop the quietest). Every clip -> SoundWave SFX_Mon_* with those three.
 2 BP_EnemyBase: SndAttack / SndRelease / SndHurt / SndDeath (SoundBase arrays), VoicePitch, VoiceChance, SndVolume, LastHurtSnd.
   Function PlayEnemySound(Sounds, Pitch): random element -> PlaySoundAtLocation(actor, SndVolume, Pitch x 0.95..1.05).
   Hooks: OnAttackWindupStart start (VoiceChance) -> SndAttack; OnAttackRelease start -> SndRelease; Event On Damage Applied before
   HitFlash (0.3 s cooldown) -> SndHurt; Event On Character Death start -> SndDeath. Overrides that skip the parent get the same call:
   BP_Ork OnAttackRelease, BP_Ork_Archer / BP_Ork_Shaman OnAttackWindupStart, BP_Boss_Arthur Event On Damage Applied.
 3 Per-enemy arrays / pitch / chance from Enemy_Sound_Map.json.
"""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[EnemySound]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
SRC = P / 'ArtSource/Audio/Enemies/Game_20261203'
DST = '/Game/Game/Audio/Enemies'
GS = '/Script/Engine.GameplayStatics.'
M = json.loads((SRC / 'Enemy_Sound_Map.json').read_text(encoding='utf-8'))
bk = P / ('Saved/EnemySoundBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in list(M) + ['Base/BP_EnemyBase']:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


def make(cls, fac, name):
    path = f'{DST}/{name}'
    return u.load_asset(path) if A.does_asset_exist(path) else T.create_asset(name, DST, cls, fac)


# ---------------------------------------------------------------- 1 mix objects + clips
sc = make(u.SoundClass, u.SoundClassFactory(), 'SC_Monster')
sc.set_editor_property('parent_class', u.load_asset('/Engine/EngineSounds/Master'))
A.save_loaded_asset(sc, False)
sa = make(u.SoundAttenuation, u.SoundAttenuationFactory(), 'SA_Monster')
st = sa.get_editor_property('attenuation')
for k, v in (('attenuate', True), ('spatialize', True), ('attenuation_shape_extents', u.Vector(600, 0, 0)), ('falloff_distance', 2000.0)):
    try:
        st.set_editor_property(k, v)
    except Exception as ex:
        u.log_warning(f'[EnemySound] attenuation {k}: {ex}')
sa.set_editor_property('attenuation', st)
A.save_loaded_asset(sa, False)
con = make(u.SoundConcurrency, u.SoundConcurrencyFactory(), 'SCon_Monster')
cs = con.get_editor_property('concurrency')
for k, v in (('max_count', 6), ('resolution_rule', u.MaxConcurrentResolutionRule.STOP_QUIETEST)):
    try:
        cs.set_editor_property(k, v)
    except Exception as ex:
        u.log_warning(f'[EnemySound] concurrency {k}: {ex}')
con.set_editor_property('concurrency', cs)
A.save_loaded_asset(con, False)
WAVE = {}
for f in sorted((SRC / 'Clips').iterdir()):
    nm = 'SFX_Mon_' + re.sub(r'[^A-Za-z0-9_]', '_', f.stem)
    task = u.AssetImportTask()
    for k, v in (('filename', str(f)), ('destination_path', DST + '/Clips'), ('destination_name', nm), ('automated', True),
                 ('replace_existing', True), ('save', False)):
        task.set_editor_property(k, v)
    T.import_asset_tasks([task])
    w = u.load_asset(f'{DST}/Clips/{nm}')
    need(w, nm)
    w.set_editor_property('sound_class_object', sc)
    w.set_editor_property('attenuation_settings', sa)
    w.set_editor_property('concurrency_set', [con])
    A.save_loaded_asset(w, False)
    WAVE[f.name] = w
done.append(f'{len(WAVE)} waves')

# ---------------------------------------------------------------- 2 EnemyBase
eb = bb.load(BPS + 'Base/BP_EnemyBase')
EB = bb.cls_path(eb)
ev = G.get_graph_editor(B.find_event_graph(eb))
need('SndHurt' not in [str(v) for v in B.list_member_variable_names(eb)], 'already built')
SARR = B.get_array_type(B.get_object_reference_type(u.SoundBase.static_class()))
for v in ('SndAttack', 'SndRelease', 'SndHurt', 'SndDeath'):
    bb.add_var(eb, ev, v, SARR, '', 'Sound', editable=True)
bb.add_var(eb, ev, 'VoicePitch', bb.T('real'), 1.0, 'Sound', editable=True)
bb.add_var(eb, ev, 'VoiceChance', bb.T('real'), 0.5, 'Sound', editable=True)
bb.add_var(eb, ev, 'SndVolume', bb.T('real'), 1.0, 'Sound', editable=True)
bb.add_var(eb, ev, 'LastHurtSnd', bb.T('real'), -10.0, 'Sound', editable=False)
B.compile_blueprint(eb)
ed = bb.new_function(eb, 'PlayEnemySound', inputs=(('Sounds', SARR), ('Pitch', bb.T('real'))))
en, res = bb.entry_of(ed), bb.result_of(ed)
g = GB(ed, en.get_node_pos().x + 300, en.get_node_pos().y)
ln = g.pure(ARR + 'Array_Length')
link(en, 'Sounds', ln, 'TargetArray')
gt0 = g.pure(KML + 'Greater_IntInt', B=0)
link(ln, 'ReturnValue', gt0, 'A')
br = g.branch()
link(en, 'then', br, 'execute')
link(gt0, 'ReturnValue', br, 'Condition')
mx = g.pure(KML + 'Subtract_IntInt', B=1)
link(ln, 'ReturnValue', mx, 'A')
ri = g.pure(KML + 'RandomIntegerInRange', Min=0)
link(mx, 'ReturnValue', ri, 'Max')
ag = g.pure(ARR + 'Array_Get')
link(en, 'Sounds', ag, 'TargetArray')
link(ri, 'ReturnValue', ag, 'Index')
rf = g.pure(KML + 'RandomFloatInRange', Min=0.95, Max=1.05)
pm = g.pure(KML + 'Multiply_DoubleDouble')
link(en, 'Pitch', pm, 'A')
link(rf, 'ReturnValue', pm, 'B')
loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', loc, 'self')
ps = g.call(GS + 'PlaySoundAtLocation')
link(br, 'then', ps, 'execute')
link(ag, bb.output_pins(ag)[0], ps, 'Sound')
link(loc, 'ReturnValue', ps, 'Location')
g.getv('SndVolume', ps, 'VolumeMultiplier')
link(pm, 'ReturnValue', ps, 'PitchMultiplier')
if bb.has_pin(ps, 'OwningActor'):
    link(g.self_(), 'self', ps, 'OwningActor')
link(ps, 'then', res, 'execute')
link(br, 'else', res, 'execute')
bb.check_pending()
B.compile_blueprint(eb)
EBF = EB + '.PlayEnemySound'


def insert_after(ed_, node, pin, build):
    """node.pin -> build(g, prev, prev_pin) -> (last, last_pin, alt) -> old targets; alt = extra (node, pin) that also continues"""
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(node, pin, True).list_connected_pins()]
    bb.pin(node, pin, True).break_pin_links()
    p = node.get_node_pos()
    g_ = GB(ed_, p.x + 150, p.y + 420)
    ends = build(g_, node, pin)
    for o, op in nxt:
        for e, ep in ends:
            link(e, ep, o, op)


def snd_call(g_, prev, prev_pin, arr, pitch_var):
    c = g_.call(EBF)
    link(prev, prev_pin, c, 'execute')
    g_.getv(arr, c, 'Sounds')
    if pitch_var:
        g_.getv(pitch_var, c, 'Pitch')
    else:
        lit(c, 'Pitch', 1.0)
    return c


def windup_build(g_, prev, pin):
    rb = g_.pure(KML + 'RandomBoolWithWeight')
    g_.getv('VoiceChance', rb, 'Weight')
    b = g_.branch()
    link(prev, pin, b, 'execute')
    link(rb, 'ReturnValue', b, 'Condition')
    c = snd_call(g_, b, 'then', 'SndAttack', 'VoicePitch')
    return [(c, 'then'), (b, 'else')]


def release_build(g_, prev, pin):
    return [(snd_call(g_, prev, pin, 'SndRelease', None), 'then')]


def hurt_build(g_, prev, pin):
    now = g_.pure(GS + 'GetTimeSeconds')
    sub = g_.pure(KML + 'Subtract_DoubleDouble')
    link(now, 'ReturnValue', sub, 'A')
    g_.getv('LastHurtSnd', sub, 'B')
    ge = g_.pure(KML + 'GreaterEqual_DoubleDouble', B=0.3)
    link(sub, 'ReturnValue', ge, 'A')
    b = g_.branch()
    link(prev, pin, b, 'execute')
    link(ge, 'ReturnValue', b, 'Condition')
    s = g_.set('LastHurtSnd')
    link(now, 'ReturnValue', s, 'LastHurtSnd')
    link(b, 'then', s, 'execute')
    c = snd_call(g_, s, 'then', 'SndHurt', 'VoicePitch')
    return [(c, 'then'), (b, 'else')]


def death_build(g_, prev, pin):
    return [(snd_call(g_, prev, pin, 'SndDeath', 'VoicePitch'), 'then')]


def hook_function(bp, fname, build):
    ed_ = bb.graph(bp, fname)
    en_ = bb.entry_of(ed_)
    insert_after(ed_, en_, 'then', build)


def hook_event(bp, word, build):
    ed_ = G.get_graph_editor(B.find_event_graph(bp))
    evs = [n for n in ed_.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and word in t(n)]
    need(len(evs) == 1, f'{bp.get_name()} event {word}')
    insert_after(ed_, evs[0], 'then', build)


hook_function(eb, 'OnAttackWindupStart', windup_build)
hook_function(eb, 'OnAttackRelease', release_build)
hook_event(eb, 'OnDamageApplied', hurt_build)
hook_event(eb, 'OnCharacterDeath', death_build)
bb.check_pending()
save(eb)
done.append('EnemyBase hooks')

# ---------------------------------------------------------------- 3 children
EXTRA = {'Ch2/BP_Ork': [('f', 'OnAttackRelease', release_build)], 'Ch2/BP_Ork_Archer': [('f', 'OnAttackWindupStart', windup_build)],
         'Ch2/BP_Ork_Shaman': [('f', 'OnAttackWindupStart', windup_build)], 'Final/BP_Boss_Arthur': [('e', 'OnDamageApplied', hurt_build)]}
for rel, m in M.items():
    bp = bb.load(BPS + rel)
    for kind, name, build in EXTRA.get(rel, []):
        (hook_function if kind == 'f' else hook_event)(bp, name, build)
    bb.check_pending()
    B.compile_blueprint(bp)
    c = u.get_default_object(B.generated_class(bp))
    for k, var in (('Attack', 'SndAttack'), ('Release', 'SndRelease'), ('Hurt', 'SndHurt'), ('Death', 'SndDeath')):
        c.set_editor_property(var, [WAVE[f] for f in m[k]])
    c.set_editor_property('VoicePitch', float(m['Pitch']))
    c.set_editor_property('VoiceChance', float(m['Chance']))
    save(bp)
    done.append(f'{rel} {[len(m[k]) for k in ("Attack", "Release", "Hurt", "Death")]}')
u.log_warning('[EnemySound] ' + ' | '.join(done) + f' backup {bk}')
