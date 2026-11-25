"""One-time authoring, not a runtime layout generator. Existing WBP edits are preserved.
Run via run_editor_script.py. --replace must be explicit and only used with a backup.
"""
import json
import os
from pathlib import Path
import unreal as u

ROOT = '/Game/Game/UI/Designer'
VIEW = '/Script/Action_RogueLike.ARRunDesignerView'
RICH = '/Script/Action_RogueLike.ARRunRichText'
PARTS = {}

def node(kind, name='', rect=None, children=None, **kw):
    value = dict(type=kind, name=name, **kw)
    if rect is not None: value['rect'] = rect
    if children is not None: value['children'] = children
    return value
def canvas(name='', rect=None, children=None, **kw): return node('CanvasPanel', name, rect, children, **kw)
def label(name, text='', rect=None, font=9, **kw): return node('TextBlock', name, rect, text=text, font=font, **kw)
def rich(name, rect=None, text='', **kw): return node(RICH, name, rect, text=text, **kw)
def frame(rect, brush='panel.main', name='', children=None, **kw): return node('Border', name, rect, children, brush=brush, **kw)
def image(name, rect, brush='', **kw): return node('Image', name, rect, brush=brush, **kw)
def fit(name, rect, brush=''):
    return node('ScaleBox', '', rect, [image(name, None, brush)])
def button(name, text, rect, label_name=None, **kw):
    return node('Button', name, rect, [label(label_name or name+'Label', text, align='center')], padding=[3,1,3,1], **kw)
def scroll(name, rect, content, **kw): return node('ScrollBox', name, rect, [content], **kw)
def host(name, rect): return canvas(name, rect)
def wrap(name, rect=None, width=228, gap=(0,0)):
    return node('WrapBox', name, rect, wrap_size=width, gap=list(gap))
def size(width, height, child): return node('SizeBox', '', children=[child], width=width, height=height)
def asset(key, name, tree, parent=VIEW): PARTS[key] = (ROOT+'/'+name, parent, tree)

asset('root', 'WBP_RunScreen', node('Overlay', 'Root', children=[
    image('ScreenShade', None, color=[.015,.025,.04,.65]),
    node('ScaleBox', 'PixelScale', children=[size(640,360,canvas('ScreenCanvas', children=[host('DesignerPageHost',[0,0,640,360])]))], stretch='user')
]), '/Script/Action_RogueLike.ARRunUIWidget')

def npc(kind):
    shop=kind=='shop'; evo=kind=='evolution'
    outer=[20,25,600,310] if shop else [42,28,556,316]
    header=[37,14,248,39] if shop else [163,10,313,50] if evo else [160,0,321,61]
    title=[62,23,203,23] if shop else [194,19,250,23] if evo else [195,28,250,23]
    nodes=[frame(outer,'npc.frame.'+kind,'FacilityOuterFrame'),image('FacilityHeader',header,'npc.header.'+kind),
        label('FacilityTitle',{'shop':'여우의 잡화점','evolution':'호수의 진화','shrine':'고요한 성소'}[kind],title,14,align='center',accent=True),
        label('Money','보유 골드 0',[426,35,132,18] if shop else [442,51,132,18],align='right',accent=True),
        frame([33,281,410,46] if shop else [64,296,518,41]),
        fit('FacilityPortrait',[40,274,52,52] if shop else [68,285,82,50] if evo else [66,274,64,64],'npc.portrait.'+kind),
        label('FacilitySpeaker',{'shop':'여우 상인','evolution':'호수의 요정','shrine':'성소의 수호자'}[kind],[104,285,327,14] if shop else [157,299,351,14] if evo else [140,299,351,14],11,accent=True),
        scroll('DialogueScroll',[104,302,327,20] if shop else [157,316,331,17] if evo else [140,316,348,17],rich('Dialogue')),
        button('FacilityClose','나가기 · Esc',[458,308,148,20] if shop else [501,313,73,20]),
        button('FacilityInventory','I · 인벤토리',[307,253,128,15] if shop else [63,49,108,18],plain=True),
        host('RemovalHost',[0,0,640,360])]
    return nodes

