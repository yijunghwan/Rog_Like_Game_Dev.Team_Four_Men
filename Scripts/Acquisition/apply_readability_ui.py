"""Explicit display-only migration. Existing Designer trees and combat definitions survive."""
from pathlib import Path
import ast,json,os,re,sys,shutil,traceback
import unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/UIReadability_20261102';O.mkdir(exist_ok=True)
sys.path.insert(0,str(P/'Scripts/Acquisition'))
from readability_text_ko import DETAILS,SKILL_COPY,STAT_COPY
R={'success':False,'saved':[],'combat_preserved':{},'stat_descriptions':0}
def backup(asset):
    relative=asset.get_path_name().split('.')[0].replace('/Game/','Content/')+'.uasset'
    target=O/'BeforeApply'/relative;target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists() and (P/relative).exists():shutil.copy2(P/relative,target)
def save(asset):
    assert unreal.EditorAssetLibrary.save_loaded_asset(asset,False);R['saved'].append(asset.get_path_name())
try:
    style=unreal.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle');assert style;backup(style)
    for name,value in {'body_size':9,'title_size':14,'name_size':11,'small_size':9,'stat_size':10,'stat_row_height':18,
                       'content_padding':6,'inventory_slot_size':32,'inventory_icon_size':22,'skill_frame_size':30,'tooltip_width':292,'tooltip_padding':12}.items():style.set_editor_property(name,value)
    colors=dict(style.get_editor_property('description_colors'))
    for key,rgba in {'강조':(.91,.73,.43,1),'물리':(.86,.83,.72,1),'화염':(.95,.39,.23,1),'마법':(.42,.74,.92,1),'회복':(.40,.81,.58,1)}.items():colors.setdefault(key,unreal.LinearColor(*rgba))
    style.set_editor_property('description_colors',colors)
    icons=dict(style.get_editor_property('description_icons'))
    for key,path in {'강화':'/Game/Game/UI/Art/T_service_stat','골드':'/Game/Game/UI/Art/T_service_money','회복':'/Game/Game/UI/Art/T_service_heal',
                     '마법검':'/Game/Game/Art/Items/Weapons/Excalibur/Textures/T_throw_icon_v02_32x32'}.items():
        texture=unreal.load_asset(path);assert texture,path
        icons.setdefault(key,unreal.ARRunInlineIcon(image=texture,line_scale=1,label=unreal.Text(key)))
    style.set_editor_property('description_icons',icons)
    names=dict(style.get_editor_property('stat_names'));descriptions=dict(style.get_editor_property('stat_descriptions'))
    for line in (P/'Docs/Guides/common/OBJECT_STAT_GUIDE_KO.html').read_text(encoding='utf-8-sig').splitlines():
        if not re.match(r"^\['[A-Z]",line):continue
        row=ast.literal_eval(line.rstrip().rstrip(','));camel,label,category,unit,summary,detail=row[:6]
        key=re.sub(r'(?<!^)(?=[A-Z])','_',camel).upper();stat=getattr(unreal.ARStatType,key)
        names.setdefault(stat,unreal.Text(label))
        current=descriptions.get(stat)
        if not current or (str(current.summary)==summary and str(current.detail)==summary+'\n\n'+detail):
            short,full=STAT_COPY[camel]
            descriptions[stat]=unreal.ARRunStatDescription(summary=unreal.Text(short),detail=unreal.Text(short+'\n\n'+full))
    assert len(descriptions)>=54
    style.set_editor_property('stat_names',names);style.set_editor_property('stat_descriptions',descriptions);R['stat_descriptions']=len(descriptions);save(style)
    for name in ('WBP_RunUIRoot','WBP_RunHUD'):backup(unreal.load_asset('/Game/Game/UI/Widgets/'+name))
    assert unreal.ARRunUIAuthoringLibrary.apply_readability_layouts()
    poses=json.loads((P/'Scripts/Acquisition/Data/weapon_preview_poses.json').read_text(encoding='utf-8'))['families']
    for family,samples in poses.items():
        folder='/Game/Game/Objects/Items/Weapons/'+family+'/UI';unreal.EditorAssetLibrary.make_directory(folder)
        path=folder+'/DA_InventoryPose';asset=unreal.load_asset(path)
        if asset:backup(asset)
        else:
            factory=unreal.DataAssetFactory();factory.set_editor_property('data_asset_class',unreal.ARRunWeaponPreviewDefinition)
            asset=unreal.AssetToolsHelpers.get_asset_tools().create_asset('DA_InventoryPose',folder,unreal.ARRunWeaponPreviewDefinition,factory)
        assert asset
        rows=[]
        for source in samples['poses']:
            pose=unreal.ARRunWeaponPreviewPose()
            for name,key in [('GripOffset','grip_offset'),('Size','size'),('Pivot','pivot')]:pose.set_editor_property(name,unreal.Vector2D(*source[key]))
            for name,key in [('AngleDegrees','angle_degrees'),('bInFront','in_front'),('bValid','valid')]:pose.set_editor_property(name,source[key])
            rows.append(pose)
        assert len(rows)==8;asset.set_editor_property('poses',rows);asset.set_editor_property('turn_speed',samples['turn_speed']);save(asset)
        da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family);assert da;backup(da)
        before=unreal.ARRunUIAuthoringLibrary.definition_gameplay_snapshot(da)
        text=DETAILS[family]
        text+='\n\n<강조>아발론 성장 기록</>\n이미 얻은 아발론 영구 성장 기록은 같은 플레이어가 무기 단계를 바꾸어도 초기화되지 않습니다.'
        if family!='SealedCaliburn':text+='\n\n<강조>호숫가 여인의 축복</>\n마법검을 보유하고 검술과 함께 사용합니다. AAA1S에서는 보유 마법검이 회전하며 공격하고, 투척으로 적중시킬 수 있습니다.'
        da.set_editor_property('detailed_description',unreal.Text(text));da.set_editor_property('inventory_preview_pose',asset)
        skills=list(da.get_editor_property('skill_definitions'))
        for skill in skills:
            key=str(skill.skill_id);lookup={'KnightSwordsmanship':'Skill1','TorchLight':'Skill2','Liberation':'Inheritance'}.get(key,key)
            assert lookup in SKILL_COPY,key
            copy=SKILL_COPY[lookup]
            if lookup=='Skill2':
                if family=='SealedCaliburn':copy='현재 마나와 최대 마나의50% 중 작은 양을 모아 검을 달군 뒤 격발합니다. 봉인 단계에는 완충 해방이 없습니다.\n쿨타임은 격발 후 시작하며, 격발 전 취소하면 취소 시점부터 적용됩니다.'
                elif family=='Caliburn':copy+='\n3초를 모으면 반경400cm로 완충 해방합니다. 차징 중에는3초 동안 경직 저항이2배가 됩니다.'
                else:copy+='\n3초를 모으면 반경400cm로 완충 해방합니다. 차징 중 슈퍼아머와 상태이상 면역을 얻고, 완충은 적 보호막을 무시·제거합니다.'
            skill.set_editor_property('skill_description',unreal.Text(copy))
        da.set_editor_property('skill_definitions',skills)
        after=unreal.ARRunUIAuthoringLibrary.definition_gameplay_snapshot(da)
        (O/(family+'_combat_before.txt')).write_text(before,encoding='utf-8');(O/(family+'_combat_after.txt')).write_text(after,encoding='utf-8')
        assert before==after,'Combat definition changed: '+family
        R['combat_preserved'][family]=True;save(da)
    R['success']=True
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    (O/'apply_result.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    out=P/'Saved/AcquisitionUI_20261102'/(os.environ.get('AR_UI_RUN_NAME','ReadabilityApply')+'-result.json');out.write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
