"""Unreal Editor Python (editor closed): after every K2_TeleportTo in BP_Boss_Arthur, put the moved character back to walking
(2026-11-15, user '미끄러지는 게 아서 끌어당기기도 그러더라').

PIE check showed: after the shadow-hand teleport the player switched to MOVE_FALLING and never landed (height is fixed in
this game), so any later push made it slide forever. Arthur's own teleports (backstab, flurry lunge) can do the same to him
(then he cannot walk). BP_Boss_Arthur only, in place (backup). Re-run after setup_arthur.py.
  TeleportTo -> (target = the player: Cast To Character, else self) -> GetCharacterMovement -> StopMovementImmediately
             -> SetMovementMode(Walking) -> (what followed the teleport)
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, log, need, link, lit, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurWalk]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurWalkBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
done = 0
for gr in B.list_graphs(art):
    ed = G.get_graph_editor(gr)
    tps = [n for n in ed.list_all_nodes() if 'TeleportTo' in n.get_name() or 'Teleport' in bb.title(n)]
    for tp in tps:
        if not bb.has_pin(tp, 'DestLocation'):
            continue
        nxt = list(bb.pin(tp, 'then', True).list_connected_pins())
        if any(x in bb.title(q.get_owning_node()).replace(' ', '') for q in nxt for x in ('SetMovementMode', 'StopMovement', 'CastTo')):
            continue
        src = bb.pin(tp, 'self').list_connected_pins()
        p = tp.get_node_pos()
        g = GB(ed, p.x + 60, p.y + 420)
        bb.pin(tp, 'then', True).break_pin_links()
        prev = (tp, 'then')
        if src:   # another actor (the player): cast to Character
            cast = g.node(g.find_action('castto', 'character'))
            link(tp, 'then', cast, 'execute')
            link(src[0].get_owning_node(), str(src[0].get_pin_name()), cast, 'Object')
            obj = [x for x in bb.output_pins(cast) if x.startswith('As')][0]
            mc = g.pure('/Script/Engine.Pawn.GetMovementComponent')
            link(cast, obj, mc, 'self')
            prev = (cast, 'then')
        else:
            mc = g.pure('/Script/Engine.Pawn.GetMovementComponent')
        st = g.call('/Script/Engine.MovementComponent.StopMovementImmediately')
        link(prev[0], prev[1], st, 'execute')
        link(mc, 'ReturnValue', st, 'self')
        c2 = g.node(g.find_action('castto', 'charactermovementcomponent'))
        link(st, 'then', c2, 'execute')
        link(mc, 'ReturnValue', c2, 'Object')
        cmo = [x for x in bb.output_pins(c2) if x.startswith('As')][0]
        sm = g.call('/Script/Engine.CharacterMovementComponent.SetMovementMode', NewMovementMode='MOVE_Walking')
        link(c2, 'then', sm, 'execute')
        link(c2, cmo, sm, 'self')
        jn = g.branch()
        lit(jn, 'Condition', True)
        link(sm, 'then', jn, 'execute')
        link(c2, 'CastFailed', jn, 'execute')
        if src:
            link(cast, 'CastFailed', jn, 'execute')
        for q in nxt:
            link(jn, 'then', q.get_owning_node(), str(q.get_pin_name()))
        done += 1
        log(f'{gr.get_name()}: teleport -> walking ({"player" if src else "self"})')
bb.check_pending()
need(done >= 3, f'expected 3 teleports, fixed {done}')
B.compile_blueprint(art)
need(not bb.errors(art), 'errors: ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[ArthurWalk] fixed {done}')