shop=[frame([33,65,251,205]),frame([299,65,144,205]),frame([457,65,150,205]),
    label('ShopHeading','진열 상품',[43,71,230,18],11,align='center'),label('OwnedHeading','보유 장비',[307,71,128,18],11,align='center'),label('DetailHeading','상품 정보',[465,71,134,18],11,align='center'),
    scroll('OffersScroll',[40,91,236,172],wrap('OfferList',width=236,gap=(6,6))),
    host('OwnedWeaponHost',[309,96,32,32]),label('OwnedWeaponName','무기 없음',[348,97,83,29],11,accent=True,wrap=True),label('OwnedWeaponCaption','장착 무기',[348,126,83,13]),
    label('ActiveHeading','액티브 유물',[309,143,120,14],11),host('OwnedActive0',[324,161,32,32]),host('OwnedActive1',[372,161,32,32]),label('Capacity','패시브 0/3',[309,199,120,16],11),
    scroll('FacilityOwnedPassives',[309,217,122,35],wrap('OwnedPassiveList',width=122,gap=(5,3))),
    fit('OfferIcon',[515,94,32,32]),label('OfferTitle','상품 이름',[465,133,134,28],11,align='center',accent=True,wrap=True),label('OfferType','유물',[465,162,134,14],align='center'),
    scroll('OfferScroll',[465,180,134,52],rich('OfferCopy',wrap_at=122)),button('Buy','구매',[465,241,134,22]),button('Reroll','상품 리롤',[458,281,148,22])]
for kind in ('shop','evolution','shrine'):
    nodes=npc(kind)
    if kind=='shop': content=shop
    elif kind=='evolution':
        content=[label('Hint','장착한 무기를 다음 단계로 진화시킵니다',[64,63,512,17],align='center')]
        for prefix,x,caption in [('Current',64,'현재 무기'),('Next',367,'다음 단계')]:
            content += [frame([x,85,208,164]),label(prefix+'Caption',caption,[x+8,91,192,18],11,align='center',color_srgb=[164,203,208,1]),frame([x+84,111,40,40],'slot.normal'),fit(prefix+'Icon',[x+88,115,32,32]),label(prefix+'Name','무기 이름',[x+8,159,192,22],14,align='center',accent=True),scroll(prefix+'Scroll',[x+12,190,184,52],rich(prefix+'Copy'))]
        content += [label('Arrow','→\n무료\n1회 이용',[279,149,80,64],11,align='center'),button('Evolve','무료로 진화',[225,260,190,23]),scroll('EvolutionChoicesScroll',[225,257,230,31],node('VerticalBox','EvolutionChoices'))]
    else:
        content=[frame([64,74,512,33])]
        for i,(text,color) in enumerate([('체력 100/100',[216,184,165,1]),('마나 100/100',[164,203,208,1]),('ST 100/100',[215,195,145,1])]):content.append(label('Resource'+str(i),text,[76+i*166,82,152,18],11,align='center',color_srgb=color))
        content += [frame([65,118,242,147]),frame([333,118,242,147]),label('HealHeading','생명의 축복',[75,129,222,22],14,align='center',accent=True),label('RemoveHeading','유물 내려놓기',[343,129,222,22],14,align='center',accent=True),fit('HealIcon',[80,162,32,32],'service.heal'),fit('RemoveIcon',[347,162,32,32],'service.remove'),scroll('HealScroll',[121,158,172,58],rich('HealCopy')),scroll('RemoveScroll',[388,158,174,58],rich('RemoveCopy',text='패시브 유물1개 제거\n대상을 직접 선택\n빈 슬롯을 확보합니다')),button('Heal','회복',[78,230,216,23]),button('Remove','대상 선택',[346,230,216,23]),button('Gift','축복의 선물',[197,270,245,22]),label('ShrineHint','회복 또는 제거 중 하나만 이용할 수 있습니다',[64,275,512,18],align='center')]
    nodes.insert(-1,canvas('ServiceContent',[0,0,640,360],content))
    asset(kind,'WBP_NPC_'+kind.title(),canvas('FacilityPage',children=nodes))

