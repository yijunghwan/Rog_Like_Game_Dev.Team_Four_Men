"""Unreal Editor Python (headless), 2026-12-06 user: '코어가 기절할 때는 수정부분은 푸른 빛이 돌지만 어둡게 유지하고 기절에서
풀리기 전에 밝게 빛나면서 활성화 느낌을 주게' + '기절 풀리기 0.5초 전에 빛나게'.

Art: ArtSource/Characters/Enemies/Production/CoreStunGlow_20261206 (recoloured approved wave-damage frames, mana colours only).
Imports to /Game/Game/Art/Characters/Enemies/Ch3/DungeonCore/Body/StunGlow:
  FB_DungeonCore_WaveDim01..10  wave-clear crack clip (10 x 60 ms) whose crystal dims while the cracks spread
  FB_DungeonCore_HoldDim01..10  dormant hold (dark blue crystal)
  FB_DungeonCore_Awaken01..10   0.5 s: dim -> bright peak (+halo) -> normal hold
BP_Boss_DungeonCore wave-clear chain (stun = WaveInterval + WavePrePause, unchanged):
  * the wave clip / idle hold now come from CoreWaveDimFBs / CoreHoldDimFBs (same stage index)
  * AnimHitR/L = None during the stun (the base PlayHit would show AnimHit = the stage-0 idle on every hit)
  * timer Evt_CoreAwaken at stun - 0.5 s: if the idle is still the dormant hold -> idle = normal hold, play Awaken, lock 0.5 s
  * timer Evt_CoreAwakenEnd at stun end: AnimHitR/L = normal hold of the current stage
"""
import os
import shutil
import sys
import time
import json
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreStunGlow]'
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
P = Path(u.Paths.project_dir()).resolve()
ART = P / 'ArtSource/Characters/Enemies/Production/CoreStunGlow_20261206/Out'
man = json.load(open(ART / 'Manifest.json'))
BODY = '/Game/Game/Art/Characters/Enemies/Ch3/DungeonCore/Body/'
DST = BODY + 'StunGlow'
BASE = '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.BP_EnemyBase_C'
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
done = []

