"""Unreal Editor Python (editor closed): Arthur melee hit size separate from the attack range (2026-11-16, found while fitting hit
areas to body size: SpawnMeleeHitbox sphere radius = Attack.MaxRange, and Arthur's Slash (1000, blink) / Backstab (1500) ranges are
the 'when to use' distance, so the slash hit a 10-15 m sphere).

BP_Boss_Arthur only, in place (backup). New var ArthurMeleeReach (300 = old slash 250 + body radius 88 - 34).
New function MeleeReachAttack(Attack) -> Out: Break S_EnemyAttack -> Make S_EnemyAttack with every field copied, MaxRange <-
ArthurMeleeReach. Inserted on the exec line before every SpawnMeleeHitbox (CastSlash, Evt_AfterImage, Evt_Backstab).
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

bb.TAG[0] = '[ArthurReach]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurReachBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
ATTACK_T = bb.pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
need(not G.get_graph_editor_by_name(art, 'MeleeReachAttack'), 'already built')
ev = G.get_graph_editor(B.find_event_graph(art))
bb.add_var(art, ev, 'ArthurMeleeReach', bb.T('real'), 300, 'Arthur', editable=True)
bb.new_function(art, 'MeleeReachAttack', (('Attack', ATTACK_T),), (('Out', ATTACK_T),))
B.compile_blueprint(art)
ed = bb.graph(art, 'MeleeReachAttack')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(e, 'Attack', brk, bb.input_pins(brk)[0])
mk = g.node(g.find_action('make', 'enemyattack'), False)
copied = 0
for pn in bb.output_pins(brk):
    if pn in bb.input_pins(mk):
        if pn.startswith('MaxRange'):
            g.getv('ArthurMeleeReach', mk, pn)
        else:
            link(brk, pn, mk, pn)
            copied += 1
need(copied >= 6, f'copied only {copied} fields')
ret = g._place(bb.result_of(ed), True)
link(e, 'then', ret, 'execute')
link(mk, bb.output_pins(mk)[0], ret, 'Out')
B.compile_blueprint(art)
done = []
for gr in B.list_graphs(art):
    ged = G.get_graph_editor(gr)
    for h in [n for n in ged.list_all_nodes() if 'SpawnMeleeHitbox' in bb.title(n).replace(' ', '')]:
        ins = list(bb.pin(h, 'execute').list_connected_pins())
        src = list(bb.pin(h, 'Attack').list_connected_pins())
        need(ins and src, f'{gr.get_name()} hitbox links')
        p = h.get_node_pos()
        gg = GB(ged, p.x - 40, p.y + 260)
        c = gg.call(ART + '.MeleeReachAttack')
        for q in ins:
            link(q.get_owning_node(), str(q.get_pin_name()), c, 'execute')
        bb.pin(h, 'execute').break_pin_links()
        link(c, 'then', h, 'execute')
        link(src[0].get_owning_node(), str(src[0].get_pin_name()), c, 'Attack')
        bb.pin(h, 'Attack').break_pin_links()
        link(c, 'Out', h, 'Attack')
        done.append(gr.get_name())
need(len(done) >= 3, 'hitboxes found: ' + str(done))
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors: ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[ArthurReach] done {done} fields {copied}, backup {bk}')
