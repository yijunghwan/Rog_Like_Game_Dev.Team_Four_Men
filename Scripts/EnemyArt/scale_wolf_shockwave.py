"""Unreal Editor Python (editor closed), 2026-11-26 user '늑대 도약시 나오는 투사체 크기 1.5배 키워'.
BP_WolfSlash (wolf leader leap / slam shockwave) has no HitRadius variable: its construction script end now sets
WaveVis relative scale 1.5 and the Collision sphere radius = template radius x 1.5 (runs once per spawn from the template, no
compounding). BP_ArthurCrescent (child) runs this through its parent call first and then sets its own HitRadius sphere, so it
is unaffected (WaveVis has no flipbook there).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, KML, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfWave15]'
ws = bb.load(BPS + 'Base/BP_WolfSlash')
ucs = bb.graph(ws, 'UserConstructionScript')
need(not [n for n in ucs.list_all_nodes() if 'SetSphereRadius' in bb.title(n).replace(' ', '')], 'already built')
x = bb.entry_of(ucs)
while True:
    nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if x.find_output_pin('then').is_valid() else []
    if not nx:
        break
    x = nx[0]
if bb.title(x).replace(' ', '').startswith('ForEachLoop'):
    pin_out = 'Completed'
else:
    pin_out = 'then'
g = GB(ucs, x.get_node_pos().x + 400, x.get_node_pos().y)
sc = g.call('/Script/Engine.SceneComponent.SetRelativeScale3D')
g.getv('WaveVis', sc, 'self')
mv = g.pure(KML + 'MakeVector', X=1.5, Y=1.5, Z=1.5)
link(mv, 'ReturnValue', sc, 'NewScale3D')
link(x, pin_out, sc, 'execute')
gr = g.pure('/Script/Engine.SphereComponent.GetUnscaledSphereRadius')
g.getv('Collision', gr, 'self')
mul = g.pure(KML + 'Multiply_DoubleDouble')
link(gr, 'ReturnValue', mul, 'A')
bb.lit_later(mul, 'B', 1.5)
ss = g.call('/Script/Engine.SphereComponent.SetSphereRadius', bUpdateOverlaps=True)
g.getv('Collision', ss, 'self')
link(mul, 'ReturnValue', ss, 'InSphereRadius')
chain(sc, ss)
bb.check_pending()
B.compile_blueprint(ws)
need(not bb.errors(ws), 'errors ' + str(bb.errors(ws)))
need(u.EditorAssetLibrary.save_loaded_asset(ws, False), 'save')
cr = bb.load(BPS + 'Final/BP_ArthurCrescent')
B.compile_blueprint(cr)
need(not bb.errors(cr) and u.EditorAssetLibrary.save_loaded_asset(cr, False), 'crescent')
u.log_warning(f'[WolfWave15] WaveVis + collision x1.5 after {bb.title(x)}.{pin_out}')
