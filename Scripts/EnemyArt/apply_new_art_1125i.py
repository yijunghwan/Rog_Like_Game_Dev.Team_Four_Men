"""Unreal Editor Python (editor closed): 2026-11-25 user '그림 지금 바뀐거 확인해서 고치고 아까 오크로드 투사체 크기 증가한거 그림이
새로 나왔으니 그거로 고치고 스케일 다시 되돌리고'.
 1 Orc lord projectiles redrawn bigger (Effects/Fire|Water|Earth/Projectile, ProjectileScale_20261125) -> import_enemy_projectiles.py
   PROJ_ONLY LordFireball, LordWaterOrb, LordEarth. FireScale goes back to 1.0 in Excel.
 2 Arthur sword designs (Phase1/2 Effects/SwordVariants: Sunblade, ThornRapier, CinderSabre, GraveCleaver, ForkFang, RavenEstoc;
   Flight 56x16 pivot 9,8 / Hover, Fall (8 x 35 ms), Embedded 24x64) -> import_enemy_fx_folder.py -> Final/Arthur/FX/P1, P2.
   BP_ArthurRainSword: RainHover / RainFall / RainEmbedded (+P2) = the 6 designs, RainBreak padded to 6 (A..E + A), RainVariant
   random 0..5. BP_ArthurSword: SwordFlight / SwordFlightP2 arrays, construction script picks SwordVariantIdx (random) ->
   SwordVis = SwordFlight[idx]; ApplyPhase2Art override -> SwordVis = SwordFlightP2[idx].
"""
import os
import runpy
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[NewArt1125i]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
S = os.path.dirname(os.path.abspath(__file__))
bk = P / ('Saved/NewArt1125iBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_ArthurRainSword', 'Final/BP_ArthurSword'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []
os.environ['PROJ_ONLY'] = 'LordFireball,LordWaterOrb,LordEarth'
runpy.run_path(os.path.join(S, 'import_enemy_projectiles.py'), run_name='__main__')
done.append('lord projectiles')
for ph in ('1', '2'):
    os.environ['FX_SRC'] = f'Final/Arthur/Phase{ph}/Effects/SwordVariants'
    os.environ['FX_DEST'] = f'/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/P{ph}'
    os.environ['FX_MAT'] = ''
    runpy.run_path(os.path.join(S, 'import_enemy_fx_folder.py'), run_name='__main__')
NAMES = ['Sunblade', 'ThornRapier', 'CinderSabre', 'GraveCleaver', 'ForkFang', 'RavenEstoc']
FX = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'


def v(ph, name, state):
    a = u.load_asset(f'{FX}P{ph}/FB_Arthur_P{ph}_{name}{state}')
    need(a, f'P{ph} {name}{state}')
    return a


FBT = B.get_object_reference_type(u.PaperFlipbook.static_class())


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


# rain sword
rs = bb.load(BPS + 'Final/BP_ArthurRainSword')
cdo = u.get_default_object(B.generated_class(rs))
for arr, state in (('RainHover', 'Hover'), ('RainFall', 'Fall'), ('RainEmbedded', 'Embedded')):
    cdo.set_editor_property(arr, [v(1, n, state) for n in NAMES])
    cdo.set_editor_property(arr + 'P2', [v(2, n, state) for n in NAMES])
for arr in ('RainBreak', 'RainBreakP2'):
    old = list(cdo.get_editor_property(arr))
    cdo.set_editor_property(arr, (old + old)[:6])
ev = G.get_graph_editor(B.find_event_graph(rs))
nr = 0
for n in ev.list_all_nodes():
    if 'RandomInteger' in t(n) and bb.has_pin(n, 'Max') and str(bb.pin(n, 'Max').get_pin_value()) == '4':
        lit(n, 'Max', 5)
        nr += 1
need(nr == 1, 'rain variant random ' + str(nr))
B.compile_blueprint(rs)
need(not bb.errors(rs) and A.save_loaded_asset(rs, False), 'rain sword')
done.append('rain sword 6 designs')

# flying sword
sw = bb.load(BPS + 'Final/BP_ArthurSword')
ev = G.get_graph_editor(B.find_event_graph(sw))
ARRT = B.get_array_type(FBT)
bb.add_var(sw, ev, 'SwordFlight', ARRT, '', 'Sword', editable=True)
bb.add_var(sw, ev, 'SwordFlightP2', ARRT, '', 'Sword', editable=True)
bb.add_var(sw, ev, 'SwordVariantIdx', bb.T('int'), 0, 'Sword', editable=False)
B.compile_blueprint(sw)
cdo = u.get_default_object(B.generated_class(sw))
cdo.set_editor_property('SwordFlight', [v(1, n, 'Flight') for n in NAMES])
cdo.set_editor_property('SwordFlightP2', [v(2, n, 'Flight') for n in NAMES])
SWD = bb.cls_path(sw)
ed = bb.graph(sw, 'UserConstructionScript')
wr = [n for n in ed.list_all_nodes() if 'SetWorldRotation' in t(n)]
need(len(wr) == 1, 'sword UCS rotation')
g = GB(ed, wr[0].get_node_pos().x + 320, wr[0].get_node_pos().y)
si = g.set('SwordVariantIdx')
link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=len(NAMES) - 1), 'ReturnValue', si, 'SwordVariantIdx')
chain(wr[0], si)
ag = g.pure(ARR + 'Array_Get')
g.getv('SwordFlight', ag, 'TargetArray')
g.getv('SwordVariantIdx', ag, 'Index')
sf = g.call('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook')
g.getv('SwordVis', sf, 'self')
link(ag, bb.output_pins(ag)[0], sf, 'NewFlipbook')
chain(si, sf)
ed, en, par = bb.override(sw, 'ApplyPhase2Art')
if not bb.pin(par, 'execute').list_connected_pins():
    chain(en, par)
g = GB(ed, par.get_node_pos().x + 320, par.get_node_pos().y)
ag = g.pure(ARR + 'Array_Get')
g.getv('SwordFlightP2', ag, 'TargetArray')
g.getv('SwordVariantIdx', ag, 'Index')
sf = g.call('/Script/Paper2D.PaperFlipbookComponent.SetFlipbook')
g.getv('SwordVis', sf, 'self')
link(ag, bb.output_pins(ag)[0], sf, 'NewFlipbook')
chain(par, sf)
bb.check_pending()
B.compile_blueprint(sw)
need(not bb.errors(sw), 'sword errors ' + str(bb.errors(sw)))
need(A.save_loaded_asset(sw, False), 'save sword')
done.append('flying sword 6 designs')
u.log_warning('[NewArt1125i] ' + ' | '.join(done) + f' backup {bk}')
