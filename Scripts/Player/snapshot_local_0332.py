from pathlib import Path
import hashlib,json,shutil
P=Path(__file__).resolve().parents[2];O=P/'Saved/LocalPatch_0_3_3_2';O.mkdir(parents=True,exist_ok=True)
if not (O/'before.json').exists():
    files={str(f.relative_to(P)).replace('\\','/'):hashlib.sha256(f.read_bytes()).hexdigest() for folder in ['Source','Content','Config'] for f in (P/folder).rglob('*') if f.is_file()}
    files['VERSION']=hashlib.sha256((P/'VERSION').read_bytes()).hexdigest()
    (O/'before.json').write_text(json.dumps(files,indent=2),encoding='utf-8')
    for rel in files:
        if rel.startswith('Source/') or rel in ['Content/Game/Objects/Characters/Player/BP_Player_Pixel.uasset','Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset']:
            dest=O/'Before'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(P/rel,dest)
    (O/'html-before.json').write_text(json.dumps({str(f.relative_to(P.parent/'HTML')):hashlib.sha256(f.read_bytes()).hexdigest() for f in (P.parent/'HTML').rglob('*') if f.is_file()},indent=2),encoding='utf-8')
print('Snapshot retained:',O)
