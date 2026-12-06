"""Unreal Editor Python (editor closed), 2026-12-04 전조 그림 2판 연결.
User: '엔진에서 제작한거로 쓰는거는 다 그림으로' / '테두리 다른색 강조 빼' / '보스들은 고유한 디자인으로' /
      '원거리 공격 선 단색, 방향만, 길이 맞출 필요 없음' / '화살표 표시는 색 달라도 된다'.
Art: ArtSource/Characters/Enemies/Production/TelegraphPixel_20261204 (Build_Telegraphs_v2.py, Telegraph_Manifest_v2.json).
 1 Import: mob Tele_* -> _Shared/Telegraph (replace v1 FB_Tele_*, stale v1 frame sprites/textures deleted), boss BossTele_* ->
   _Shared/Telegraph/Boss.
 2 BP_EnemyLoopFX: new function PlayOnceAtRate(Rate) = FX.SetPlayRate(Rate) + SetLooping(false) (holds the last frame).
 3 BP_EnemyTelegraph (sector / circle): the art now plays as LoopFB + PlayOnceAtRate(art length / Duration) -> the fill ends exactly
   when the telegraph ends (v1 had fixed frame times). Boss keys added: S_354_40 wolf bite, S_240_0 wolf leap, S_1200_30 ork earth.
 4 (cast nodes are not offered to the commandlet) -> boss art table on BP_BossTelegraph: BossArtKeys "<boss class>|<key>" / BossArtFBs.
 5 BP_BossTelegraph: end of BeginPlay -> old art (parent key hit) destroyed, Plane visible -> boss = class part of GetObjectName(GetActorOfClass(BP_BossBase))
   -> boss class name + key: circle 'C[G]_k' (R step 75*2^k, k 0..3), ring 'R<round(In/R*10)>_k' (k 0..4), box 'B_j_k' (W step 50*2^j, j 0..3;
   L step 200*2^k, k 0..5); G = green TeleColor (ork wind / arthur safe zone). Found -> LoopFX(LoopFB, Life Duration, FXScale =
   size / step, StretchY = box width correction, Direction Facing) + PlayOnceAtRate, attached, Plane hidden. Not found -> the
   material plane stays (fallback).
 6 BP_EnemyTelegraphLine: Width > ArtMaxWidth (wolf dash 160) -> WideFB (wolf B_2_3, base 1600 x 200) scaled to Length / Width.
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

bb.TAG[0] = '[TeleArt2]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
SRC = P / 'ArtSource/Characters/Enemies/Production/TelegraphPixel_20261204'
DST = '/Game/Game/Art/Characters/Enemies/_Shared/Telegraph'
DSTB = DST + '/Boss'
KSTR = '/Script/Engine.KismetStringLibrary.'
P2D = '/Script/Paper2D.'
ACT = '/Script/Engine.Actor.'
STYLE_BP = {'Wolf': 'Ch1/BP_Boss_Wolf', 'Ork': 'Ch2/BP_Boss_OrkLord', 'Core': 'Ch3/BP_Boss_DungeonCore', 'Arthur': 'Final/BP_Boss_Arthur'}
bk = P / ('Saved/TeleArt2Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
REL = ['Base/BP_EnemyLoopFX', 'Base/BP_EnemyTelegraph', 'Base/BP_BossTelegraph', 'Base/BP_EnemyTelegraphLine', 'Base/BP_BossBase'] + list(STYLE_BP.values())
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


def step(s):
    u.log_warning('[TeleArt2] step ' + s)


# ---------------------------------------------------------------- 1 import
ref = u.load_asset('/Game/Game/Art/Characters/Enemies/Ch2/GreenSlime/FX/SPR_GreenSlime_AcidLoopWorld_00')
MAT = ref.get_editor_property('default_material') if ref else None
MAT = MAT or u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
man = json.loads((SRC / 'Telegraph_Manifest_v2.json').read_text(encoding='utf-8'))
FB = {}
for name, m in man.items():
    dst = DSTB if name.startswith('BossTele_') else DST
    keys = []
    w, h = m['size']
    pvx, pvy = m['pivot']
    for i in range(m['frames']):
        nm = f'{name}_{i:02}'
        task = u.AssetImportTask()
        for k, v in (('filename', str(SRC / name / f'{nm}.png')), ('destination_path', dst), ('destination_name', 'T_' + nm),
                     ('automated', True), ('replace_existing', True), ('save', False)):
            task.set_editor_property(k, v)
        T.import_asset_tasks([task])
        tex = u.load_asset(f'{dst}/T_{nm}')
        need(tex, nm)
        for k, v in (('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                     ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D),
                     ('compression_settings', u.TextureCompressionSettings.TC_BC7 if dst == DSTB else u.TextureCompressionSettings.TC_EDITOR_ICON),
                     ('srgb', True)):
            tex.set_editor_property(k, v)
        A.save_loaded_asset(tex, False)
        sp_path = f'{dst}/SPR_{nm}'
        spr = u.load_asset(sp_path) if A.does_asset_exist(sp_path) else T.create_asset('SPR_' + nm, dst, u.PaperSprite, u.PaperSpriteFactory())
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
    fp = f'{dst}/FB_{name}'
    fb = u.load_asset(fp) if A.does_asset_exist(fp) else T.create_asset('FB_' + name, dst, u.PaperFlipbook, u.PaperFlipbookFactory())
    fb.set_editor_property('frames_per_second', float(m['fps']))
    fb.set_editor_property('key_frames', keys)
    try:
        fb.set_editor_property('default_material', MAT)
    except Exception:
        pass
    A.save_loaded_asset(fb, False)
    FB[name] = fb
    # stale v1 frames (v1 had 8 frames)
    for i in range(m['frames'], 8):
        for pre in ('SPR_', 'T_'):
            sp = f'{dst}/{pre}{name}_{i:02}'
            if A.does_asset_exist(sp):
                A.delete_asset(sp)
done.append(f'imported {len(FB)} flipbooks')
step('import ok')

# ---------------------------------------------------------------- 2 LoopFX.PlayOnceAtRate
LFX = bb.load(BPS + 'Base/BP_EnemyLoopFX')
LFXC = B.generated_class(LFX)
LFXP = bb.cls_path(LFX)
FBT = B.get_object_reference_type(u.PaperFlipbook.static_class())
if not G.get_graph_editor_by_name(LFX, 'PlayOnceAtRate'):
    bb.new_function(LFX, 'PlayOnceAtRate', (('Rate', bb.T('real')),), ())
    B.compile_blueprint(LFX)
    ed = bb.graph(LFX, 'PlayOnceAtRate')
    g = GB(ed, 0, 0)
    en = g._place(bb.entry_of(ed), True)
    sr = g.call(P2D + 'PaperFlipbookComponent.SetPlayRate')
    chain(en, sr)
    g.getv('FX', sr, 'self')
    link(en, 'Rate', sr, 'NewRate')
    sl = g.call(P2D + 'PaperFlipbookComponent.SetLooping', bNewLooping=False)
    chain(sr, sl)
    g.getv('FX', sl, 'self')
    save(LFX)
done.append('LoopFX.PlayOnceAtRate')
step('loopfx ok')


def rate_call(g, prev, prev_pin, fx_node, fb_src, fb_pin, dur_src):
    """fx.PlayOnceAtRate(FB.GetTotalDuration / max(Duration, 0.05)); returns the call node."""
    td = g.pure(P2D + 'PaperFlipbook.GetTotalDuration')
    link(fb_src, fb_pin, td, 'self')
    mx = g.pure(KML + 'FMax', B=0.05)
    link(dur_src[0], dur_src[1], mx, 'A')
    dv = g.pure(KML + 'Divide_DoubleDouble')
    link(td, 'ReturnValue', dv, 'A')
    link(mx, 'ReturnValue', dv, 'B')
    c = g.call(LFXP + '.PlayOnceAtRate')
    link(prev, prev_pin, c, 'execute')
    link(fx_node, 'ReturnValue', c, 'self')
    link(dv, 'ReturnValue', c, 'Rate')
    return c


def spawn_fx(g, prev, prev_pin, fb_src, fb_pin, scale_src, stretch_src):
    """SpawnActor LoopFX(LoopFB, Life = Duration, FXScale, StretchY, Direction = Facing) at self -> rate -> ArtActor -> attach -> hide."""
    sp = g.spawn(LFXC)
    link(prev, prev_pin, sp, 'execute')
    link(fb_src, fb_pin, sp, 'LoopFB')
    g.getv('Duration', sp, 'Life')
    for pin_, src in (('FXScale', scale_src), ('StretchY', stretch_src)):
        if isinstance(src, tuple):
            link(src[0], src[1], sp, pin_)
        else:
            lit(sp, pin_, src)
    g.getv('Facing', sp, 'Direction')
    tr = g.pure(KML + 'MakeTransform')
    loc = g.pure(ACT + 'K2_GetActorLocation')
    link(g.self_(), 'self', loc, 'self')
    link(loc, 'ReturnValue', tr, 'Location')
    link(tr, 'ReturnValue', sp, 'SpawnTransform')
    dur = g.get('Duration')
    rc = rate_call(g, sp, 'then', sp, fb_src, fb_pin, (dur, 'Duration'))
    sa = g.set('ArtActor')
    link(sp, 'ReturnValue', sa, 'ArtActor')
    chain(rc, sa)
    at = g.call(ACT + 'K2_AttachToActor', LocationRule='KeepWorld', RotationRule='KeepWorld', ScaleRule='KeepWorld',
                bWeldSimulatedBodies=False)
    link(sp, 'ReturnValue', at, 'self')
    link(g.self_(), 'self', at, 'ParentActor')
    chain(sa, at)
    hv = g.call('/Script/Engine.SceneComponent.SetVisibility', bNewVisibility=False, bPropagateToChildren=False)
    g.getv('Plane', hv, 'self')
    chain(at, hv)
    return hv


def art_spawn_node(ed):
    m = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass' and 'LoopFX' in t(n)]
    need(len(m) == 1, f'art spawn nodes {len(m)}')
    return m[0]


# ---------------------------------------------------------------- 3 BP_EnemyTelegraph: LoopFB + rate, boss sector keys
tel = bb.load(BPS + 'Base/BP_EnemyTelegraph')
ev = G.get_graph_editor(B.find_event_graph(tel))
sp = art_spawn_node(ev)
src = list(bb.pin(sp, 'StartFB').list_connected_pins())
if src:
    fb_src = (src[0].get_owning_node(), str(src[0].get_pin_name()))
    bb.pin(sp, 'StartFB').break_pin_links()
    link(fb_src[0], fb_src[1], sp, 'LoopFB')
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sp, 'then', True).list_connected_pins()]
    bb.pin(sp, 'then', True).break_pin_links()
    p = sp.get_node_pos()
    g = GB(ev, p.x + 150, p.y + 420)
    dur = g.get('Duration')
    rc = rate_call(g, sp, 'then', sp, fb_src[0], fb_src[1], (dur, 'Duration'))
    for o, op in nxt:
        link(rc, 'then', o, op)
    B.compile_blueprint(tel)
c = u.get_default_object(B.generated_class(tel))
ak, af = list(c.get_editor_property('ArtKeys')), list(c.get_editor_property('ArtFBs'))
for name, fb in FB.items():
    mm = re.match(r'BossTele_\w+?_S_(\d+)_(\d+)$', name)
    if mm:
        key = f'S_{mm.group(1)}_{mm.group(2)}'
        if key in ak:
            af[ak.index(key)] = fb
        else:
            ak.append(key)
            af.append(fb)
c.set_editor_property('ArtKeys', ak)
c.set_editor_property('ArtFBs', af)
save(tel)
done.append(f'EnemyTelegraph rate + keys {ak}')
step('enemy telegraph ok')

# ---------------------------------------------------------------- 5 BP_BossTelegraph
base = bb.load(BPS + 'Base/BP_BossBase')
bt = bb.load(BPS + 'Base/BP_BossTelegraph')
ev = G.get_graph_editor(B.find_event_graph(bt))
bb.add_var(bt, ev, 'BossArtKeys', B.get_array_type(bb.T('string')), '', 'Art', editable=True)
bb.add_var(bt, ev, 'BossArtFBs', B.get_array_type(FBT), '', 'Art', editable=True)
B.compile_blueprint(bt)
ev = G.get_graph_editor(B.find_event_graph(bt))
ls = [n for n in ev.list_all_nodes() if t(n) == 'SetLifeSpan']
need(len(ls) == 1, 'boss tele SetLifeSpan')
ls = ls[0]
need(not list(bb.pin(ls, 'then', True).list_connected_pins()), 'SetLifeSpan already continued')
p = ls.get_node_pos()
g = GB(ev, p.x + 320, p.y)
# old parent art away, plane back
iv = g.macro('IsValid')
link(ls, 'then', iv, 'exec')
g.getv('ArtActor', iv, 'InputObject')
da = g.call(ACT + 'K2_DestroyActor')
g.getv('ArtActor', da, 'self')
link(iv, 'Is Valid', da, 'execute')
sv = g.call('/Script/Engine.SceneComponent.SetVisibility', bNewVisibility=True, bPropagateToChildren=False)
g.getv('Plane', sv, 'self')
link(da, 'then', sv, 'execute')
link(iv, 'Is Not Valid', sv, 'execute')
# boss
ga = g.call('/Script/Engine.GameplayStatics.GetActorOfClass', False, ActorClass=B.generated_class(base))
an = g.pure('/Script/Engine.KismetSystemLibrary.GetObjectName')     # 'BP_Boss_Wolf_C_0' / '..._C_UAID_..'
link(ga, 'ReturnValue', an, 'Object')
fs = g.pure(KSTR + 'FindSubstring', Substring='_C_', bUseCase=True, bSearchFromEnd=False, StartPosition=-1)
link(an, 'ReturnValue', fs, 'SearchIn')
a2 = g.pure(KML + 'Add_IntInt', B=2)
link(fs, 'ReturnValue', a2, 'A')
on = g.pure(KSTR + 'Left')                                              # class name 'BP_Boss_Wolf_C'
link(an, 'ReturnValue', on, 'SourceString')
link(a2, 'ReturnValue', on, 'Count')


def num(var):
    n = g.get(var)
    return n, var


def div(a, b):
    n = g.pure(KML + 'Divide_DoubleDouble')
    link(a[0], a[1], n, 'A')
    if isinstance(b, tuple):
        link(b[0], b[1], n, 'B')
    else:
        lit(n, 'B', b)
    return n, 'ReturnValue'


def mul(a, b):
    n = g.pure(KML + 'Multiply_DoubleDouble')
    link(a[0], a[1], n, 'A')
    if isinstance(b, tuple):
        link(b[0], b[1], n, 'B')
    else:
        lit(n, 'B', b)
    return n, 'ReturnValue'


def kstep(size, base_cm, hi):
    """k = clamp(round(log2(size / base)), 0, hi); returns (k int src, step float src)."""
    lg = g.pure(KML + 'Log', Base=2.0)
    link(*div(size, base_cm), lg, 'A')
    rd = g.pure(KML + 'Round')
    link(lg, 'ReturnValue', rd, 'A')
    cl = g.pure(KML + 'Clamp', Min=0, Max=hi)
    link(rd, 'ReturnValue', cl, 'Value')
    kd = g.pure(KML + 'Conv_IntToDouble')
    link(cl, 'ReturnValue', kd, 'InInt')
    pw = g.pure(KML + 'MultiplyMultiply_FloatFloat', Base=2.0)
    link(kd, 'ReturnValue', pw, 'Exp')
    stp = mul((pw, 'ReturnValue'), base_cm)
    return (cl, 'ReturnValue'), stp


def istr(src):
    n = g.pure(KSTR + 'Conv_IntToString')
    link(src[0], src[1], n, 'InInt')
    return n, 'ReturnValue'


def cat(*parts):
    def put(n, pn, prt):
        if isinstance(prt, tuple):
            link(prt[0], prt[1], n, pn)
        else:
            lit(n, pn, prt)
    n = g.pure(KSTR + 'Concat_StrStr')
    put(n, 'A', parts[0])
    put(n, 'B', parts[1])
    for prt in parts[2:]:
        m = g.pure(KSTR + 'Concat_StrStr')
        link(n, 'ReturnValue', m, 'A')
        put(m, 'B', prt)
        n = m
    return n, 'ReturnValue'


R = num('Radius')
In = num('InnerRadius')
Ln = num('Length')
Wd = num('Width')
# circle
kc, stc = kstep(R, 75.0, 3)
bc = g.pure(KML + 'BreakColor')
g.getv('TeleColor', bc, 'InColor')
gr = g.pure(KML + 'Add_DoubleDouble', B=0.3)
link(bc, 'R', gr, 'A')
isg = g.pure(KML + 'Greater_DoubleDouble')
link(bc, 'G', isg, 'A')
link(gr, 'ReturnValue', isg, 'B')
gs = g.pure(KML + 'SelectString', A='CG_', B='C_')
link(isg, 'ReturnValue', gs, 'bPickA')
key_c = cat((gs, 'ReturnValue'), istr(kc))
scale_c = div(R, stc)
# ring
kr, str_ = kstep(R, 75.0, 4)
sd = g.pure(KML + 'SafeDivide')
link(In[0], In[1], sd, 'A')
link(R[0], R[1], sd, 'B')
rb = g.pure(KML + 'Round')
link(*mul((sd, 'ReturnValue'), 10.0), rb, 'A')
key_r = cat('R', istr((rb, 'ReturnValue')), '_', istr(kr))
scale_r = div(R, str_)
# box
kj, stw = kstep(Wd, 50.0, 3)
kb, stl = kstep(Ln, 200.0, 5)
key_b = cat('B_', istr(kj), '_', istr(kb))
scale_b = div(Ln, stl)
stretch_b = div(div(Wd, stw), scale_b)


def shape_is(v):
    sh = g.get('Shape')
    e = g.pure(KML + 'EqualEqual_IntInt', B=v)
    link(sh, 'Shape', e, 'A')
    return e, 'ReturnValue'


is2, is1 = shape_is(2), shape_is(1)


def sel(kind, a, b, pick):
    n = g.pure(KML + ('SelectString' if kind == 's' else 'SelectFloat'))
    for pn, s_ in (('A', a), ('B', b)):
        if isinstance(s_, tuple):
            link(s_[0], s_[1], n, pn)
        else:
            lit(n, pn, s_)
    link(pick[0], pick[1], n, 'bPickA')
    return n, 'ReturnValue'


key = sel('s', key_b, sel('s', key_r, key_c, is1), is2)
scale = sel('f', scale_b, sel('f', scale_r, scale_c, is1), is2)
stretch = sel('f', stretch_b, 1.0, is2)
fk = cat((on, 'ReturnValue'), '|', key)
fd = g.pure(ARR + 'Array_Find')
g.getv('BossArtKeys', fd, 'TargetArray')
link(fk[0], fk[1], fd, 'ItemToFind')
ge = g.pure(KML + 'GreaterEqual_IntInt', B=0)
link(fd, 'ReturnValue', ge, 'A')
br = g.branch()
chain(sv, br)
link(ge, 'ReturnValue', br, 'Condition')
gt = g.pure(ARR + 'Array_Get')
g.getv('BossArtFBs', gt, 'TargetArray')
link(fd, 'ReturnValue', gt, 'Index')
spawn_fx(g, br, 'then', gt, bb.output_pins(gt)[0], scale, stretch)
B.compile_blueprint(bt)
cd = u.get_default_object(B.generated_class(bt))
keys, fbs = [], []
for st, rel in STYLE_BP.items():
    cn = rel.split('/')[-1] + '_C'
    pre = f'BossTele_{st}_'
    for name, fb in FB.items():
        if name.startswith(pre) and not name[len(pre):].startswith('S_'):
            keys.append(cn + '|' + name[len(pre):])
            fbs.append(fb)
cd.set_editor_property('BossArtKeys', keys)
cd.set_editor_property('BossArtFBs', fbs)
save(bt)
done.append(f'BossTelegraph {len(keys)} boss keys')
done.append('BossTelegraph art by boss key')
step('boss telegraph ok')

# ---------------------------------------------------------------- 6 wide line (wolf dash)
lb = bb.load(BPS + 'Base/BP_EnemyTelegraphLine')
ev = G.get_graph_editor(B.find_event_graph(lb))
bb.add_var(lb, ev, 'WideFB', FBT, '', 'Art', editable=True)
bb.add_var(lb, ev, 'WideBaseL', bb.T('real'), 1600.0, 'Art', editable=True)
bb.add_var(lb, ev, 'WideBaseW', bb.T('real'), 200.0, 'Art', editable=True)
B.compile_blueprint(lb)
ev = G.get_graph_editor(B.find_event_graph(lb))
sp = art_spawn_node(ev)
abr = list(bb.pin(sp, 'execute').list_connected_pins())[0].get_owning_node()
need(t(abr) == 'Branch' and not list(bb.pin(abr, 'else', True).list_connected_pins()), 'line art branch else free')
p = abr.get_node_pos()
g = GB(ev, p.x + 300, p.y + 900)
vv = g.pure('/Script/Engine.KismetSystemLibrary.IsValid')
g.getv('WideFB', vv, 'Object')
wb = g.branch()
link(abr, 'else', wb, 'execute')
link(vv, 'ReturnValue', wb, 'Condition')
sc = div(num('Length'), num('WideBaseL'))
stch = div(div(num('Width'), num('WideBaseW')), sc)
wf = g.get('WideFB')
spawn_fx(g, wb, 'then', wf, 'WideFB', sc, stch)
B.compile_blueprint(lb)
u.get_default_object(B.generated_class(lb)).set_editor_property('WideFB', FB['BossTele_Wolf_B_2_3'])
save(lb)
done.append('Line wide art (wolf dash)')
u.log_warning('[TeleArt2] ' + ' | '.join(done) + f' | backup {bk}')
