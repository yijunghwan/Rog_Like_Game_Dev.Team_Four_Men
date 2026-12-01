"""Unreal Editor Python (editor closed), 2026-11-28 effect review finding: elite wolves and the wolf leader fell through / out of
the floor (PIE: BP_Wolf down to z -99838, BP_Boss_Wolf -25755, MOVE_Falling) after dash / leap, so their attack effects were
drawn far below the floor.
BP_EnemyBase Event Tick start (before the existing chain): CharacterMovement.IsFalling?
  no  -> LastGroundLoc = actor location, bHasGround = true
  yes -> bHasGround and z < LastGroundLoc.z - 120 -> SetActorLocation(LastGroundLoc, teleport), SetMovementMode(Walking),
         StopMovementImmediately.
Chase / attack decisions are untouched.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[FallSafety]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/FallSafetyBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.uasset', bk)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


eb = bb.load(BPS + 'Base/BP_EnemyBase')
ev = G.get_graph_editor(B.find_event_graph(eb))
need('LastGroundLoc' not in [str(v) for v in B.list_member_variable_names(eb)], 'already built')
bb.add_var(eb, ev, 'LastGroundLoc', bb.struct_t(u.Vector.static_struct()), '', 'Enemy', editable=False)
bb.add_var(eb, ev, 'bHasGround', bb.T('bool'), 'false', 'Enemy', editable=False)
B.compile_blueprint(eb)
ev = G.get_graph_editor(B.find_event_graph(eb))
tk = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Tick' in t(n)]
need(len(tk) == 1, 'Event Tick')
tk = tk[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tk, 'then', True).list_connected_pins()]
bb.pin(tk, 'then', True).break_pin_links()
g = GB(ev, tk.get_node_pos().x, tk.get_node_pos().y - 1400)
cm = g.get('CharacterMovement')
isf = None
for path in ('/Script/Engine.NavMovementComponent.IsFalling', '/Script/Engine.MovementComponent.IsFalling',
             '/Script/Engine.CharacterMovementComponent.IsFalling'):
    try:
        isf = g.pure(path)
        break
    except Exception:
        isf = None
need(isf, 'IsFalling node')
link(cm, 'CharacterMovement', isf, 'self')
fa = g.pure(KML + 'BooleanAND')
link(isf, 'ReturnValue', fa, 'A')
g.getv('bHasGround', fa, 'B')
br = g.branch()   # falling with a known ground -> check the drop; otherwise remember this spot (first frame counts too)
link(fa, 'ReturnValue', br, 'Condition')
link(tk, 'then', br, 'execute')
loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', loc, 'self')
s1 = g.set('LastGroundLoc')
link(loc, 'ReturnValue', s1, 'LastGroundLoc')
link(br, 'else', s1, 'execute')
s2 = g.set('bHasGround')
lit(s2, 'bHasGround', True)
chain(s1, s2)
# falling: far below the last ground?
bl = g.pure(KML + 'BreakVector')
link(loc, 'ReturnValue', bl, 'InVec')
bg = g.pure(KML + 'BreakVector')
g.getv('LastGroundLoc', bg, 'InVec')
lim = g.pure(KML + 'Subtract_DoubleDouble')
link(bg, 'Z', lim, 'A')
bb.lit_later(lim, 'B', 120.0)
lt = g.pure(KML + 'Less_DoubleDouble')
link(bl, 'Z', lt, 'A')
link(lim, 'ReturnValue', lt, 'B')
b2 = g.branch()
link(lt, 'ReturnValue', b2, 'Condition')
link(br, 'then', b2, 'execute')
tp = g.call('/Script/Engine.Actor.K2_SetActorLocation', bSweep=False, bTeleport=True)
g.getv('LastGroundLoc', tp, 'NewLocation')
link(b2, 'then', tp, 'execute')
smm = g.call('/Script/Engine.CharacterMovementComponent.SetMovementMode', NewMovementMode='MOVE_Walking', NewCustomMode=0)
link(g.get('CharacterMovement'), 'CharacterMovement', smm, 'self')
chain(tp, smm)
stp = g.call('/Script/Engine.MovementComponent.StopMovementImmediately')
link(g.get('CharacterMovement'), 'CharacterMovement', stp, 'self')
chain(smm, stp)
for o, op in nxt:
    link(s2, 'then', o, op)
    link(b2, 'else', o, op)
    link(stp, 'then', o, op)
bb.check_pending()
B.compile_blueprint(eb)
need(not bb.errors(eb), 'errors ' + str(bb.errors(eb)))
need(u.EditorAssetLibrary.save_loaded_asset(eb, False), 'save')
u.log_warning(f'[FallSafety] fall safety in BP_EnemyBase Tick, backup {bk}')
