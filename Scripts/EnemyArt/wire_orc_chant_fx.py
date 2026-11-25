"""Unreal Editor Python (editor closed): orc shaman / orc lord chant FX (2026-11-21, user '오크쪽에 마법진같은거도 다 넣었나?';
art Production/ChantSigils_20261121: body and FX separate, floor sigil / hand sigil / staff charge / aura per element, all 36
frames on the cast timing). Run after run_chant_import (FX in Ch2/<Owner>/FX/Chant) and sync_enemy_attack_anims (cast bodies).

New function ChantFXByAttack(Attack) on each, called right after the OnAttackWindupStart entry:
  Branch(AttackId == id) per element -> SpawnGroundFX(<Owner>_Chant<El>FloorWorld) under the feet,
  SpawnBodyFX(Chant<El>Hand) at the fixed hand anchor, SpawnBodyFX(Chant<El>Staff) at the staff-head anchor of the release frame,
  SpawnBodyFX(<El> aura) at the feet pivot behind the body. All one-shot clips (they end with the 36-frame cast).
  Anchors: Effects/Chant/<El>/Attachments.json R_local_pixels (offset = (anchor - body pivot) * 3.125 cm, Y up; L mirrors).
Replaced (bypassed + removed): the old element Charge / Aura body FX at windup (lord Prep* functions; shaman ShamanChargeFX call)
and the lord windup curse rune (the new floor sigil is the chant floor). Lord cast-time effects (summon rune, strikes) stay.
Shaman timing: the art reaches release at 0.86 s; shaman windups are 0.70 - 0.95 s, so its FX can be up to ~0.16 s off (lord exact).
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ChantFX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
ARTS = P / 'ArtSource/Characters/Enemies/Ch2'
bk = P / ('Saved/ChantFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Ch2/BP_Ork_Shaman', 'Ch2/BP_Boss_OrkLord'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
PX = 3.125
OWNERS = {
    'Ch2/BP_Boss_OrkLord': ('OrcLord', {'Fire': 'Fire', 'Water': 'Water', 'Wind': 'Wind', 'Lightning': 'Lightning', 'Earth': 'Earth',
                                        'Curse': 'Curse', 'Totem': 'Summon'}, 19,
                            lambda el: f'FB_OrcLord_ChantSummonAura' if el == 'Summon' else f'FB_OrcLord_Lord{el}Aura'),
    'Ch2/BP_Ork_Shaman': ('OrcShaman', {'Fire': 'Fire', 'Water': 'Water', 'Wind': 'Wind', 'Lightning': 'Lightning'}, 16,
                          lambda el: f'FB_OrcShaman_Chant{el}Aura'),
}
out = []


def fbp(owner, name):
    path = f'/Game/Game/Art/Characters/Enemies/Ch2/{owner}/FX/Chant/{name}'
    a = u.load_asset(path)
    need(a, 'missing ' + path)
    return a


def anchors(owner, el, key):
    j = json.loads((ARTS / owner / 'Effects/Chant' / el / 'Attachments.json').read_text(encoding='utf-8'))
    px, py = j['body_pivot']
    fr = j['R_local_pixels']
    hand = fr[0]['hand']
    staff = fr[min(key, len(fr) - 1)]['staff']
    return ((hand[0] - px) * PX, (py - hand[1]) * PX), ((staff[0] - px) * PX, (py - staff[1]) * PX)


def body(g, fbook, ox, oy, depth):
    n = g.call(BASE + '.SpawnBodyFX', StartFB=fbook, Life=0.0, Scale=1.0, OffsetX=ox, OffsetY=oy, Depth=depth)
    return n


def bypass(ed, n):
    ins = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'execute').list_connected_pins()]
    outs = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(n, 'then', True).list_connected_pins()]
    for a, ap in ins:
        for b, bp_ in outs:
            link(a, ap, b, bp_)
    ed.remove_nodes([n])


def fx_lit(n):
    vals = []
    for pn in ('StartFB', 'LoopFB', 'EndFB'):
        p = n.find_input_pin(pn)
        if p.is_valid():
            vals.append(str(p.get_pin_value()))
    return ' '.join(vals)


for rel, (owner, ids, key, aura_name) in OWNERS.items():
    bp = bb.load(BPS + rel)
    need(not G.get_graph_editor_by_name(bp, 'ChantFXByAttack'), rel + ' already built')
    removed = 0
    # ---- old windup charge / aura (and lord windup curse rune)
    for gr in B.list_graphs(bp):
        ed = G.get_graph_editor(gr)
        gname = str(gr.get_name())
        if not ed or not (gname.startswith('Prep') or gname == 'ShamanChargeFX'):
            continue
        for n in [x for x in ed.list_all_nodes() if 'SpawnBodyFX' in bb.title(x).replace(' ', '') or 'SpawnGroundFX' in bb.title(x).replace(' ', '')]:
            v = fx_lit(n)
            if 'Charge' in v or 'Aura' in v or ('CastRune' in v and 'Curse' in v):
                bypass(ed, n)
                removed += 1
    # ---- ChantFXByAttack
    wd = bb.graph(bp, 'OnAttackWindupStart')
    attack_t = bb.pin(bb.entry_of(wd), 'Attack', True).get_pin_type()
    bb.new_function(bp, 'ChantFXByAttack', (('Attack', attack_t),), ())
    B.compile_blueprint(bp)
    ed = bb.graph(bp, 'ChantFXByAttack')
    g = GB(ed, 0, 0)
    e = g._place(bb.entry_of(ed), True)
    brk = g.node(g.find_action('break', 'enemyattack'), False)
    link(e, 'Attack', brk, bb.input_pins(brk)[0])
    aid = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
    prev = (e, 'then')
    for atk, el in ids.items():
        eq = g.pure(KML + 'EqualEqual_NameName', B=atk)
        link(brk, aid, eq, 'A')
        br = g.branch()
        link(prev[0], prev[1], br, 'execute')
        link(eq, 'ReturnValue', br, 'Condition')
        (hx, hy), (sx, sy) = anchors(owner, el, key)
        fl = g.call(BASE + '.SpawnGroundFX', StartFB=fbp(owner, f'FB_{owner}_Chant{el}FloorWorld'), Life=0.0, Scale=1.0, StretchY=1.0)
        al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
        link(g.self_(), 'self', al, 'self')
        link(al, 'ReturnValue', fl, 'Location')
        link(br, 'then', fl, 'execute')
        au = body(g, fbp(owner, aura_name(el)), 0.0, 0.0, -2.0)
        chain(fl, au)
        h = body(g, fbp(owner, f'FB_{owner}_Chant{el}Hand'), hx, hy, 3.0)
        chain(au, h)
        s = body(g, fbp(owner, f'FB_{owner}_Chant{el}Staff'), sx, sy, 3.0)
        chain(h, s)
        prev = (br, 'else')
        out.append(f'{owner}.{atk} hand=({hx:.0f},{hy:.0f}) staff=({sx:.0f},{sy:.0f})')
    # ---- call it first in the windup
    e = bb.entry_of(wd)
    nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(e, 'then', True).list_connected_pins()]
    bb.pin(e, 'then', True).break_pin_links()
    p = e.get_node_pos()
    g = GB(wd, p.x + 100, p.y - 300)
    c = g.call(bb.cls_path(bp) + '.ChantFXByAttack')
    chain(e, c)
    link(e, 'Attack', c, 'Attack')
    for n, pn in nxt:
        link(c, 'then', n, pn)
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
    out.append(f'{rel}: old windup FX removed {removed}')
u.log_warning('[ChantFX] done ' + ' | '.join(out) + f' backup {bk}')
