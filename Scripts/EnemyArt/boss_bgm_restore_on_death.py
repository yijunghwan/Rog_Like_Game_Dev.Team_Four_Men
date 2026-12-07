"""Unreal Editor Python (editor closed), 2026-12-04 user '원래 방 곡으로 돌아가게 해줘' (after the boss dies).
BP_BossBase only (backup):
 - variable PrevBGM (Sound Base, not editable).
 - Evt_BossBGM start: Set PrevBGM = 'OST 현재 조회' (GetRequestedMusic = the room song, or None if silent) -> original chain.
 - Event On Character Death start: IsValid(BossBGM) (this boss changed the music) -> 'OST 재생 요청'(PrevBGM)
   (None = stop, same as the team guide's example 2) -> original chain. Not valid -> original chain.
Phase-2 music does not touch PrevBGM, so the room song comes back after either phase.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BossBGMRestore]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/BossBGMRestoreBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.uasset', bk)
LIB = '/Script/Action_RogueLike.ARMusicLibrary.'


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


base = bb.load(BPS + 'Base/BP_BossBase')
need('PrevBGM' not in [str(v) for v in B.list_member_variable_names(base)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(base))
bb.add_var(base, ev, 'PrevBGM', B.get_object_reference_type(u.SoundBase.static_class()), '', 'Sound', editable=False)
B.compile_blueprint(base)
ev = G.get_graph_editor(B.find_event_graph(base))


def detach(n):
    nx = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'then', True).list_connected_pins()]
    bb.pin(n, 'then', True).break_pin_links()
    return nx


# Evt_BossBGM: remember the room song
evb = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_BossBGM']
need(len(evb) == 1, 'Evt_BossBGM')
evb = evb[0]
nx = detach(evb)
g = GB(ev, evb.get_node_pos().x + 200, evb.get_node_pos().y - 300)
sv = g.set('PrevBGM')
link(evb, 'then', sv, 'execute')
gm = g.pure(LIB + 'GetRequestedMusic')
link(gm, 'ReturnValue', sv, 'PrevBGM')
for o, op in nx:
    link(sv, 'then', o, op)

# death: give the room song back
de = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'CharacterDeath' in t(n)]
need(len(de) == 1, 'death event ' + str(len(de)))
de = de[0]
nx = detach(de)
need(nx, 'death chain empty')
g = GB(ev, de.get_node_pos().x + 200, de.get_node_pos().y - 400)
iv = g.macro('IsValid')
link(de, 'then', iv, 'exec')
g.getv('BossBGM', iv, 'InputObject')
rq = g.call(LIB + 'RequestMusic')
g.getv('PrevBGM', rq, 'Sound')
link(iv, 'Is Valid', rq, 'execute')
for o, op in nx:
    link(rq, 'then', o, op)
    link(iv, 'Is Not Valid', o, op)

bb.check_pending()
B.compile_blueprint(base)
need(not bb.errors(base), 'errors ' + str(bb.errors(base)))
need(A.save_loaded_asset(base, False), 'save')
u.log_warning(f'[BossBGMRestore] PrevBGM saved at Evt_BossBGM, restored on {t(de)} | backup {bk}')
