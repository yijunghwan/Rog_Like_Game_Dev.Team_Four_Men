"""Enable a display-only menu click pulse; preserve all unrelated saved content."""
from pathlib import Path
import hashlib,json,os,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve()
context=(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
W=P/'Saved/CursorClick_20261106';O=P/'Saved/AcquisitionUI_20261102'
NAME=os.environ.get('AR_UI_RUN_NAME','CursorClickApply');CHECK=os.environ.get('AR_CURSOR_CLICK_MODE')=='check'
R={'success':False,'checks':[],'saved':[],'context':context}
def ck(v,label):
 R['checks'].append({'name':label,'ok':bool(v)})
 if not v:raise AssertionError(label)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def stable(v):
 if isinstance(v,unreal.Object):return v.get_path_name()
 if hasattr(v,'export_text'):return v.export_text()
 if hasattr(v,'items'):return {str(k):stable(x) for k,x in v.items()}
 if hasattr(v,'__iter__') and not isinstance(v,(str,bytes)):return [stable(x) for x in v]
 return str(v)
FIELDS=('font','small_font','heading_font','body_size','title_size','name_size','small_size','stat_size','stat_row_height','content_padding','inventory_slot_size','inventory_icon_size','skill_frame_size','tooltip_width','tooltip_padding','description_colors','description_icons','stat_descriptions','images','slice_margins','player_idle_atlas','player_idle_frame_count','player_idle_fps','dim_color','stat_names','text_color','accent_color','use_pixel_cursors','aim_cursor')
try:
 style=unreal.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle');ck(bool(style),'saved style loaded')
 menu=style.get_editor_property('menu_cursor');snapshot=W/'style-before.json'
 if CHECK:base=json.loads(snapshot.read_text(encoding='utf-8'))
 else:
  ck(not snapshot.exists(),'fresh click migration')
  base={k:stable(style.get_editor_property(k)) for k in FIELDS}
  base['menu']={'image':menu.image.get_path_name(),'hotspot':[menu.hotspot.x,menu.hotspot.y],'scale':menu.pixel_scale,'width':menu.display_width}
  snapshot.write_text(json.dumps(base,ensure_ascii=False,indent=2),encoding='utf-8')
  ck(menu.display_width==48 and not menu.animate_clicks,'existing48 pixel menu with animation off')
  menu.set_editor_property('animate_clicks',True);menu.set_editor_property('click_duration',.18)
  style.set_editor_property('menu_cursor',menu)
  ck(unreal.EditorAssetLibrary.save_loaded_asset(style,False),'save style only');R['saved'].append(style.get_path_name())
 menu=style.get_editor_property('menu_cursor')
 ck(menu.animate_clicks and abs(menu.click_duration-.18)<.0001,'saved click pulse180ms')
 ck({'image':menu.image.get_path_name(),'hotspot':[menu.hotspot.x,menu.hotspot.y],'scale':menu.pixel_scale,'width':menu.display_width}==base['menu'],'image48 pixel size and click point unchanged')
 ck({k:stable(style.get_editor_property(k)) for k in FIELDS}=={k:base[k] for k in FIELDS},'all other UI fields and aim cursor unchanged')
 hashes=json.loads((W/'baseline.json').read_text(encoding='utf-8'))
 changed=[rel for rel,digest in hashes.items() if not (P/rel).is_file() or sha(P/rel)!=digest]
 ck(set(changed)=={str(Path('Content/Game/UI/Styles/DA_RunUIStyle.uasset'))},'all other Content Config unchanged including maps NPC weapons textures')
 R.update(success=True,changed=changed)
except Exception:
 R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:(O/(NAME+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