bk = P / ('Saved/CoreStunGlowBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)

# ---------------------------------------------------------------- art
ref = u.load_asset(BODY + 'SPR_DungeonCore_WaveDamageTransitions_09')
MAT = ref.get_editor_property('default_material')
sprites = {}


def orig(stage, f):
    return u.load_asset(BODY + f'SPR_DungeonCore_WaveDamageTransitions_{(stage - 1) * 10 + f:02}')


def sprite(stage, f, lv):
    if lv == 0:
        return orig(stage, f)
    key = (stage, f, lv)
    if key in sprites:
        return sprites[key]
    png = ART / man['files'][f'{stage}_{f}_{lv}']
    nm = f'DungeonCore_StunGlow_S{stage:02}_F{f}_L{"m" if lv < 0 else "p"}{abs(lv)}'
    task = u.AssetImportTask()
    for k, v in (('filename', str(png)), ('destination_path', DST), ('destination_name', 'T_' + nm),
                 ('automated', True), ('replace_existing', True), ('save', False)):
        task.set_editor_property(k, v)
    T.import_asset_tasks([task])
    tex = u.load_asset(f'{DST}/T_{nm}')
    need(tex, 'tex ' + nm)
    for k, v in (('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                 ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D),
                 ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON), ('srgb', True)):
        tex.set_editor_property(k, v)
    A.save_loaded_asset(tex, False)
    sp = f'{DST}/SPR_{nm}'
    spr = u.load_asset(sp) if A.does_asset_exist(sp) else T.create_asset('SPR_' + nm, DST, u.PaperSprite, u.PaperSpriteFactory())
    for k in ('source_uv', 'source_dimension', 'pixels_per_unreal_unit', 'pivot_mode', 'custom_pivot_point', 'sprite_collision_domain'):
        spr.set_editor_property(k, ref.get_editor_property(k))
    spr.set_editor_property('source_texture', tex)
    spr.set_editor_property('default_material', MAT)
    A.save_loaded_asset(spr, False)
    sprites[key] = spr
    return spr


def flipbook(name, frames, ms):
    keys = []
    for spr in frames:
        kf = u.PaperFlipbookKeyFrame()
        kf.set_editor_property('sprite', spr)
        kf.set_editor_property('frame_run', int(round(ms / 10)))
        keys.append(kf)
    fp = f'{DST}/FB_{name}'
    fb = u.load_asset(fp) if A.does_asset_exist(fp) else T.create_asset('FB_' + name, DST, u.PaperFlipbook, u.PaperFlipbookFactory())
    fb.set_editor_property('frames_per_second', 100.0)
    fb.set_editor_property('key_frames', keys)
    try:
        fb.set_editor_property('default_material', MAT)
    except Exception:
        pass
    need(A.save_loaded_asset(fb, False), 'save ' + name)
    return fb


waves, holds, awakes = [], [], []
for s in range(1, 11):
    waves.append(flipbook(f'DungeonCore_WaveDim{s:02}', [sprite(s, f, lv) for f, lv in enumerate(man['wave_levels'])], man['wave_ms']))
    holds.append(flipbook(f'DungeonCore_HoldDim{s:02}', [sprite(s, 9, -2)], 60))
    awakes.append(flipbook(f'DungeonCore_Awaken{s:02}', [sprite(s, 9, lv) for lv in man['awake_levels']], man['awake_ms']))
done.append(f'imported {len(sprites)} sprites, wave {waves[0].get_total_duration():.2f}s hold {holds[0].get_total_duration():.2f}s '
            f'awaken {awakes[0].get_total_duration():.2f}s')

# ---------------------------------------------------------------- BP
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
FB_ARR = B.get_array_type(B.get_object_reference_type(u.PaperFlipbook))
for v in ('CoreWaveDimFBs', 'CoreHoldDimFBs', 'CoreAwakenFBs'):
    bb.add_var(core, ev, v, FB_ARR, '', 'CoreArt', editable=True)
B.compile_blueprint(core)
ev = G.get_graph_editor(B.find_event_graph(core))
names = [t(n) for n in ev.list_all_nodes()]
need('Evt_CoreAwaken' not in names, 'already wired (Evt_CoreAwaken exists)')

# wave-clear art chain: Set CoreWavesHit -> Set AnimIdleR -> Set AnimIdleL -> PlayAnim -> Set AnimLockUntil -> SpawnBodyFX -> Clear
ids = [n for n in ev.list_all_nodes() if t(n) == 'SetAnimIdleR'
       and any(t(q.get_owning_node()) == 'SetCoreWavesHit' for q in bb.pin(n, 'execute').list_connected_pins())]
need(len(ids) == 1, 'wave-clear Set AnimIdleR ' + str(len(ids)))
hold_get = [q.get_owning_node() for q in bb.pin(ids[0], 'AnimIdleR').list_connected_pins()]
need(len(hold_get) == 1, 'hold get')
hold_get = hold_get[0]
arr_src = [q.get_owning_node() for q in bb.pin(hold_get, 'TargetArray').list_connected_pins()]
need(len(arr_src) == 1 and t(arr_src[0]) == 'GetCoreHoldFBs', 'hold array ' + str([t(x) for x in arr_src]))
idx_src = [q.get_owning_node() for q in bb.pin(hold_get, 'Index').list_connected_pins()]
need(len(idx_src) == 1 and t(idx_src[0]).startswith('Clamp'), 'stage index')
clamp = idx_src[0]
pa = [q.get_owning_node() for q in bb.pin(bb.pin(ids[0], 'then', True).list_connected_pins()[0].get_owning_node(), 'then', True).list_connected_pins()]
need(len(pa) == 1 and t(pa[0]) == 'PlayAnim', 'wave PlayAnim')
pa = pa[0]
wave_get = [q.get_owning_node() for q in bb.pin(pa, 'Right').list_connected_pins()]
need(len(wave_get) == 1, 'wave get')
wave_get = wave_get[0]
need(t(bb.pin(wave_get, 'TargetArray').list_connected_pins()[0].get_owning_node()) == 'GetCoreWaveFBs', 'wave array')
lk = bb.pin(pa, 'then', True).list_connected_pins()[0].get_owning_node()
need(t(lk) == 'SetAnimLockUntil', 'lock')
rp = bb.pin(lk, 'then', True).list_connected_pins()[0].get_owning_node()
need(t(rp) == 'SpawnBodyFX', 'ripple')
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(rp, 'then', True).list_connected_pins()]
need(len(nxt) == 1 and t(nxt[0][0]) == 'Clear', 'after ripple ' + str([t(x) for x, _ in nxt]))

p = hold_get.get_node_pos()
g = GB(ev, p.x, p.y + 260)
for getn, var in ((hold_get, 'CoreHoldDimFBs'), (wave_get, 'CoreWaveDimFBs')):
    bb.pin(getn, 'TargetArray').break_pin_links()
    g.getv(var, getn, 'TargetArray')
