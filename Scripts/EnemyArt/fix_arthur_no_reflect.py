"""Unreal Editor Python (editor closed): Arthur passive without the reflect (2026-11-17, user '아서 패링 제거하고 무적만').

BP_Boss_Arthur only, in place (backup). On Damage Applied: ReflectChance (20 %) branch -> [ApplyCombatDamage to the attacker]
-> RestoreHealth(the damage taken). The ApplyCombatDamage (+ its request / attack power x ReflectRatio nodes) is removed, the
branch goes straight to RestoreHealth -> the hit is ignored, nothing is sent back.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[NoReflect]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurNoReflectBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
heal = [n for n in ev.list_all_nodes() if 'RestoreHealth' in bb.title(n).replace(' ', '')]
need(len(heal) == 1, 'RestoreHealth')
heal = heal[0]
dmg = [q.get_owning_node() for q in bb.pin(heal, 'execute').list_connected_pins()]
need(len(dmg) == 1 and 'ApplyCombatDamage' in bb.title(dmg[0]).replace(' ', ''), 'reflect damage before heal: ' + str([bb.title(d) for d in dmg]))
dmg = dmg[0]
ins = list(bb.pin(dmg, 'execute').list_connected_pins())
# private pure inputs of the damage node (request, attack power x ratio)
rem, stack = {dmg.get_name()}, [dmg]
keep_used = set()
while stack:
    n = stack.pop()
    for pn in bb.input_pins(n):
        for q in bb.pin(n, pn).list_connected_pins():
            c = q.get_owning_node()
            if c.get_name() in rem or 'execute' in bb.input_pins(c) or 'then' in bb.output_pins(c):
                continue
            # keep nodes also feeding something else (e.g. the hit context break feeding the heal / branch)
            others = [x.get_owning_node().get_name() for pp in bb.output_pins(c) for x in bb.pin(c, pp, True).list_connected_pins()]
            if any(o not in rem and o != n.get_name() for o in others):
                continue
            rem.add(c.get_name())
            stack.append(c)
byname = {n.get_name(): n for n in ev.list_all_nodes()}
ev.remove_nodes([byname[k] for k in rem])
for q in ins:
    link(q.get_owning_node(), str(q.get_pin_name()), heal, 'execute')
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[NoReflect] done removed {len(rem)} nodes, backup {bk}')
