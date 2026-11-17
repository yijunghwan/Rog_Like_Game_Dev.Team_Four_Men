"""Build the UI patch using workspace-local logs/temp and the standard local executor."""
from pathlib import Path
import os,sys,subprocess
P=Path(__file__).resolve().parents[2];O=P/'Saved'/(sys.argv[2] if len(sys.argv)>2 else 'UITonePatch_20261117')
assert O.resolve().parent==(P/'Saved').resolve()
kind=sys.argv[1] if len(sys.argv)>1 else 'Editor';assert kind in ['Editor','Game']
temp=O/'BuildTemp';temp.mkdir(exist_ok=True)
cache=O/'BuildCache';cache.mkdir(exist_ok=True)
env=dict(os.environ,TMP=str(temp),TEMP=str(temp),UBA_ROOT=str(cache))
target='Action_RogueLikeEditor' if kind=='Editor' else 'Action_RogueLike'
cmd=['C:/Program Files/Epic Games/UE_5.8/Engine/Build/BatchFiles/Build.bat',target,'Win64','Development',
     '-Project='+str(P/'Action_RogueLike.uproject'),'-WaitMutex','-NoHotReload','-NoUBA','-UBARootDir='+str(cache),
     '-Log='+str(O/('Build'+kind+'.log'))]
with (O/('Build'+kind+'-console.log')).open('w',encoding='utf-8') as log:
    result=subprocess.run(cmd,cwd=P,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
print(kind,'build exit:',result.returncode,'log:',O/('Build'+kind+'.log'))
raise SystemExit(result.returncode)
