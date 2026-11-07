"""Launch one owned editor and reject stale test results."""
from pathlib import Path
import json,os,subprocess,sys,time
P=Path(__file__).resolve().parents[2];O=P/'Saved/RoomVariantMapFix_20261107';O.mkdir(exist_ok=True)
tag='before' if '--baseline' in sys.argv else 'after'
cmd=['C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',str(P/'Action_RogueLike.uproject'),
 '-ExecutePythonScript='+str(P/'Scripts/MapDelivery/test_variant_map_display_pie.py'),'-RenderOffscreen','-windowed',
 '-ResX=1280','-ResY=720','-ForceRes','-unattended','-nosound','-nop4','-nosplash','-abslog='+str(O/(tag+'.log'))]
env={**os.environ,'AR_UI_TEST_MAP':'/Game/Game/Maps/Variants/L_RoomVariants','AR_UI_RUN_NAME':'VariantMapDisplay','AR_VARIANT_MAP_BASELINE':'1' if tag=='before' else '0'}
started=time.time()
with (O/(tag+'-stdout.log')).open('w',encoding='utf-8') as log:
    run=subprocess.run(cmd,cwd=P,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300,creationflags=subprocess.CREATE_NO_WINDOW)
receipt=O/(tag+'-result.json')
result=json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() and receipt.stat().st_mtime>=started else {}
report=dict(exit_code=run.returncode,success=result.get('success',False),checks=len(result.get('checks',[])),error=result.get('error'))
(O/(tag+'-execution.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
sys.exit(0 if run.returncode==0 and report['success'] else 1)
