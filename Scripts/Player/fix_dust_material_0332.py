"""Finish dust alpha binding only; no body, weapon, test pawn or map saves."""
import sys,json,traceback,time
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'));import patch_local_0332 as patch
from blueprint_tools import *
started=time.monotonic();callback=None;unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def tick(dt):
 global callback
 if time.monotonic()-started<2:return
 unreal.unregister_slate_post_tick_callback(callback)
 try:
  material=unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
  manifest=json.loads((patch.PACK/'manifest.json').read_text())
  for mode in ['Run','Roll']:
   for di,dr in enumerate(patch.DIRS):
    seq=next(s for s in manifest['sequences'] if s['mode']==mode and s['direction']==dr)
    for f in range(8):
     sprite=A.load_asset(patch.ART+'/Sprites/'+f'S_Dust_{mode}_{dr}_{f:02}');sprite.set_editor_property('bSnapPivotToPixelGrid',False);sprite.set_editor_property('custom_pivot_point',unreal.Vector2D(f*32+seq['pivot'][0],di*32+seq['pivot'][1]));save(sprite)
    clip=A.load_asset(patch.ART+'/Flipbooks/FB_Dust_'+mode+'_'+dr);clip.set_editor_property('default_material',material);save(clip)
  patch.build_dust();(patch.O/'dust-material.json').write_text(json.dumps(dict(success=True,flipbooks=16,spriteAtlasPivotsCorrected=128,material=material.get_path_name())),encoding='utf-8')
 except Exception:
  (patch.O/'dust-material-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc());unreal.SystemLibrary.quit_editor();return
 if 'DustCapture' in unreal.SystemLibrary.get_command_line():
  source=P/'Scripts/Player/test_local_0332.py';exec(compile(source.read_text(encoding='utf-8'),str(source),'exec'),{'__name__':'__main__'})
 else:unreal.SystemLibrary.quit_editor()
callback=unreal.register_slate_post_tick_callback(tick)
