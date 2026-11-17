"""Unreal Editor Python (editor closed): Arthur basic attack = blink behind the player, then the normal slash (2026-11-15, user
'아서 기본 공격을 순간이동해서 공격하는 거로', chose '플레이어 등 뒤').

BP_Boss_Arthur only, in place (backup). Re-run after setup_arthur.py (+ fix_arthur_teleport_walk.py).
  CastSlash: entry -> IsValid(TargetActor) -> K2_TeleportTo(Target + dir(Arthur->Target) * BackstabDistance, Arthur Z)
             -> movement Walking reset (same fix as the other teleports) -> AimAtTarget -> the old slash chain
             (not valid -> old chain directly).
  OnAttackWindupStart: Slash warning ShowSectorTelegraph (at Arthur) -> PrepBackstab (small circle at the player).
  The attack range (Slash MaxRange) is raised in the balance sheet.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, log, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurBlinkSlash]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurBlinkSlashBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)

ed = bb.graph(art, 'CastSlash')
need(not [n for n in ed.list_all_nodes() if 'Teleport' in bb.title(n)], 'already built')
e = bb.entry_of(ed)
nxt = list(bb.pin(e, 'then', True).list_connected_pins())
need(len(nxt) == 1, 'CastSlash entry chain')
p = e.get_node_pos()
g = GB(ed, p.x + 100, p.y - 500)
v = g.macro('IsValid')
g.getv('TargetActor', v, 'InputObject')
bb.pin(e, 'then', True).break_pin_links()
link(e, 'then', v, 'exec')


def loc_of(var):
    n = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    g.getv(var, n, 'self') if var else link(g.self_(), 'self', n, 'self')
    return n


tl = loc_of('TargetActor')
sl = loc_of(None)
sub = g.pure(KML + 'Subtract_VectorVector')
link(tl, 'ReturnValue', sub, 'A')
link(sl, 'ReturnValue', sub, 'B')
bv = g.pure(KML + 'BreakVector')
link(sub, 'ReturnValue', bv, 'InVec')
flat = g.pure(KML + 'MakeVector', Z=0.0)
link(bv, 'X', flat, 'X')
link(bv, 'Y', flat, 'Y')
nrm = g.pure(KML + 'Normal')
link(flat, 'ReturnValue', nrm, 'A')
off = g.pure(KML + 'Multiply_VectorFloat')
link(nrm, 'ReturnValue', off, 'A')
g.getv('BackstabDistance', off, 'B')
dst = g.pure(KML + 'Add_VectorVector')
link(tl, 'ReturnValue', dst, 'A')
link(off, 'ReturnValue', dst, 'B')
dbv = g.pure(KML + 'BreakVector')
link(dst, 'ReturnValue', dbv, 'InVec')
sbv = g.pure(KML + 'BreakVector')
link(sl, 'ReturnValue', sbv, 'InVec')
fin = g.pure(KML + 'MakeVector')
link(dbv, 'X', fin, 'X')
link(dbv, 'Y', fin, 'Y')
link(sbv, 'Z', fin, 'Z')
tp = g.call('/Script/Engine.Actor.K2_TeleportTo')
link(v, 'Is Valid', tp, 'execute')
link(g.self_(), 'self', tp, 'self')
link(fin, 'ReturnValue', tp, 'DestLocation')
rot = g.pure('/Script/Engine.Actor.K2_GetActorRotation')
link(g.self_(), 'self', rot, 'self')
link(rot, 'ReturnValue', tp, 'DestRotation')
mc = g.pure('/Script/Engine.Pawn.GetMovementComponent')
st = g.call('/Script/Engine.MovementComponent.StopMovementImmediately')
link(tp, 'then', st, 'execute')
link(mc, 'ReturnValue', st, 'self')
c2 = g.node(g.find_action('castto', 'charactermovementcomponent'))
link(st, 'then', c2, 'execute')
link(mc, 'ReturnValue', c2, 'Object')
cmo = [x for x in bb.output_pins(c2) if x.startswith('As')][0]
sm = g.call('/Script/Engine.CharacterMovementComponent.SetMovementMode', NewMovementMode='MOVE_Walking')
link(c2, 'then', sm, 'execute')
link(c2, cmo, sm, 'self')
aim = g.call(BASE + '.AimAtTarget')
link(sm, 'then', aim, 'execute')
link(c2, 'CastFailed', aim, 'execute')
tgt = (nxt[0].get_owning_node(), str(nxt[0].get_pin_name()))
link(aim, 'then', *tgt)
link(v, 'Is Not Valid', *tgt)

ws = bb.graph(art, 'OnAttackWindupStart')
sec = [n for n in ws.list_all_nodes() if 'ShowSectorTelegraph' in bb.title(n).replace(' ', '')]
need(len(sec) == 1, 'Slash sector telegraph node')
sec = sec[0]
ins = list(bb.pin(sec, 'execute').list_connected_pins())
outs = list(bb.pin(sec, 'then', True).list_connected_pins())
p = sec.get_node_pos()
g = GB(ws, p.x, p.y + 200)
pb = g.call(ART + '.PrepBackstab')
link(bb.entry_of(ws), 'Attack', pb, 'Attack')
for q in ins:
    link(q.get_owning_node(), str(q.get_pin_name()), pb, 'execute')
for q in outs:
    link(pb, 'then', q.get_owning_node(), str(q.get_pin_name()))
ws.remove_nodes([sec])
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors: ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning('[ArthurBlinkSlash] done, backup ' + str(bk))
