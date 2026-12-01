"""Unreal Editor Python (editor closed), 2026-11-27 user '코어 보호막 이미지랑 토템이 코어를 죽여도 남아있거든'.
 1 BP_EnemyBase Event On Character Death: before Destroy Actor -> GetAttachedActors(self) -> ForEach -> Destroy Actor (body FX
   actors spawned by SpawnBodyFX and attached to the enemy, e.g. the dungeon core barrier CoreBarrier, outlived their owner).
 2 BP_BossBase Event On Character Death: after KillSummons -> GetAllActorsOfClass(BP_OrkTotem) -> ForEach -> Destroy Actor
   (totems raised by wave shamans are not in the boss's summon list).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[DeathCleanup]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/DeathCleanupBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Base/BP_EnemyBase', 'Base/BP_BossBase'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def death_event(ev):
    d = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'CharacterDeath' in t(n)]
    need(len(d) == 1, 'death event')
    return d[0]


# 1 enemy base
eb = bb.load(BPS + 'Base/BP_EnemyBase')
ev = G.get_graph_editor(B.find_event_graph(eb))
de = death_event(ev)
x, dst = de, None
seen = set()
todo = [de]
while todo:
    x = todo.pop()
    if x.get_path_name() in seen:
        continue
    seen.add(x.get_path_name())
    if t(x) == 'DestroyActor' and not bb.pin(x, 'self').list_connected_pins():
        dst = x
        break
    for pn in bb.output_pins(x):
        for q in bb.pin(x, pn, True).list_connected_pins():
            if str(q.get_pin_name()) in ('execute', 'exec'):
                todo.append(q.get_owning_node())
need(dst, 'self Destroy Actor in the death chain')
need(not [n for n in ev.list_all_nodes() if t(n) == 'GetAttachedActors'], 'already built')
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(dst, 'execute').list_connected_pins()]
bb.pin(dst, 'execute').break_pin_links()
g = GB(ev, dst.get_node_pos().x - 200, dst.get_node_pos().y + 400)
ga = g.pure('/Script/Engine.Actor.GetAttachedActors', bResetArray=True, bRecursivelyIncludeAttachedActors=False)
fe = g.macro('ForEachLoop')
for o, op in src:
    link(o, op, fe, 'Exec')
link(ga, 'OutActors', fe, 'Array')
d2 = g.call('/Script/Engine.Actor.K2_DestroyActor')
link(fe, 'Array Element', d2, 'self')
link(fe, 'LoopBody', d2, 'execute')
link(fe, 'Completed', dst, 'execute')
bb.check_pending()
B.compile_blueprint(eb)
need(not bb.errors(eb) and A.save_loaded_asset(eb, False), 'save enemy base ' + str(bb.errors(eb)))

# 2 boss base totems
bs = bb.load(BPS + 'Base/BP_BossBase')
ev = G.get_graph_editor(B.find_event_graph(bs))
de = death_event(ev)
ks = [n for n in ev.list_all_nodes() if t(n) == 'KillSummons' and n.get_class().get_name() == 'K2Node_CallFunction']
need(len(ks) == 1, 'KillSummons call')
ks = ks[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(ks, 'then', True).list_connected_pins()]
bb.pin(ks, 'then', True).break_pin_links()
g = GB(ev, ks.get_node_pos().x, ks.get_node_pos().y + 400)
gaa = g.call('/Script/Engine.GameplayStatics.GetAllActorsOfClass')
lit(gaa, 'ActorClass', B.generated_class(bb.load(BPS + 'Ch2/BP_OrkTotem')))
link(ks, 'then', gaa, 'execute')
fe = g.macro('ForEachLoop')
chain(gaa, fe, 'then', 'Exec')
link(gaa, bb.output_pins(gaa)[-1] if 'OutActors' not in bb.output_pins(gaa) else 'OutActors', fe, 'Array')
d3 = g.call('/Script/Engine.Actor.K2_DestroyActor')
link(fe, 'Array Element', d3, 'self')
link(fe, 'LoopBody', d3, 'execute')
for o, op in nxt:
    link(fe, 'Completed', o, op)
bb.check_pending()
B.compile_blueprint(bs)
need(not bb.errors(bs) and A.save_loaded_asset(bs, False), 'save boss base ' + str(bb.errors(bs)))
u.log_warning(f'[DeathCleanup] attached FX destroyed on death, totems destroyed on boss death, backup {bk}')
