"""Unreal Editor Python (editor closed): 2026-11-24 follow-ups (user '숫자 아예 안뜨고', '보스 이펙트는 각 보스의 폴더에 있는거만 사용하고
아서쪽에 코어 이펙트가 있어', '늑대 돌진할 때는 검은 잔상 애니메이션으로 교체하고 중간에 다시 방향 전환하려 멈출 때 그때도 유지').

1) Rain sword not hittable: the player's Excalibur attack picks ARBaseEnemy targets and checks line of sight with a Line Trace for
   ObstacleTypes (WorldStatic, WorldDynamic, ARWorldObstacle). The sword Blocker sphere was WorldDynamic, so every sword hid
   behind its own (and its neighbours') blocker. Blocker object type -> PhysicsBody (the player still blocks it; not an obstacle
   type for the trace; responses: Block Pawn only).
2) Arthur SlashStorm spawned Ch3/BP_CoreLaser (which now carries the core beam art). Replaced by Final/BP_ArthurBeam (Arthur's own
   copy; RotateSpeed 0 = no turn), every pin link / literal copied by name.
3) Wolf dash afterimage: lock = now + 999 at every StartDash (kept through the aim pauses between dashes); released
   (AnimLockUntil 0) when the chain ends (StopDash 'no more dashes' branch) and in OnAttackCleanup (end / cancel).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, lit, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Fix1124b]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Fix1124bBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Final/BP_ArthurRainSword', 'Final/BP_Boss_Arthur', 'Ch1/BP_Boss_Wolf'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SDL = u.SubobjectDataBlueprintFunctionLibrary
done = []


def title(n):
    return bb.title(n).splitlines()[0].strip()


# 1) sword blocker
sw = bb.load(BPS + 'Final/BP_ArthurRainSword')
n = 0
for h in S.k2_gather_subobject_data_for_blueprint(sw):
    if str(SDL.get_variable_name(SDL.get_data(h))) == 'Blocker':
        o = SDL.get_object(SDL.get_data(h))
        o.set_collision_object_type(u.CollisionChannel.ECC_PHYSICS_BODY)
        o.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
        o.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN, u.CollisionResponseType.ECR_BLOCK)
        n += 1
need(n == 1, 'Blocker')
B.compile_blueprint(sw)
need(not bb.errors(sw), 'sword errors')
need(A.save_loaded_asset(sw, False), 'save sword')
done.append('sword blocker PhysicsBody')

# 2) Arthur slash storm -> BP_ArthurBeam
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
BEAM = B.generated_class(bb.load(BPS + 'Final/BP_ArthurBeam'))
swapped = 0
for gr in B.list_graphs(art):
    ed = G.get_graph_editor(gr)
    if not ed:
        continue
    for old in [x for x in ed.list_all_nodes() if x.get_class().get_name() == 'K2Node_SpawnActorFromClass'
                and 'CoreLaser' in str(x.find_input_pin('Class').get_pin_value())]:
        p = old.get_node_pos()
        g = GB(ed, p.x, p.y + 600)
        new = g.spawn(BEAM)
        for pin in old.list_all_pins():
            pn = str(pin.get_pin_name())
            if pn in ('Class', 'self'):
                continue
            np_ = new.find_output_pin(pn) if new.find_output_pin(pn).is_valid() else new.find_input_pin(pn)
            if not np_.is_valid():
                continue
            conns = list(pin.list_connected_pins())
            if conns:
                for q in conns:
                    if new.find_output_pin(pn).is_valid():
                        link(new, pn, q.get_owning_node(), str(q.get_pin_name()))
                    else:
                        link(q.get_owning_node(), str(q.get_pin_name()), new, pn)
            elif str(pin.get_pin_value()) not in ('', 'None'):
                try:
                    lit(new, pn, str(pin.get_pin_value()))
                except Exception:
                    pass
        ed.remove_nodes([old])
        swapped += 1
if swapped:   # re-run safe (already swapped on an earlier run)
    bb.check_pending()
    B.compile_blueprint(art)
    need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
    need(A.save_loaded_asset(art, False), 'save Arthur')
done.append(f'Arthur CoreLaser spawns -> ArthurBeam x{swapped}')

# 3) wolf afterimage through the pauses
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
long_ = 0
for gr in B.list_graphs(wolf):
    ed = G.get_graph_editor(gr)
    if not ed:
        continue
    for x in ed.list_all_nodes():
        if title(x).replace(' ', '') in ('float+float', '+') and str(x.find_input_pin('B').get_pin_value()) in ('0.05', '0.050000') \
                and any('SafeDivide' in title(q.get_owning_node()).replace(' ', '') or title(q.get_owning_node()) in ('/', 'Safe Divide')
                        for q in bb.pin(x, 'A').list_connected_pins()):
            lit(x, 'B', 999.0)
            long_ += 1
need(long_ >= 1, 'dash lock add nodes: ' + str(long_))
ed = bb.graph(wolf, 'StopDash')
brs = [x for x in ed.list_all_nodes() if x.get_class().get_name() == 'K2Node_IfThenElse'
       and any('DashRemaining' in title(q.get_owning_node()) for q in bb.pin(x, 'then', True).list_connected_pins())]
need(len(brs) == 1, 'StopDash chain branch: ' + str(len(brs)))
br = brs[0]
else_old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(br, 'else', True).list_connected_pins()]
bb.pin(br, 'else', True).break_pin_links()
p = br.get_node_pos()
g = GB(ed, p.x + 300, p.y + 300)
s = g.set('AnimLockUntil')
lit(s, 'AnimLockUntil', 0.0)
link(br, 'else', s, 'execute')
for x, pn in else_old:   # chain over -> release the afterimage, then whatever ran there before
    link(s, 'then', x, pn)
ed, en, par = bb.override(wolf, 'OnAttackCleanup')
nx = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(par, 'then', True).list_connected_pins()]
bb.pin(par, 'then', True).break_pin_links()
p = par.get_node_pos()
g = GB(ed, p.x + 300, p.y + 200)
s2 = g.set('AnimLockUntil')
lit(s2, 'AnimLockUntil', 0.0)
link(par, 'then', s2, 'execute')
for x, pn in nx:
    link(s2, 'then', x, pn)
bb.check_pending()
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'wolf errors ' + str(bb.errors(wolf)))
need(A.save_loaded_asset(wolf, False), 'save wolf')
done.append(f'wolf afterimage hold (locks {long_})')
u.log_warning('[Fix1124b] done ' + ' | '.join(done) + f' backup {bk}')
