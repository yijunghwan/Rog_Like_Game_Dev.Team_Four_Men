"""Unreal Editor Python (editor closed), 2026-11-26 user '검 소환 패턴에 한번에 소환되는검 좀 줄이고 … 소환 타이밍 발사타이밍
따로따로 … 난도질 이펙트가 안 보이고 … 검의 비가 뭉친 패턴이 너무 똑같은데 퍼짐 정도는 랜덤', '검의비 퍼짐 간격도 조금은 늘리고'.
 1 SwordVolley: Evt_VolleySpawn started the fire chain only after the LAST sword appeared (all appear, wait VolleyAim, all fire)
   -> the fire chain now starts VolleyAim after the FIRST sword, so every sword fires VolleyAim after its own appearance and
   appearing / firing overlap. VolleyCount (Excel) 15 -> 10 (phase 2 x1.5).
 2 SlashStorm active picture was on screen only for SlashActive (0.25 s) and its last frame is empty: BP_ArthurBeam gets
   LingerTime (0; SetBeamArtPx = the slash storm sets 0.6): the beam actor lives WarnTime + ActiveTime + LingerTime, damage only
   until WarnTime + ActiveTime; the active picture does not loop (holds its last drawn frame); FB_Arthur_P{1,2}_GridActiveWorldOne
   drops the empty last frame.
 3 Rain bundle spread: BeginPlay picks SpreadScale = random 0.9..1.5 per bundle; each extra sword = base offset x 1.2 (a bit wider)
   x SpreadScale + random -10..10 cm (X and picture-up).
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

bb.TAG[0] = '[Fix1126d]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Fix1126dBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_Boss_Arthur', 'Final/BP_ArthurBeam', 'Final/BP_ArthurRainSword'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
FX = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
OFFS = [(-34.0, -1.0, 16.0), (34.0, -1.0, 14.0), (-52.0, 1.0, -6.0), (52.0, 1.0, -8.0), (4.0, 2.0, -22.0)]
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


# ------------------------------------------------------------------ 1 volley
RERUN = 'LingerTime' in [str(v) for v in B.list_member_variable_names(bb.load(BPS + 'Final/BP_ArthurBeam'))]
if not RERUN:
    ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
    ev = G.get_graph_editor(B.find_event_graph(ar))
    fire_t = [n for n in ev.list_all_nodes() if 'SetTimerbyEvent' in t(n)
              and any(bb.title(q.get_owning_node()).splitlines()[0].strip() == 'Evt_VolleyFire' for q in bb.pin(n, 'Delegate').list_connected_pins())
              and any(bb.title(q.get_owning_node()).replace(' ', '').startswith('Branch') for q in bb.pin(n, 'execute').list_connected_pins())]
    cands = []
    for n in fire_t:
        for q in bb.pin(n, 'execute').list_connected_pins():
            br = q.get_owning_node()
            cond = bb.pin(br, 'Condition').list_connected_pins()
            if cond and 'Equal' in t(cond[0].get_owning_node()) and 'Integer' in bb.title(cond[0].get_owning_node()) or (cond and t(cond[0].get_owning_node()).startswith('Equal')):
                cands.append(cond[0].get_owning_node())
    need(len(cands) == 1, f'volley spawn==count compare {len(cands)}')
    eq = cands[0]
    info = {pn: [bb.title(q.get_owning_node()).splitlines()[0] for q in bb.pin(eq, pn).list_connected_pins()] for pn in bb.input_pins(eq)}
    need(info.get('A') == ['Get VolleySpawned'] and not info.get('B'), 'compare inputs ' + str(info))
    old_b = str(bb.pin(eq, 'B').get_pin_value())
    done.append('volley compare B literal ' + old_b + ' -> 1')
    lit(eq, 'B', 1)
    save(ar)
    done.append('volley fire chain starts after the first sword')

    # ------------------------------------------------------------------ 2 slash linger
    for ph in ('P1', 'P2'):
        fb = u.load_asset(f'{FX}{ph}/FB_Arthur_{ph}_GridActiveWorldOne')
        keys = list(fb.get_editor_property('key_frames'))
        if len(keys) == 12:
            fb.set_editor_property('key_frames', keys[:11])
            need(A.save_loaded_asset(fb, False), 'save ' + fb.get_name())
    bm = bb.load(BPS + 'Final/BP_ArthurBeam')
    ev = G.get_graph_editor(B.find_event_graph(bm))
    need('LingerTime' not in [str(v) for v in B.list_member_variable_names(bm)], 'already built')
    bb.add_var(bm, ev, 'LingerTime', bb.T('real'), 0.0, 'Beam', editable=True)
    B.compile_blueprint(bm)
    ev = G.get_graph_editor(B.find_event_graph(bm))
    # the branch that leads (via IsValid Line) to the destroys
    end_br = None
    for n in ev.list_all_nodes():
        if t(n) == 'Branch':
            for q in bb.pin(n, 'then', True).list_connected_pins():
                o = q.get_owning_node()
                if t(o) == 'IsValid' and any('Line' in bb.title(x.get_owning_node()) for x in bb.pin(o, 'InputObject').list_connected_pins()):
                    if any(t(z.get_owning_node()) == 'DestroyActor' for z in bb.pin(o, 'Is Valid', True).list_connected_pins()):
                        end_br = n
    need(end_br, 'end branch')
    cmp_ = bb.pin(end_br, 'Condition').list_connected_pins()[0].get_owning_node()
    limB = bb.pin(cmp_, 'B').list_connected_pins()
    need(limB, 'end limit source')
    lim_node, lim_pin = limB[0].get_owning_node(), str(limB[0].get_pin_name())
    bb.pin(cmp_, 'B').break_pin_links()
    g = GB(ev, cmp_.get_node_pos().x - 300, cmp_.get_node_pos().y + 200)
    addl = g.pure(KML + 'Add_DoubleDouble')
    link(lim_node, lim_pin, addl, 'A')
    g.getv('LingerTime', addl, 'B')
    link(addl, 'ReturnValue', cmp_, 'B')
    # damage only until WarnTime + ActiveTime: gate the else path
    els = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(end_br, 'else', True).list_connected_pins()]
    need(els, 'else path')
    bb.pin(end_br, 'else', True).break_pin_links()
    el = g.pure(KML + 'GetElapsed' if False else '/Script/Engine.KismetMathLibrary.Less_DoubleDouble')
    g.getv('Elapsed', el, 'A')
    link(lim_node, lim_pin, el, 'B')
    gate = g.branch()
    link(el, 'ReturnValue', gate, 'Condition')
    link(end_br, 'else', gate, 'execute')
    for o, op in els:
        link(gate, 'then', o, op)
    bb.check_pending()
    B.compile_blueprint(bm)
    # SetBeamArtPx (slash storm only): LingerTime 0.6 + BeamVis no loop
    ed = bb.graph(bm, 'SetBeamArtPx')
    res = bb.result_of(ed)
    src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(res, 'execute').list_connected_pins()]
    bb.pin(res, 'execute').break_pin_links()
    g = GB(ed, res.get_node_pos().x, res.get_node_pos().y + 300)
    sl = g.set('LingerTime')
    lit(sl, 'LingerTime', 0.6)
    for o, op in src:
        link(o, op, sl, 'execute')
    lp = g.call('/Script/Paper2D.PaperFlipbookComponent.SetLooping', bNewLooping=False)
    g.getv('BeamVis', lp, 'self')
    chain(sl, lp)
    chain(lp, res)
    bb.check_pending()
    save(bm)
    done.append('slash active picture lingers 0.6 s, damage window unchanged')


# ------------------------------------------------------------------ 3 rain spread
rs = bb.load(BPS + 'Final/BP_ArthurRainSword')
ev = G.get_graph_editor(B.find_event_graph(rs))
bb.add_var(rs, ev, 'SpreadScale', bb.T('real'), 1.0, 'RainSword', editable=False)
B.compile_blueprint(rs)
ev = G.get_graph_editor(B.find_event_graph(rs))
s5 = [n for n in ev.list_all_nodes() if t(n) == 'SetExtraV5']
need(len(s5) == 1, 'SetExtraV5')
s5 = s5[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(s5, 'then', True).list_connected_pins()]
bb.pin(s5, 'then', True).break_pin_links()
g = GB(ev, s5.get_node_pos().x + 300, s5.get_node_pos().y - 600)
rf = g.pure(KML + 'RandomFloatInRange', Min=0.9, Max=1.5)
ss = g.set('SpreadScale')
link(rf, 'ReturnValue', ss, 'SpreadScale')
chain(s5, ss)
prev = ss
for i, (x, y, z) in enumerate(OFFS, 1):
    def comp(base):
        m1 = g.pure(KML + 'Multiply_DoubleDouble', B=round(base * 1.2, 2))
        g.getv('SpreadScale', m1, 'A')
        ad = g.pure(KML + 'Add_DoubleDouble')
        link(m1, 'ReturnValue', ad, 'A')
        link(g.pure(KML + 'RandomFloatInRange', Min=-10.0, Max=10.0), 'ReturnValue', ad, 'B')
        return ad
    mv = g.pure(KML + 'MakeVector', Y=y)
    link(comp(x), 'ReturnValue', mv, 'X')
    link(comp(z), 'ReturnValue', mv, 'Z')
    sr = g.call('/Script/Engine.SceneComponent.K2_SetRelativeLocation', bSweep=False, bTeleport=True)
    g.getv(f'Extra{i}', sr, 'self')
    link(mv, 'ReturnValue', sr, 'NewLocation')
    chain(prev, sr)
    prev = sr
for o, op in nxt:
    link(prev, 'then', o, op)
bb.check_pending()
save(rs)
done.append('rain bundle spread random 0.9..1.5 x 1.2 + jitter 10 cm')
u.log_warning('[Fix1126d] ' + ' | '.join(done) + f' backup {bk}')
