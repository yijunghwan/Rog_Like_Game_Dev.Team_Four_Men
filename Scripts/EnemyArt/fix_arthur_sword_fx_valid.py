"""Unreal Editor Python (editor closed): Arthur flying sword FX guarded by IsValid (2026-11-25, user PIE log 'Attempted to access
BP_ArthurSword_C_6 via property CallFunc_FinishSpawningActor_ReturnValue ... not valid' at SpawnActor BP Enemy Loop FX).
A sword can be gone right after its spawn; the Materialize / Launch FX read its location / velocity. For every BP_ArthurSword
spawn in the event graph: spawn -> IsValid(sword) -> Is Valid: PhaseFB -> FX -> ApplyPhase2Art part (as before);
Is Not Valid: straight to what came after that part.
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

bb.TAG[0] = '[SwordFXValid]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SwordFXValidBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def outs(n, pin='then'):
    p = n.find_output_pin(pin)
    return [(q.get_owning_node(), str(q.get_pin_name())) for q in p.list_connected_pins()] if p.is_valid() else []


fixed = 0
for s in list(ev.list_all_nodes()):
    if 'SpawnActor' not in t(s) or 'ArthurSword' not in t(s):
        continue
    nx = outs(s)
    if len(nx) != 1 or 'PhaseFB' not in t(nx[0][0]):
        continue   # not one of the FX hooks, or already guarded
    pc = nx[0][0]
    # walk to the closing join (Branch with literal Condition true) of the hook
    x, join = pc, None
    for _ in range(12):
        nn = outs(x) or outs(x, 'Is Valid')
        if not nn:
            break
        x = nn[0][0]
        if x.get_class().get_name() == 'K2Node_IfThenElse' and not bb.pin(x, 'Condition').list_connected_pins() \
                and str(bb.pin(x, 'Condition').get_pin_value()).lower() == 'true':
            join = x
            break
    need(join is not None, 'hook join not found after ' + bb.title(s))
    cont = outs(join)
    bb.pin(s, 'then', True).break_pin_links()
    p = s.get_node_pos()
    g = GB(ev, p.x + 200, p.y + 300)
    iv = g.macro('IsValid')
    link(s, 'then', iv, 'exec')
    link(s, 'ReturnValue', iv, 'InputObject')
    link(iv, 'Is Valid', pc, 'execute')
    for n, pn in cont:
        link(iv, 'Is Not Valid', n, pn)
    fixed += 1
need(fixed, 'no sword hooks found')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[SwordFXValid] guarded {fixed} sword spawns, backup {bk}')
