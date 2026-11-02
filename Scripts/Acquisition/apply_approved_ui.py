"""Explicit, backed-up presentation migration to the approved 640x360 layout.

Run once when adopting this layout. Normal asset import preserves Designer edits.
No skill graphs, stats, encounter settings or acquisition rules are changed.
"""
from pathlib import Path
import json,os,shutil,traceback
import unreal

P=Path(unreal.Paths.project_dir()).resolve()
O=P/'Saved/AcquisitionUI_20261102';O.mkdir(exist_ok=True)
R={'success':False,'saved':[],'previews':{},'context':(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]}
E=unreal.EditorAssetLibrary

def backup(asset):
    rel=asset.get_path_name().split('.')[0].replace('/Game/','Content/')+'.uasset'
    target=O/'BeforeApprovedLayout'/rel;target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():shutil.copy2(P/rel,target)

def save(asset):
    assert E.save_loaded_asset(asset,False),asset.get_path_name()
    R['saved'].append(asset.get_path_name())

def color(hex_value):
    values=[int(hex_value[i:i+2],16)/255 for i in (0,2,4)]
    return unreal.LinearColor(*[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in values],1)

try:
    style=unreal.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle');assert style;backup(style)
    for key,family in [('font','Galmuri11'),('small_font','Galmuri9'),('heading_font','Galmuri14')]:
        font=unreal.load_asset('/Game/Game/UI/Fonts/FF_'+family+'_Font');assert font
        style.set_editor_property(key,font)
    for key,value in [('text_color',color('e0e1d9')),('accent_color',color('eedcb5')),('dim_color',color('a0a6a9')),
                      ('body_size',12),('title_size',15),('player_idle_frame_count',24),('player_idle_fps',8.)]:
        style.set_editor_property(key,value)
    atlas=unreal.load_asset('/Game/Game/Art/Characters/Player/PixelV04/Textures/T_Player_Idle');assert atlas
    style.set_editor_property('player_idle_atlas',atlas);save(style)
    rows={'Charges':('충전',0,False,'KnightSwordsmanship'),'Recharge':('',0,True,''),
          'Inheritance':('계승',2,True,''),'Recoil':('반동',2,True,''),
          'Lightning':('벼락',1,False,''),'MagicSwords':('마법검',1,False,'')}
    for family in ('SealedCaliburn','Caliburn','Excalibur'):
        da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family);assert da;backup(da)
        runtime=unreal.get_default_object(da.get_editor_property('runtime_behavior_class'))
        sprite=runtime.get_editor_property('FamilyBlade');assert sprite
        texture=sprite.get_editor_property('source_texture');assert texture
        da.set_editor_property('inventory_preview_texture',texture)
        R['previews'][family]=texture.get_path_name()
        definitions=list(da.get_editor_property('ui_state_display_definitions'))
        for d in definitions:
            tag=str(unreal.GameplayTagLibrary.get_tag_name(d.state_id));suffix=tag.rsplit('.',1)[-1]
            if suffix not in rows:continue
            label,line,hide,skill=rows[suffix]
            for key,value in [('hud_short_label',unreal.Text(label)),('hud_line',line),('hud_hide_when_zero',hide),('hud_skill_id',unreal.Name(skill))]:
                d.set_editor_property(key,value)
            d.set_editor_property('hud_time_seconds',suffix in ('Recharge','Inheritance','Recoil'))
            if suffix=='Lightning':d.set_editor_property('display_type',unreal.ARItemUIStateDisplayType.NUMBER)
        da.set_editor_property('ui_state_display_definitions',definitions);save(da)
    for name in ('WBP_RunUIRoot','WBP_RunHUD'):
        asset=unreal.load_asset('/Game/Game/UI/Widgets/'+name);assert asset;backup(asset)
    assert unreal.ARRunUIAuthoringLibrary.apply_approved_layouts()
    R['success']=True
except Exception:
    R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    (O/(os.environ.get('AR_UI_RUN_NAME','ApprovedLayout')+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
