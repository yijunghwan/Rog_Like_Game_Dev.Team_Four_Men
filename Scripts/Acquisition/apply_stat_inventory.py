"""Import the approved native 16px stat symbols and migrate only character-sheet parts."""
from pathlib import Path
import json,os,re,sys
import unreal as u
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Acquisition'))
import build_designer_views as d
S=P/'ArtSource/UI/StatIcons_20261117';O=P/'Saved/AcquisitionUI_20261102'
def main():
    assert (P/'Saved/UIRefresh_20261117/baseline.json').is_file()
    manifest=json.loads((S/'stat_manifest.json').read_text(encoding='utf-8'))
    assert len(manifest['entries'])==55
    theme=u.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle');icons={};tasks=[]
    for e in manifest['entries']:
        task=u.AssetImportTask();task.filename=str(S/e['icon']);task.destination_path='/Game/Game/UI/Art/Stats';task.destination_name='T_Stat_'+e['key'];task.automated=True;task.replace_existing=True;task.save=False;tasks.append(task)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for e in manifest['entries']:
        texture=u.load_asset('/Game/Game/UI/Art/Stats/T_Stat_'+e['key']);assert texture,e['key']
        for k,v in [('filter',u.TextureFilter.TF_NEAREST),('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',u.TextureGroup.TEXTUREGROUP_UI),('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)]:texture.set_editor_property(k,v)
        assert u.EditorAssetLibrary.save_loaded_asset(texture)
        enum=getattr(u.ARStatType,re.sub(r'(?<!^)(?=[A-Z])','_',e['key']).upper());icons[enum]=texture
    assert len(icons)==55
    theme.set_editor_property('stat_icons',icons);assert u.EditorAssetLibrary.save_loaded_asset(theme)
    n,c,l,i=d.node,d.canvas,d.label,d.image
    parts={}
    summary=c('CharacterSummary',children=[d.frame([0,0,290,80]),l('Heading','주요 능력치 · 12',[9,5,270,14],9),n('/Script/Action_RogueLike.ARRunPlayerPreview','PlayerPreview',[7,20,276,55]),d.button('PrimaryTab','주요 능력치',[4,85,136,20]),d.button('AdditionalTab','추가 능력치',[145,85,136,20]),d.scroll('PrimaryScroll',[4,111,282,126],d.wrap('PrimaryStats',width=280,gap=(4,0))),d.wrap('StatGroups',[4,112,282,124],width=280,gap=(3,6)),l('GroupHeading','회복',[6,111,206,17],10,accent=True),d.button('GroupBack','항목 목록',[218,109,63,20],plain=True),d.scroll('AdditionalScroll',[4,133,282,110],n('VerticalBox','AdditionalStats'))],clip=True)
    parts['inventory.character']=('/Game/Game/UI/Designer/WBP_StatCharacterSummary',d.VIEW,summary)
    def row(width,primary):
        return d.size(width,20,c('StatRow',children=[i('Stripe',[0,0,width,20],color_srgb=[27,41,50,.7]),d.button('Action','',[0,0,width,20],plain=True),d.fit('Icon',[1,2,16,16]),l('Name','능력치',[21,4,68 if primary else 170,13],9),l('Value','100',[88 if primary else 193,4,48 if primary else width-197,13],9,align='right')]))
    parts['inventory.primary.row']=('/Game/Game/UI/Designer/WBP_PrimaryStatRow',d.VIEW,row(138,True))
    parts['inventory.stat.row']=('/Game/Game/UI/Designer/WBP_IconStatRow',d.VIEW,row(267,False))
    tile=d.size(90,32,c('StatGroup',children=[d.button('Action','',[0,0,90,32],plain=True),d.fit('Icon',[2,7,16,16]),l('Name','주는 피해 증폭',[22,2,67,15],8,wrap=True),l('Count','7개',[22,19,65,11],7)]))
    parts['inventory.stat.group']=('/Game/Game/UI/Designer/WBP_StatGroup',d.VIEW,tile)
    for key,(path,parent,tree) in parts.items():assert u.ARRunUIAuthoringLibrary.build_designer_view(path,parent,json.dumps(tree,ensure_ascii=False),True),path
    mapping=dict(theme.get_editor_property('designer_parts'))
    for key,(path,_,_) in parts.items():mapping[key]=u.load_class(None,path+'.'+path.rsplit('/',1)[1]+'_C')
    theme.set_editor_property('designer_parts',mapping);assert u.EditorAssetLibrary.save_loaded_asset(theme)
    (O/(os.environ.get('AR_UI_RUN_NAME','StatInventoryAssets')+'-result.json')).write_text(json.dumps(dict(success=True,icons=55,parts=list(parts)),ensure_ascii=False,indent=2),encoding='utf-8')
main()
