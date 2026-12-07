"""2026-12-07 user '코어의 투사체가 맵 끝에 가면 거리가 멀어서 사거리가 안닿는거 같고 / 아서 난도질도 맵 중앙에 밀집하는 느낌이야'.
1 BP_Boss_DungeonCore BulletMaxDistance 1800 -> 2600 (room 41x23 m: centre->side wall 20.5 m, corner ~23.5 m).
2 BP_Boss_Arthur Evt_SlashLine: the clipped room chord through RandomArenaPoint was cut to SlashLength around the CHORD MIDDLE
  (Origin + Dir*(L-min)/2) -> lines gathered in the room centre. Now the kept segment is centred on the random point:
  start = Origin + Dir * Clamp(Dot(Point-Origin, Dir) - min/2, 0, L-min)  (still fully inside the room)."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, KML, need, link, GB
import unreal as u
bb.TAG[0] = '[CoreRangeSlash]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreRangeSlashBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
for r in ('Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
t = lambda n: (bb.title(n) or '').splitlines()[0] if bb.title(n) else ''
done = []
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore'); c = u.get_default_object(B.generated_class(core))
done.append(f"BulletMaxDistance {c.get_editor_property('BulletMaxDistance')} -> 2600"); c.set_editor_property('BulletMaxDistance', 2600.0)
B.compile_blueprint(core); need(not bb.errors(core), 'core err'); need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save core')

ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ed = G.get_graph_editor(B.find_event_graph(ar))
sl = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_SlashLine']
need(len(sl) == 1, 'evt')
def nxt(n, pin='then'):
    q = bb.pin(n, pin, True).list_connected_pins(); need(len(q) == 1, f'{t(n)}.{pin}'); return q[0].get_owning_node()
pe = nxt(sl[0]); rp = nxt(pe); cl = nxt(rp)
need(t(rp) == 'RandomArenaPoint' and t(cl) == 'ClipLineToRoom', f'{t(rp)} {t(cl)}')
users = lambda n, pin: [q.get_owning_node() for q in bb.pin(n, pin, True).list_connected_pins()]
mn = [x for x in users(cl, 'Length') if t(x) == 'Min (Float)']; need(len(mn) == 1, 'min')
add = [x for x in users(cl, 'Origin') if t(x) == 'vector + vector']; need(len(add) == 1, 'add')
dirn = [q.get_owning_node() for q in bb.pin(cl, 'Dir').list_connected_pins()]; need(len(dirn) == 1, 'dir')
sub = [x for x in users(cl, 'Length') if t(x) == 'float - float']; need(len(sub) == 1, 'sub')
mn, add, dirn, sub = mn[0], add[0], dirn[0], sub[0]
g = GB(ed, 3000, 3000)
d = g.pure(KML + 'Subtract_VectorVector'); link(rp, 'Point', d, 'A'); link(cl, 'Origin', d, 'B')
dot = g.pure(KML + 'Dot_VectorVector'); link(d, 'ReturnValue', dot, 'A'); link(dirn, 'ReturnValue', dot, 'B')
half = g.pure(KML + 'Multiply_DoubleDouble'); link(mn, 'ReturnValue', half, 'A'); bb.lit_later(half, 'B', 0.5)
st = g.pure(KML + 'Subtract_DoubleDouble'); link(dot, 'ReturnValue', st, 'A'); link(half, 'ReturnValue', st, 'B')
cp = g.pure(KML + 'FClamp'); link(st, 'ReturnValue', cp, 'Value'); bb.lit_later(cp, 'Min', 0.0); link(sub, 'ReturnValue', cp, 'Max')
mv = g.pure(KML + 'Multiply_VectorFloat'); link(dirn, 'ReturnValue', mv, 'A'); link(cp, 'ReturnValue', mv, 'B')
link(mv, 'ReturnValue', add, 'B')
src = [t(q.get_owning_node()) for q in bb.pin(add, 'B').list_connected_pins()]
need(src == ['vector * float'] or len(src) == 1, 'add.B ' + str(src))
done.append('SlashLine segment centred on RandomArenaPoint (add.B <- ' + str(src) + ')')
bb.check_pending()
B.compile_blueprint(ar); need(not bb.errors(ar), 'arthur err ' + str(bb.errors(ar))); need(u.EditorAssetLibrary.save_loaded_asset(ar, False), 'save arthur')
u.log_warning('[CoreRangeSlash] DONE ' + ' | '.join(done) + f' backup {bk}')
