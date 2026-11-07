"""Launch the owned offscreen PIE check and require its JSON assertions to pass."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time

root = Path(__file__).resolve().parents[2]
out = root / 'Saved/RoomVariants_20261107'
kind = 'main' if '--main' in sys.argv else 'pie'
script = root / ('Scripts/MapDelivery/test_room_variants_main.py' if kind == 'main' else 'Scripts/MapDelivery/test_room_variants_pie.py')
command = [
    'C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
    str(root / 'Action_RogueLike.uproject'), '-ExecutePythonScript=' + str(script),
    '-RenderOffscreen', '-windowed', '-ResX=1280', '-ResY=720', '-ForceRes',
    '-unattended', '-nosound', '-nop4', '-nosplash', '-abslog=' + str(out / (kind + '.log')),
]
environment = {**os.environ, 'AR_UI_TEST_MAP': '/Game/Game/Maps/Variants/L_RoomVariants', 'AR_UI_RUN_NAME': 'RoomVariants'}
started = time.time()
with (out / (kind + '-stdout.log')).open('w', encoding='utf-8') as stream:
    result = subprocess.run(command, cwd=root, env=environment, stdout=stream,
                            stderr=subprocess.STDOUT, timeout=360, creationflags=subprocess.CREATE_NO_WINDOW)
receipt = out / (kind + '-result.json')
report = json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() and receipt.stat().st_mtime >= started else {}
execution = dict(exit_code=result.returncode, success=report.get('success', False),
                 checks=len(report.get('checks', [])), error=report.get('error'))
(out / (kind + '-execution.json')).write_text(json.dumps(execution, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(execution, ensure_ascii=False))
sys.exit(0 if result.returncode == 0 and execution['success'] else 1)