asset('shop.offer','WBP_ShopOffer',size(110,51,button('Action','',None,children_override=True)))
# The button's immediate canvas is a data target; the author can move its icon/text freely.
PARTS['shop.offer'][2]['children'][0]['children']=[canvas('Content',children=[fit('Icon',[4,9,28,28]),label('Name','상품 이름',[36,3,68,27],align='center',wrap=True),label('Price','0 골드',[36,33,68,14],align='center',accent=True)],clip=True)]
asset('owned.slot','WBP_OwnedSlot',size(32,32,node('Button','Action',children=[canvas('SlotCanvas',children=[fit('Icon',[.5,0,24,24])])],brush='slot.normal')))
asset('removal','WBP_PassiveRemoval',canvas('RemovalPage',children=[frame([64,82,512,202]),label('Heading','내려놓을 패시브 유물을 선택하세요',[76,90,488,20],11,align='center',accent=True),scroll('PassiveScroll',[78,117,484,107],wrap('PassiveList',width=484,gap=(7,5))),label('RemovalCopy','',[80,230,480,18],align='center'),button('RemovalConfirm','이 유물 제거 · 결제 확정',[201,253,238,23]),label('RemovalHint','최종 확정 전에는 비용과 이용 횟수가 소모되지 않습니다',[80,240,480,30],align='center')]))
asset('removal.item','WBP_RemovalItem',size(150,46,node('Button','Action',children=[canvas('Content',children=[fit('Icon',[5,8,28,28]),label('Name','유물 이름',[39,9,103,31],wrap=True)])],brush='panel.main')))
asset('action.row','WBP_ActionRow',size(190,24,button('Action','선택',None,label_name='Label')))

confirm=frame([165,114,310,142],'panel.dialog','ConfirmPanel',children=[canvas('ConfirmContent',children=[label('DiscardTitle','액티브 유물을 버릴까요?',[15,10,280,25],15,align='center',accent=True),label('DiscardName','유물 이름',[15,42,280,20],12,align='center'),label('DiscardWarning','버리면 파괴되며 되돌릴 수 없습니다',[14,70,282,18],12,align='center'),button('DiscardCancel','취소',[20,104,125,26]),button('DiscardConfirm','버리기',[165,104,125,26])])],visibility='Collapsed')
asset('inventory','WBP_Inventory',canvas('InventoryPage',children=[frame([12,8,616,344]),frame([20,14,600,36]),frame([22,58,310,263]),frame([344,58,274,263]),host('LeftColumn',[32,66,291,247]),host('RightColumn',[350,64,260,249]),label('PageTitle','모험가의 기록',[30,20,360,24],14,accent=True),label('MoneyValue','1층 · 골드 0',[408,23,199,18],align='right',accent=True),label('FooterMessage','',[160,331,300,16]),button('InventoryButton','I · 인벤토리',[29,329,118,20],plain=True),button('CloseButton','ESC · 이전 단계',[488,329,124,20],plain=True),confirm]))
asset('inventory.character','WBP_CharacterSummary',canvas('CharacterSummary',children=[frame([0,0,290,100]),label('Heading','현재 상태',[9,5,270,16]),node('/Script/Action_RogueLike.ARRunPlayerPreview','PlayerPreview',[7,23,276,70]),scroll('StatsScroll',[5,110,281,126],node('VerticalBox','StatList'))],clip=True))
asset('inventory.stat.row','WBP_StatRow',size(267,18,canvas('StatRow',children=[image('Stripe',[0,0,267,18],color_srgb=[27,41,50,1]),button('Action','',[0,0,267,18],plain=True),label('Name','스탯',[6,2,147,14],10),label('Value','100',[155,2,106,14],10,align='right')])) )
asset('inventory.stat.detail','WBP_StatDetail',canvas('StatDetail',children=[label('Title','스탯 이름',[7,6,277,24],14,accent=True),scroll('DetailScroll',[7,40,277,172],rich('Copy')),button('Back','이전 상태 · Esc',[7,220,110,22])],clip=True))
asset('inventory.item.detail','WBP_ItemDetail',canvas('ItemDetail',children=[fit('Icon',[133,7,24,24]),label('Name','아이템 이름',[7,40,277,24],11,align='center',accent=True),label('Kind','종류',[7,69,277,16],align='center'),scroll('DetailScroll',[7,94,277,117],rich('Copy')),button('Discard','버리기…',[176,220,108,22])],clip=True))
equipment=[label('WeaponHeading','장착 무기',[6,2,245,18],11,accent=True),host('WeaponHost',[6,28,32,32]),label('WeaponName','무기 이름',[48,28,206,18],11,accent=True),label('WeaponHint','좌클릭 · 상세 보기',[48,48,206,16]),label('ActiveHeading','액티브 유물',[6,70,245,18],11,accent=True),label('PassiveHeading','패시브 유물',[6,148,168,18],11,accent=True),label('Capacity','0/3',[186,148,67,18],11,align='right',accent=True),scroll('PassiveScroll',[6,170,248,72],wrap('PassiveList',width=228,gap=(14,8)))]
for i,key in enumerate(('E','R')):equipment += [host('Active'+str(i),[6+i*46,94,32,32]),label('ActiveKey'+str(i),key,[6+i*46,129,32,16],align='center')]
asset('inventory.equipment','WBP_Equipment',canvas('Equipment',children=equipment,clip=True))
asset('inventory.slot','WBP_InventorySlot',size(32,32,frame(None,'slot.normal',children=[node('ScaleBox',children=[image('Icon',None)])],padding=[5])), '/Script/Action_RogueLike.ARRunItemSlot')
asset('reward','WBP_RewardSelection',canvas('RewardPage',children=[frame([85,24,470,50]),label('PageTitle','여정의 보상',[95,30,450,22],14,align='center',accent=True),label('RewardHint','하나를 선택하거나 넘길 수 있습니다',[95,54,450,14],align='center'),label('RewardCapacity','패시브 유물 0/3',[106,5,450,17]),wrap('RewardCards',[88,84,464,190],width=464,gap=(16,0)),node('HorizontalBox','RewardRerolls',[88,282,480,22]),button('Skip','넘기기',[432,315,124,24],label_name='SkipLabel'),button('InventoryButton','I · 인벤토리',[88,315,118,20]),label('FooterMessage','',[219,315,201,18],align='center')]))
asset('reward.card','WBP_RewardCard',node('SizeBox',children=[frame(None,'panel.main',children=[canvas('Content',children=[label('Kind','유물',[3,3,124,16],align='center'),fit('Icon',[53,31,24,24]),label('Name','보상 이름',[4,65,122,32],11,align='center',accent=True,wrap=True),scroll('DescriptionScroll',[4,103,122,39],rich('Copy',wrap_at=122),hide_bar=True),button('Choose','+0 골드',[4,148,122,22],label_name='ChooseLabel')],clip=True)],padding=[7])],width=144,height=190,slot_padding=[0,0,16,0]))
asset('reward.reroll','WBP_RewardReroll',node('SizeBox',children=[canvas('Content',children=[button('Action','리롤',[27,0,90,22])])],width=160,height=22))

