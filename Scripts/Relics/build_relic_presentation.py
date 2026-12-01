"""RelicRework 1·3단계 에셋 (2026-11-28). 유물 효과는 바꾸지 않는다.

- 새로 만든다 (이미 있으면 그대로 둔다):
  /Game/Game/Art/Items/Relics/Presentation/  T_RelicFx_*, SPR_RelicFx_*  (단순 도형, C:/rog_ai/RelicRework_v1/Impl_v1/art)
  /Game/Game/Objects/Items/Relics/Presentation/DA_RelicPresentation  (세트 12종·티어 색·연출 그림)
  /Game/Game/UI/Designer/WBP_RelicBanner  (획득·세트 이름 띠)
- 고친다: /Game/Game/UI/Designer/WBP_RewardCard 에 이름 붙은 위젯만 추가 (TierTop/Bottom/Left/Right, TierChip(+Text), SetLine(+Text)).
  기존 위젯의 위치·글꼴은 건드리지 않는다 (PatchDesignerView 'add'는 같은 이름이 있으면 건너뛴다).
환경 변수 RELIC_PRESENTATION_CHECK=1 이면 저장하지 않고 상태만 확인한다.
RELIC_SETPANEL_ONLY=1 은 세트 창 위젯과 설정 링크만 갱신한다.
"""
import json, os
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
ART_SRC = Path('C:/rog_ai/RelicRework_v1/Impl_v1/art')
ART = '/Game/Game/Art/Items/Relics/Presentation'
DATA = '/Game/Game/Objects/Items/Relics/Presentation/DA_RelicPresentation'
BANNER = '/Game/Game/UI/Designer/WBP_RelicBanner'
CARD = '/Game/Game/UI/Designer/WBP_RewardCard'
CHECK = os.environ.get('RELIC_PRESENTATION_CHECK') == '1'
PANEL_ONLY = os.environ.get('RELIC_SETPANEL_ONLY') == '1'
E = u.EditorAssetLibrary
R = {'created': [], 'patched': [], 'kept': []}

def ck(ok, what):
    if not ok: raise RuntimeError('FAILED: ' + what)

# ---------------------------------------------------------------- textures & sprites
def texture(name):
    path = ART + '/' + name
    if not E.does_asset_exist(path):
        ck(not CHECK, 'missing ' + path)
        task = u.AssetImportTask()
        for k, v in {'filename': str(ART_SRC / (name + '.png')), 'destination_path': ART, 'destination_name': name,
                     'automated': True, 'replace_existing': False, 'save': False}.items(): task.set_editor_property(k, v)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]); R['created'].append(path)
    else: R['kept'].append(path)
    t = u.load_asset(path); ck(isinstance(t, u.Texture2D), 'texture ' + path)
    for k, v in {'filter': u.TextureFilter.TF_NEAREST, 'mip_gen_settings': u.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                 'lod_group': u.TextureGroup.TEXTUREGROUP_PIXELS2D, 'compression_settings': u.TextureCompressionSettings.TC_EDITOR_ICON, 'srgb': True}.items():
        if not CHECK: t.set_editor_property(k, v)
    if not CHECK: ck(E.save_loaded_asset(t, False), 'save ' + path)
    return t

def sprite(name, tex):
    path = ART + '/' + name
    if not E.does_asset_exist(path):
        ck(not CHECK, 'missing ' + path)
        s = u.AssetToolsHelpers.get_asset_tools().create_asset(name, ART, u.PaperSprite, u.PaperSpriteFactory()); R['created'].append(path)
    else:
        s = u.load_asset(path); R['kept'].append(path)
    w, h = tex.blueprint_get_size_x(), tex.blueprint_get_size_y()
    if not CHECK:
        for k, v in {'source_texture': tex, 'source_uv': u.Vector2D(0, 0), 'source_dimension': u.Vector2D(w, h), 'pixels_per_unreal_unit': .32,
                     'sprite_collision_domain': u.SpriteCollisionMode.NONE, 'default_material': u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'),
                     'pivot_mode': u.SpritePivotMode.CENTER_CENTER}.items(): s.set_editor_property(k, v)
        ck(E.save_loaded_asset(s, False), 'save ' + path)
    return s

