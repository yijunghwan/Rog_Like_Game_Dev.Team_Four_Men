"""Follow-up of arthur_transform_align_1206f.py: BP_EnemyBase UpdateFacing sets Sprite scale X = SpriteBaseScale.X x (facing right
OR AnimIdleR valid ? 1 : -1) every tick -> the transform mirror (Sprite scale X -1) was reset after one frame.
Now the mirror / restore nodes also set SpriteBaseScale (-1,1,1) / (1,1,1) so UpdateFacing keeps the mirror for the transform."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS, need, link, chain, GB
import unreal as u
bb.TAG[0] = '[ArthurMirrorBase]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurMirrorBaseBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
N = {n.get_name(): n for n in ev.list_all_nodes()}
done = []
for nm, val in (('K2Node_CallFunction_332', '-1,1,1'), ('K2Node_CallFunction_334', '1,1,1')):
    n = N[nm]
    need(t(n) == 'SetRelativeScale3D', nm)
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'then', True).list_connected_pins()]
    bb.pin(n, 'then', True).break_pin_links()
    p = n.get_node_pos()
    g = GB(ev, p.x + 300, p.y)
    s = g.set('SpriteBaseScale')
    chain(n, s)
    bb.lit(s, 'SpriteBaseScale', val)
    for o, pn in nxt:
        link(s, 'then', o, pn)
    done.append(f'{nm} -> Set SpriteBaseScale {val} -> {[t(o) for o, _ in nxt]}')
bb.check_pending()
B.compile_blueprint(ar)
need(not bb.errors(ar), 'errors ' + str(bb.errors(ar)))
need(u.EditorAssetLibrary.save_loaded_asset(ar, False), 'save')
u.log_warning('[ArthurMirrorBase] DONE\n' + '\n'.join(done) + '\nbackup ' + str(bk))
