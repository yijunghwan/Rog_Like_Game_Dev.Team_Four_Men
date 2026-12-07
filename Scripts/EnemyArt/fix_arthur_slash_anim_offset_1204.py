"""Unreal Editor Python (editor closed), 2026-12-04 follow-up of fix_arthur_slash_anim_wolf_bite_gap_1204.py: the restarted basic
slash body reached its swing frame (frame 6: P1 0.52 s, P2 0.43 s into the flipbook) 0.17 s after the hit. After the arrival PlayAnim:
Sprite.SetPlaybackPosition(Max(0, Select(bPhase2, 0.43, 0.52) - ArthurSlashTele)) -> swing frame = hit time."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SlashAnimOffset]'
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '')
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
pa = []
for n in ev.list_all_nodes():
    if t(n) == 'PlayAnim':
        prev = [q.get_owning_node() for q in bb.pin(n, 'execute').list_connected_pins()]
        if prev and t(prev[0]) == 'SpawnGroundFX':
            pa.append(n)
need(len(pa) == 1, f'arrival PlayAnim {len(pa)}')
pa = pa[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(pa, 'then', True).list_connected_pins()]
need(len(nxt) == 1, 'next')
bb.pin(pa, 'then', True).break_pin_links()
p = pa.get_node_pos()
g = GB(ev, p.x + 100, p.y - 300)
sp = g.call('/Script/Paper2D.PaperFlipbookComponent.SetPlaybackPosition', bFireEvents=False)
link(pa, 'then', sp, 'execute')
g.getv('Sprite', sp, 'self')
sel = g.pure(KML + 'SelectFloat', A=0.43, B=0.52)
g.getv('bPhase2', sel, 'bPickA')
sub = g.pure(KML + 'Subtract_DoubleDouble')
link(sel, 'ReturnValue', sub, 'A')
g.getv('ArthurSlashTele', sub, 'B')
mx = g.pure(KML + 'FMax', B=0.0)
link(sub, 'ReturnValue', mx, 'A')
link(mx, 'ReturnValue', sp, 'NewPosition')
link(sp, 'then', nxt[0][0], nxt[0][1])
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning('[SlashAnimOffset] ok')
