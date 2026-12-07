"""Unreal Editor Python (editor closed), 2026-12-03 user 'bgm 변경가능하게 노드 만들었다고 하는데 그거 확인해서 이거로 bgm 되게 해줘'
(user mp3 files: 던전코어, 늑대보스, 아서 1페, 아서 2페, 오크로드, 오크로드2).
Uses the team's OST node (UARMusicLibrary::RequestMusic = 'OST 재생 요청', Docs/Guides/맵환경/OST_PLAYBACK_GUIDE_KO.md): same rules as a room
entry, 1 s cross fade, SC_Music volume, last request wins.
 1 Import the mp3s (copied to Saved/BossBGMImport with ascii names) -> /Game/Game/Audio/Bosses/BGM_<Boss>[_P2] (Looping on,
   virtualization Play When Silent like the guide says).
 2 BP_BossBase: variables BossBGM / BossBGMPhase2 (Sound Base, editable, category Sound).
   End of BeginPlay -> timer 0.3 s (after the room entry's own request) -> Evt_BossBGM: IsValid(BossBGM) -> RequestMusic(BossBGM).
   EnterPhase2 start -> IsValid(BossBGMPhase2) -> RequestMusic(BossBGMPhase2) -> original chain.
 3 Defaults: wolf leader BGM_WolfLeader, ork lord BGM_OrkLord / BGM_OrkLord_P2, dungeon core BGM_DungeonCore,
   Arthur BGM_Arthur / BGM_Arthur_P2.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BossBGM]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
SRC = Path(os.environ.get('BGM_SRC', r'C:\Users\jpg10\Downloads'))
TMP = P / 'Saved/BossBGMImport'
TMP.mkdir(parents=True, exist_ok=True)
DST = '/Game/Game/Audio/Bosses'
FILES = {'BGM_DungeonCore': '던전코어.mp3', 'BGM_WolfLeader': '늑대보스.mp3', 'BGM_Arthur': '아서 1페.mp3', 'BGM_Arthur_P2': '아서 2페.mp3',
         'BGM_OrkLord': '오크로드.mp3', 'BGM_OrkLord_P2': '오크로드2.mp3'}
bk = P / ('Saved/BossBGMBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
REL = ['Base/BP_BossBase', 'Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur']
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


# ---------------------------------------------------------------- 1 import
SW = {}
for name, fn in FILES.items():
    src = SRC / fn
    need(src.exists(), 'missing ' + str(src))
    ext = src.suffix.lower()
    tmp = TMP / (name + ext)
    shutil.copy2(src, tmp)
    task = u.AssetImportTask()
    for k, v in (('filename', str(tmp)), ('destination_path', DST), ('destination_name', name), ('automated', True),
                 ('replace_existing', True), ('save', False)):
        task.set_editor_property(k, v)
    T.import_asset_tasks([task])
    sw = u.load_asset(f'{DST}/{name}')
    need(sw, 'import failed ' + name + ' (' + fn + ')')
    sw.set_editor_property('looping', True)
    try:
        sw.set_editor_property('virtualization_mode', u.VirtualizationMode.PLAY_WHEN_SILENT)
    except Exception as e:
        u.log_warning('[BossBGM] virtualization ' + str(e))
    need(A.save_loaded_asset(sw, False), 'save ' + name)
    SW[name] = sw
    done.append(f'{name} {sw.get_editor_property("duration"):.0f}s')

# ---------------------------------------------------------------- 2 BP_BossBase
base = bb.load(BPS + 'Base/BP_BossBase')
ev = G.get_graph_editor(B.find_event_graph(base))
names = [str(v) for v in B.list_member_variable_names(base)]
need('BossBGM' not in names, 'already built')
SB = B.get_object_reference_type(u.SoundBase.static_class())
bb.add_var(base, ev, 'BossBGM', SB, '', 'Sound', editable=True)
bb.add_var(base, ev, 'BossBGMPhase2', SB, '', 'Sound', editable=True)
ev.add_custom_event_node('Evt_BossBGM')
B.compile_blueprint(base)
ev = G.get_graph_editor(B.find_event_graph(base))
REQ = '/Script/Action_RogueLike.ARMusicLibrary.RequestMusic'


def request(g, var, prev, prev_pin):
    iv = g.macro('IsValid')
    link(prev, prev_pin, iv, 'exec')
    g.getv(var, iv, 'InputObject')
    rq = g.call(REQ)
    g.getv(var, rq, 'Sound')
    link(iv, 'Is Valid', rq, 'execute')
    return iv, rq


bpn = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'BeginPlay' in t(n)]
need(len(bpn) == 1, 'BossBase BeginPlay')
x = bpn[0]
while True:
    nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if bb.has_pin(x, 'then') else []
    if not nx:
        break
    x = nx[0]
g = GB(ev, x.get_node_pos().x + 320, x.get_node_pos().y)
tm = g.call(KSL + 'K2_SetTimerDelegate', Time=0.3, bLooping=False)
link(x, 'then', tm, 'execute')
evb = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_BossBGM'][0]
link(evb, 'OutputDelegate', tm, 'Delegate')
g = GB(ev, 0, 120000)
g._place(evb, True)
request(g, 'BossBGM', evb, 'then')
done.append(f'BeginPlay end ({t(x)}) -> 0.3 s -> BossBGM')

# EnterPhase2: function graph or custom event
ed = None
try:
    ed = bb.graph(base, 'EnterPhase2')
    en = bb.entry_of(ed)
except Exception:
    ed = ev
    en = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'EnterPhase2'][0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(en, 'then', True).list_connected_pins()]
bb.pin(en, 'then', True).break_pin_links()
g = GB(ed, en.get_node_pos().x + 100, en.get_node_pos().y + 600)
iv, rq = request(g, 'BossBGMPhase2', en, 'then')
for o, op in nxt:
    link(rq, 'then', o, op)
    link(iv, 'Is Not Valid', o, op)
done.append('EnterPhase2 -> BossBGMPhase2')
bb.check_pending()
B.compile_blueprint(base)
need(not bb.errors(base), 'BossBase errors ' + str(bb.errors(base)))
need(A.save_loaded_asset(base, False), 'save base')

# ---------------------------------------------------------------- 3 defaults
for rel, p1, p2 in (('Ch1/BP_Boss_Wolf', 'BGM_WolfLeader', None), ('Ch2/BP_Boss_OrkLord', 'BGM_OrkLord', 'BGM_OrkLord_P2'),
                    ('Ch3/BP_Boss_DungeonCore', 'BGM_DungeonCore', None), ('Final/BP_Boss_Arthur', 'BGM_Arthur', 'BGM_Arthur_P2')):
    bp = bb.load(BPS + rel)
    B.compile_blueprint(bp)
    c = u.get_default_object(B.generated_class(bp))
    c.set_editor_property('BossBGM', SW[p1])
    if p2:
        c.set_editor_property('BossBGMPhase2', SW[p2])
    need(not bb.errors(bp), rel + ' errors')
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
    done.append(f'{rel.split("/")[-1]} = {p1}' + (f' / {p2}' if p2 else ''))
u.log_warning('[BossBGM] ' + ' | '.join(done) + f' backup {bk}')