if not PANEL_ONLY:
    sprites = {key: sprite('SPR_RelicFx_' + key, texture('T_RelicFx_' + key)) for key in ['Dot', 'Spark', 'Pool', 'Column']}

# ---------------------------------------------------------------- banner widget (only created when missing)
def node(kind, name='', rect=None, children=None, **kw):
    d = {'type': kind, 'name': name, **kw}
    if rect is not None: d['rect'] = rect
    if children is not None: d['children'] = children
    return d
# ScaleRoot: the subsystem sets its user scale so text is laid out (not stretched) at the run UI scale.
# 2026-11-29 사용자 요청: 상자를 줄이고(최대 420 → 고정 220, 이름 14 → 10, 설명 9 → 7), 폭을 고정해 이름이 짧을 때 설명이 좁게 접혀 세로로 길어지지 않게 한다
banner_spec = node('ScaleBox', 'ScaleRoot', stretch='user', children=[node('SizeBox', 'Root', width=220, children=[
    node('Border', 'Frame', padding=[1], color_srgb=[201, 180, 138, 1], children=[
        node('Border', 'Inner', padding=[7, 2, 7, 3], color_srgb=[23, 22, 27, .94], children=[
            node('VerticalBox', 'Rows', children=[
                node('HorizontalBox', 'Head', slot_align='center', children=[
                    node('Border', 'Chip', padding=[4, 0, 4, 0], color_srgb=[201, 180, 138, 1], slot_padding=[0, 1, 6, 1],
                         children=[node('TextBlock', 'ChipText', text='T1', font=7, color_srgb=[23, 22, 27, 1], align='center')]),
                    node('TextBlock', 'NameText', text='유물 이름', font=10, align='left', slot_fill=True)]),
                node('TextBlock', 'DescText', text='설명', font=7, align='center', wrap=True, slot_padding=[0, 1, 0, 0])])])])])])
REBUILD_BANNER = os.environ.get('RELIC_BANNER_REBUILD') == '1'  # only for this tool's own banner; replaces Designer edits
if PANEL_ONLY:
    ck(E.does_asset_exist(BANNER), 'missing ' + BANNER)
elif not E.does_asset_exist(BANNER) or REBUILD_BANNER:
    ck(not CHECK, 'missing ' + BANNER)
    ck(u.ARRunUIAuthoringLibrary.build_designer_view(BANNER, '/Script/UMG.UserWidget', json.dumps(banner_spec, ensure_ascii=False), REBUILD_BANNER), 'build ' + BANNER)
    R['created'].append(BANNER)
else: R['kept'].append(BANNER)

# ---------------------------------------------------------------- set window (created when missing; RELIC_SETPANEL_REBUILD=1 rebuilds this tool's own asset)
SETPANEL = '/Game/Game/UI/Designer/WBP_RelicSetPanel'
setpanel_spec = node('ScaleBox', 'ScaleRoot', stretch='user', children=[node('SizeBox', 'Root', width=268, children=[
    node('Border', 'Frame', brush='panel.main', padding=[9, 7, 9, 9], children=[
        node('VerticalBox', 'Rows', children=[
            node('TextBlock', 'Title', text='세트', font=11, accent=True, slot_padding=[0, 0, 0, 2]),
            node('TextBlock', 'Count', text='', font=9, slot_padding=[0, 0, 0, 4]),
            node('/Script/Action_RogueLike.ARRunRichText', 'Stages', text='', font=9, wrap_at=250, slot_padding=[0, 0, 0, 6]),
            node('TextBlock', 'OwnedLabel', text='보유', font=9, accent=True, slot_padding=[0, 0, 0, 2]),
            node('WrapBox', 'OwnedList', wrap_size=250, gap=[6, 6], slot_padding=[0, 0, 0, 6]),
            node('TextBlock', 'MissingLabel', text='남은 유물', font=9, accent=True, slot_padding=[0, 0, 0, 2]),
            node('WrapBox', 'MissingList', wrap_size=250, gap=[6, 6])])])])])
