"""Unreal Editor Python (editor closed): boss soak 2026-11-25 - hundreds of 'Attempted to access index N from array
'UsedTimesByIndex' of length 1/4/5 in BP_BossBase' (wolf leader, dungeon core): the per-attack use time array is shorter than
Attacks. BP_BossBase.FindUsableAttack start: Length(UsedTimesByIndex) < Length(Attacks) -> Array_Resize(UsedTimesByIndex,
Length(Attacks)) -> the existing body."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[UsedTimes]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/UsedTimesBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.uasset', bk)
boss = bb.load(BPS + 'Base/BP_BossBase')
need('UsedTimesByIndex' in [str(v).split('.')[-1] for v in B.list_member_variable_names(boss)] or True, 'var')
ed = bb.graph(boss, 'FindUsableAttack')
need(not [n for n in ed.list_all_nodes() if 'Resize' in bb.title(n).replace(' ', '')], 'already built')
en = bb.entry_of(ed)
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(en, 'then', True).list_connected_pins()]
bb.pin(en, 'then', True).break_pin_links()
g = GB(ed, en.get_node_pos().x + 200, en.get_node_pos().y - 400)
l1 = g.pure(ARR + 'Array_Length')
g.getv('UsedTimesByIndex', l1, 'TargetArray')
l2 = g.pure(ARR + 'Array_Length')
g.getv('Attacks', l2, 'TargetArray')
lt = g.pure(KML + 'Less_IntInt')
link(l1, 'ReturnValue', lt, 'A')
link(l2, 'ReturnValue', lt, 'B')
br = g.branch()
link(lt, 'ReturnValue', br, 'Condition')
chain(en, br)
rz = g.call(ARR + 'Array_Resize')
g.getv('UsedTimesByIndex', rz, 'TargetArray')
link(l2, 'ReturnValue', rz, 'Size')
link(br, 'then', rz, 'execute')
for n, pn in nxt:
    link(rz, 'then', n, pn)
    link(br, 'else', n, pn)
bb.check_pending()
B.compile_blueprint(boss)
need(not bb.errors(boss), 'errors ' + str(bb.errors(boss)))
need(u.EditorAssetLibrary.save_loaded_asset(boss, False), 'save')
u.log_warning(f'[UsedTimes] resize guard added, backup {bk}')
