"""Apply approved art and named visual properties only; preserve gameplay and trees."""
from pathlib import Path
import unreal as u
import json,re,hashlib,os,traceback
P=Path(u.Paths.project_dir()).resolve();O=P/'Saved/UITonePatch_20261117'
R=dict(success=False,imports=[],patched=[])

def save(asset):
    assert asset.get_path_name().startswith('/Game/Game/UI/'),asset.get_path_name()
    assert u.EditorAssetLibrary.save_loaded_asset(asset)

def patch(path,updates):
    assert u.ARRunUIAuthoringLibrary.patch_designer_view(path,json.dumps(dict(update=updates),ensure_ascii=False)),path
    R['patched'].append(path)

try:
    assert (O/'baseline.json').is_file() and (O/'approved-art.json').is_file()
    S=P/'ArtSource/UI/StatIcons_20261117';H=P/'ArtSource/UI/HUDTone_20261117'
    manifest=json.loads((S/'stat_manifest.json').read_text(encoding='utf-8'))
    assert manifest['approved_revision']=='v08'
    sources=[(S/e['icon'],'/Game/Game/UI/Art/Stats','T_Stat_'+e['key']) for e in manifest['entries'] if e['key']!='Money']
    sources += [(H/'ResourceOutline_3.png','/Game/Game/UI/Art/CompactHUD','T_ResourceOutline'),
                (H/'SkillFeather.png','/Game/Game/UI/Art/CompactHUD','T_HUD_Feather')]
    tasks=[]
    for source,dest,name in sources:
        t=u.AssetImportTask();t.filename=str(source);t.destination_path=dest;t.destination_name=name
        t.automated=True;t.replace_existing=True;t.replace_existing_settings=True;t.save=False;tasks.append(t)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for source,dest,name in sources:
        texture=u.load_asset(dest+'/'+name);assert texture,name
        for k,v in [('filter',u.TextureFilter.TF_BILINEAR if name=='T_HUD_Feather' else u.TextureFilter.TF_NEAREST),
                    ('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',u.TextureGroup.TEXTUREGROUP_UI),
                    ('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON),('srgb',True)]:texture.set_editor_property(k,v)
        save(texture);R['imports'].append(dict(path=dest+'/'+name,sha256=hashlib.sha256(source.read_bytes()).hexdigest()))
    theme=u.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle');images={str(k):v for k,v in theme.images.items()}
    images['hud.resource.outline']=u.load_asset('/Game/Game/UI/Art/CompactHUD/T_ResourceOutline')
    images['hud.feather']=u.load_asset('/Game/Game/UI/Art/CompactHUD/T_HUD_Feather')
    theme.set_editor_property('images',images)
    margins={str(k):v for k,v in theme.slice_margins.items()}
    margins['hud.resource.outline']=u.Margin(left=1/3,top=1/3,right=1/3,bottom=1/3)
    theme.set_editor_property('slice_margins',margins)
    icons=dict(theme.stat_icons);inline={str(k):v for k,v in theme.description_icons.items()}
    for e in manifest['entries']:
        stat=getattr(u.ARStatType,re.sub(r'(?<!^)(?=[A-Z])','_',e['key']).upper())
        texture=images['service.money'] if e['key']=='Money' else u.load_asset('/Game/Game/UI/Art/Stats/T_Stat_'+e['key'])
        icons[stat]=texture;inline['능력치.'+e['key']]=u.ARRunInlineIcon(image=texture,line_scale=1,label=e['label'])
    inline['골드']=u.ARRunInlineIcon(image=images['service.money'],line_scale=1,label='골드')
    theme.set_editor_property('stat_icons',icons);theme.set_editor_property('description_icons',inline);save(theme)
    gold=[172,149,106,1];ivory=[222,212,174,1];navy=[17,26,34]
    changes=[]
    for prefix in ['Health','Mana','Stamina']:
        changes += [dict(name=prefix+'Backing',color_srgb=navy+[.60]),
                    dict(name=prefix+'Label',color_srgb=ivory),dict(name=prefix+'Value',color_srgb=ivory),
                    dict(name=prefix+'Frame',brush='hud.resource.outline',slice=True,color_srgb=gold),
                    dict(name=prefix+'Track',color_srgb=navy+[.35])]
    changes += [dict(name='RunFloor',color_srgb=ivory,align='center'),dict(name='RunMoney',color_srgb=ivory,align='left'),
                dict(name='ShieldValue',color_srgb=ivory),dict(name='CompactDivider',color_srgb=gold[:3]+[.55]),
                dict(name='CompactBackdrop',brush='hud.feather',color=[1,1,1,1]),dict(name='MapBackdrop',color_srgb=navy+[.22])]
    patch('/Game/Game/UI/Widgets/WBP_RunHUD',changes)
    patch('/Game/Game/UI/Designer/WBP_CompactSkill',[
        dict(name='Frame',color_srgb=gold[:3]+[.85]),dict(name='Track',color_srgb=navy+[.85]),
        dict(name='Input',color_srgb=ivory),dict(name='Cooldown',color_srgb=ivory)])
    patch('/Game/Game/UI/Designer/WBP_CompactEffect',[
        dict(name='Frame',color_srgb=gold[:3]+[.85]),dict(name='Track',color_srgb=navy+[.80]),
        dict(name='Count',color_srgb=ivory),dict(name='Time',color_srgb=ivory),dict(name='Fallback',color_srgb=ivory)])
    R.update(success=True,stat_icons=len(icons),approved_revision='v08')
except Exception:
    R['error']=traceback.format_exc();u.log_error(R['error'])
finally:
    (O/'apply-result.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    out=P/'Saved/AcquisitionUI_20261102'/(os.environ['AR_UI_RUN_NAME']+'-result.json')
    out.write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
if not R['success']:raise RuntimeError(R.get('error'))