REBUILD_SETPANEL = os.environ.get('RELIC_SETPANEL_REBUILD') == '1'
if not E.does_asset_exist(SETPANEL) or REBUILD_SETPANEL:
    ck(not CHECK, 'missing ' + SETPANEL)
    ck(u.ARRunUIAuthoringLibrary.build_designer_view(SETPANEL, '/Script/Action_RogueLike.ARRelicSetPanel', json.dumps(setpanel_spec, ensure_ascii=False), REBUILD_SETPANEL), 'build ' + SETPANEL)
    R['created'].append(SETPANEL)
else: R['kept'].append(SETPANEL)

# ---------------------------------------------------------------- reward card: add named widgets only
edges = [('TierTop', [0, 0, 0, 1], [0, 0, 1, 0]), ('TierBottom', [0, -1, 0, 1], [0, 1, 1, 1]),
         ('TierLeft', [0, 0, 1, 0], [0, 0, 0, 1]), ('TierRight', [-1, 0, 1, 0], [1, 0, 1, 1])]
adds = [{'parent': 'Content', 'node': node('Image', n, rect, anchors=a, z=5, visibility='Collapsed')} for n, rect, a in edges]
adds.append({'parent': 'Content', 'node': node('Border', 'TierChip', [2, 2, 36, 15], z=6, padding=[2, 0, 2, 0], visibility='Collapsed', color_srgb=[201, 180, 138, 1],
                                                children=[node('TextBlock', 'TierChipText', text='T1', font=8, color_srgb=[23, 22, 27, 1], align='center')])})
adds.append({'parent': 'Content', 'node': node('Border', 'SetLine', [4, 126, 122, 18], z=6, padding=[3, 1, 3, 1], visibility='Collapsed', color_srgb=[165, 140, 240, .2],
                                                children=[node('TextBlock', 'SetLineText', text='', font=8, align='center')])})
if not CHECK and not PANEL_ONLY:
    ck(u.ARRunUIAuthoringLibrary.patch_designer_view(CARD, json.dumps({'add': adds}, ensure_ascii=False)), 'patch ' + CARD)
    R['patched'].append(CARD)

# ---------------------------------------------------------------- shop (RelicRework step 4): add named widgets only
SHOP_OFFER = '/Game/Game/UI/Designer/WBP_ShopOffer'
SHOP_PAGE = '/Game/Game/UI/Designer/WBP_NPC_Shop'
offer_adds = [{'parent': 'Content', 'node': node('Image', n, rect, anchors=a, z=5, visibility='Collapsed')} for n, rect, a in edges]
page_adds = [{'parent': 'ServiceContent', 'node': node('Border', 'OfferSetLine', [500, 162, 64, 15], z=6, padding=[4, 0, 4, 0], visibility='Collapsed',
                                                         children=[node('TextBlock', 'OfferSetLineText', text='', font=9, align='center')])}]
if not CHECK and not PANEL_ONLY:
    ck(u.ARRunUIAuthoringLibrary.patch_designer_view(SHOP_OFFER, json.dumps({'add': offer_adds}, ensure_ascii=False)), 'patch ' + SHOP_OFFER)
    ck(u.ARRunUIAuthoringLibrary.patch_designer_view(SHOP_PAGE, json.dumps({'add': page_adds}, ensure_ascii=False)), 'patch ' + SHOP_PAGE)
    R['patched'] += [SHOP_OFFER, SHOP_PAGE]

