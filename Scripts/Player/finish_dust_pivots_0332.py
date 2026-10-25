"""Preserve half-pixel pivots: disable snapping BEFORE setting the coordinate."""
import unreal,json,sys
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'));from blueprint_tools import *
M=json.loads((P/'ArtSource/Characters/Player/GroundDust_v01_20261025/manifest.json').read_text());R='/Game/Game/Art/Characters/Player/GroundDust/Sprites/'
for seq in M['sequences']:
    di=M['order'].index(seq['direction'])
    for f in range(8):
        sprite=A.load_asset(R+f"S_Dust_{seq['mode']}_{seq['direction']}_{f:02}");sprite.set_editor_property('bSnapPivotToPixelGrid',False);sprite.set_editor_property('custom_pivot_point',unreal.Vector2D(f*32+seq['pivot'][0],di*32+seq['pivot'][1]));save(sprite)
source=P/'Scripts/Player/validate_saved_0332.py';exec(compile(source.read_text(encoding='utf-8'),str(source),'exec'),{'__name__':'__main__'})
