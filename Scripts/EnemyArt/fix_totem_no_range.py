"""Unreal Editor Python (editor closed): orc totem debuff without range (2026-11-18, user '토템도 범위 필요없고 플레이어한테
토템이 살아있으면 무조건 디버프 적용').
BP_OrkTotem only (backup):
  BeginPlay: the purple BP_GroundZone circle (SpawnActor + Set ZoneActor) is cut out of the chain (no range shown).
  Tick: the 'distance <= ZoneRadius' check is removed and its Branch is always true -> the kind debuff (0 attack power /
        1 spell power / 2 magic defence, ZonePercent) is applied once (bZoneApplied) and stays while the totem lives.
  Unchanged: random global debuff at BeginPlay, EndPlay removes both debuffs (= totem dead -> debuffs gone).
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

bb.TAG[0] = '[TotemNoRange]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/TotemNoRangeBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_OrkTotem.uasset', bk)
totem = bb.load(BPS + 'Ch2/BP_OrkTotem')
ev = G.get_graph_editor(B.find_event_graph(totem))
nodes = ev.list_all_nodes()


def data_feeders(n, keep):
    """pure nodes that only feed n (recursively)."""
    out = []
    for p in n.list_all_pins():
        if n.find_input_pin(str(p.get_pin_name())).is_valid():
            for c in p.list_connected_pins():
                m = c.get_owning_node()
                if m not in keep and not any('execute' == str(x.get_pin_name()) for x in m.list_all_pins()):
                    out.append(m)
                    out += data_feeders(m, keep)
    return out


# BeginPlay: cut the zone spawn
sp = [n for n in nodes if n.get_class().get_name() == 'K2Node_SpawnActorFromClass' and 'groundzone' in bb.title(n).replace(' ', '').lower()]
need(len(sp) == 1, 'zone spawn %d' % len(sp))
sp = sp[0]
prev = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(sp, 'execute').list_connected_pins()]
zset = [p.get_owning_node() for p in bb.pin(sp, 'then', True).list_connected_pins()]
need(len(zset) == 1 and 'zoneactor' in bb.title(zset[0]).replace(' ', '').lower(), 'Set ZoneActor after spawn')
zset = zset[0]
nxt = [(p.get_owning_node(), str(p.get_pin_name())) for p in bb.pin(zset, 'then', True).list_connected_pins()]
dead = [sp, zset] + data_feeders(sp, [sp, zset])
ev.remove_nodes(dead)
for pn, pp in prev:
    for tn, tp in nxt:
        link(pn, pp, tn, tp)

# Tick: drop the distance check
nodes = ev.list_all_nodes()
le = [n for n in nodes if bb.title(n).replace(' ', '').startswith('float<=float') or 'lessequal' in n.get_name().lower()]
le = [n for n in le if any('radius' in bb.title(c.get_owning_node()).lower() for p in n.list_all_pins() for c in p.list_connected_pins())]
need(len(le) == 1, 'distance compare %d' % len(le))
le = le[0]
br = [c.get_owning_node() for c in bb.pin(le, 'ReturnValue', True).list_connected_pins()]
need(len(br) == 1, 'range branch')
br = br[0]
ev.remove_nodes([le] + data_feeders(le, [le]))
need(bb.pin(br, 'Condition').set_pin_value('true'), 'branch true')
B.compile_blueprint(totem)
need(not bb.errors(totem), 'errors ' + str(bb.errors(totem)))
need(u.EditorAssetLibrary.save_loaded_asset(totem, False), 'save')
u.log_warning('[TotemNoRange] done, backup ' + str(bk))
