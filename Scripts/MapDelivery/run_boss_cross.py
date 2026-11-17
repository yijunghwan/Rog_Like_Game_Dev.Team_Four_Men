"""Run the isolated boss-map authoring/PIE scripts and require their receipts."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument('mode', choices=('inspect', 'create', 'test', 'relocate'))
parser.add_argument('--render', action='store_true', help='Optional GPU rendering; gameplay checks use NullRHI by default')
args = parser.parse_args()
root = Path(__file__).resolve().parents[2]
out = root / 'Saved/BossCrossTest_20261117'
out.mkdir(parents=True, exist_ok=True)
script = root / ('Scripts/MapDelivery/' + {'inspect': 'inspect_boss_cross.py',
    'create': 'create_boss_cross.py', 'test': 'test_boss_cross_pie.py',
    'relocate': 'relocate_boss_cross.py'}[args.mode])
assert script.is_file(), script
cmd = ['C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
       str(root / 'Action_RogueLike.uproject')]
if args.mode == 'test':
    cmd += ['-ExecutePythonScript=' + str(script), '-RenderOffscreen']
    cmd += ['-windowed', '-ResX=1280', '-ResY=720', '-ForceRes', '-NoVSync'] if args.render else ['-NullRHI']
else:
    cmd += ['-run=pythonscript', '-script=' + str(script), '-NullRHI']
cmd += ['-unattended', '-nosound', '-nop4', '-nosplash',
        '-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False',
        '-abslog=' + str(out / (args.mode + '-engine.log'))]
started = time.time()
with (out / (args.mode + '-stdout.log')).open('w', encoding='utf-8') as log:
    result = subprocess.run(cmd, cwd=root, stdout=log, stderr=subprocess.STDOUT,
        timeout=420, creationflags=subprocess.CREATE_NO_WINDOW)
receipt = out / (args.mode + '.json')
report = json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() and receipt.stat().st_mtime >= started else {}
summary = {'mode': args.mode, 'exit': result.returncode, 'success': report.get('success', False),
           'checks': len(report.get('checks', [])), 'error': report.get('error')}
(out / (args.mode + '-execution.json')).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=False))
sys.exit(0 if result.returncode == 0 and summary['success'] else 1)
