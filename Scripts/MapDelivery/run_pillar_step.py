"""Own one editor process; logs and JSON receipts stay in Saved."""
from pathlib import Path
import os,subprocess,sys,json,time
P=Path(__file__).resolve().parents[2];O=P/'Saved/PillarPlacement_20261113';O.mkdir(exist_ok=True)
name,script=sys.argv[1:3];render='--render' in sys.argv
args=[a for a in sys.argv[3:] if a!='--render']
command=['C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',str(P/'Action_RogueLike.uproject')]
command+=['-ExecutePythonScript='+str(P/script),'-RenderOffscreen','-windowed','-ResX=1600','-ResY=1000','-ForceRes'] if render else ['-run=pythonscript','-script='+str(P/script),'-NullRHI']
command+=['-unattended','-nosound','-nop4','-nosplash','-abslog='+str(O/(name+'.log'))]+args
env={**os.environ,'AR_UI_TEST_MAP':'/Game/Game/Maps/Main/LevelTestXY','AR_UI_RUN_NAME':'PillarPlacement'}
started=time.time()
with (O/(name+'-stdout.log')).open('w',encoding='utf-8') as log:
    run=subprocess.run(command,cwd=P,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=420,creationflags=subprocess.CREATE_NO_WINDOW)
result=dict(step=name,exit_code=run.returncode,log=str(O/(name+'.log')))
if render and Path(script).name=='test_square_pillars_pie.py':
    receipt=O/'pie-result.json'
    data=json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() and receipt.stat().st_mtime>=started else {}
    result.update(success=data.get('success',False),checks=len(data.get('checks',[])),error=data.get('error'))
    (O/(name+'-execution.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
sys.exit(0 if run.returncode==0 and result.get('success',True) else 1)
