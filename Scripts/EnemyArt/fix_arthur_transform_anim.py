"""Unreal Editor Python (editor closed): Arthur phase-2 transformation actually shows (2026-11-21, user '2페 돌입시 하던일 다 멈추고
2페 연출 넣고 2페 케릭터로 바꿔야지').

Cause: the transform start (Arthur On Damage Applied, right after EnterPhase2 = cancel skills + self stun) called
SetAttackAnim(TransformFlipbook), but BP_EnemyBase.UpdateAnim (every 0.05 s) replaced it with idle at once (not attacking, no
AnimLockUntil). Fix: after that SetAttackAnim -> AnimLockUntil = now + Phase2GroggyTime (UpdateAnim waits for the whole drawing),
then OnPhase2Start swaps to the phase-2 body (setup_arthur_art.py) and the lock has ended.
Also any Arthur skill timers still running are cleared by name at the transform start (CancelBossEffects + GroggyCancelEvents
already run in EnterPhase2; this repeats it for the 11-21 skills' timers in case they were armed in the same frame).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[TransformAnim]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/TransformAnimBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
sas = [n for n in ev.list_all_nodes() if bb.title(n).splitlines()[0].replace(' ', '') == 'SetAttackAnim'
       and any('TransformFlipbook' in bb.title(q.get_owning_node()).replace(' ', '')
               for p in n.list_all_pins() for q in p.list_connected_pins())]
need(len(sas) == 1, 'transform SetAttackAnim: ' + str(len(sas)))
sa = sas[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sa, 'then', True).list_connected_pins()]
need(not any('AnimLockUntil' in bb.title(n).replace(' ', '') for n, _ in nxt), 'already locked')
bb.pin(sa, 'then', True).break_pin_links()
p = sa.get_node_pos()
g = GB(ev, p.x + 300, p.y + 250)
now = g.pure(KSL + 'GetGameTimeInSeconds')
add = g.pure(KML + 'Add_DoubleDouble')
link(now, 'ReturnValue', add, 'A')
g.getv('Phase2GroggyTime', add, 'B')
s = g.set('AnimLockUntil')
chain(sa, s)
link(add, 'ReturnValue', s, 'AnimLockUntil')
prev = s
for evn in ('Evt_VolleySpawn', 'Evt_VolleyFire', 'Evt_SafeRound', 'Evt_SafeBlast', 'Evt_SafeTick', 'Evt_WhirlHit', 'Evt_WhirlMove',
            'Evt_PullDo', 'Evt_PullStun'):
    c = g.call(KSL + 'K2_ClearTimer', FunctionName=evn)
    link(g.self_(), 'self', c, 'Object')
    chain(prev, c)
    prev = c
for n, pn in nxt:
    link(prev, 'then', n, pn)

# user '2페 변신 중에 스킬도 쓰는거 같던데': while bTransforming, windup start and release do nothing
for fn in ('OnAttackWindupStart', 'OnAttackRelease'):
    ed = bb.graph(art, fn)
    e = bb.entry_of(ed)
    old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(e, 'then', True).list_connected_pins()]
    bb.pin(e, 'then', True).break_pin_links()
    ep = e.get_node_pos()
    g = GB(ed, ep.x + 150, ep.y - 400)
    br = g.branch()
    chain(e, br)
    g.getv('bTransforming', br, 'Condition')
    for n, pn in old:
        link(br, 'else', n, pn)
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f'[TransformAnim] done backup {bk}')
