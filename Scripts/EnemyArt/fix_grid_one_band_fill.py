"""Unreal Editor Python (editor closed), 2026-11-28 user '난도질 공격 범위 그림이 안 보이는 것 같다 (아래 있거나 투명)'.
Render check: the active sword-mark picture is drawn, but only rows 18..47 (30 px) of the 64 px crop hold pixels, so scaled to
the 180 cm slash width the visible band was ~84 cm and dark -> hard to see. BP_ArthurBeam.SetBeamArtPx (slash storm only):
ActivePx Y 64 -> 30, so the drawn band fills the whole damage width (about 2.1x thicker). Warning lines unchanged."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need, lit  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[GridBand]'
bm = bb.load(BPS + 'Final/BP_ArthurBeam')
ed = bb.graph(bm, 'SetBeamArtPx')
mvs = [n for n in ed.list_all_nodes() if bb.title(n).splitlines()[0].replace(' ', '') == 'MakeVector'
       and bb.pin(n, 'X').list_connected_pins()]
need(len(mvs) == 1, 'active MakeVector (X from ActivePxX)')
lit(mvs[0], 'Y', 30.0)
B.compile_blueprint(bm)
need(not bb.errors(bm) and u.EditorAssetLibrary.save_loaded_asset(bm, False), 'save')
u.log_warning('[GridBand] ActivePx Y 30')