done.append('wave clear: wave clip / idle hold <- CoreWaveDimFBs / CoreHoldDimFBs')

# after the ripple: AnimHit None, two timers, then the old Clear
bb.pin(rp, 'then', True).break_pin_links()
q = rp.get_node_pos()
g = GB(ev, q.x, q.y + 700)
h1 = g.set('AnimHitR')
h2 = g.set('AnimHitL')
chain(rp, h1)
chain(h1, h2)
stun = g.pure(KML + 'Add_DoubleDouble')
g.getv('WaveInterval', stun, 'A')
g.getv('WavePrePause', stun, 'B')
early = g.pure(KML + 'Subtract_DoubleDouble', B=0.5)
link(stun, 'ReturnValue', early, 'A')
tm1 = g.call(KSL + 'K2_SetTimerDelegate', bLooping=False)
chain(h2, tm1)
link(early, 'ReturnValue', tm1, 'Time')
tm2 = g.call(KSL + 'K2_SetTimerDelegate', bLooping=False)
chain(tm1, tm2)
link(stun, 'ReturnValue', tm2, 'Time')
link(tm2, 'then', nxt[0][0], nxt[0][1])

# Evt_CoreAwaken
g = GB(ev, q.x, q.y + 1300)
aw = ev.add_custom_event_node('Evt_CoreAwaken')
aw.set_node_pos(u.IntPoint(int(q.x - 340), int(q.y + 1300)))
link(aw, 'OutputDelegate', tm1, 'Delegate')


def stage_get(g, var):
    n = g.pure(ARR + 'Array_Get')
    g.getv(var, n, 'TargetArray')
    link(clamp, 'ReturnValue', n, 'Index')
    return n, bb.output_pins(n)[0]


br = g.branch()
chain(aw, br)
eq = g.pure(KML + 'EqualEqual_ObjectObject')
g.getv('AnimIdleR', eq, 'A')
dg, dpin = stage_get(g, 'CoreHoldDimFBs')
link(dg, dpin, eq, 'B')
link(eq, 'ReturnValue', br, 'Condition')
hg, hpin = stage_get(g, 'CoreHoldFBs')
s1 = g.set('AnimIdleR')
link(br, 'then', s1, 'execute')
link(hg, hpin, s1, 'AnimIdleR')
s2 = g.set('AnimIdleL')
chain(s1, s2)
link(hg, hpin, s2, 'AnimIdleL')
ag, apin = stage_get(g, 'CoreAwakenFBs')
pl = g.call(BASE + '.PlayAnim', Loop=False, Restart=True)
chain(s2, pl)
link(ag, apin, pl, 'Right')
link(ag, apin, pl, 'Left')
l2 = g.set('AnimLockUntil')
chain(pl, l2)
ad = g.pure(KML + 'Add_DoubleDouble', B=0.5)
link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', ad, 'A')
link(ad, 'ReturnValue', l2, 'AnimLockUntil')

# Evt_CoreAwakenEnd
g = GB(ev, q.x, q.y + 1800)
ae = ev.add_custom_event_node('Evt_CoreAwakenEnd')
ae.set_node_pos(u.IntPoint(int(q.x - 340), int(q.y + 1800)))
link(ae, 'OutputDelegate', tm2, 'Delegate')
hg2, hpin2 = stage_get(g, 'CoreHoldFBs')
r1 = g.set('AnimHitR')
chain(ae, r1)
link(hg2, hpin2, r1, 'AnimHitR')
r2 = g.set('AnimHitL')
chain(r1, r2)
link(hg2, hpin2, r2, 'AnimHitL')
done.append('stun: AnimHit None, Evt_CoreAwaken at (WaveInterval + WavePrePause - 0.5), Evt_CoreAwakenEnd at the stun end')

bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
c = u.get_default_object(B.generated_class(core))
c.set_editor_property('CoreWaveDimFBs', waves)
c.set_editor_property('CoreHoldDimFBs', holds)
c.set_editor_property('CoreAwakenFBs', awakes)
need(A.save_loaded_asset(core, False), 'save core')
done.append(f"CDO arrays {len(c.get_editor_property('CoreWaveDimFBs'))}/{len(c.get_editor_property('CoreHoldDimFBs'))}/"
            f"{len(c.get_editor_property('CoreAwakenFBs'))}, stun {c.get_editor_property('WaveInterval') + c.get_editor_property('WavePrePause')}s")
done.append('backup ' + str(bk))
u.log_warning('[CoreStunGlow] DONE\n' + '\n'.join(done))
