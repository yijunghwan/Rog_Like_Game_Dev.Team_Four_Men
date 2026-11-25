"""Unreal Editor Python (editor closed): Arthur basic blink slash x3 (2026-11-17, user '아서 기본 공격이 순간이동해서 공격인데
이거 3번으로'). BP_Boss_Arthur only, in place (backup). Re-run after fix_arthur_blink_slash_tele.py.
  CastSlash blink path start: Branch(bBlinkRepeat) false (= from the attack) -> BlinkIndex 0; bBlinkRepeat = false.
  Strike path end (after the after-image timer): BlinkIndex + 1 < BlinkSlashCount (3) -> BlinkIndex + 1 -> timer BlinkSlashGap (1.1)
     -> Evt_BlinkSlashAgain: bBlinkRepeat = true -> CastSlash(PendingSlashAttack) (blink + fan warning + strike again).
  Groggy cancel list += Evt_BlinkSlashAgain. Slash recovery is raised in the balance sheet.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BlinkSlashX3]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/BlinkSlashX3Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
need('BlinkSlashCount' not in [str(v) for v in B.list_member_variable_names(art)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(art))
for n, t, d, e_ in (('BlinkSlashCount', bb.T('int'), 3, True), ('BlinkSlashGap', bb.T('real'), 1.1, True),
                    ('BlinkIndex', bb.T('int'), 0, False), ('bBlinkRepeat', bb.T('bool'), 'false', False)):
    bb.add_var(art, ev, n, t, d, 'Arthur', editable=e_)
ev.add_custom_event_node('Evt_BlinkSlashAgain')
B.compile_blueprint(art)

ed = bb.graph(art, 'CastSlash')
# blink path start = Branch(bSlashStrikeNow).else target
br = [n for n in ed.list_all_nodes() if 'Branch' in bb.title(n)
      and any('bSlashStrikeNow' in bb.title(q.get_owning_node()).replace(' ', '') for q in bb.pin(n, 'Condition').list_connected_pins())]
need(len(br) == 1, 'strike branch')
br = br[0]
blink_start = list(bb.pin(br, 'else', True).list_connected_pins())
need(len(blink_start) == 1, 'blink path')
p = br.get_node_pos()
g = GB(ed, p.x + 60, p.y + 700)
b2 = g.branch()
bb.pin(br, 'else', True).break_pin_links()
link(br, 'else', b2, 'execute')
g.getv('bBlinkRepeat', b2, 'Condition')
z = g.set('BlinkIndex')
lit(z, 'BlinkIndex', 0)
link(b2, 'else', z, 'execute')
cl = g.set('bBlinkRepeat')
lit(cl, 'bBlinkRepeat', False)
link(b2, 'then', cl, 'execute')
link(z, 'then', cl, 'execute')
link(cl, 'then', blink_start[0].get_owning_node(), str(blink_start[0].get_pin_name()))
# strike path end = the timer after Set AfterImageIndex
sai = [n for n in ed.list_all_nodes() if bb.title(n).replace(' ', '').startswith('SetAfterImageIndex')]
need(len(sai) == 1, 'Set AfterImageIndex')
tail = [q.get_owning_node() for q in bb.pin(sai[0], 'then', True).list_connected_pins()]
need(len(tail) == 1 and 'Timer' in bb.title(tail[0]), 'after-image timer')
tail = tail[0]
need(not bb.pin(tail, 'then', True).list_connected_pins(), 'timer tail free')
p = tail.get_node_pos()
g = GB(ed, p.x + 360, p.y)
nx = g.pure(KML + 'Add_IntInt', B=1)
g.getv('BlinkIndex', nx, 'A')
lt = g.pure(KML + 'Less_IntInt')
link(nx, 'ReturnValue', lt, 'A')
g.getv('BlinkSlashCount', lt, 'B')
b3 = g.branch()
link(tail, 'then', b3, 'execute')
link(lt, 'ReturnValue', b3, 'Condition')
si = g.set('BlinkIndex')
link(b3, 'then', si, 'execute')
link(nx, 'ReturnValue', si, 'BlinkIndex')
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(si, tm)
cd = g.node(g.find_action('createevent'), False)
B.set_create_delegate_function(cd, 'Evt_BlinkSlashAgain')
link(cd, 'OutputDelegate', tm, 'Delegate')
g.getv('BlinkSlashGap', tm, 'Time')
# Evt_BlinkSlashAgain
ev = G.get_graph_editor(B.find_event_graph(art))
ea = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_BlinkSlashAgain'][0]
g = GB(ev, 0, -3600)
ea.set_node_pos(u.IntPoint(g.x, g.y))
on = g.set('bBlinkRepeat')
lit(on, 'bBlinkRepeat', True)
chain(ea, on)
cs = g.call(ART + '.CastSlash')
chain(on, cs)
g.getv('PendingSlashAttack', cs, 'Attack')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
cdo = u.get_default_object(B.generated_class(art))
names = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
if 'Evt_BlinkSlashAgain' not in names:
    cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in names + ['Evt_BlinkSlashAgain']])
B.compile_blueprint(art)
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[BlinkSlashX3] done, backup {bk}')
