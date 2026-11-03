"""Align the two approved Caliburn sprites to the existing Excalibur grip, without moving art pixels."""
import hashlib,json,shutil,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/CaliburnAlignment_20261030';OUT.mkdir(parents=True,exist_ok=True)
ROOT='/Game/Game/Art/Items/Weapons/Excalibur/Sprites/'
NAMES=['S_caliburn_v19_white_center_32x64','S_sealed_caliburn_v03_caliburn_palette_32x64']
R={'success':False,'sprites':[]}
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def digest(q):return hashlib.sha256(q.read_bytes()).hexdigest()
try:
    require(not(OUT/'pivot_patch.json').exists(),'Already attempted; inspect the saved receipt')
    paths={P/('Content/'+ROOT.removeprefix('/Game/')+n+'.uasset') for n in NAMES}
    protected={str(q.relative_to(P)):digest(q) for root in ['Content','Source','Config','ArtSource'] for q in (P/root).rglob('*') if q.is_file() and q not in paths}
    (OUT/'pivot_protected.json').write_text(json.dumps(protected,indent=2),encoding='utf8')
    backup=P.parent/'_Backups/CaliburnGrip_20261030'
    reference=unreal.load_asset(ROOT+'S_excalibur_v18_wide_fuller_32x64');pivot=reference.get_editor_property('custom_pivot_point')
    require(reference.get_editor_property('pivot_mode')==unreal.SpritePivotMode.CUSTOM and abs(pivot.x-16)<.001 and abs(pivot.y-11)<.001,'Confirmed Excalibur grip')
    for name in NAMES:
        q=P/('Content/'+ROOT.removeprefix('/Game/')+name+'.uasset');dest=backup/q.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
        require(not dest.exists(),'Do not overwrite original backup');shutil.copy2(q,dest);require(digest(q)==digest(dest),'Verified backup')
        sprite=unreal.load_asset(ROOT+name);tex=sprite.get_editor_property('source_texture');row={'asset':sprite.get_path_name(),'before_mode':str(sprite.get_editor_property('pivot_mode')),'before_pivot':str(sprite.get_editor_property('custom_pivot_point')),'texture':tex.get_path_name()}
        require(sprite.get_editor_property('pivot_mode')==unreal.SpritePivotMode.CENTER_CENTER,'Expected existing centered pivot')
        sprite.set_editor_property('pivot_mode',unreal.SpritePivotMode.CUSTOM);sprite.set_editor_property('custom_pivot_point',unreal.Vector2D(pivot.x,pivot.y))
        require(unreal.EditorAssetLibrary.save_loaded_asset(sprite,only_if_is_dirty=False),'Save adjusted pivot')
        row.update(after_mode=str(sprite.get_editor_property('pivot_mode')),after_pivot=str(sprite.get_editor_property('custom_pivot_point')));R['sprites'].append(row)
    require(all(digest(P/q)==sha for q,sha in protected.items()),'Unrelated file/source texture changed')
    R.update(success=True,pivot=[pivot.x,pivot.y],correction_native_pixels=21,correction_cm_at_existing_scale=65.625,protected_files=len(protected),backup=str(backup))
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
(OUT/'pivot_patch.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
