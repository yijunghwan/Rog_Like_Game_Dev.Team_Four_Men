"""Resize only the menu cursor; preserve current user weapon and UI settings."""
from pathlib import Path
import hashlib,json,os,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve()
context=(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
W=P/'Saved/CursorGem48_20261106';W.mkdir(exist_ok=True)
O=P/'Saved/AcquisitionUI_20261102';O.mkdir(exist_ok=True)
name=os.environ.get('AR_UI_RUN_NAME','CursorGem48Apply')
CHECK=os.environ.get('AR_CURSOR_GEM48_MODE')=='check'
R={'success':False,'checks':[],'saved':[],'context':context}
def ck(v,s):
 R['checks'].append({'name':s,'ok':bool(v)})
 if not v:raise AssertionError(s)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def stable(v):
 if isinstance(v,unreal.Object):return v.get_path_name()
 if hasattr(v,'export_text'):return v.export_text()
 if hasattr(v,'items'):return {str(k):stable(x) for k,x in v.items()}
 if hasattr(v,'__iter__') and not isinstance(v,(str,bytes)):return [stable(x) for x in v]
 return str(v)
FIELDS=('font','small_font','heading_font','body_size','title_size','name_size','small_size','stat_size','stat_row_height','content_padding','inventory_slot_size','inventory_icon_size','skill_frame_size','tooltip_width','tooltip_padding','description_colors','description_icons','stat_descriptions','images','slice_margins','player_idle_atlas','player_idle_frame_count','player_idle_fps','dim_color','stat_names','text_color','accent_color','use_pixel_cursors','aim_cursor')
try:
 path='/Game/Game/UI/Styles/DA_RunUIStyle';style=unreal.load_asset(path)
 ck(bool(style),'saved UI style loaded')
 menu=style.get_editor_property('menu_cursor')
 baseline=W/'baseline.json'
 if CHECK:base=json.loads(baseline.read_text(encoding='utf-8'))
 else:
  ck(not baseline.exists(),'fresh migration, check mode required for repeat')
  ck(menu.display_width==0 and menu.pixel_scale==2,'previous64 pixel menu cursor')
  ck((W/'Before/Content/Game/UI/Styles/DA_RunUIStyle.uasset').is_file(),'previous style backup exists')
  base={'style':{k:stable(style.get_editor_property(k)) for k in FIELDS},'menu':{'image':menu.image.get_path_name(),'hotspot':[menu.hotspot.x,menu.hotspot.y],'scale':menu.pixel_scale},'hashes':{}}
  for folder in ('Content','Config'):
   for f in (P/folder).rglob('*'):
    if f.is_file():base['hashes'][str(f.relative_to(P))]=sha(f)
  baseline.write_text(json.dumps(base,ensure_ascii=False,indent=2),encoding='utf-8')
  menu.set_editor_property('display_width',48)
  style.set_editor_property('menu_cursor',menu)
  ck(unreal.EditorAssetLibrary.save_loaded_asset(style,False),'save style only')
  R['saved'].append(style.get_path_name())
 menu=style.get_editor_property('menu_cursor');aim=style.get_editor_property('aim_cursor')
 ck(menu.display_width==48 and menu.pixel_scale==base['menu']['scale'],'48 screen pixels, legacy scale preserved')
 ck(menu.image.get_path_name()==base['menu']['image'],'gem texture unchanged')
 ck([menu.hotspot.x,menu.hotspot.y]==base['menu']['hotspot'],'native click point unchanged')
 ck(menu.image.blueprint_get_size_x()==32 and menu.image.blueprint_get_size_y()==32,'native32 menu texture')
 ck(aim.display_width==0 and aim.pixel_scale==2,'world compass remains64 pixels')
 ck({k:stable(style.get_editor_property(k)) for k in FIELDS}==base['style'],'all other style settings preserved')
 changed=[rel for rel,digest in base['hashes'].items() if not (P/rel).is_file() or sha(P/rel)!=digest]
 ck(set(changed)=={str(Path('Content/Game/UI/Styles/DA_RunUIStyle.uasset'))},'only style asset changed; all weapons, textures, maps and Config preserved')
 R.update(success=True,changed=changed)
except Exception:
 R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
 (O/(name+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
