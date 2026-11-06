"""One-time approved UI migration. Re-run with AR_SET_CURSOR_MODE=check to inspect.

Only cursor textures, the three cursor fields on DA_RunUIStyle and the detailed
description of the 42 existing set members are saved. Combat/sets are read-only.
"""
from pathlib import Path
import hashlib,json,os,re,shutil,struct,traceback
import unreal

P=Path(unreal.Paths.project_dir()).resolve()
CONTEXT=(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
O=P/'Saved/AcquisitionUI_20261102';O.mkdir(exist_ok=True)
W=P/'Saved/SetsCursor_20261104';W.mkdir(exist_ok=True)
NAME=os.environ.get('AR_UI_RUN_NAME','SetsCursorApply')
CHECK=os.environ.get('AR_SET_CURSOR_MODE')=='check'
RESUME=os.environ.get('AR_SET_CURSOR_MODE')=='resume'
E=unreal.EditorAssetLibrary
R={'success':False,'context':CONTEXT,'check_only':CHECK,'checks':[],'saved':[]}


def ck(value,label):
    R['checks'].append({'name':label,'ok':bool(value)})
    if not value:raise AssertionError(label)


def stable(value):
    if isinstance(value,unreal.Object):return value.get_path_name()
    if hasattr(value,'export_text'):return value.export_text()
    if hasattr(value,'items'):return {str(k):stable(v) for k,v in value.items()}
    if hasattr(value,'__iter__') and not isinstance(value,(str,bytes)):
        return [stable(v) for v in value]
    return str(value)


ITEM_FIELDS=('item_type_tag','item_id','additional_tags','display_name','short_description','icon','runtime_behavior_class',
             'default_stat_modifiers','skill_definitions','ui_state_display_definitions','evolution_group_id','evolution_stage',
             'next_evolution_candidates','inventory_preview_texture','inventory_preview_pose','run_hud_hidden_skills','run_hud_resource_skills')
STYLE_FIELDS=('font','small_font','heading_font','body_size','title_size','name_size','small_size','stat_size','stat_row_height',
              'content_padding','inventory_slot_size','inventory_icon_size','skill_frame_size','tooltip_width','tooltip_padding',
              'description_colors','description_icons','stat_descriptions','images','slice_margins','player_idle_atlas','player_idle_frame_count',
              'player_idle_fps','dim_color','stat_names','text_color','accent_color')


def fields(asset,names):return {key:stable(asset.get_editor_property(key)) for key in names}
def disk(path):return P/'Content'/(path.removeprefix('/Game/')+'.uasset')
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def backup(path):
    src=disk(path);dst=W/'BeforeAssets'/src.relative_to(P)
    ck(src.is_file(),'original exists '+path)
    ck(not dst.exists(),'fresh backup '+path)
    dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)


def save(asset):
    ck(E.save_loaded_asset(asset,False),'save '+asset.get_path_name())
    R['saved'].append(asset.get_path_name().split('.')[0])


def cursor(source,path,expected_sha):
    payload=source.read_bytes()
    ck(digest(source)==expected_sha,'approved source '+source.name)
    ck(struct.unpack('>II',payload[16:24])==(32,32),'native32 '+source.name)
    if CHECK:
        ck(E.does_asset_exist(path),'saved cursor exists '+path)
    elif RESUME and E.does_asset_exist(path):
        prior=[json.loads(x.read_text(encoding='utf-8')) for x in O.glob('SetsCursorApply*-result.json')]
        ck(any(path in x.get('saved',[]) for x in prior),'resume only cursor saved by this migration '+path)
    else:
        ck(not E.does_asset_exist(path),'new cursor path '+path)
        task=unreal.AssetImportTask()
        for key,value in {'filename':str(source),'destination_path':path.rsplit('/',1)[0],'destination_name':path.rsplit('/',1)[1],
                          'automated':True,'replace_existing':False,'save':False}.items():task.set_editor_property(key,value)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture=unreal.load_asset(path);ck(isinstance(texture,unreal.Texture2D),'texture '+path)
    desired={'filter':unreal.TextureFilter.TF_NEAREST,'mip_gen_settings':unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
             'lod_group':unreal.TextureGroup.TEXTUREGROUP_UI,'compression_settings':unreal.TextureCompressionSettings.TC_EDITOR_ICON,'srgb':True}
    if not CHECK:
        for key,value in desired.items():texture.set_editor_property(key,value)
        save(texture)
    for key,value in desired.items():ck(texture.get_editor_property(key)==value,'texture setting '+key+' '+path)
    return texture


