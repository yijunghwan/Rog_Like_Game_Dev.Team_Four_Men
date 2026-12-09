"""2026-12-08 user runtime error: 'Attempted to access BP_GroundZone_C_8 via property CallFunc_SpawnGroundZone_Zone,
but BP_GroundZone_C_8 is not valid (pending kill or garbage)'. Node HideDecal, Graph CastCurse, BP_Boss_OrkLord.
CastCurse loop body: SpawnGroundZone -> HideDecal(Zone) -> curse floor art. The zone can already be destroyed in the
same frame, so HideDecal read a dead actor. Same pattern as the 12-06 water orb fix:
SpawnGroundZone -> Branch(IsValid(Zone)): true -> HideDecal (unchanged chain), false -> skip (no zone = no art).
Damage, timing and Evt_CurseTick are unchanged."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import KSL, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CurseZoneValid]'
P = Path(u.Paths.project_dir()).resolve()
REL = 'Ch2/BP_Boss_OrkLord'
bk = P / ('Saved/CurseZoneValidBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{REL}.uasset', bk)
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''

bp = bb.load(BPS + REL)
ed = bb.graph(bp, 'CastCurse')
sz = [n for n in ed.list_all_nodes() if t(n) == 'SpawnGroundZone']
need(len(sz) == 1, 'SpawnGroundZone ' + str(len(sz)))
sz = sz[0]
zo = [p for p in bb.output_pins(sz) if p != 'then']
need(len(zo) == 1, 'zone out ' + str(zo))
nxt = [q.get_owning_node() for q in bb.pin(sz, 'then', True).list_connected_pins()]
need(len(nxt) == 1 and t(nxt[0]) == 'HideDecal', 'then -> ' + str([t(x) for x in nxt]))
hd = nxt[0]
bb.pin(sz, 'then', True).break_pin_links()
p = sz.get_node_pos()
g = GB(ed, p.x + 260, p.y + 260)
br = g.branch()
link(sz, 'then', br, 'execute')
iv = g.pure(KSL + 'IsValid')
link(sz, zo[0], iv, 'Object')
link(iv, 'ReturnValue', br, 'Condition')
link(br, 'then', hd, 'execute')
bb.check_pending()
bb.B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors ' + str(bb.errors(bp)))
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
u.log_warning(f'[CurseZoneValid] DONE CastCurse: SpawnGroundZone -> IsValid Branch -> HideDecal (invalid -> skip) backup {bk}')
