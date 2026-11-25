"""Unreal Editor Python (editor closed): head marks still showed at the feet in the 2026-11-26 soak screenshots. The StatusMark
component ends up under the capsule root (not the sprite plane), so its relative Z never meant 'image up'. ShowStatusMark now
places it like SpawnBodyFX does: rotation / scale = the Sprite's world rotation / scale, location = Sprite location +
Sprite up (image up) x (HeadZ + StatusMarkLift) x sprite scale + Sprite normal x 2 cm. It stays attached, so it follows the enemy.
HeadZ <= 0 still means this enemy's StatusMarkHeadZ."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[MarkPlace]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/MarkPlaceBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.uasset', bk)
eb = bb.load(BPS + 'Base/BP_EnemyBase')
SC = '/Script/Engine.SceneComponent.'
PFC = '/Script/Paper2D.PaperFlipbookComponent.'
ed = bb.graph(eb, 'ShowStatusMark')
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
iv = g.macro('IsValid')
link(e, 'then', iv, 'exec')
g.getv('Sprite', iv, 'InputObject')


def sprite(fn):
    n = g.pure(SC + fn)
    g.getv('Sprite', n, 'self')
    return n


sf = g.call(PFC + 'SetFlipbook')
g.getv('StatusMark', sf, 'self')
link(e, 'FB', sf, 'NewFlipbook')
link(iv, 'Is Valid', sf, 'execute')
wr = g.call(SC + 'K2_SetWorldRotation', bSweep=False, bTeleport=True)
g.getv('StatusMark', wr, 'self')
link(sprite('K2_GetComponentRotation'), 'ReturnValue', wr, 'NewRotation')
chain(sf, wr)
scl = sprite('K2_GetComponentScale')
ws = g.call(SC + 'SetWorldScale3D')
g.getv('StatusMark', ws, 'self')
link(scl, 'ReturnValue', ws, 'NewScale')
chain(wr, ws)
# height
pos = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
link(e, 'HeadZ', pos, 'A')
sel = g.pure(KML + 'SelectFloat')
link(e, 'HeadZ', sel, 'A')
g.getv('StatusMarkHeadZ', sel, 'B')
link(pos, 'ReturnValue', sel, 'bPickA')
lift = g.pure(KML + 'Add_DoubleDouble')
link(sel, 'ReturnValue', lift, 'A')
g.getv('StatusMarkLift', lift, 'B')
bs = g.pure(KML + 'BreakVector')
link(scl, 'ReturnValue', bs, 'InVec')
h = g.pure(KML + 'Multiply_DoubleDouble')
link(lift, 'ReturnValue', h, 'A')
link(bs, 'Z', h, 'B')
up = g.pure(KML + 'Multiply_VectorFloat')
link(sprite('GetUpVector'), 'ReturnValue', up, 'A')
link(h, 'ReturnValue', up, 'B')
nr = g.pure(KML + 'Multiply_VectorFloat', B=2.0)
link(sprite('GetRightVector'), 'ReturnValue', nr, 'A')
a1 = g.pure(KML + 'Add_VectorVector')
link(sprite('K2_GetComponentLocation'), 'ReturnValue', a1, 'A')
link(up, 'ReturnValue', a1, 'B')
a2 = g.pure(KML + 'Add_VectorVector')
link(a1, 'ReturnValue', a2, 'A')
link(nr, 'ReturnValue', a2, 'B')
wl = g.call(SC + 'K2_SetWorldLocation', bSweep=False, bTeleport=True)
g.getv('StatusMark', wl, 'self')
link(a2, 'ReturnValue', wl, 'NewLocation')
chain(ws, wl)
lp = g.call(PFC + 'SetLooping', bNewLooping=True)
g.getv('StatusMark', lp, 'self')
chain(wl, lp)
pl = g.call(PFC + 'PlayFromStart')
g.getv('StatusMark', pl, 'self')
chain(lp, pl)
vs = g.call(SC + 'SetVisibility', bNewVisibility=True, bPropagateToChildren=False)
g.getv('StatusMark', vs, 'self')
chain(pl, vs)
until = g.pure(KML + 'Add_DoubleDouble')
link(g.pure(KSL + 'GetGameTimeInSeconds'), 'ReturnValue', until, 'A')
link(e, 'Seconds', until, 'B')
sp = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
link(e, 'Seconds', sp, 'A')
s2 = g.pure(KML + 'SelectFloat', B=0.0)
link(until, 'ReturnValue', s2, 'A')
link(sp, 'ReturnValue', s2, 'bPickA')
su = g.set('StatusMarkUntil')
link(s2, 'ReturnValue', su, 'StatusMarkUntil')
chain(vs, su)
bb.check_pending()
B.compile_blueprint(eb)
need(not bb.errors(eb), 'errors ' + str(bb.errors(eb)))
need(u.EditorAssetLibrary.save_loaded_asset(eb, False), 'save')
u.log_warning(f'[MarkPlace] rebuilt, backup {bk}')
