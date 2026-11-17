"""Scoped, backed-up migration of the approved compact HUD. No other pages rebuilt."""
from pathlib import Path
import json, os, copy, sys
import unreal as u
sys.path.insert(0,str(Path(u.Paths.project_dir()).resolve()/'Scripts/Acquisition'))
import build_designer_views as d

P=Path(u.Paths.project_dir()).resolve()
O=P/'Saved/AcquisitionUI_20261102'
S=P/'ArtSource/UI/CompactHUD_20261117'
def main():
    assert (P/'Saved/UIRefresh_20261117/baseline.json').is_file()
    theme=u.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle')
    task=u.AssetImportTask();task.filename=str(S/'HUD_Feather.png');task.destination_path='/Game/Game/UI/Art/CompactHUD';task.destination_name='T_HUD_Feather';task.automated=True;task.replace_existing=True;task.save=False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture=u.load_asset('/Game/Game/UI/Art/CompactHUD/T_HUD_Feather')
    assert texture
    for k,v in [('filter',u.TextureFilter.TF_BILINEAR),('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',u.TextureGroup.TEXTUREGROUP_UI),('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)]:texture.set_editor_property(k,v)
    assert u.EditorAssetLibrary.save_loaded_asset(texture)
    images=dict(theme.get_editor_property('images'));images['hud.feather']=texture;theme.set_editor_property('images',images)
    assert u.EditorAssetLibrary.save_loaded_asset(theme)
    n,c,l,i,b=d.node,d.canvas,d.label,d.image,d.bar
    parts={}
    skill=c('CompactSkill',children=[i('Frame',[0,0,16,16],color_srgb=[112,111,91,.85]),i('Track',[1,1,14,14],color=[.008,.012,.018,.85]),b('Recharge',[1,1,14,14],color=[.02,.02,.02,.6]),d.fit('Icon',[2,2,12,12]),b('CooldownMask',[1,1,14,14],color=[.018,.018,.018,.65]),l('Cooldown','',[0,3,16,10],6,align='center'),l('Input','RMB',[-2,19,20,10],7,align='center'),n('HorizontalBox','Charges',[1,15,14,1],children=[i('Charge'+str(j),None,color=[.8,.75,.55,1],slot_fill=True,slot_padding=[0,0,1,0]) for j in range(6)])])
    parts['compact.skill']=('/Game/Game/UI/Designer/WBP_CompactSkill',d.VIEW,d.size(20,29,skill))
    effect=c('CompactEffect',children=[i('Frame',[0,0,16,16],color_srgb=[112,111,91,.85]),i('Track',[1,1,14,14],color=[.008,.012,.018,.8]),b('Remaining',[1,1,14,14],color=[.025,.18,.055,.95]),d.fit('Icon',[2,2,12,12]),l('Fallback','',[1,3,14,10],7,align='center'),l('Time','',[0,18,16,9],6,align='center'),l('Count','',[17,5,10,10],6,align='left')])
    parts['compact.effect']=('/Game/Game/UI/Designer/WBP_CompactEffect',d.VIEW,d.size(27,27,effect))
    children=[i('CompactBackdrop',[0,54,212,94],brush='hud.feather')]
    for j,(name,title) in enumerate([('Health','HP'),('Mana','MP'),('Stamina','ST')]):
        y=12+18*j
        bars=([b('ShieldBar',brush='bar.fill.shield')] if j==0 else [])+[b(name+'Bar',brush='bar.fill.'+name.lower())]
        children += [i(name+'Backing',[9,y-2,88,15],color=[.008,.014,.021,.76]),l(name+'Label',title,[12,y,18,12],8),i(name+'Frame',[32,y,62,11],color=[.21,.21,.17,1]),i(name+'Track',[33,y+1,60,9],color=[.008,.014,.02,.94]),n('Overlay',name+'Layers',[33,y+1,60,9],children=bars),l(name+'Value','100/100',[33,y-1,60,12],8,align='center')]
    children += [l('ShieldValue','',[197,11,45,12],7),c('SkillStrip',[12,68,96,29]),c('ActiveSkillStrip',[12,105,96,29]),i('CompactDivider',[115,67,1,65],color=[.38,.40,.36,.55]),c('RunEffectIcons',[124,68,86,62]),n('VerticalBox','WeaponStateHost',[12,163,116,64]),n('HorizontalBox','CountersRow',[12,144,150,14],children=[n('HorizontalBox','StateCounters'),n('HorizontalBox','ResourceSkillStrip')]),c('BottomStack',[0,0,0,0],visibility='Collapsed')]
    # Keep the existing minimap recipe and asset references unchanged.
    original=d.PARTS['hud'][2]['children'][0]['children'][0]['children'][0]['children']
    children += [copy.deepcopy(x) for x in original if x.get('name') in ('MiniMap','RunFloor','RunMoney')]
    root=n('Overlay','Root',children=[n('ScaleBox','PixelScale',children=[d.size(640,360,c('ScreenCanvas',children=children))],stretch='user')])
    parts['hud']=('/Game/Game/UI/Widgets/WBP_RunHUD','/Script/Action_RogueLike.ARRunHUDWidget',root)
    report=[]
    for key,(path,parent,tree) in parts.items():
        assert u.ARRunUIAuthoringLibrary.build_designer_view(path,parent,json.dumps(tree,ensure_ascii=False),True),path
        report.append(dict(key=key,path=path))
    mapping=dict(theme.get_editor_property('designer_parts'))
    for key,(path,_,_) in parts.items():mapping[key]=u.load_class(None,path+'.'+path.rsplit('/',1)[1]+'_C')
    theme.set_editor_property('designer_parts',mapping)
    assert u.EditorAssetLibrary.save_loaded_asset(theme)
    (O/(os.environ.get('AR_UI_RUN_NAME','CompactHUDAssets')+'-result.json')).write_text(json.dumps(dict(success=True,assets=report),ensure_ascii=False,indent=2),encoding='utf-8')
main()
