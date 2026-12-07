"""Unreal Editor Python (headless), 2026-12-06 user '검흔 디자인 너가 일체형으로 () ...' + '전조를 실선하고 두꺼운 면이 2개있는데
실선만 남기고 색을 공격이랑 통일해서 적용해봐'.
Source: ArtSource/Characters/Enemies/Production/ArthurSlashLens_20261206 (build_lens.py / build_runtime.py).
 * import FX/P{1,2}: T/SPR_Arthur_P{n}_SlashLens_00..10 (896x64, pivot 448,32) -> FB_Arthur_P{n}_SlashLensWorld (run 8, fps 100)
                     T/SPR_Arthur_P{n}_SlashWarnLine_00..11 (128x64, pivot 64,32) -> FB_Arthur_P{n}_SlashWarnLineWorld (run 6)
   sprite settings copied from the current GridActiveCut / GridWarningWorld sprites (ppu 0.32, material).
 * BP_Boss_Arthur Evt_SlashLine: PhaseFB(warn) -> SlashWarnLine, PhaseFB(active) -> SlashLens, SetBeamArtPx ActivePxX 32 -> 896
   (one picture over the 28 m line instead of a 1 m period stretched). Old assets kept."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, need
import unreal as u
bb.TAG[0] = '[ArthurSlashLens]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
SRC = P / 'ArtSource/Characters/Enemies/Production/ArthurSlashLens_20261206'
FX = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
bk = P / ('Saved/ArthurSlashLensBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
done = []
FB = {}


def build(ph, kind, n, size, run, ref_sprite):
    dst = FX + ph
    ref = u.load_asset(ref_sprite)
    mat = ref.get_editor_property('default_material')
    ppu = ref.get_editor_property('pixels_per_unreal_unit')
    keys = []
    for i in range(n):
        nm = f'Arthur_{ph}_{kind}_{i:02}'
        sub = 'Lens' if kind == 'SlashLens' else 'WarnLine'
        task = u.AssetImportTask()
        for k, v in (('filename', str(SRC / sub / ph / f'{nm}.png')), ('destination_path', dst), ('destination_name', 'T_' + nm),
                     ('automated', True), ('replace_existing', True), ('save', False)):
            task.set_editor_property(k, v)
        T.import_asset_tasks([task])
        tex = u.load_asset(f'{dst}/T_{nm}')
        need(tex, nm)
        for k, v in (('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                     ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D),
                     ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON), ('srgb', True)):
            tex.set_editor_property(k, v)
        A.save_loaded_asset(tex, False)
        sp = f'{dst}/SPR_{nm}'
        spr = u.load_asset(sp) if A.does_asset_exist(sp) else T.create_asset('SPR_' + nm, dst, u.PaperSprite, u.PaperSpriteFactory())
        for k, v in (('source_texture', tex), ('source_uv', u.Vector2D(0, 0)), ('source_dimension', u.Vector2D(*size)),
                     ('pixels_per_unreal_unit', ppu), ('sprite_collision_domain', u.SpriteCollisionMode.NONE),
                     ('default_material', mat), ('pivot_mode', u.SpritePivotMode.CUSTOM),
                     ('custom_pivot_point', u.Vector2D(size[0] / 2, size[1] / 2))):
            spr.set_editor_property(k, v)
        A.save_loaded_asset(spr, False)
        kf = u.PaperFlipbookKeyFrame()
        kf.set_editor_property('sprite', spr)
        kf.set_editor_property('frame_run', run)
        keys.append(kf)
    fname = f'FB_Arthur_{ph}_{kind}World'
    fp = f'{dst}/{fname}'
    fb = u.load_asset(fp) if A.does_asset_exist(fp) else T.create_asset(fname, dst, u.PaperFlipbook, u.PaperFlipbookFactory())
    fb.set_editor_property('frames_per_second', 100.0)
    fb.set_editor_property('key_frames', keys)
    try:
        fb.set_editor_property('default_material', mat)
    except Exception:
        pass
    need(A.save_loaded_asset(fb, False), 'save ' + fname)
    done.append(f'{fname} {n} frames {fb.get_total_duration():.2f}s')
    return fb


for ph in ('P1', 'P2'):
    FB[(ph, 'lens')] = build(ph, 'SlashLens', 11, (896, 64), 8, f'{FX}{ph}/SPR_Arthur_{ph}_GridActiveCut_00')
    FB[(ph, 'warn')] = build(ph, 'SlashWarnLine', 12, (128, 64), 6, f'{FX}{ph}/SPR_Arthur_{ph}_GridWarningWorld_00')

ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
sl = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_SlashLine']
need(len(sl) == 1, 'Evt_SlashLine')
setart = []
seen, stack = set(), [sl[0]]
while stack:
    n = stack.pop()
    if n.get_name() in seen:
        continue
    seen.add(n.get_name())
    if t(n) == 'SetBeamArtPx':
        setart.append(n)
    for p in n.list_all_pins():
        if not n.find_input_pin(str(p.get_pin_name())).is_valid():
            for q in p.list_connected_pins():
                stack.append(q.get_owning_node())
need(len(setart) == 1, 'SetBeamArtPx in Evt_SlashLine ' + str(len(setart)))
sa = setart[0]
for pin_name, kind in (('Warn', 'warn'), ('Active', 'lens')):
    src = bb.pin(sa, pin_name).list_connected_pins()
    need(len(src) == 1 and t(src[0].get_owning_node()) == 'PhaseFB', pin_name + ' source')
    pf = src[0].get_owning_node()
    old = [str(bb.pin(pf, x).get_pin_value()).split('.')[-1] for x in ('P1', 'P2')]
    bb.lit(pf, 'P1', FB[('P1', kind)])
    bb.lit(pf, 'P2', FB[('P2', kind)])
    done.append(f'{pin_name} PhaseFB {old} -> {FB[("P1", kind)].get_name()}/{FB[("P2", kind)].get_name()}')
done.append(f"ActivePxX {bb.pin(sa, 'ActivePxX').get_pin_value()} -> 896")
bb.lit(sa, 'ActivePxX', 896.0)
bb.check_pending()
B.compile_blueprint(ar)
need(not bb.errors(ar), 'errors ' + str(bb.errors(ar)))
need(A.save_loaded_asset(ar, False), 'save arthur')
done.append('backup ' + str(bk))
u.log_warning('[ArthurSlashLens] DONE\n' + '\n'.join(done))
