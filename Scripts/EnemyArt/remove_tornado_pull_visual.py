"""Unreal Editor Python (editor closed): tornado floor 'pull' picture removed (2026-11-20, user '바람 마법에 토네이도랑 바닥 부분
따로 있는데 그거 바닥부분은 없애고'; the art side also deleted Wind/Pull). The pull itself (gameplay) is unchanged.

Base/BP_Tornado:
  ApplyVisual rebuilt: destroy old VisActor / PullActor if any -> HideDecal -> spawn BP_EnemyLoopFX body (VisStart/Loop/End,
  Life = Lifetime - 0.3, VisScale) attached -> VisActor.  No PullActor spawn any more.
  CDO VisPull = None; BeginPlay SetVisual (lord look) Pull pin -> None.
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

bb.TAG[0] = '[TornadoPull]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/TornadoPullBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_Tornado.uasset', bk)
ACT = '/Script/Engine.Actor.'
tor = bb.load(BPS + 'Base/BP_Tornado')
GZ = bb.cls_path(bb.load(BPS + 'Base/BP_GroundZone'))
FX_CLS = B.generated_class(bb.load(BPS + 'Base/BP_EnemyLoopFX'))

ed = bb.graph(tor, 'ApplyVisual')
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() not in ('K2Node_FunctionEntry', 'K2Node_FunctionResult')])
g = GB(ed, 0, 0)
pending = [(g._place(bb.entry_of(ed), True), 'then')]
for var in ('VisActor', 'PullActor'):   # clean up both (old tornadoes may still hold a pull actor)
    iv = g.macro('IsValid')
    for pn, pp in pending:
        link(pn, pp, iv, 'exec')
    g.getv(var, iv, 'InputObject')
    de = g.call(ACT + 'K2_DestroyActor')
    link(iv, 'Is Valid', de, 'execute')
    g.getv(var, de, 'self')
    pending = [(de, 'then'), (iv, 'Is Not Valid')]
hd = g.call(GZ + '.HideDecal')
for pn, pp in pending:
    link(pn, pp, hd, 'execute')
sp = g.spawn(FX_CLS)
chain(hd, sp)
loc = g.pure(ACT + 'K2_GetActorLocation')
link(g.self_(), 'self', loc, 'self')
lz = g.pure(KML + 'Add_VectorVector', B='0,0,60')
link(loc, 'ReturnValue', lz, 'A')
mt = g.pure(KML + 'MakeTransform')
link(lz, 'ReturnValue', mt, 'Location')
link(mt, 'ReturnValue', sp, 'SpawnTransform')
lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
for pn, vn in (('StartFB', 'VisStart'), ('LoopFB', 'VisLoop'), ('EndFB', 'VisEnd')):
    g.getv(vn, sp, pn)
lf = g.pure(KML + 'Subtract_DoubleDouble', B=0.3)
g.getv('Lifetime', lf, 'A')
link(lf, 'ReturnValue', sp, 'Life')
g.getv('VisScale', sp, 'FXScale')
lit(sp, 'StretchY', 1.0)
st = g.set('VisActor')
chain(sp, st)
link(sp, 'ReturnValue', st, 'VisActor')
att = g.call(ACT + 'K2_AttachToActor')
chain(st, att)
link(sp, 'ReturnValue', att, 'self')
link(g.self_(), 'self', att, 'ParentActor')
for rule in ('LocationRule', 'RotationRule', 'ScaleRule'):
    lit(att, rule, 'KeepWorld')
bb.check_pending()

ev = G.get_graph_editor(B.find_event_graph(tor))
sv = [n for n in ev.list_all_nodes() if 'SetVisual' in bb.title(n).replace(' ', '') and bb.has_pin(n, 'Pull')]
need(len(sv) == 1, 'BeginPlay SetVisual: ' + str(len(sv)))
bb.pin(sv[0], 'Pull').set_pin_value('None')
B.compile_blueprint(tor)
need(not bb.errors(tor), 'tornado errors ' + str(bb.errors(tor)))
cdo = u.get_default_object(B.generated_class(tor))
cdo.set_editor_property('VisPull', None)
need(A.save_loaded_asset(tor, False), 'save tornado')
spawns = [bb.title(n) for n in bb.graph(tor, 'ApplyVisual').list_all_nodes() if 'SpawnActor' in bb.title(n).replace(' ', '')]
u.log_warning(f'[TornadoPull] done spawns_in_ApplyVisual={spawns} pull_default={cdo.get_editor_property("VisPull")} backup {bk}')
