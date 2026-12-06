"""2026-12-07 user '코어 폭발 전조 깜빡이지 말고 가만히 있게'.
BP_CoreBlast WarnVis: FB_DungeonCore_ZoneWarningWorld (8 frames 0.8 s, circle fills 0->7) was SetLooping(True) -> restarted
from the empty frame every 0.8 s during ZoneWarn 2.4 s = blink. SetLooping(False) on WarnVis -> plays once, holds full circle."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, need
import unreal as u
bb.TAG[0] = '[CoreWarnStill]'
P = Path(u.Paths.project_dir()).resolve()
src = list(P.glob('Content/**/BP_CoreBlast.uasset'))
need(len(src) == 1, 'find ' + str(src))
bk = P / ('Saved/CoreWarnStillBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(src[0], bk)
path = '/Game/' + src[0].relative_to(P / 'Content').as_posix()[:-7]
cb = bb.load(path)
done = []
for gr in B.list_graphs(cb):
    for n in G.get_graph_editor(gr).list_all_nodes():
        if (bb.title(n) or '').replace(' ', '').startswith('SetLooping'):
            tgt = [q.get_owning_node() for q in bb.pin(n, 'self').list_connected_pins()]
            names = [(bb.title(x) or '') for x in tgt]
            if any('WarnVis' in x for x in names):
                done.append(f'{gr.get_name()} SetLooping {bb.pin(n, "bNewLooping").get_pin_value()} -> False')
                bb.lit(n, 'bNewLooping', False)
need(done, 'no WarnVis SetLooping')
B.compile_blueprint(cb)
need(not bb.errors(cb), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(cb, False), 'save')
u.log_warning('[CoreWarnStill] DONE ' + ' | '.join(done) + f' backup {bk}')
