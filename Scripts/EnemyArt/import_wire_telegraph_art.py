"""Unreal Editor Python (editor closed), 2026-12-03 user '반지름별로 뽑아서 게임에 연결해줘'.
Art: ArtSource/Characters/Enemies/Production/TelegraphPixel_20261203 (Build_All_Telegraphs.py, Telegraph_Manifest.json).
 1 Import every Tele_* item (not *_Sample) -> /Game/Game/Art/Characters/Enemies/_Shared/Telegraph: T_/SPR_ (full texture, pivot from
   the manifest, 32 px = 1 m -> ppu 0.32, material = the slime puddle sprite's (semi-transparent)) and FB_ (100 fps, frame_run).
 2 BP_EnemyTelegraph (sector / circle): ArtKeys / ArtFBs arrays (key 'S_<round radius>_<round half angle>'). End of BeginPlay: key
   found -> SpawnActor BP_EnemyLoopFX(StartFB = art, Life = Duration, Direction = Facing) at the actor, attach, Plane hidden.
   Other sizes keep the old material.
 3 BP_EnemyTelegraphLine / BP_EnemyTelegraphLineFan: Width <= 40 (projectile lines) -> arrow path loop (LoopFB, Life = Duration,
   Direction = Facing) attached to the line actor (follows FaceTo / aim tracking), Plane hidden.
 4 Both: ReceiveEndPlay -> ArtActor destroyed (telegraph cleared / cancelled -> art gone).
 5 Mob attacks with art: bShowTelegraph -> True (goblin / wolf Slash, orc Combo, stone / giant golem Slash, shaman Lightning,
   archers Shoot, shaman Fire / Water). Wolf Leap / slime / shaman Wind stay off (no art yet).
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

bb.TAG[0] = '[TeleArt]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
SRC = P / 'ArtSource/Characters/Enemies/Production/TelegraphPixel_20261203'
DST = '/Game/Game/Art/Characters/Enemies/_Shared/Telegraph'
KSTR = '/Script/Engine.KismetStringLibrary.'
bk = P / ('Saved/TeleArtBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
REL = ['Base/BP_EnemyTelegraph', 'Base/BP_EnemyTelegraphLine', 'Base/BP_EnemyTelegraphLineFan', 'Ch1/BP_Goblin', 'Ch1/BP_Wolf',
       'Ch2/BP_Ork', 'Ch3/BP_StoneGolem', 'Ch3/BP_GiantStoneGolem', 'Ch2/BP_Ork_Shaman', 'Ch1/BP_Goblin_Archer', 'Ch2/BP_Ork_Archer',
       'Ch3/BP_Golem_Archer']
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


# ---------------------------------------------------------------- 1 import
ref = u.load_asset('/Game/Game/Art/Characters/Enemies/Ch2/GreenSlime/FX/SPR_GreenSlime_AcidLoopWorld_00')
MAT = ref.get_editor_property('default_material') if ref else u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
if MAT is None:
    MAT = u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
man = json.loads((SRC / 'Telegraph_Manifest.json').read_text(encoding='utf-8'))
FB = {}
for name, m in man.items():
    if name.endswith('_Sample'):
        continue
    keys = []
    w, h = m['size']
    pvx, pvy = m['pivot']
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
    fp = f'{DST}/FB_{name}'
    fb = u.load_asset(fp) if A.does_asset_exist(fp) else T.create_asset('FB_' + name, DST, u.PaperFlipbook, u.PaperFlipbookFactory())
    fb.set_editor_property('frames_per_second', float(m['fps']))
    fb.set_editor_property('key_frames', keys)
    try:
        fb.set_editor_property('default_material', MAT)
    except Exception:
        pass
    A.save_loaded_asset(fb, False)
    FB[name] = fb
done.append(f'imported {len(FB)} flipbooks, material {MAT.get_name()}')

# ---------------------------------------------------------------- 2-4 telegraph actors
LFX = u.load_asset(BPS + 'Base/BP_EnemyLoopFX')
LFXC = B.generated_class(LFX)
FBT = B.get_object_reference_type(u.PaperFlipbook.static_class())


def chain_end(ev):
    bp_ = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'BeginPlay' in t(n)]
    need(len(bp_) == 1, 'BeginPlay')
    x = bp_[0]
    while True:
        nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if bb.has_pin(x, 'then') else []
        if not nx:
            return x
        x = nx[0]


def spawn_art(g, ev, prev, prev_pin, fb_src, fb_pin, loop):
    sp = g.spawn(LFXC)
    link(prev, prev_pin, sp, 'execute')
    link(fb_src, fb_pin, sp, 'LoopFB' if loop else 'StartFB')
    g.getv('Duration', sp, 'Life')
    lit(sp, 'FXScale', 1.0)
    lit(sp, 'StretchY', 1.0)
    g.getv('Facing', sp, 'Direction')
    tr = g.pure(KML + 'MakeTransform')
    loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', loc, 'self')
    link(loc, 'ReturnValue', tr, 'Location')
    link(tr, 'ReturnValue', sp, 'SpawnTransform')
    sa = g.set('ArtActor')
    link(sp, 'ReturnValue', sa, 'ArtActor')
    chain(sp, sa)
    at = g.call('/Script/Engine.Actor.K2_AttachToActor', LocationRule='KeepWorld', RotationRule='KeepWorld', ScaleRule='KeepWorld',
                bWeldSimulatedBodies=False)
    link(sp, 'ReturnValue', at, 'self')
    link(g.self_(), 'self', at, 'ParentActor')
    chain(sa, at)
    hv = g.call('/Script/Engine.SceneComponent.SetVisibility', bNewVisibility=False, bPropagateToChildren=False)
    g.getv('Plane', hv, 'self')
    chain(at, hv)


def end_play(bp):
    ev = G.get_graph_editor(B.find_event_graph(bp))
    ep = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'EndPlay' in t(n)]
    if ep:
        ep = ep[0]
        nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ep, 'then', True).list_connected_pins()]
        bb.pin(ep, 'then', True).break_pin_links()
    else:
        ep = B.add_event_override(bp, 'ReceiveEndPlay', u.IntPoint(0, 3000))
        ev = G.get_graph_editor(B.find_event_graph(bp))
        ep = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'EndPlay' in t(n)][0]
        nxt = []
    g = GB(ev, ep.get_node_pos().x + 300, ep.get_node_pos().y)
    iv = g.macro('IsValid')
    link(ep, 'then', iv, 'exec')
    g.getv('ArtActor', iv, 'InputObject')
    d = g.call('/Script/Engine.Actor.K2_DestroyActor')
    g.getv('ArtActor', d, 'self')
    link(iv, 'Is Valid', d, 'execute')
    for o, op in nxt:
        link(d, 'then', o, op)
        link(iv, 'Is Not Valid', o, op)


# sector / circle
tel = bb.load(BPS + 'Base/BP_EnemyTelegraph')
ev = G.get_graph_editor(B.find_event_graph(tel))
need('ArtKeys' not in [str(v) for v in B.list_member_variable_names(tel)], 'already built')
bb.add_var(tel, ev, 'ArtKeys', B.get_array_type(bb.T('string')), '', 'Art', editable=True)
bb.add_var(tel, ev, 'ArtFBs', B.get_array_type(FBT), '', 'Art', editable=True)
bb.add_var(tel, ev, 'ArtActor', B.get_object_reference_type(u.Actor.static_class()), '', 'Art', editable=False)
B.compile_blueprint(tel)
c = u.get_default_object(B.generated_class(tel))
akeys, afbs = [], []
for name, fb in FB.items():
    m = re.match(r'Tele_Sector_R(\d+)_A(\d+)$', name)
    if m:
        akeys.append(f'S_{m.group(1)}_{m.group(2)}')
        afbs.append(fb)
    m = re.match(r'Tele_Circle_R(\d+)$', name)
    if m:
        akeys.append(f'S_{m.group(1)}_0')
        afbs.append(fb)
c.set_editor_property('ArtKeys', akeys)
c.set_editor_property('ArtFBs', afbs)
ev = G.get_graph_editor(B.find_event_graph(tel))
last = chain_end(ev)
g = GB(ev, last.get_node_pos().x + 300, last.get_node_pos().y + 300)


def to_s(var):
    rd = g.pure(KML + 'Round')
    g.getv(var, rd, 'A')
    s = g.pure(KSTR + 'Conv_IntToString' if True else '')
    try:
        link(rd, 'ReturnValue', s, 'InInt')
    except Exception:
        s = g.pure(KSTR + 'Conv_Int64ToString')
        link(rd, 'ReturnValue', s, 'InInt')
    return s


c1 = g.pure(KSTR + 'Concat_StrStr', A='S_')
link(to_s('Radius'), 'ReturnValue', c1, 'B')
c2 = g.pure(KSTR + 'Concat_StrStr', B='_')
link(c1, 'ReturnValue', c2, 'A')
c3 = g.pure(KSTR + 'Concat_StrStr')
link(c2, 'ReturnValue', c3, 'A')
link(to_s('HalfAngle'), 'ReturnValue', c3, 'B')
fd = g.call(ARR + 'Array_Find', exec_node=False) if False else g.pure(ARR + 'Array_Find')
g.getv('ArtKeys', fd, 'TargetArray')
link(c3, 'ReturnValue', fd, 'ItemToFind')
ge = g.pure(KML + 'GreaterEqual_IntInt', B=0)
link(fd, 'ReturnValue', ge, 'A')
br = g.branch()
link(last, 'then', br, 'execute')
link(ge, 'ReturnValue', br, 'Condition')
gt = g.pure(ARR + 'Array_Get')
g.getv('ArtFBs', gt, 'TargetArray')
link(fd, 'ReturnValue', gt, 'Index')
spawn_art(g, ev, br, 'then', gt, bb.output_pins(gt)[0], False)
bb.check_pending()
B.compile_blueprint(tel)
end_play(tel)
bb.check_pending()
save(tel)
done.append(f'BP_EnemyTelegraph art keys {akeys}')

# lines
ARROW = FB['Tele_ArrowPath_3m']
for rel in ('Base/BP_EnemyTelegraphLine', 'Base/BP_EnemyTelegraphLineFan'):
    lb = bb.load(BPS + rel)
    ev = G.get_graph_editor(B.find_event_graph(lb))
    bb.add_var(lb, ev, 'ArtFB', FBT, '', 'Art', editable=True)
    bb.add_var(lb, ev, 'ArtActor', B.get_object_reference_type(u.Actor.static_class()), '', 'Art', editable=False)
    bb.add_var(lb, ev, 'ArtMaxWidth', bb.T('real'), 40.0, 'Art', editable=True)
    B.compile_blueprint(lb)
    u.get_default_object(B.generated_class(lb)).set_editor_property('ArtFB', ARROW)
    ev = G.get_graph_editor(B.find_event_graph(lb))
    last = chain_end(ev)
    g = GB(ev, last.get_node_pos().x + 300, last.get_node_pos().y + 300)
    le = g.pure(KML + 'LessEqual_DoubleDouble')
    g.getv('Width', le, 'A')
    g.getv('ArtMaxWidth', le, 'B')
    vv = g.pure('/Script/Engine.KismetSystemLibrary.IsValid')
    g.getv('ArtFB', vv, 'Object')
    an = g.pure(KML + 'BooleanAND')
    link(le, 'ReturnValue', an, 'A')
    link(vv, 'ReturnValue', an, 'B')
    br = g.branch()
    link(last, 'then', br, 'execute')
    link(an, 'ReturnValue', br, 'Condition')
    gf = g.get('ArtFB')
    spawn_art(g, ev, br, 'then', gf, 'ArtFB', True)
    bb.check_pending()
    B.compile_blueprint(lb)
    end_play(lb)
    bb.check_pending()
    save(lb)
    done.append(rel + ' arrow art')

# ---------------------------------------------------------------- 5 mob telegraphs on
ON = {'Ch1/BP_Goblin': ('Slash',), 'Ch1/BP_Wolf': ('Slash',), 'Ch2/BP_Ork': ('Combo',), 'Ch3/BP_StoneGolem': ('Slash',),
      'Ch3/BP_GiantStoneGolem': ('Slash',), 'Ch2/BP_Ork_Shaman': ('Lightning', 'Fire', 'Water'), 'Ch1/BP_Goblin_Archer': ('Shoot',),
      'Ch2/BP_Ork_Archer': ('Shoot',), 'Ch3/BP_Golem_Archer': ('Shoot',)}
for rel, ids in ON.items():
    bp = u.load_asset(BPS + rel)
    cd = u.get_default_object(B.generated_class(bp))
    new, hit = [], []
    for a in cd.get_editor_property('Attacks'):
        tx = a.export_text()
        m = re.search(r'AttackId_[^=]*="?([^",)]+)', tx)
        if m and m.group(1) in ids:
            tx2 = re.sub(r'(bShowTelegraph_[0-9A-F_]*=)False', r'\1True', tx)
            if tx2 != tx:
                a.import_text(tx2)
            hit.append(m.group(1))
        new.append(a)
    cd.set_editor_property('Attacks', new)
    save(bp)
    done.append(f'{rel} on {hit}')
u.log_warning('[TeleArt] ' + ' | '.join(done) + f' backup {bk}')
