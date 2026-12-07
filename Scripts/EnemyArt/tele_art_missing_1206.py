"""Unreal Editor Python (headless), 2026-12-06 user '일반 늑대 도약에 전조원이 안보여' + '다른 것들도 전수조사해서 없으면 만들어'.
Survey (Saved/Probe/teleaudit.txt): mob attacks whose telegraph was switched off on 12-03 because no picture existed:
  BP_Wolf Leap (circle at the landing point, LeapLandRadius 80 -> key S_80_0), BP_Blue/Green/purple_Slime Dash (line 800 x 40 ->
  the existing arrow-path art), BP_Ork_Shaman Wind (line width TornadoRadius x 2 = 240 > ArtMaxWidth 40 -> the wide-line art,
  which was the wolf-boss box B_2_3 for every owner).
Art (ArtSource/.../TelegraphPixel_20261204/Build_Telegraphs_v2.py, mob style, existing PNGs unchanged):
  Tele_Circle_R80 (6 frames) and Tele_Box_W200_L1600 (mob wide path, same base size as the wolf B_2_3 -> same scaling).
Changes:
  1 import both into /Game/Game/Art/Characters/Enemies/_Shared/Telegraph
  2 BP_EnemyTelegraph (+ BP_BossTelegraph CDO copy) ArtKeys/ArtFBs += S_80_0 -> FB_Tele_Circle_R80
  3 BP_EnemyBase.ShowLineTelegraph: the spawned line gets Owner = self (was empty)
  4 BP_EnemyTelegraphLine: new MobWideFB; wide branch: owner object name contains 'BP_Boss_' -> WideFB (wolf dash, unchanged),
    otherwise WideFB = MobWideFB on that line before the art spawns
  5 bShowTelegraph true: BP_Wolf Leap, 3 slimes Dash, BP_Ork_Shaman Wind (and BP_Orc_Shaman_C if it has its own Wind entry)
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[TeleMissing]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
SRC = P / 'ArtSource/Characters/Enemies/Production/TelegraphPixel_20261204'
DST = '/Game/Game/Art/Characters/Enemies/_Shared/Telegraph'
KSTR = '/Script/Engine.KismetStringLibrary.'
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
REL = ['Base/BP_EnemyBase', 'Base/BP_EnemyTelegraph', 'Base/BP_BossTelegraph', 'Base/BP_EnemyTelegraphLine', 'Ch1/BP_Wolf',
       'Ch1/BP_Blue_Slime', 'Ch2/BP_Green_Slime', 'Ch3/BP_purple_Slime', 'Ch2/BP_Ork_Shaman', 'Ch3/BP_Orc_Shaman_C']
bk = P / ('Saved/TeleMissingBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in REL:
    f = P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset'
    if f.exists():
        shutil.copy2(f, bk)
done = []


def save(bp, nm):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), nm + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + nm)


# ---------------------------------------------------------------- 1 import
ref = u.load_asset(DST + '/SPR_Tele_Circle_R288_00')
MAT = ref.get_editor_property('default_material')
man = json.loads((SRC / 'Telegraph_Manifest_v2.json').read_text(encoding='utf-8'))
FB = {}
for name in ('Tele_Circle_R80', 'Tele_Box_W200_L1600'):
    m = man[name]
    w, h = m['size']
    keys = []
    for i in range(m['frames']):
        nm = f'{name}_{i:02}'
        task = u.AssetImportTask()
        for k, v in (('filename', str(SRC / name / f'{nm}.png')), ('destination_path', DST), ('destination_name', 'T_' + nm),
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
        sp = f'{DST}/SPR_{nm}'
        spr = u.load_asset(sp) if A.does_asset_exist(sp) else T.create_asset('SPR_' + nm, DST, u.PaperSprite, u.PaperSpriteFactory())
        for k, v in (('source_texture', tex), ('source_uv', u.Vector2D(0, 0)), ('source_dimension', u.Vector2D(w, h)),
                     ('pixels_per_unreal_unit', 0.32), ('sprite_collision_domain', u.SpriteCollisionMode.NONE),
                     ('default_material', MAT), ('pivot_mode', u.SpritePivotMode.CUSTOM),
                     ('custom_pivot_point', u.Vector2D(m['pivot'][0], m['pivot'][1]))):
            spr.set_editor_property(k, v)
        A.save_loaded_asset(spr, False)
        kf = u.PaperFlipbookKeyFrame()
        kf.set_editor_property('sprite', spr)
        kf.set_editor_property('frame_run', int(m['frame_run'][i]))
        keys.append(kf)
    fp = f'{DST}/FB_{name}'
    fb = u.load_asset(fp) if A.does_asset_exist(fp) else T.create_asset('FB_' + name, DST, u.PaperFlipbook, u.PaperFlipbookFactory())
    fb.set_editor_property('frames_per_second', float(m['fps']))
    fb.set_editor_property('key_frames', keys)
    try:
        fb.set_editor_property('default_material', MAT)
    except Exception:
        pass
    need(A.save_loaded_asset(fb, False), 'save fb ' + name)
    FB[name] = fb
done.append('imported ' + ', '.join(f'{k} {v.get_total_duration():.2f}s' for k, v in FB.items()))

# ---------------------------------------------------------------- 2 circle key
for r in ('Base/BP_EnemyTelegraph', 'Base/BP_BossTelegraph'):
    bp = bb.load(BPS + r)
    c = u.get_default_object(B.generated_class(bp))
    ak, af = [str(x) for x in c.get_editor_property('ArtKeys')], list(c.get_editor_property('ArtFBs'))
    need(len(ak) == len(af), r + ' key/fb count')
    if 'S_80_0' not in ak:
        ak.append('S_80_0')
        af.append(FB['Tele_Circle_R80'])
        c.set_editor_property('ArtKeys', ak)
        c.set_editor_property('ArtFBs', af)
    save(bp, r)
    done.append(f'{r} ArtKeys {len(ak)} (+S_80_0)')

# ---------------------------------------------------------------- 3 line owner
eb = bb.load(BPS + 'Base/BP_EnemyBase')
ed = bb.graph(eb, 'ShowLineTelegraph')
sp = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass']
need(len(sp) == 1, 'line spawn')
if not bb.pin(sp[0], 'Owner').list_connected_pins():
    g = GB(ed, sp[0].get_node_pos().x - 250, sp[0].get_node_pos().y + 300)
    link(g.self_(), 'self', sp[0], 'Owner')
save(eb, 'BP_EnemyBase')
done.append('ShowLineTelegraph Owner = self')

# ---------------------------------------------------------------- 4 mob wide art
lb = bb.load(BPS + 'Base/BP_EnemyTelegraphLine')
ev = G.get_graph_editor(B.find_event_graph(lb))
FBT = B.get_object_reference_type(u.PaperFlipbook.static_class())
bb.add_var(lb, ev, 'MobWideFB', FBT, '', 'Art', editable=True)
B.compile_blueprint(lb)
ev = G.get_graph_editor(B.find_event_graph(lb))
wide = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass'
        and any(t(q.get_owning_node()) == 'GetWideFB' for q in bb.pin(n, 'LoopFB').list_connected_pins())]
need(len(wide) == 1, 'wide spawn ' + str(len(wide)))
wide = wide[0]
ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(wide, 'execute').list_connected_pins()]
need(len(ins) == 1 and t(ins[0][0]) == 'Branch', 'wide spawn input')
need(not any(t(n) == 'SetWideFB' for n in ev.list_all_nodes()), 'already wired')
bb.pin(wide, 'execute').break_pin_links()
p = wide.get_node_pos()
g = GB(ev, p.x - 700, p.y + 500)
br = g.branch()
link(ins[0][0], ins[0][1], br, 'execute')
own = g.pure('/Script/Engine.Actor.GetOwner')
link(g.self_(), 'self', own, 'self')
on = g.pure(KSL + 'GetObjectName')
link(own, 'ReturnValue', on, 'Object')
ct = g.pure(KSTR + 'Contains', SubString='BP_Boss_', bUseCase=True, bSearchFromEnd=False)
link(on, 'ReturnValue', ct, 'SearchIn')
link(ct, 'ReturnValue', br, 'Condition')
link(br, 'then', wide, 'execute')
sw = g.set('WideFB')
link(br, 'else', sw, 'execute')
g.getv('MobWideFB', sw, 'WideFB')
chain(sw, wide, 'then', 'execute')
B.compile_blueprint(lb)
u.get_default_object(B.generated_class(lb)).set_editor_property('MobWideFB', FB['Tele_Box_W200_L1600'])
save(lb, 'BP_EnemyTelegraphLine')
lf = u.load_asset(BPS + 'Base/BP_EnemyTelegraphLineFan')
if lf:
    B.compile_blueprint(lf)
    A.save_loaded_asset(lf, False)
done.append('Line: owner BP_Boss_* -> WideFB, else MobWideFB (Tele_Box_W200_L1600)')

# ---------------------------------------------------------------- 5 telegraphs on
ON = {'Ch1/BP_Wolf': 'Leap', 'Ch1/BP_Blue_Slime': 'Dash', 'Ch2/BP_Green_Slime': 'Dash', 'Ch3/BP_purple_Slime': 'Dash',
      'Ch2/BP_Ork_Shaman': 'Wind', 'Ch3/BP_Orc_Shaman_C': 'Wind'}
for r, aid in ON.items():
    bp = bb.load(BPS + r)
    if not bp or not isinstance(bp, u.Blueprint):
        done.append(f'{r} not a blueprint asset - skipped')
        continue
    c = u.get_default_object(B.generated_class(bp))
    atks = list(c.get_editor_property('Attacks'))
    hit = 0
    for a in atks:
        if str(a.get_editor_property('AttackId')) == aid:
            a.set_editor_property('bShowTelegraph', True)
            hit += 1
    if not hit:
        done.append(f'{r} has no own {aid} entry')
        continue
    c.set_editor_property('Attacks', atks)
    save(bp, r)
    done.append(f'{r} {aid} bShowTelegraph -> True')
done.append('backup ' + str(bk))
u.log_warning('[TeleMissing] DONE\n' + '\n'.join(done))