def flat_frame(name='', rect=None):
    c=canvas(name,rect,visibility='Pass')
    c['children']=[image('',[1,1,1,1],color_srgb=[17,26,34,.78],anchors=[0,0,1,1])]
    for box,anchor in [([0,0,0,1],[0,0,1,0]),([0,-1,0,1],[0,1,1,1]),([0,1,1,1],[0,0,0,1]),([-1,1,1,1],[1,0,1,1])]:c['children'].append(image('',box,color_srgb=[172,149,106,.65],anchors=anchor))
    return c
def plate(name, content, **kw):
    return node('Overlay',name,children=[flat_frame(),node('Border',children=[content],color=[1,1,1,0],padding=[4])],**kw)
def bar(name, rect=None, brush='', color=None, **kw):
    return node('ProgressBar',name,rect,brush=brush,**({'color':color} if color else {}),**kw)

resources=[flat_frame('ResourceBackdrop',[8,8,124,58])]
for i,(name,title) in enumerate([('Health','체력'),('Mana','마나'),('Stamina','ST')]):
    y=12+18*i
    layers=[]
    layers.append(bar(name+'Bar',brush='bar.fill.'+name.lower()))
    if i==0:layers.append(bar('ShieldBar',brush='bar.fill.shield'))
    resources += [label(name+'Label',title,[12,y+1,24,13]),image('',[38,y,90,14],color_srgb=[123,119,94,1]),image('',[39,y+1,88,12],color=[.015,.023,.032,.94]),node('Overlay',rect=[39,y+1,88,12],children=layers),label(name+'Value','100/100',[40,y+1,86,12],align='center')]
