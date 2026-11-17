"""Unreal Editor Python (editor closed): orc lord earth shotgun scatters like thrown dirt (2026-11-16, user '토 속성은 흙을 흩뿌리듯이,
같은 선에 있기보다 속도를 무작위로').

BP_Boss_OrkLord only, in place (backup). CastEarth: every FireAtAngle gets its own random ratio r = RandomFloatInRange(
EarthSpeedMinRatio 0.5, 1.0): Speed = EarthSpeed * r, MaxDistance = EarthMaxDistance * r (slow clods also land shorter, all live
the same time). Re-run after setup_ork_lord.py.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[EarthScatter]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/EarthScatterBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Boss_OrkLord.uasset', bk)
lord = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
need('EarthSpeedMinRatio' not in [str(v) for v in B.list_member_variable_names(lord)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(lord))
bb.add_var(lord, ev, 'EarthSpeedMinRatio', bb.T('real'), 0.5, 'OrkLord', editable=True)
B.compile_blueprint(lord)
ed = bb.graph(lord, 'CastEarth')
fas = [n for n in ed.list_all_nodes() if 'FireAtAngle' in bb.title(n).replace(' ', '')]
need(fas, 'CastEarth FireAtAngle')
for fa in fas:
    p = fa.get_node_pos()
    g = GB(ed, p.x - 200, p.y + 300)
    rnd = g.pure(KML + 'RandomFloatInRange', Max=1.0)
    g.getv('EarthSpeedMinRatio', rnd, 'Min')
    for pin_name, var in (('Speed', 'EarthSpeed'), ('MaxDistance', 'EarthMaxDistance')):
        src = list(bb.pin(fa, pin_name).list_connected_pins())
        bb.pin(fa, pin_name).break_pin_links()
        mul = g.pure(KML + 'Multiply_DoubleDouble')
        if src:
            link(src[0].get_owning_node(), str(src[0].get_pin_name()), mul, 'A')
        else:
            g.getv(var, mul, 'A')
        link(rnd, 'ReturnValue', mul, 'B')
        link(mul, 'ReturnValue', fa, pin_name)
bb.check_pending()
B.compile_blueprint(lord)
need(not bb.errors(lord), 'errors: ' + str(bb.errors(lord)))
need(u.EditorAssetLibrary.save_loaded_asset(lord, False), 'save')
u.log_warning(f'[EarthScatter] done {len(fas)} FireAtAngle, backup {bk}')
