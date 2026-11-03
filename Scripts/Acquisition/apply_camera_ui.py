"""Move only existing HUD slots to viewport anchors; preserve Designer content."""
from pathlib import Path
import json,os,shutil,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/AcquisitionUI_20261102'
R={'success':False}
try:
    source=P/'Content/Game/UI/Widgets/WBP_RunHUD.uasset'
    backup=O/'BeforeCameraLayout/WBP_RunHUD.uasset';backup.parent.mkdir(parents=True,exist_ok=True)
    if not backup.exists():shutil.copy2(source,backup)
    assert unreal.ARRunUIAuthoringLibrary.apply_camera_anchors()
    R.update(success=True,scope='Existing HUD slot anchors only; no camera/gameplay changes')
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    (O/(os.environ.get('AR_UI_RUN_NAME','CameraLayout')+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
