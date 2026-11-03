"""Run actual Unreal automation; receipts are separate from design-preview checks."""
from pathlib import Path
import argparse,json,re,subprocess,sys

P=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser()
parser.add_argument('--prefix',default='AR.Acquisition')
parser.add_argument('--name',default='Core')
parser.add_argument('--timeout',type=int,default=240)
args=parser.parse_args()
assert re.fullmatch(r'AR\.[A-Za-z0-9_.]*',args.prefix)
assert re.fullmatch(r'[A-Za-z0-9_-]+',args.name)
O=P/'Saved/AcquisitionUI_20261102';O.mkdir(exist_ok=True)
report=O/args.name;log=O/(args.name+'.log')
exe=Path('C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe')
cmd=[str(exe),str(P/'Action_RogueLike.uproject'),'/Engine/Maps/Entry','-unattended','-nop4','-NullRHI','-nosound','-nosplash',
     '-ExecCmds=Automation RunTests '+args.prefix,'-TestExit=Automation Test Queue Empty','-ReportExportPath='+str(report),'-abslog='+str(log)]
# The repository requires a fresh read before every execution, also when run independently.
context=(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
(O/(args.name+'-context.json')).write_text(json.dumps(context,ensure_ascii=False,indent=2),encoding='utf-8')
with (O/(args.name+'-stdout.log')).open('w',encoding='utf-8') as output:
    proc=subprocess.Popen(cmd,cwd=P,stdout=output,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    try:code=proc.wait(timeout=args.timeout)
    except subprocess.TimeoutExpired:
        proc.kill();proc.wait();code=-1
data=json.loads((report/'index.json').read_text(encoding='utf-8-sig')) if (report/'index.json').is_file() else {}
result={'prefix':args.prefix,'exit_code':code,'succeeded':data.get('succeeded',0)+data.get('succeededWithWarnings',0),
        'succeeded_with_warnings':data.get('succeededWithWarnings',0),'failed':data.get('failed',None),
        'not_run':data.get('notRun',None),'report':str(report),'log':str(log),'tests':[
            {'path':t.get('fullTestPath'),'state':t.get('state')} for t in data.get('tests',[])]}
(O/(args.name+'-result.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
sys.exit(0 if code==0 and result['succeeded']>0 and result['failed']==0 else 1)
