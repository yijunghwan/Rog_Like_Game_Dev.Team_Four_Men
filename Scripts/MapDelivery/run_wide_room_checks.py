"""Launch the existing offscreen PIE harness with the new saved-room suite."""
from pathlib import Path
import json,os,subprocess,time,sys
p=Path(__file__).resolve().parents[2];folder='Saved/TwoThirdRooms_20261113' if '--two-thirds' in sys.argv else 'Saved/DoubleRooms_20261113' if '--double' in sys.argv else 'Saved/WallAudit_20261113' if '--walls' in sys.argv else 'Saved/WideRooms_20261112'
o=p/folder;o.mkdir(parents=True,exist_ok=True)
script=p/'Scripts/MapDelivery/test_wide_rooms_pie.py'
cmd=['C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',str(p/'Action_RogueLike.uproject'),
     '-ExecutePythonScript='+str(script),'-RenderOffscreen','-windowed','-ResX=1280','-ResY=720','-ForceRes',
     '-unattended','-nosound','-nop4','-nosplash','-abslog='+str(o/'main.log')]
env={**os.environ,'AR_UI_TEST_MAP':'/Game/Game/Maps/Main/LevelTestXY','AR_UI_RUN_NAME':'WideRooms','AR_WIDE_REPORT_DIR':folder,
     'AR_WALL_VISUAL_AUDIT':'1' if '--walls' in sys.argv else '0'}
started=time.time()
with (o/'main-stdout.log').open('w',encoding='utf-8') as log:
    run=subprocess.run(cmd,cwd=p,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=360,creationflags=subprocess.CREATE_NO_WINDOW)
file=o/'main-visits.json';r=json.loads(file.read_text(encoding='utf-8')) if file.exists() and file.stat().st_mtime>=started else {}
result=dict(exit_code=run.returncode,success=r.get('success',False),checks=len(r.get('checks',[])),error=r.get('error'))
(o/'main-execution.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False));sys.exit(0 if run.returncode==0 and result['success'] else 1)
