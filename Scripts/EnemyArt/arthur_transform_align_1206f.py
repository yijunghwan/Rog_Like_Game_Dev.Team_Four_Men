"""2026-12-06 user '아서 변신 그림은 엔진 정렬로 맞춰줘' (engine-only, no new drawing).
Measured (Saved/Probe/p2tex): FB_Arthur_PhaseTransition frame 0 is 2 px higher (feet -3 vs Idle -1) and 1 px left of
FB_Arthur_Idle_R; frames 3-11 feet -2; frames 12+ feet -1; last frame == P2Hover (no change).
 1 sprite pivots: frames 0-2 pivot (x-1, y-2), frames 3-11 pivot (x, y-1) -> feet on the idle line, start centred on the idle body.
 2 the transition is drawn facing right only; when Arthur faces left at the transform start (Idle_L, mirrored drawing) the body
   snapped to the right-facing pose: Sprite RelativeScale X = -|X| during the transition (only if the sprite material is
   two-sided), Evt_P2Unmirror restores +|X| after TransformFlipbook total duration.
 3 frame 11 -> 12 (kneeling body -> red cocoon, top -60 -> -38 px) is a drawing change: covered with the existing HitFlash
   (white flash) at frame 12 start = 2.83 s (Evt_P2BurstFlash)."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, KSL, BPS, need, link, chain, GB
import unreal as u
bb.TAG[0] = '[ArthurAlign]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
BASE = '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.BP_EnemyBase_C'
bk = P / ('Saved/ArthurAlignBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
done = []
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
cdo = u.get_default_object(B.generated_class(ar))
fb = cdo.get_editor_property('TransformFlipbook')
kf = fb.get_editor_property('key_frames')
for i, k in enumerate(kf[:12]):
    s = k.get_editor_property('sprite')
    shutil.copy2(P / ('Content' + s.get_path_name().split('.')[0][len('/Game'):] + '.uasset'), bk)
    pv = s.get_editor_property('custom_pivot_point')
    need(abs(pv.y - 126) < 0.01, f'frame {i} pivot already changed {pv}')
    dx, dy = (-1, -2) if i < 3 else (0, -1)
    s.set_editor_property('custom_pivot_point', u.Vector2D(pv.x + dx, pv.y + dy))
    need(A.save_loaded_asset(s, False), 'save sprite ' + str(i))
done.append('pivots: frames 0-2 (x-1,y-2), 3-11 (y-1)')
dur = fb.get_total_duration()
spr = cdo.get_editor_property('Sprite')
sc = spr.get_editor_property('relative_scale3d')
mat = spr.get_material(0)
two = False
try:
    two = bool(mat.get_base_material().get_editor_property('two_sided'))
except Exception as ex:
    done.append('two-sided read error ' + str(ex))
done.append(f'duration {dur:.3f}s sprite scale {sc} material {mat.get_name() if mat else None} two_sided {two}')

ev = G.get_graph_editor(B.find_event_graph(ar))
tm = [n for n in ev.list_all_nodes() if n.get_name() == 'K2Node_CallFunction_255'][0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tm, 'execute').list_connected_pins()]
need(len(src) == 1 and t(src[0][0]) == 'SetSavedFlipbook', 'timer input ' + str([t(x[0]) for x in src]))
bb.pin(tm, 'execute').break_pin_links()
p = src[0][0].get_node_pos()
g = GB(ev, p.x + 320, p.y + 600)
tf = g.call(KSL + 'K2_SetTimerDelegate', bLooping=False, Time=2.83)
link(src[0][0], src[0][1], tf, 'execute')
fe = ev.add_custom_event_node('Evt_P2BurstFlash')
fe.set_node_pos(u.IntPoint(int(p.x + 320), int(p.y + 1000)))
link(fe, 'OutputDelegate', tf, 'Delegate')
g2 = GB(ev, p.x + 640, p.y + 1000)
hf = g2.call(BASE + '.HitFlash')
chain(fe, hf)
prev = tf
if two:
    br = g.branch()
    chain(tf, br)
    g.getv('bFacingRight', br, 'Condition')
    ms = g.call('/Script/Engine.SceneComponent.SetRelativeScale3D')
    g.getv('Sprite', ms, 'self')
    bb.lit(ms, 'NewScale3D', f'{-abs(sc.x)},{sc.y},{sc.z}')
    link(br, 'else', ms, 'execute')
    tu = g.call(KSL + 'K2_SetTimerDelegate', bLooping=False, Time=round(dur, 3))
    chain(ms, tu)
    ue = ev.add_custom_event_node('Evt_P2Unmirror')
    ue.set_node_pos(u.IntPoint(int(p.x + 320), int(p.y + 1250)))
    link(ue, 'OutputDelegate', tu, 'Delegate')
    g3 = GB(ev, p.x + 640, p.y + 1250)
    rs = g3.call('/Script/Engine.SceneComponent.SetRelativeScale3D')
    g3.getv('Sprite', rs, 'self')
    bb.lit(rs, 'NewScale3D', f'{abs(sc.x)},{sc.y},{sc.z}')
    chain(ue, rs)
    link(br, 'then', tm, 'execute')
    link(tu, 'then', tm, 'execute')
    done.append(f'facing left -> Sprite scale X {-abs(sc.x)}, restore after {dur:.2f}s')
else:
    chain(tf, tm)
    done.append('mirror skipped (material not two-sided)')
bb.check_pending()
B.compile_blueprint(ar)
need(not bb.errors(ar), 'errors ' + str(bb.errors(ar)))
need(A.save_loaded_asset(ar, False), 'save arthur')
done.append('flash at 2.83 s (frame 12), backup ' + str(bk))
u.log_warning('[ArthurAlign] DONE\n' + '\n'.join(done))
