"""Offline cleanup of exact owned fixtures after the test engine exits. Run with normal Python."""
from pathlib import Path
import json,subprocess
P=Path(__file__).resolve().parents[2];O=P/'Saved/MapMarkerDelete_20261103'
ROOT='/Game/Game/Maps/Layouts/__DeleteTest_20261103'
target=(P/'Content'/ROOT.removeprefix('/Game/')).resolve()
assert target.is_relative_to((P/'Content/Game/Maps/Layouts').resolve()) and target.name=='__DeleteTest_20261103'
assert target.is_dir(),str(target)
running=subprocess.run(['powershell','-NoProfile','-Command',"@(Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue).Count"],capture_output=True,text=True,check=True)
assert running.stdout.strip()=='0','Close the test engine before removing its temporary fixture files.'
d=json.loads((O/'editor-result.json').read_text(encoding='utf-8'))
expected=set(d['owned']);assert d['success'] and len(expected)==6
assert all(p.startswith(ROOT+'/') for p in expected)
pie=json.loads((P/'Saved/AcquisitionUI_20261102/MapMarkerDeleteFinalPIE-result.json').read_text(encoding='utf-8'))
assert pie['success']
files=list(target.iterdir());assert len(files)==6
actual=set()
for f in files:
    assert f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(target) and f.suffix in ('.uasset','.umap'),str(f)
    actual.add(ROOT+'/'+f.stem)
assert actual==expected,(actual,expected)
for f,h in d['source_hashes'].items():
    import hashlib
    assert hashlib.sha256((P/f).read_bytes()).hexdigest()==h,f
# These files were created in a proven-empty test namespace. No recursive filesystem deletion.
for f in files:f.unlink()
target.rmdir()
(O/'cleanup-result.json').write_text(json.dumps({'success':True,'owned_assets_removed':sorted(expected)},indent=2),encoding='utf-8')
