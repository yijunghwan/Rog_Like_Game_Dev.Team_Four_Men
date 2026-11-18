"""One entry point; only a compact summary is printed on successful runs."""
from pathlib import Path
import argparse,copy,json,os,subprocess,sys,uuid
from ui_check_contract import CASES,expected,validate
P=Path(__file__).resolve().parents[2]
def self_test():
    suites=['markup'];run='probe';valid={'schema':1,'run_id':run,'success':True,'cases':[{'id':x,'ok':True} for x in expected(suites)]}
    assert validate(valid,run,suites,0)==3
    for mode in ['exit','stale','missing','duplicate','false_case','false_success']:
        r=copy.deepcopy(valid);code=0
        if mode=='exit':code=6
        elif mode=='stale':r['run_id']='old'
        elif mode=='missing':r['cases'].pop()
        elif mode=='duplicate':r['cases'].append(r['cases'][0])
        elif mode=='false_case':r['cases'][0]['ok']=False
        else:r['success']=False
        try:validate(r,run,suites,code)
        except ValueError:continue
        raise AssertionError('Accepted invalid receipt: '+mode)
    print('PASS runner contract: valid result + six failure paths')
def main():
    a=argparse.ArgumentParser();a.add_argument('--suite',action='append',choices=list(CASES));a.add_argument('--all',action='store_true');a.add_argument('--self-test',action='store_true');a.add_argument('--width',type=int,default=1280);a.add_argument('--height',type=int,default=720);args=a.parse_args()
    if args.self_test:self_test();return 0
    suites=list(CASES) if args.all or not args.suite else list(dict.fromkeys(args.suite))
    run='UICheck_'+uuid.uuid4().hex[:12];out=P/'Saved/UIRevisionChecks'/run;out.mkdir(parents=True)
    env=dict(os.environ,AR_UI_CASE_RUN=run,AR_UI_SUITES=','.join(suites),AR_UI_CASE_OUTPUT=str(out))
    cmd=[sys.executable,str(P/'Scripts/Acquisition/run_editor_script.py'),'Scripts/Acquisition/test_ui_revision_pie.py','--name',run,'--editor','--render','--width',str(args.width),'--height',str(args.height)]
    (out/'requested.json').write_text(json.dumps(dict(run_id=run,suites=suites,expected=sorted(expected(suites)))),encoding='utf-8')
    with (out/'process.log').open('w',encoding='utf-8') as log:
        process=subprocess.run(cmd,cwd=P,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=660,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        result=json.loads((out/'result.json').read_text(encoding='utf-8'));count=validate(result,run,suites,process.returncode)
    except (OSError,ValueError) as error:
        summary=dict(success=False,run_id=run,error=str(error),artifacts=str(out))
        (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
        print('FAIL',str(error)[-1600:]);print('Evidence:',out);return 1
    summary=dict(success=True,run_id=run,suites=suites,cases=count,artifacts=str(out))
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'PASS {", ".join(suites)}: {count} required cases');print('Evidence:',out);return 0
if __name__=='__main__':raise SystemExit(main())
