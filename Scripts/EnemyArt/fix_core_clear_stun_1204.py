"""Unreal Editor Python (editor closed), 2026-12-04 follow-up of fix_batch_1204b.py: PIE showed the core has no groggy gauge
(ForceGroggyDeplete did nothing, the attack in progress went on). After ForceGroggyDeplete (GroggyStunTime = WaveInterval +
WavePrePause at that moment): ApplyCrowdControl(Self, Stun, GroggyStunTime, no tenacity) (stun cancels the current action) ->
CancelBossEffects (skill timers) -> ClearWindupTelegraph -> destroy every BP_BossTelegraph -> restore GroggyStunTime (old chain)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, GPS, COMBAT, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreClearStun]'
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '')
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
BOSSP = bb.cls_path(bb.load(BPS + 'Base/BP_BossBase'))
ev = G.get_graph_editor(B.find_event_graph(core))
fg = [n for n in ev.list_all_nodes() if t(n) == 'ForceGroggyDeplete']
need(len(fg) == 1, 'ForceGroggyDeplete')
fg = fg[0]
nx = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(fg, 'then', True).list_connected_pins()]
need(len(nx) == 1 and t(nx[0][0]) == 'SetGroggyStunTime', 'next ' + str([t(o) for o, _ in nx]))
need(not any(t(o) == 'ApplyCrowdControl' for o, _ in nx), 'done already')
bb.pin(fg, 'then', True).break_pin_links()
p = fg.get_node_pos()
g = GB(ev, p.x, p.y - 600)
cc = g.call(COMBAT + 'ApplyCrowdControl', CCType='Stun', bAffectedByTenacity=False)
link(g.self_(), 'self', cc, 'Target')
g.getv('GroggyStunTime', cc, 'Duration')
chain(fg, cc)
cb = g.call(BOSSP + '.CancelBossEffects')
chain(cc, cb)
cw = g.call(BOSSP + '.ClearWindupTelegraph')
chain(cb, cw)
ga = g.call(GPS + 'GetAllActorsOfClass', ActorClass=B.generated_class(bb.load(BPS + 'Base/BP_BossTelegraph')))
chain(cw, ga)
fe = g.macro('ForEachLoop')
link(ga, 'OutActors', fe, 'Array')
chain(ga, fe, 'then', 'Exec')
da = g.call('/Script/Engine.Actor.K2_DestroyActor')
link(fe, 'LoopBody', da, 'execute')
link(fe, 'Array Element', da, 'self')
link(fe, 'Completed', nx[0][0], nx[0][1])
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'errors ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
c = u.get_default_object(B.generated_class(core))
u.log_warning('[CoreClearStun] ok; groggy vars ' + str([str(c.get_editor_property(k)) for k in ('GroggyEnterR', 'GroggyLoopR', 'GroggyFlipbook')]))
