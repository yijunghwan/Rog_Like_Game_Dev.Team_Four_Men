"""Unreal Editor Python (headless), 2026-12-04 user '아서 레이저는 플레이어 기본이속에 맞게 추적 속도 조정'.
BP_ArthurBeam Tick turned Dir toward the player by at most RotateSpeed (deg/s, Arthur BeamTurnRate 22) x DeltaSeconds - the
same angle, so the beam swept faster far away and slower close by. Now the turn limit per second =
RadiansToDegrees(TrackLinearSpeed / Max(distance origin -> player (XY), 50)) -> at the player's distance the beam sweeps at
TrackLinearSpeed cm/s = the player's base move speed (BP_Player_Pixel BaseStats MoveSpeed 600, also MaxWalkSpeed 600).
Only when RotateSpeed > 0 (Arthur energy beam); beams spawned with RotateSpeed 0 (grid / line lasers) still do not turn.
New var TrackLinearSpeed (real, 600, editable, category Beam).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BeamTrack]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/BeamTrackBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurBeam.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''

# player base move speed (read only)
pl = u.get_default_object(B.generated_class(A.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel')))
pspeed = float(dict(pl.get_editor_property('stats_component').get_editor_property('BaseStats')).get(u.ARStatType.MOVE_SPEED))
need(pspeed > 0, 'player speed')

bp = bb.load(BPS + 'Final/BP_ArthurBeam')
ev = G.get_graph_editor(B.find_event_graph(bp))
need('TrackLinearSpeed' not in [str(v) for v in B.list_member_variable_names(bp)], 'already done')
bb.add_var(bp, ev, 'TrackLinearSpeed', bb.T('real'), pspeed, 'Beam', editable=True)
B.compile_blueprint(bp)
ev = G.get_graph_editor(B.find_event_graph(bp))
nodes = ev.list_all_nodes()
# the live turn limit: RotateSpeed * DeltaSeconds feeding Clamp.Max
muls = []
for n in nodes:
    if t(n) != 'float*float':
        continue
    pins = {str(x.get_pin_name()): x for x in n.list_all_pins()}
    a_src = [q.get_owning_node() for q in pins['A'].list_connected_pins()]
    outs = [t(q.get_owning_node()) for q in pins['ReturnValue'].list_connected_pins()]
    if len(a_src) == 1 and 'RotateSpeed' in t(a_src[0]) and any('Clamp' in o for o in outs):
        muls.append((n, a_src[0]))
need(len(muls) == 1, 'turn multiply ' + str(len(muls)))
mul, getrs = muls[0]
# distance origin -> player (XY): the MakeVector(Z=0) that feeds Cross / Dot
mvs = [n for n in nodes if t(n) == 'MakeVector' and any('CrossProduct' in t(q.get_owning_node()) for x in n.list_all_pins() for q in x.list_connected_pins())]
need(len(mvs) == 1, 'rel vector ' + str(len(mvs)))
p = mul.get_node_pos()
g = GB(ev, p.x - 900, p.y + 400)
vs = g.pure(KML + 'VSize')
link(mvs[0], 'ReturnValue', vs, 'A')
mx = g.pure(KML + 'FMax', B=50.0)
link(vs, 'ReturnValue', mx, 'A')
dv = g.pure(KML + 'SafeDivide')
g.getv('TrackLinearSpeed', dv, 'A')
link(mx, 'ReturnValue', dv, 'B')
deg = g.pure(KML + 'RadiansToDegrees')
link(dv, 'ReturnValue', deg, 'A')
gt = g.pure(KML + 'Greater_DoubleDouble', B=0.0)
g.getv('RotateSpeed', gt, 'A')
sel = g.pure(KML + 'SelectFloat', B=0.0)
link(deg, 'ReturnValue', sel, 'A')
link(gt, 'ReturnValue', sel, 'bPickA')
{str(x.get_pin_name()): x for x in mul.list_all_pins()}['A'].break_pin_links()
link(sel, 'ReturnValue', mul, 'A')
bb.check_pending()
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors ' + str(bb.errors(bp)))
need(A.save_loaded_asset(bp, False), 'save')
u.log_warning(f'[BeamTrack] DONE TrackLinearSpeed {pspeed} (player base MoveSpeed), turn limit = deg(speed / max(dist,50)) when RotateSpeed > 0, backup {bk}')
