"""Host-side checkpoint before the approved stat art and HUD tone patch."""
from pathlib import Path
import hashlib,json,shutil,subprocess
P=Path(__file__).resolve().parents[2];O=P/'Saved/UITonePatch_20261117'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert not (O/'baseline.json').exists(),'Preserve existing checkpoint'
O.mkdir(parents=True,exist_ok=True)
files={str(p.relative_to(P)):digest(p) for root in ['Source','Content','Config'] for p in (P/root).rglob('*') if p.is_file()}
files['VERSION']=digest(P/'VERSION')
for rel in ['Content/Game/UI','ArtSource/UI/StatIcons_20261117']:
    shutil.copytree(P/rel,O/'Before'/rel)
for rel in ['Source/Action_RogueLike/Private/Acquisition/ARRunDesignerHUD.cpp',
            'Source/Action_RogueLikeEditor/Private/ARRunDesignerAuthoring.cpp',
            'Scripts/Acquisition/test_ui_revision_pie.py','Scripts/Acquisition/ui_check_contract.py',
            'Scripts/Acquisition/run_editor_script.py','Docs/History/CHANGELOG.md',
            'Docs/Guides/공통/UI_DESIGNER_EDITING_KO.md']:
    dest=O/'Before'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(P/rel,dest)
(O/'baseline.json').write_text(json.dumps(dict(files=files),indent=2),encoding='utf-8')
(O/'git-status-before.txt').write_bytes(subprocess.check_output(['git','status','--short'],cwd=P))
print('Checkpoint ready:',len(files),'protected files;',O)
