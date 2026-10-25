"""Collect successful final attempts, retaining the initial setup failure separately."""
import pathlib,json,subprocess,sys
P=pathlib.Path(__file__).resolve().parents[2];O=P/'Saved/Integration034'
def git(*args,cwd=P):return subprocess.check_output(['git',*args],cwd=cwd,text=True).strip()
rows={}
for name in ['suite-facility_reload.json','suite-facility_pie-map_rooms-player_actions-player_gpu-relic_vfx.json','suite-player_gpu.json']:
    for row in json.loads((O/name).read_text(encoding='utf-8')):rows[row['name']]=row
assert len(rows)==6 and all(r['success'] and r['exitCode']==0 for r in rows.values()),rows
errors={}
for name in rows:
    t=(O/(name+'.log')).read_text(encoding='utf-8-sig',errors='replace')
    errors[name]=[s for s in t.splitlines() if any(x in s for x in ['Blueprint Runtime Error','Accessed None','LogScript: Error','Fatal error','Unhandled Exception','LogPython: Error'])]
assert not any(errors.values()),errors
native=json.loads((O/'Automation/index.json').read_text(encoding='utf-8-sig'));assert native['succeeded']==100 and native['failed']==native['notRun']==0
assert int((O/'native-exit.txt').read_text())==0
for name in ['BuildEditor.log','BuildGameIntegration034.log']:assert 'Result: Succeeded' in (P/'Saved/Logs'/name).read_text(encoding='utf-8-sig',errors='replace')
original=P.parent/'Action_RogueLike';assert not git('status','--porcelain',cwd=original),'Original working tree changed'
assert git('rev-parse','HEAD',cwd=original).startswith('1e9472e')
integrity=json.loads((O/'integrity.json').read_text(encoding='utf-8'));assert integrity['success']
gpu=json.loads((P/'Saved/LocalPatch_0_3_3_3/pie_gpu.json').read_text(encoding='utf-8'));assert len(gpu['captures'])==15
final='--final' in sys.argv
if final:
    for ref in ['1e9472e','fad8473']:assert subprocess.run(['git','merge-base','--is-ancestor',ref,'HEAD'],cwd=P).returncode==0
    assert not git('status','--porcelain'),'Integration working tree is not clean'
report={'success':True,'mergeCommitted':final,'integrationHead':git('rev-parse','HEAD'),'branch':git('branch','--show-current'),'sourcePushCommit':'1e9472e','updateCommit':'fad8473','version':'0.3.4','tests':list(rows.values()),'nativeAutomation':{k:native[k] for k in ['succeeded','succeededWithWarnings','failed','notRun','totalDuration']},'editorBuild':True,'developmentGameBuild':True,'runtimeErrorCounts':{k:len(v) for k,v in errors.items()},'integrity':integrity,'gpuCaptures':15,'originalWorktreeClean':True,'initialTestSetupFailure':'GPU test imported an authoring generator requiring private ArtSource; import removed, successful retry retained','productionContentChangedForRetry':False,'integrationBranchPushed':False,'mainUpdateChanged':False,'shippingOrPackageTested':False}
(O/('FINAL_STATUS.json' if final else 'execution-summary.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
