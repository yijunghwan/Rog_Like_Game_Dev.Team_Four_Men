"""Unreal Editor Python (editor closed), 2026-12-03 user '아서 2페이즈 변신할 때 주위에 오오라 같은게 느껴지는 이펙트 넣어줘
밀칠 때도 에너지가 퍼지면서 밀치는 느낌이 날 수 있는 식으로'.
Art: ArtSource/Characters/Enemies/Production/ArthurTransformAura_20261203 (Build_Aura.py, Aura_Manifest.json, 32 px = 1 m).
 1 Import the 9 clips -> /Game/Game/Art/Characters/Enemies/Final/Arthur/FX/P2/FB_Arthur_<clip minus 'P2_' prefix -> P2_...>
   (T_/SPR_/FB_, nearest, ppu 0.32, pivot from the manifest, material = the existing Arthur P2 SafeImpactWorld sprite's).
 2 BP_Boss_Arthur transform start (the K2_SetTimerDelegate that arms Evt_P2Knock, right after Set AnimLockUntil):
   -> SpawnBodyFX(AuraBackStart / AuraBack / AuraBackEnd, Life = Phase2GroggyTime - 0.4, Depth -0.6, behind the body)
   -> SpawnBodyFX(LoopFB AuraFront sparks, Life = Phase2GroggyTime, Depth +0.6)
   -> SpawnGroundFX(AuraWorldStart / AuraWorld / AuraWorldEnd, Life = Phase2GroggyTime - 0.4, at Arthur) -> original chain.
 3 Evt_P2Knock: the white SafeImpactWorld ground burst -> KnockWaveWorld (energy wave spreading out, scale 1 = about 6.6 m),
   plus SpawnBodyFX(KnockBurst, Depth +0.8) after it. Knock timing / force / immunity check unchanged.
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

bb.TAG[0] = '[ArthurAura]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
SRC = P / 'ArtSource/Characters/Enemies/Production/ArthurTransformAura_20261203'
DST = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/P2'
bk = P / ('Saved/ArthurAuraBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


# ---------------------------------------------------------------- 1 import
ref = u.load_asset(DST + '/FB_Arthur_P2_SafeImpactWorld')
MAT = ref.get_editor_property('key_frames')[0].get_editor_property('sprite').get_editor_property('default_material')
need(MAT, 'material')
man = json.loads((SRC / 'Aura_Manifest.json').read_text(encoding='utf-8'))
FB = {}
for name, m in man.items():
    asset = 'Arthur_' + name                       # Arthur_P2_TransformAuraBack ...
    w, h = m['size']
    pvx, pvy = m['pivot']
    keys = []
    for i in range(m['frames']):
        nm = f'{asset}_{i:02}'
        task = u.AssetImportTask()
        for k, v in (('filename', str(SRC / name / f'{name}_{i:02}.png')), ('destination_path', DST), ('destination_name', 'T_' + nm),
                     ('automated', True), ('replace_existing', True), ('save', False)):
            task.set_editor_property(k, v)
        T.import_asset_tasks([task])
        tex = u.load_asset(f'{DST}/T_{nm}')
        need(tex, nm)
        for k, v in (('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                     ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D),
                     ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON), ('srgb', True)):
            tex.set_editor_property(k, v)
        A.save_loaded_asset(tex, False)
        sp_path = f'{DST}/SPR_{nm}'
        spr = u.load_asset(sp_path) if A.does_asset_exist(sp_path) else T.create_asset('SPR_' + nm, DST, u.PaperSprite, u.PaperSpriteFactory())
        for k, v in (('source_texture', tex), ('source_uv', u.Vector2D(0, 0)), ('source_dimension', u.Vector2D(w, h)),
                     ('pixels_per_unreal_unit', 0.32), ('sprite_collision_domain', u.SpriteCollisionMode.NONE),
                     ('default_material', MAT), ('pivot_mode', u.SpritePivotMode.CUSTOM),
                     ('custom_pivot_point', u.Vector2D(pvx, pvy))):
            spr.set_editor_property(k, v)
        A.save_loaded_asset(spr, False)
        kf = u.PaperFlipbookKeyFrame()
        kf.set_editor_property('sprite', spr)
        kf.set_editor_property('frame_run', int(m['frame_run'][i]))
        keys.append(kf)
    fp = f'{DST}/FB_{asset}'
    fb = u.load_asset(fp) if A.does_asset_exist(fp) else T.create_asset('FB_' + asset, DST, u.PaperFlipbook, u.PaperFlipbookFactory())
    fb.set_editor_property('frames_per_second', float(m['fps']))
    fb.set_editor_property('key_frames', keys)
    try:
        fb.set_editor_property('default_material', MAT)
    except Exception:
        pass
    need(A.save_loaded_asset(fb, False), 'save ' + asset)
    FB[name[3:]] = fb                              # key without 'P2_'
    done.append(f'{asset} {m["frames"]}f {fb.get_total_duration():.2f}s')

# ---------------------------------------------------------------- 2 transform aura
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
EB = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
ev = G.get_graph_editor(B.find_event_graph(art))
need(not any(t(n) in ('SpawnBodyFX', 'SpawnGroundFX') and 'TransformAura' in str(bb.pin(n, 'LoopFB').get_pin_value())
             for n in ev.list_all_nodes() if bb.has_pin(n, 'LoopFB')), 'already built')
kev = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_P2Knock']
need(len(kev) == 1, 'Evt_P2Knock')
kev = kev[0]
tms = [q.get_owning_node() for q in bb.pin(kev, 'OutputDelegate', True).list_connected_pins() if t(q.get_owning_node()) == 'SetTimerbyEvent']
if not tms:
    tms = [q.get_owning_node() for q in bb.pin(kev, 'OutputDelegate', True).list_connected_pins()]
need(len(tms) == 1, 'knock timer ' + str([t(x) for x in tms]))
tm = tms[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tm, 'then', True).list_connected_pins()]
bb.pin(tm, 'then', True).break_pin_links()
g = GB(ev, tm.get_node_pos().x + 200, tm.get_node_pos().y - 700)


def life(minus):
    s = g.pure(KML + 'Subtract_DoubleDouble', B=minus)
    g.getv('Phase2GroggyTime', s, 'A')
    return s


b1 = g.call(EB + '.SpawnBodyFX', StartFB=FB['TransformAuraBackStart'], LoopFB=FB['TransformAuraBack'], EndFB=FB['TransformAuraBackEnd'],
            Scale=1.0, OffsetX=0.0, OffsetY=0.0, Depth=-0.6)
link(life(0.4), 'ReturnValue', b1, 'Life')
chain(tm, b1)
b2 = g.call(EB + '.SpawnBodyFX', LoopFB=FB['TransformAuraFront'], Scale=1.0, OffsetX=0.0, OffsetY=0.0, Depth=0.6)
link(life(0.0), 'ReturnValue', b2, 'Life')
chain(b1, b2)
gf = g.call(EB + '.SpawnGroundFX', StartFB=FB['TransformAuraWorldStart'], LoopFB=FB['TransformAuraWorld'], EndFB=FB['TransformAuraWorldEnd'],
            Scale=1.0, StretchY=1.0, Direction='1,0,0')
link(life(0.4), 'ReturnValue', gf, 'Life')
me = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', me, 'self')
link(me, 'ReturnValue', gf, 'Location')
chain(b2, gf)
for n, pn in nxt:
    link(gf, 'then', n, pn)
done.append('transform aura (body back / front sparks / ground ring)')

# ---------------------------------------------------------------- 3 knock wave
fxn = [n for n in ev.list_all_nodes() if t(n) == 'SpawnGroundFX' and 'SafeImpactWorld' in str(bb.pin(n, 'StartFB').get_pin_value())
       and any(t(q.get_owning_node()) == 'LaunchCharacter' for q in bb.pin(n, 'execute').list_connected_pins())]
need(len(fxn) == 1, 'knock fx ' + str(len(fxn)))
fxn = fxn[0]
lit(fxn, 'StartFB', FB['KnockWaveWorld'])
lit(fxn, 'Scale', 1.0)
lit(fxn, 'StretchY', 1.0)
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(fxn, 'then', True).list_connected_pins()]
bb.pin(fxn, 'then', True).break_pin_links()
g = GB(ev, fxn.get_node_pos().x + 200, fxn.get_node_pos().y + 400)
kb = g.call(EB + '.SpawnBodyFX', StartFB=FB['KnockBurst'], Life=0.0, Scale=1.0, OffsetX=0.0, OffsetY=0.0, Depth=0.8)
chain(fxn, kb)
for n, pn in nxt:
    link(kb, 'then', n, pn)
done.append('knock: SafeImpactWorld -> KnockWaveWorld + KnockBurst')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save')
u.log_warning('[ArthurAura] ' + ' | '.join(done) + f' backup {bk}')