try:
    rows=json.loads((P/'Scripts/Relics/relic_manifest.json').read_text(encoding='utf-8'))['relics']
    sets=json.loads((P/'Scripts/Relics/relic_set_manifest.json').read_text(encoding='utf-8'))
    definitions={r[0]:r for r in sets['set_definitions']}
    members=[r for r in rows if r['set'] in definitions]
    ck(len(members)==42 and len(definitions)==12 and len(sets['stages'])==24,'12 sets / 42 members / 24 tiers')
    style_path='/Game/Game/UI/Styles/DA_RunUIStyle'
    style=unreal.load_asset(style_path);ck(bool(style),'current style')
    assets={r['definition_asset']:unreal.load_asset(r['definition_asset']) for r in members}
    ck(all(assets.values()),'all current set member DAs')
    baseline_path=W/'baseline.json'
    if CHECK or RESUME:
        baseline=json.loads(baseline_path.read_text(encoding='utf-8'))
        if RESUME:
            ck(fields(style,STYLE_FIELDS)==baseline['style_fields'],'resume UI style unchanged')
            for path,asset in assets.items():
                ck(str(asset.get_editor_property('detailed_description'))==baseline['items'][path]['description'] and fields(asset,ITEM_FIELDS)==baseline['items'][path]['fields'],'resume original member '+path)
            ck(all((P/rel).is_file() and digest(P/rel)==sha for rel,sha in baseline['hashes'].items()),'resume before first game asset save only')
    else:
        ck(not baseline_path.exists(),'migration not already applied; use check mode')
        baseline={'style_fields':fields(style,STYLE_FIELDS),'items':{},'hashes':{}}
        for root in (P/'Content',P/'Source/Action_RogueLike/Public/Foundation',P/'Source/Action_RogueLike/Private/Foundation',P/'Config'):
            for path in root.rglob('*'):
                if path.is_file():baseline['hashes'][str(path.relative_to(P))]=digest(path)
        for path,asset in assets.items():
            backup(path)
            baseline['items'][path]={'description':str(asset.get_editor_property('detailed_description')),'fields':fields(asset,ITEM_FIELDS)}
        backup(style_path)
        baseline_path.write_text(json.dumps(baseline,ensure_ascii=False,indent=2),encoding='utf-8')
    # Read actual large-set helper membership, without modifying the Blueprints.
    for sid,definition in definitions.items():
        group=[r for r in members if r['set']==sid]
        ck(set(re.findall(r'N\d{3}',definition[3]))=={r['id'] for r in group},'manifest member list '+sid)
        for row in group:ck(assets[row['definition_asset']].has_additional_tag('Set.'+sid),'existing membership tag '+row['id'])
        if int(sid[1:])>=4:
            host=group[0];actor_path=host['runtime_asset']+'_Set'
            actor_bp=unreal.load_asset(actor_path);ck(bool(actor_bp),'actual set helper '+sid)
            cdo=unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(actor_bp))
            actual={x.get_path_name().split('.')[0] for x in cdo.get_editor_property('MemberDefinitions')}
            ck(actual=={r['definition_asset'] for r in group},'actual BP and display membership match '+sid)
    aim=cursor(P/'ArtSource/UI/Cursor_Drafts_20261104/v02/Cursor_CompassDot_32.png','/Game/Game/UI/Art/Cursors/T_Cursor_Aim_32',
               '4496c0f59c3b21bf7c53ca5165cb72a5c5b0e9e0754b976a5852956291aa2dd2')
    royal=cursor(P/'ArtSource/UI/Cursor_Drafts_20261104/v05/Cursor_RoyalGem_32.png','/Game/Game/UI/Art/Cursors/T_Cursor_RoyalGem_32',
                 '93f5c2ce8e9b3c5e66d7e2bcfc6fd4bceee9bdeebddbdbadc4498885a1edd163')
    if not CHECK:
        style.set_editor_property('use_pixel_cursors',True)
        style.set_editor_property('aim_cursor',unreal.ARRunCursorStyle(image=aim,hotspot=unreal.Vector2D(16,16),pixel_scale=1))
        style.set_editor_property('menu_cursor',unreal.ARRunCursorStyle(image=royal,hotspot=unreal.Vector2D(5,5),pixel_scale=1))
        save(style)
    ck(style.get_editor_property('use_pixel_cursors'),'pixel cursors enabled')
    ck(fields(style,STYLE_FIELDS)==baseline['style_fields'],'all existing UI style fields preserved')
    for prop,texture,xy in [('aim_cursor',aim,(16,16)),('menu_cursor',royal,(5,5))]:
        value=style.get_editor_property(prop)
        ck(value.image==texture and (value.hotspot.x,value.hotspot.y)==xy and value.pixel_scale==1,'saved cursor definition '+prop)
    R['descriptions']={}
    for row in members:
        path=row['definition_asset'];asset=assets[path];sid=row['set'];definition=definitions[sid]
        lines=[f'<강조>{definition[1]} 세트 · <세트개수 태그="Set.{sid}"/>/{definition[2]}</>']
        for effect in sets['stages']:
            if effect[0]==sid:lines.append(f'<세트 태그="Set.{sid}" 필요="{effect[1]}">{effect[1]}개 효과: {effect[2]}</>')
        old=baseline['items'][path]['description']
        ck('<세트 ' not in old and '<세트개수 ' not in old,'original has no pre-existing condition block '+row['id'])
        wanted=old+'\n\n'+'\n'.join(lines)
        if not CHECK:asset.set_editor_property('detailed_description',unreal.Text(wanted));save(asset)
        ck(str(asset.get_editor_property('detailed_description'))==wanted,'complete conditional description '+row['id'])
        ck(fields(asset,ITEM_FIELDS)==baseline['items'][path]['fields'],'protected item fields '+row['id'])
        plain=str(unreal.ARRunDescriptionLibrary.format_description(None,unreal.Text(wanted),style,True))
        ck('<세트' not in plain and definition[1]+' 세트 · 0/' in plain,'plain readable count '+row['id'])
        R['descriptions'][path]=wanted
    allowed={str(disk(path).relative_to(P)) for path in list(assets)+[style_path]}
    changed=[rel for rel,sha in baseline['hashes'].items() if not (P/rel).is_file() or digest(P/rel)!=sha]
    ck(set(changed)<=allowed,'all other Content/Foundation/Config files preserved')
    R['changed_existing_files']=changed
    R['success']=True
except Exception:
    R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    (O/(NAME+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    if R['success'] and not CHECK:(W/'applied.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
