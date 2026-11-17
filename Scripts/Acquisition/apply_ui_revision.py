"""Named-widget patches only. Preserve unrelated saved Designer trees and gameplay."""
from pathlib import Path
import sys,json,os,re
import unreal as u
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Acquisition'))
import readability_text_ko as copy
O=P/'Saved/AcquisitionUI_20261102'
def image(name,rect,brush,**kw):return dict(type='Image',name=name,rect=rect,brush=brush,**kw)
def text(name,rect,value,font=9,**kw):return dict(type='TextBlock',name=name,rect=rect,text=value,font=font,**kw)
def patch(path,update=(),add=()):
    assert u.ARRunUIAuthoringLibrary.patch_designer_view(path,json.dumps(dict(update=list(update),add=list(add)),ensure_ascii=False)),path
def main():
    assert (P/'Saved/UIRevision_20261117/baseline.json').is_file()
    theme=u.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle');images={str(k):v for k,v in theme.images.items()}
    for key in ['mouse.left','mouse.right','shift.left','shift.right']:
        task=u.AssetImportTask();task.filename=str(P/'ArtSource/UI/InputHints_20261117'/(key+'.png'));task.destination_path='/Game/Game/UI/Art/InputHints';task.destination_name='T_Input_'+key.replace('.','_');task.automated=True;task.replace_existing=True;task.save=False
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);asset=u.load_asset(task.destination_path+'/'+task.destination_name);assert asset
        for k,v in [('filter',u.TextureFilter.TF_NEAREST),('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',u.TextureGroup.TEXTUREGROUP_UI),('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)]:asset.set_editor_property(k,v)
        assert u.EditorAssetLibrary.save_loaded_asset(asset);images['input.'+key]=asset
    theme.set_editor_property('images',images)
    colors={str(k):v for k,v in theme.description_colors.items()}
    for key,color in {'체력':(.9,.28,.34,1),'마나':(.35,.68,.82,1),'스태미나':(.86,.72,.32,1),'주의':(.9,.4,.4,1),'보조':(.62,.72,.72,1)}.items():colors[key]=u.LinearColor(*color)
    theme.set_editor_property('description_colors',colors)
    icons=dict(theme.stat_icons);icons[u.ARStatType.MONEY]=images['service.money'];theme.set_editor_property('stat_icons',icons)
    inline={str(k):v for k,v in theme.description_icons.items()}
    manifest=json.loads((P/'ArtSource/UI/StatIcons_20261117/stat_manifest.json').read_text(encoding='utf-8'))
    for e in manifest['entries']:
        stat=getattr(u.ARStatType,re.sub(r'(?<!^)(?=[A-Z])','_',e['key']).upper())
        inline['능력치.'+e['key']]=u.ARRunInlineIcon(image=icons[stat],line_scale=1,label=e['label'])
    inline['골드']=u.ARRunInlineIcon(image=images['service.money'],line_scale=1,label='골드')
    theme.set_editor_property('description_icons',inline)
    descriptions=dict(theme.stat_descriptions)
    for e in manifest['entries']:
        key=e['key'];stat=getattr(u.ARStatType,re.sub(r'(?<!^)(?=[A-Z])','_',key).upper());short,long=copy.STAT_COPY[key]
        semantic='물리' if 'Physical' in key else '화염' if 'Fire' in key else '마법' if 'Magic' in key else '체력' if key in ['MaxHealth','RecoveryPower','Absorption'] else '마나' if key in ['MaxMana','ManaRecoveryPerSecond','CooldownReduction'] else '스태미나' if 'Stamina' in key else '강조'
        # Description data, rather than C++ strings, owns player-facing wording.
        short=f'<img id="능력치.{key}"/> <{semantic}>{short}</>'
        long=f'{short}\n\n{long}' if long and long!=copy.STAT_COPY[key][0] else short
        descriptions[stat]=u.ARRunStatDescription(summary=short,detail=long)
    theme.set_editor_property('stat_descriptions',descriptions)
    assert u.EditorAssetLibrary.save_loaded_asset(theme)
    root='/Game/Game/UI/Designer/'
    updates=[]
    for j,name in enumerate(['Health','Mana','Stamina']):
        y=12+j*20
        updates += [dict(name=name+'Backing',rect=[9,y,22,14]),dict(name=name+'Label',rect=[12,y+1,18,12],font=8),dict(name=name+'Frame',rect=[32,y,62,14]),dict(name=name+'Track',rect=[33,y+1,60,12]),dict(name=name+'Layers',rect=[33,y+1,60,12]),dict(name=name+'Value',rect=[33,y,60,14],font=8)]
    updates += [dict(name='SkillStrip',rect=[12,80,96,32]),dict(name='ActiveSkillStrip',rect=[12,117,96,32]),dict(name='RunFloor',text='1층'),dict(name='RunMoney',align='right')]
    patch('/Game/Game/UI/Widgets/WBP_RunHUD',updates,[dict(parent='ScreenCanvas',node=image('RunGoldIcon',[-76,92,14,14],'service.money',anchors=[1,0,1,0]))])
    patch(root+'WBP_CompactSkill',[dict(name='Input',font=7)],[dict(parent='CompactSkill',node=dict(type='ScaleBox',name='InputIconFit',rect=[0,18,16,12],children=[dict(type='Image',name='InputIcon')]))])
    patch(root+'WBP_CompactEffect',[dict(name='Count',rect=[18,2,16,12],font=8,align='left'),dict(name='Time',rect=[-2,18,20,10],font=7)])
    patch(root+'WBP_StatCharacterSummary',[dict(name='AdditionalTabLabel',text='세부 능력치')])
    # Same row widget in both lists; preserve the former two-column asset as history.
    mapping={str(k):v for k,v in theme.designer_parts.items()};mapping['inventory.primary.row']=mapping['inventory.stat.row'];theme.set_editor_property('designer_parts',mapping)
    patch(root+'WBP_StatDetail',[dict(name='Title',rect=[29,6,255,24]),dict(name='DetailScroll',rect=[7,65,277,147])],[dict(parent='StatDetail',node=image('StatIcon',[7,9,16,16],'')),dict(parent='StatDetail',node=text('CurrentValue',[7,37,270,18],'현재 수치',10))])
    patch(root+'WBP_Inventory',[dict(name='MoneyValue',rect=[500,23,107,18],align='right')],[dict(parent='InventoryPage',node=image('InventoryGoldIcon',[480,24,16,16],'service.money')),dict(parent='InventoryPage',node=text('InventoryFloor',[406,23,64,18],'1층',9,align='right'))])
    for kind in ['Shop','Evolution','Shrine']:
        patch(root+'WBP_NPC_'+kind,add=[dict(parent='FacilityPage',node=image('FacilityGoldIcon',[420,35,14,14],'service.money'))])
    assert u.EditorAssetLibrary.save_loaded_asset(theme)
    result=dict(success=True,updated='Named UI widgets, existing style mappings, 55 semantic descriptions, 4 pixel hints')
    (O/(os.environ['AR_UI_RUN_NAME']+'-result.json')).write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
main()