resources.append(label('ShieldValue','',[103,13,23,12],align='right'))
bottom=node('VerticalBox','BottomStack',[8,-8,0,0],anchors=[0,1,0,1],auto_size=True,pivot=[0,1],children=[node('VerticalBox','WeaponStateHost',slot_padding=[4,0,0,8],slot_align='left'),plate('WeaponBackdrop',node('VerticalBox',children=[node('HorizontalBox','CountersRow',children=[node('HorizontalBox','StateCounters'),node('HorizontalBox','ResourceSkillStrip')],slot_padding=[0,0,0,12]),wrap('SkillStrip',width=116,gap=(2,0))]),slot_align='left')])
hud_tree=node('Overlay','Root',children=[node('ScaleBox','PixelScale',children=[size(640,360,canvas('ScreenCanvas',children=resources+[wrap('RunEffectIcons',[12,70,116,72],width=116,gap=(1,2)),bottom,canvas('MiniMap',[-76,12,64,64],children=[image('MapBackdrop',[0,0,64,64],color=[.02,.035,.045,.22]),host('MapNodes',[0,0,64,64])],anchors=[1,0,1,0],clip=True),label('RunFloor','1층 · 골드',[-76,80,64,12],align='center',accent=True,anchors=[1,0,1,0]),label('RunMoney','0',[-76,92,64,12],align='center',anchors=[1,0,1,0])]))],stretch='user')])
asset('hud','WBP_RunHUD',hud_tree,'/Script/Action_RogueLike.ARRunHUDWidget')
PARTS['hud']=('/Game/Game/UI/Widgets/WBP_RunHUD',PARTS['hud'][1],PARTS['hud'][2])
skill=canvas('Skill',children=[flat_frame('',[0,0,20,20]),fit('Icon',[2,2,16,16]),image('CooldownMask',[2,2,16,16],color=[0,0,0,.72]),label('Cooldown','',[1,4,18,12],align='center'),label('Input','RMB',[0,24,20,12],align='center'),node('HorizontalBox','Charges',[2,18,16,2],children=[image('Charge'+str(i),None,color=[.89,.79,.52,1],slot_fill=True,slot_padding=[0,0,2,0]) for i in range(6)]),bar('Recharge',[2,21,16,1],color_srgb=[145,187,179,1])])
asset('hud.skill','WBP_HUDSkill',size(20,38,skill))
asset('hud.resource.skill','WBP_HUDResourceSkill',size(34,14,canvas('ResourceSkill',children=[fit('Icon',[0,1,10,10]),label('Input','Q',[11,1,9,12]),label('Cooldown','',[21,1,13,12],align='right')])))
asset('hud.counter','WBP_WeaponCounter',node('HorizontalBox',children=[node('SizeBox',children=[fit('Icon',None)],width=10,height=12),label('Value','0/45',slot_padding=[2,0,4,0])]))
asset('hud.popup','WBP_WeaponPopup',node('SizeBox',children=[canvas('Popup',children=[image('',[0,0,116,14],color=[.025,.035,.047,.9]),image('',[0,0,2,14],color_srgb=[207,176,105,1]),label('Name','계승',[5,1,80,12]),label('Value','10s',[86,1,26,12],align='right'),bar('Progress',[2,13,114,1],color_srgb=[161,142,99,1])])],width=116,height=16))
asset('hud.effect','WBP_BuffDebuff',size(22,34,canvas('Effect',children=[flat_frame('',[0,2,20,20]),fit('Icon',[2,4,16,16]),label('Fallback','',[2,5,16,12],align='center'),image('',[10,0,12,10],color=[.02,.03,.04,.98]),label('Count','1',[10,0,12,10],8,align='right'),label('Time','10s',[0,23,22,11],align='center')])))
asset('map.edge','WBP_MapConnection',image('Line',None,color_srgb=[143,149,132,1]))
asset('map.node','WBP_MapRoom',canvas('MapRoom',children=[image('',[1,1,12,12],color_srgb=[126,131,119,1]),image('',[2,2,10,10],color=[.027,.04,.052,.94]),image('Current',[2,2,10,10],color_srgb=[31,103,106,1]),fit('Icon',[3,3,8,8]),canvas('MiniMapCurrentMarker',children=[image('',[0,0,3,3],color_srgb=[178,239,224,1]),image('',[11,0,3,3],color_srgb=[178,239,224,1]),image('',[0,11,3,3],color_srgb=[178,239,224,1]),image('',[11,11,3,3],color_srgb=[178,239,224,1]),image('',[5,5,4,4],color=[.02,.05,.06,1]),image('',[6,6,2,2],color_srgb=[178,239,224,1])],rect=[0,0,14,14])]))
asset('tooltip','WBP_ItemTooltip',node('ScaleBox','TooltipScale',stretch='user',children=[node('SizeBox','TooltipBounds',width=292,max_height=260,children=[frame(None,'panel.tooltip','TooltipFrame',padding=[12],clip=True,children=[node('VerticalBox',children=[label('TooltipTitle','설명 제목',font=11,accent=True,wrap=True,slot_padding=[0,0,0,8]),scroll('TooltipScroll',None,rich('TooltipBody',wrap_at=268),hide_bar=True)])])])]),'/Script/Action_RogueLike.ARRunTooltip')
for key,width,hot in [('aim',64,(16,16)),('menu',48,(5,5))]:
    ratio=width/32;at=width*.5-hot[0]*ratio
    image_node=image('CursorImage',[at,at,width,width],render_pivot=[hot[0]/32,hot[1]/32])
    glint=canvas('Glint',[at,at,width,width],children=[image('',[14*ratio,14*ratio,ratio,ratio],color=[1,.96,.76,1]),image('',[15*ratio,14*ratio,ratio,ratio],color=[1,.96,.76,1]),image('',[14*ratio,15*ratio,ratio,ratio],color=[1,.96,.76,1])],opacity=0)
    asset('cursor.'+key,'WBP_Cursor_'+key.title(),size(width,width,canvas('CursorCanvas',children=[image_node,glint],visibility='Pass')),'/Script/Action_RogueLike.ARRunCursorView')

