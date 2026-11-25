"""Unreal Editor Python (editor closed): 2026-11-25 user requests.
 1 '아서 기본 공격 전조도 이런거 있는데 ... html에 다 있다니까': the basic slash warning art (BasicSlash/Warning, review composite
   frame 1 after the arrival) is the one shown; fixes: scale = reach / 300 cm (the art's radius_cm 300, was / 350), shown at least
   0.3 s (ArthurSlashTele became 0.17 s after the speed-ups); every Arthur attack bShowTelegraph = false so no generic shape
   telegraph can appear (the skills draw their own warning art).
 2 '아서 안전지대도 너무 겹쳐지게 생기는거 같은데 최소 거리를 보장': Evt_SafeRound picks zone i (1..SafeZoneCount) in its own
   band along the long room axis Y: the band is 2*(RoomHalfY - SafeEdgeMargin) / count wide and the point lies in its middle
   half -> neighbouring centres are at least half a band apart (3 zones: about 5.8 m, safe radius 2.5 m).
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

bb.TAG[0] = '[Fix1125f]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Fix1125fBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def src(n, pn):
    c = bb.pin(n, pn).list_connected_pins()
    return c[0] if c else None


# 1a warning scale / life
for n in ev.list_all_nodes():
    if 'SpawnGroundFX' not in t(n):
        continue
    s = src(n, 'LoopFB')
    if not s or 'PhaseFB' not in t(s.get_owning_node()) or 'BasicWarningWorld' not in str(bb.pin(s.get_owning_node(), 'P1').get_pin_value()):
        continue
    sc = src(n, 'Scale')
    if sc and 'Multiply' in t(sc.get_owning_node()) or (sc and '*' in bb.title(sc.get_owning_node())):
        lit(sc.get_owning_node(), 'B', 1.0 / 300.0)
    lf = src(n, 'Life')
    bb.pin(n, 'Life').break_pin_links()
    g = GB(ev, n.get_node_pos().x, n.get_node_pos().y + 300)
    mx = g.pure(KML + 'FMax', B=0.3)
    g.getv('ArthurSlashTele', mx, 'A')
    link(mx, 'ReturnValue', n, 'Life')
    done.append('slash warning scale /300, life >= 0.3 s')
# 1b attack flags
cdo = u.get_default_object(B.generated_class(art))
rows = list(cdo.get_editor_property('Attacks'))
for r in rows:
    txt = r.export_text()
    new = txt.replace('bShowTelegraph_35_110DEBA048912125AF7433ADEECFEE25=True', 'bShowTelegraph_35_110DEBA048912125AF7433ADEECFEE25=False')
    if new != txt:
        need(r.import_text(new), 'import attack')
cdo.set_editor_property('Attacks', rows)
done.append('attack telegraph flags off')

# 2 safe zones in bands
sr = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == 'Evt_SafeRound']
need(len(sr) == 1, 'Evt_SafeRound')
ry = None
for n in ev.list_all_nodes():
    if 'RandomFloatinRange' not in t(n) and 'RandomFloatInRange' not in t(n):
        continue
    mxs = src(n, 'Max')
    if not mxs:
        continue
    sub = mxs.get_owning_node()
    a = src(sub, 'A') if bb.has_pin(sub, 'A') else None
    if a and 'RoomHalfY' in t(a.get_owning_node()):
        b = src(sub, 'B')
        if b and 'SafeEdgeMargin' in t(b.get_owning_node()):
            ry = (n, sub)
need(ry is not None, 'safe Y random')
rnd, half = ry
# the loop index: ForLoop whose body adds to SafePoints
lps = [n for n in ev.list_all_nodes() if 'ForLoop' in t(n) and any(
    'Add' in t(q.get_owning_node()) and src(q.get_owning_node(), 'TargetArray') and 'SafePoints' in t(src(q.get_owning_node(), 'TargetArray').get_owning_node())
    for q in bb.pin(n, 'LoopBody', True).list_connected_pins())]
need(len(lps) == 1, 'safe loop ' + str(len(lps)))
lp = lps[0]
g = GB(ev, rnd.get_node_pos().x - 600, rnd.get_node_pos().y + 300)
cnt = g.pure(KML + 'Conv_IntToDouble')
g.getv('SafeZoneCount', cnt, 'InInt')
full = g.pure(KML + 'Multiply_DoubleDouble', B=2.0)
link(half, 'ReturnValue', full, 'A')
cell = g.pure(KML + 'SafeDivide')
link(full, 'ReturnValue', cell, 'A')
link(cnt, 'ReturnValue', cell, 'B')
im1 = g.pure(KML + 'Subtract_IntInt', B=1)
link(lp, 'Index', im1, 'A')
imd = g.pure(KML + 'Conv_IntToDouble')
link(im1, 'ReturnValue', imd, 'InInt')
q = g.pure(KML + 'Add_DoubleDouble', B=0.25)
link(imd, 'ReturnValue', q, 'A')
off = g.pure(KML + 'Multiply_DoubleDouble')
link(q, 'ReturnValue', off, 'A')
link(cell, 'ReturnValue', off, 'B')
neg = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
link(half, 'ReturnValue', neg, 'A')
lo = g.pure(KML + 'Add_DoubleDouble')
link(neg, 'ReturnValue', lo, 'A')
link(off, 'ReturnValue', lo, 'B')
hw = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
link(cell, 'ReturnValue', hw, 'A')
hi = g.pure(KML + 'Add_DoubleDouble')
link(lo, 'ReturnValue', hi, 'A')
link(hw, 'ReturnValue', hi, 'B')
bb.pin(rnd, 'Min').break_pin_links()
bb.pin(rnd, 'Max').break_pin_links()
link(lo, 'ReturnValue', rnd, 'Min')
link(hi, 'ReturnValue', rnd, 'Max')
done.append('safe zones in separate bands')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save')
u.log_warning('[Fix1125f] ' + ' | '.join(done) + f' backup {bk}')
