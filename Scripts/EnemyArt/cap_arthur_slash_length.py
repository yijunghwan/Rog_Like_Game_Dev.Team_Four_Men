"""Unreal Editor Python (editor closed): (1) Arthur slash lines a bit shorter (2026-11-21, user '아서 난도질은 그럼 길이는 조금
줄이자'): the wall-to-wall line from ClipLineToRoom is capped at SlashLength, kept centred on the clipped line
(Length' = min(Length, SlashLength), Origin' = Origin + Dir * (Length - Length') / 2). SlashLength value comes from Excel.
(2) Lord tornado picture scale follows the new damage radius: BP_Tornado BeginPlay SetVisual Scale = TornadoRadius / 192.2
(visible half width of the 11-19 drawing). Env TORNADO_RADIUS (default 300)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SlashCap]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/SlashCapBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Final/BP_Boss_Arthur', 'Base/BP_Tornado'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
cl = [n for n in ev.list_all_nodes() if 'ClipLineToRoom' in bb.title(n).replace(' ', '')]
need(len(cl) == 1, 'ClipLineToRoom in Arthur event graph: ' + str(len(cl)))
cl = cl[0]
need(not any('SlashLength' in bb.title(q.get_owning_node()) for p in cl.list_all_pins() for q in p.list_connected_pins()), 'already capped')
o_users = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(cl, 'Origin', True).list_connected_pins()]
l_users = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(cl, 'Length', True).list_connected_pins()]
dsrc = cl.find_input_pin('Dir').list_connected_pins()[0]
bb.pin(cl, 'Origin', True).break_pin_links()
bb.pin(cl, 'Length', True).break_pin_links()
p = cl.get_node_pos()
g = GB(ev, p.x + 200, p.y + 700)
ln = g.pure(KML + 'FMin')
link(cl, 'Length', ln, 'A')
g.getv('SlashLength', ln, 'B')
diff = g.pure(KML + 'Subtract_DoubleDouble')
link(cl, 'Length', diff, 'A')
link(ln, 'ReturnValue', diff, 'B')
half = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
link(diff, 'ReturnValue', half, 'A')
sh = g.pure(KML + 'Multiply_VectorFloat')
link(dsrc.get_owning_node(), str(dsrc.get_pin_name()), sh, 'A')
link(half, 'ReturnValue', sh, 'B')
org = g.pure(KML + 'Add_VectorVector')
link(cl, 'Origin', org, 'A')
link(sh, 'ReturnValue', org, 'B')
for n, pn in o_users:
    link(org, 'ReturnValue', n, pn)
for n, pn in l_users:
    link(ln, 'ReturnValue', n, pn)
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')

radius = float(os.environ.get('TORNADO_RADIUS', '300'))
scale = round(radius / 192.2, 3)
tor = bb.load(BPS + 'Base/BP_Tornado')
tev = G.get_graph_editor(B.find_event_graph(tor))
sv = [n for n in tev.list_all_nodes() if 'SetVisual' in bb.title(n).replace(' ', '') and bb.has_pin(n, 'Scale')]
need(len(sv) == 1, 'SetVisual')
bb.lit(sv[0], 'Scale', scale)
B.compile_blueprint(tor)
need(not bb.errors(tor), 'tornado errors ' + str(bb.errors(tor)))
need(A.save_loaded_asset(tor, False), 'save tornado')
u.log_warning(f'[SlashCap] done slash capped by SlashLength (origin users {len(o_users)}, length users {len(l_users)}); '
              f'lord tornado scale {scale} for r{radius} backup {bk}')