# Selection is its own editable layer. Runtime changes visibility rather than replacing button styling.
for selected_key in ('shop.offer','removal.item'):
    action=PARTS[selected_key][2]['children'][0]
    content=action['children'][0]
    action['brush']='panel.main'
    action['padding']=[0]
    action['children']=[node('Overlay',children=[frame(None,'panel.tooltip','Selection',visibility='Collapsed'),content])]

def main():
    lib=u.ARRunUIAuthoringLibrary
    replace=os.environ.get('AR_REPLACE_DESIGNER_VIEWS')=='1'
    report=[]
    theme=u.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle')
    old_mapping=dict(theme.get_editor_property('designer_parts'))
    # Only the already referenced HUD is migrated in place, once. The pre-migration asset is backed up.
    for key,(path,parent,tree) in PARTS.items():
        if key.startswith('cursor.'):
            cursor=theme.get_editor_property('menu_cursor' if key.endswith('menu') else 'aim_cursor')
            for child in tree['children'][0]['children']:
                if child['name']=='CursorImage':child['texture']=cursor.image.get_path_name()
        ok=lib.build_designer_view(path,parent,json.dumps(tree,ensure_ascii=False),replace or (key=='hud' and key not in old_mapping))
        report.append(dict(key=key,path=path,success=ok))
        if not ok: raise RuntimeError('Designer asset failed: '+path)
    theme=u.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle')
    mapping=dict(theme.get_editor_property('designer_parts'))
    for key,(path,_,_) in PARTS.items(): mapping[key]=u.load_class(None,path+'.'+path.rsplit('/',1)[1]+'_C')
    theme.set_editor_property('designer_parts',mapping)
    theme.set_editor_property('use_designer_views',True)
    if not u.EditorAssetLibrary.save_loaded_asset(theme): raise RuntimeError('Style save failed')
    out=Path(u.Paths.project_saved_dir())/'UIDesignerMigration_20261107'/'assets-result.json'
    out.write_text(json.dumps(dict(success=True,assets=report),ensure_ascii=False,indent=2),encoding='utf-8')
    standard=Path(u.Paths.project_saved_dir())/'AcquisitionUI_20261102'/(os.environ.get('AR_UI_RUN_NAME','DesignerAssets')+'-result.json')
    standard.write_text(out.read_text(encoding='utf-8'),encoding='utf-8')
if __name__=='__main__':main()
