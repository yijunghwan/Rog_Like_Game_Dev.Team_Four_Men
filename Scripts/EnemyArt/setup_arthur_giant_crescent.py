"""Unreal Editor Python (editor closed): Arthur crescent = one giant sword wave per shot (2026-11-21, user '아서가 3방향으로 검기
쏘는거 그냥 거대한 검기 하나씩 발사하는거로').

New Final/BP_ArthurCrescent (child of Base/BP_WolfSlash, which the wolf keeps using unchanged):
  HitRadius 130 cm (= CrescentTeleWidth 260 / 2, the rectangle warning width) -> Construction Script
  Collision.SetSphereRadius(HitRadius) -> Visual.SetRelativeScale3D(HitRadius / 50, HitRadius / 50, 0.3)
  (placeholder sphere mesh, flat disc so it stays under the 200 cm wall-occlusion height; Arthur crescent art not made).
BP_Boss_Arthur CDO: ProjectileClass = CrescentClass = BP_ArthurCrescent, CrescentCount 1, CrescentSpread 0 (straight at the
  player; with count 1 the old fan formula would aim -Spread/2), CrescentHeight 36 -> 140 (sphere bottom stays above the floor).
Volleys (CrescentShots / CrescentInterval), speed, range and damage are unchanged.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[GiantCrescent]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ArthurCrescentBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
PATH = BPS + 'Final/BP_ArthurCrescent'
need(not A.does_asset_exist(PATH), 'BP_ArthurCrescent exists')
ENG = '/Script/Engine.'
cr = bb.recreate(PATH, B.generated_class(bb.load(BPS + 'Base/BP_WolfSlash')))
ev = G.get_graph_editor(B.find_event_graph(cr))
bb.add_var(cr, ev, 'HitRadius', bb.T('real'), 130, 'Crescent', editable=True)
B.compile_blueprint(cr)
ucs = G.get_graph_editor_by_name(cr, 'UserConstructionScript')
need(ucs, 'UCS')
g = GB(ucs, 0, 0)
e = g._place(bb.entry_of(ucs), True)
ss = g.call(ENG + 'SphereComponent.SetSphereRadius')
chain(e, ss)
g.getv('Collision', ss, 'self')
g.getv('HitRadius', ss, 'InSphereRadius')
sc = g.call(ENG + 'SceneComponent.SetRelativeScale3D')
chain(ss, sc)
g.getv('Visual', sc, 'self')
d = g.pure(KML + 'Divide_DoubleDouble', B=50.0)
g.getv('HitRadius', d, 'A')
mv = g.pure(KML + 'MakeVector', Z=0.3)
link(d, 'ReturnValue', mv, 'X')
link(d, 'ReturnValue', mv, 'Y')
link(mv, 'ReturnValue', sc, 'NewScale3D')
bb.check_pending()
B.compile_blueprint(cr)
need(not bb.errors(cr), 'crescent errors ' + str(bb.errors(cr)))
need(A.save_loaded_asset(cr, False), 'save crescent')

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
cdo = u.get_default_object(B.generated_class(art))
cls = B.generated_class(cr)
for k, v in (('ProjectileClass', cls), ('CrescentClass', cls), ('CrescentCount', 1), ('CrescentSpread', 0.0), ('CrescentHeight', 140.0)):
    cdo.set_editor_property(k, v)
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f"[GiantCrescent] done class={cdo.get_editor_property('ProjectileClass').get_name()} count={cdo.get_editor_property('CrescentCount')} "
              f"spread={cdo.get_editor_property('CrescentSpread')} height={cdo.get_editor_property('CrescentHeight')} "
              f"shots={cdo.get_editor_property('CrescentShots')} backup {bk}")