# ---------------------------------------------------------------- settings data asset
relics = json.loads((P / 'Scripts/Relics/relic_manifest.json').read_text(encoding='utf-8'))['relics']
sets = json.loads((P / 'Scripts/Relics/relic_set_manifest.json').read_text(encoding='utf-8'))
COLORS = {'S01': (232, 132, 74), 'S02': (143, 208, 240), 'S03': (184, 176, 112), 'S04': (111, 156, 240), 'S05': (201, 162, 106), 'S06': (127, 191, 90),
          'S07': (176, 160, 140), 'S08': (143, 191, 106), 'S09': (90, 176, 200), 'S10': (165, 140, 240), 'S11': (224, 208, 160), 'S12': (212, 87, 78)}
def color(rgb, a=1.): return u.LinearColor(*(pow(c / 255, 2.2) for c in rgb), a)
infos = []
for sid, name, count, members, *_ in sets['set_definitions']:
    rows = [r for r in relics if r['set'] == sid]
    host = sorted(rows, key=lambda r: (r['tier'], r['id']))[-1]
    info = u.ARRelicSetInfo()
    info.set_editor_property('set_id', sid); info.set_editor_property('display_name', name); info.set_editor_property('member_count', count)
    stages = []
    for st in sets['stages']:
        if st[0] != sid: continue
        s = u.ARRelicSetStage(); s.set_editor_property('count', st[1]); s.set_editor_property('summary', st[2]); stages.append(s)
    info.set_editor_property('stages', stages)
    info.set_editor_property('color', color(COLORS[sid]))
    info.set_editor_property('icon', u.load_asset(host['icon_asset']))
    infos.append(info)
ck(len(infos) == 12 and sum(len(i.get_editor_property('stages')) for i in infos) == 24, '12 sets / 24 stages')
if not E.does_asset_exist(DATA):
    ck(not CHECK and not PANEL_ONLY, 'missing ' + DATA)
    f = u.DataAssetFactory(); f.set_editor_property('data_asset_class', u.ARRelicPresentationSettings)
    da = u.AssetToolsHelpers.get_asset_tools().create_asset(DATA.rsplit('/', 1)[1], DATA.rsplit('/', 1)[0], u.ARRelicPresentationSettings, f); R['created'].append(DATA)
else:
    da = u.load_asset(DATA); R['kept'].append(DATA)
if not CHECK and not PANEL_ONLY:
    da.set_editor_property('sets', infos)
    da.set_editor_property('tier_colors', [color(c) for c in [(232, 226, 207), (111, 176, 240), (185, 138, 232), (242, 192, 74)]])
    for key, prop in [('Dot', 'dot_sprite'), ('Spark', 'spark_sprite'), ('Pool', 'pool_sprite'), ('Column', 'column_sprite')]: da.set_editor_property(prop, sprites[key])
    da.set_editor_property('sprite_material', u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'))
    da.set_editor_property('banner_class', u.load_class(None, BANNER + '.WBP_RelicBanner_C'))
    da.set_editor_property('shake_class', u.load_class(None, '/Game/Game/Objects/Items/Weapons/MerlinStaff/Actors/BP_MerlinShakeLight.BP_MerlinShakeLight_C'))
panel_class = u.load_class(None, SETPANEL + '.WBP_RelicSetPanel_C')
ck(panel_class, 'compiled set panel')
if not CHECK:
    da.set_editor_property('set_panel_class', panel_class)
    ck(E.save_loaded_asset(da, False), 'save ' + DATA)
da = u.load_asset(DATA)
ck(len(da.get_editor_property('sets')) == 12, 'saved sets')
ck(da.get_editor_property('dot_sprite') is not None and da.get_editor_property('banner_class') is not None, 'saved sprites/banner')
ck(da.get_editor_property('set_panel_class') is not None, 'saved set panel class')
name = 'build_set_panel_result.json' if PANEL_ONLY else 'build_relic_presentation_result.json'
out = Path('C:/rog_ai/RelicRework_v1/Impl_v1/logs') / name
out.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
print('RELIC_PRESENTATION_OK', json.dumps(R, ensure_ascii=False))
