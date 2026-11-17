"""Unreal Editor Python (editor closed): Arthur reflect damage = Arthur's AttackPower x ReflectRatio (2026-11-15, user
'반사는 아서 공격력의 1배로 데미지'). In place (backup); same change is in setup_arthur.py."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, log, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Reflect]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurReflectBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
muls = []
for n in ev.list_all_nodes():
    if 'Multiply' not in n.get_class().get_name() and 'Multiply' not in bb.title(n) and '*' not in bb.title(n):
        continue
    if not bb.has_pin(n, 'B'):
        continue
    srcB = [q.get_owning_node() for q in bb.pin(n, 'B').list_connected_pins()]
    if srcB and 'ReflectRatio' in bb.title(srcB[0]):
        muls.append(n)
need(len(muls) == 1, 'reflect multiply node: ' + str(len(muls)))
mul = muls[0]
a_src = bb.pin(mul, 'A').list_connected_pins()
need(a_src and 'ToDouble' in bb.title(a_src[0].get_owning_node()).replace(' ', '') or a_src and 'Float' in bb.title(a_src[0].get_owning_node()),
     'A source: ' + (bb.title(a_src[0].get_owning_node()) if a_src else 'none'))
bb.pin(mul, 'A').break_pin_links()
p = mul.get_node_pos()
g = GB(ev, p.x, p.y + 200)
sc = g.pure('/Script/Action_RogueLike.ARBaseCharacter.GetStatsComponent')
ap = g.pure('/Script/Action_RogueLike.ARStatsComponent.GetFinalStat', StatType='AttackPower')
link(sc, 'ReturnValue', ap, 'self')
link(ap, 'ReturnValue', mul, 'A')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors: ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
log('done')
