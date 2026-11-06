"""Approved straight compass + two-times display. Saves only texture and style."""
from pathlib import Path
import hashlib,json,os,shutil,struct,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve()
context=(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
W=P/'Saved/CursorV07_20261106';W.mkdir(exist_ok=True)
O=P/'Saved/AcquisitionUI_20261102';name=os.environ.get('AR_UI_RUN_NAME','CursorV07Apply')
CHECK=os.environ.get('AR_CURSOR_V07_MODE')=='check'
R={'success':False,'checks':[],'saved':[],'context':context}
def ck(v,s):
 R['checks'].append({'name':s,'ok':bool(v)})
 if not v:raise AssertionError(s)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def disk(a):return P/'Content'/(a.removeprefix('/Game/')+'.uasset')
def stable(v):
 if isinstance(v,unreal.Object):return v.get_path_name()
 if hasattr(v,'export_text'):return v.export_text()
 if hasattr(v,'items'):return {str(k):stable(x) for k,x in v.items()}
 if hasattr(v,'__iter__') and not isinstance(v,(str,bytes)):return [stable(x) for x in v]
 return str(v)
FIELDS=('font','small_font','heading_font','body_size','title_size','name_size','small_size','stat_size','stat_row_height','content_padding','inventory_slot_size','inventory_icon_size','skill_frame_size','tooltip_width','tooltip_padding','description_colors','description_icons','stat_descriptions','images','slice_margins','player_idle_atlas','player_idle_frame_count','player_idle_fps','dim_color','stat_names','text_color','accent_color','use_pixel_cursors')
try:
 stylepath='/Game/Game/UI/Styles/DA_RunUIStyle';aimpath='/Game/Game/UI/Art/Cursors/T_Cursor_Aim_32'
 royalpath='/Game/Game/UI/Art/Cursors/T_Cursor_RoyalGem_32'
 style=unreal.load_asset(stylepath);ck(bool(style),'current style')
 baseline=W/'baseline.json'
 if CHECK:base=json.loads(baseline.read_text(encoding='utf-8'))
 else:
  ck(not baseline.exists(),'fresh migration; use check for subsequent verification')
  base={'style':{k:stable(style.get_editor_property(k)) for k in FIELDS},'hashes':{}}
  for folder in ('Content','Source','Config'):
   for f in (P/folder).rglob('*'):
    if f.is_file():base['hashes'][str(f.relative_to(P))]=sha(f)
  for a in (stylepath,aimpath):
   f=disk(a);dst=W/'Before'/f.relative_to(P);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dst)
  baseline.write_text(json.dumps(base,ensure_ascii=False,indent=2),encoding='utf-8')
 source=P/'ArtSource/UI/Cursor_Drafts_20261104/v07/Cursor_Compass_Straight_32.png'
 ck(sha(source)=='af561d5da21efeb37078095114c380151fe2f0373deefc6577820a1f3011564c','approved v07 pixels')
 ck(struct.unpack('>II',source.read_bytes()[16:24])==(32,32),'native32')
 if not CHECK:
  task=unreal.AssetImportTask()
  for k,v in {'filename':str(source),'destination_path':aimpath.rsplit('/',1)[0],'destination_name':aimpath.rsplit('/',1)[1],'automated':True,'replace_existing':True,'replace_existing_settings':False,'save':False}.items():task.set_editor_property(k,v)
  unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
 aim=unreal.load_asset(aimpath);royal=unreal.load_asset(royalpath)
 settings={'filter':unreal.TextureFilter.TF_NEAREST,'mip_gen_settings':unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,'lod_group':unreal.TextureGroup.TEXTUREGROUP_UI,'compression_settings':unreal.TextureCompressionSettings.TC_EDITOR_ICON,'srgb':True}
 if not CHECK:
  for k,v in settings.items():aim.set_editor_property(k,v)
  for prop,image,xy in [('aim_cursor',aim,16),('menu_cursor',royal,5)]:
   style.set_editor_property(prop,unreal.ARRunCursorStyle(image=image,hotspot=unreal.Vector2D(xy,xy),pixel_scale=2))
  for a in (aim,style):ck(unreal.EditorAssetLibrary.save_loaded_asset(a,False),'save '+a.get_name());R['saved'].append(a.get_path_name())
 for k,v in settings.items():ck(aim.get_editor_property(k)==v,'texture '+k)
 for prop,image,xy in [('aim_cursor',aim,16),('menu_cursor',royal,5)]:
  value=style.get_editor_property(prop);ck(value.image==image and value.pixel_scale==2 and (value.hotspot.x,value.hotspot.y)==(xy,xy),'cursor '+prop)
 ck({k:stable(style.get_editor_property(k)) for k in FIELDS}==base['style'],'other style fields unchanged')
 allowed={str(disk(a).relative_to(P)) for a in (aimpath,stylepath)}
 changed=[rel for rel,d in base['hashes'].items() if not (P/rel).is_file() or sha(P/rel)!=d]
 ck(set(changed)<=allowed,'all unrelated Source Config Content including gem unchanged')
 ck(sha(disk(royalpath))==base['hashes'][str(disk(royalpath).relative_to(P))],'RoyalGem texture preserved')
 R['changed']=changed;R['success']=True
except Exception:
 R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
 (O/(name+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
 if not CHECK:(W/'applied.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
