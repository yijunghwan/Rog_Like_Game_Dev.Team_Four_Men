"""Unreal Editor Python (editor closed): head marks sat over the body (soak screenshots 2026-11-25): the mark art is centred on
its pivot, so ShowStatusMark lifts it by StatusMarkLift (50 cm, about half a mark) above the head height: Z = -(HeadZ + 50)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[MarkLift]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/MarkLiftBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.uasset', bk)
eb = bb.load(BPS + 'Base/BP_EnemyBase')
ev = G.get_graph_editor(B.find_event_graph(eb))
need('StatusMarkLift' not in [str(v) for v in B.list_member_variable_names(eb)], 'already built')
bb.add_var(eb, ev, 'StatusMarkLift', bb.T('real'), 50.0, 'FX', editable=True)
B.compile_blueprint(eb)
ed = bb.graph(eb, 'ShowStatusMark')
neg = [n for n in ed.list_all_nodes() if 'Multiply' in bb.title(n).replace(' ', '') or bb.title(n).strip() == 'float * float'
       and any('MakeVector' in bb.title(q.get_owning_node()).replace(' ', '') for q in bb.pin(n, 'ReturnValue', True).list_connected_pins())]
neg = [n for n in neg if any('MakeVector' in bb.title(q.get_owning_node()).replace(' ', '') for q in bb.pin(n, 'ReturnValue', True).list_connected_pins())]
need(len(neg) == 1, 'negate node ' + str(len(neg)))
src = bb.pin(neg[0], 'A').list_connected_pins()[0]
bb.pin(neg[0], 'A').break_pin_links()
g = GB(ed, neg[0].get_node_pos().x - 250, neg[0].get_node_pos().y + 200)
ad = g.pure(KML + 'Add_DoubleDouble')
link(src.get_owning_node(), str(src.get_pin_name()), ad, 'A')
g.getv('StatusMarkLift', ad, 'B')
link(ad, 'ReturnValue', neg[0], 'A')
bb.check_pending()
B.compile_blueprint(eb)
need(not bb.errors(eb), 'errors ' + str(bb.errors(eb)))
need(u.EditorAssetLibrary.save_loaded_asset(eb, False), 'save')
u.log_warning(f'[MarkLift] done, backup {bk}')
