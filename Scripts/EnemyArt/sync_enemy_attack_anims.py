"""Unreal Editor Python (editor closed): attack / cast / guard animations + attack FX timed to each attack's windup
(2026-11-18, user '지금 이미지 새로 뽑은 거랑 기존 것들 애니메이션이랑 이펙트를 공격의 설정된 시간에 맞춰서 애니메이션이랑 맞게').
Re-run after any windup change (reads Saved/EnemyAnimRun/balance_apply.json) or re-import.

Body: flipbook playback = native ms / rate, rate = (time to the key frame in the art) / WindupSeconds, so the key frame
(hit / release / launch / shield up) lands exactly when the windup ends. Key frames come from the art manifests.
Wiring: single-attack enemies -> AnimAttackR/L; green / purple slime hit -> AnimHitR/L; orc shaman (4 element casts) and giant golem
(slash / guard) get SkillAnimByAttack(Attack) called first in OnAttackWindupStart (SetAttackAnim per AttackId).
FX (played at their own speed): delay from the windup start = (attack key time / rate) - (FX contact time); wolf FX fixed to the
current art (attack = claw -> WolfClaw, leap = bite -> WolfBite).
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[AnimSync]'
P = Path(u.Paths.project_dir()).resolve()
E = u.EditorAssetLibrary
ART = P / 'ArtSource/Characters/Enemies'
FBR = '/Game/Game/Art/Characters/Enemies/'
D = json.loads((P / 'Saved/EnemyAnimRun/balance_apply.json').read_text(encoding='utf-8'))
bk = P / ('Saved/AnimSyncBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
# (bp, AttackId, art dir (enemy), flipbook action, manifest folder, key frame)
SYNC = [
    ('Ch1/BP_Goblin', 'Slash', 'Ch1/GoblinWarrior', 'Attack', 'Ch1/GoblinWarrior/Attack', 10),
    ('Ch1/BP_Goblin_Archer', 'Shoot', 'Ch1/GoblinArcher', 'Attack', 'Ch1/GoblinArcher/Attack', 20),
    ('Ch1/BP_Blue_Slime', 'Dash', 'Ch1/BlueSlime', 'Attack', 'Ch1/BlueSlime/Charge', 6),
    ('Ch1/BP_Wolf', 'Slash', 'Ch1/Wolf', 'Attack', 'Ch1/Wolf/Attack', 12),
    ('Ch1/BP_Wolf', 'Leap', 'Ch1/Wolf', 'Leap', 'Ch1/Wolf/Leap', 5),
    ('Ch1/BP_Boss_Wolf', 'Bite', 'Ch1/WolfLeader', 'BiteCombo', 'Ch1/WolfLeader/BiteCombo', 7),
    ('Ch1/BP_Boss_Wolf', 'GroundSlam', 'Ch1/WolfLeader', 'ClawCombo', 'Ch1/WolfLeader/ClawCombo', 15),
    ('Ch1/BP_Boss_Wolf', 'Leap', 'Ch1/WolfLeader', 'LeapP2', 'Ch1/WolfLeader/Leap/Phase2', 6),
    ('Ch1/BP_Boss_Wolf', 'Roar', 'Ch1/WolfLeader', 'Roar', 'Ch1/WolfLeader/Roar', 6),
    ('Ch2/BP_Ork', 'Combo', 'Ch2/OrcWarrior', 'Attack', 'Ch2/OrcWarrior/Attack', 22),
    ('Ch2/BP_Ork_Archer', 'Shoot', 'Ch2/OrcArcher', 'Attack', 'Ch2/OrcArcher/Attack', 20),
    ('Ch2/BP_Ork_Shaman', 'Fire', 'Ch2/OrcShaman', 'CastFire', 'Ch2/OrcShaman/Cast/Fire', 17),
    ('Ch2/BP_Ork_Shaman', 'Water', 'Ch2/OrcShaman', 'CastWater', 'Ch2/OrcShaman/Cast/Water', 17),
    ('Ch2/BP_Ork_Shaman', 'Wind', 'Ch2/OrcShaman', 'CastWind', 'Ch2/OrcShaman/Cast/Wind', 17),
    ('Ch2/BP_Ork_Shaman', 'Lightning', 'Ch2/OrcShaman', 'CastLightning', 'Ch2/OrcShaman/Cast/Lightning', 17),
    ('Ch2/BP_Green_Slime', 'Dash', 'Ch2/GreenSlime', 'Attack', 'Ch2/GreenSlime/Charge', 6),
    ('Ch3/BP_StoneGolem', 'Slash', 'Ch3/GolemKnight', 'Attack', 'Ch3/GolemKnight/Attack', 22),
    ('Ch3/BP_Golem_Archer', 'Shoot', 'Ch3/GolemArcher', 'Attack', 'Ch3/GolemArcher/Attack', 16),
    ('Ch3/BP_purple_Slime', 'Dash', 'Ch3/PurpleSlime', 'Attack', 'Ch3/PurpleSlime/Charge', 6),
    ('Ch3/BP_GiantStoneGolem', 'Slash', 'Ch3/GiantGolemKnight', 'Attack', 'Ch3/GiantGolemKnight/Attack', 24),
    ('Ch3/BP_GiantStoneGolem', 'Guard', 'Ch3/GiantGolemKnight', 'Guard', 'Ch3/GiantGolemKnight/Guard', 8),
]
# Arthur 2026-11-21 skill bodies (release frame 12). Phase 1 art is wired here; phase 2 art gets the same speed and is
# swapped in by setup_arthur_art.py at phase 2 (SkillAnimP2<id>R/L).
ARTHUR_ART = {'Slash': 'BasicSlash', 'Backstab': 'BlinkStrike', 'Crescent': 'Crescent', 'ShadowHand': 'ShadowHand',
              'SlashStorm': 'SlashGrid', 'SwordRain': 'SwordRain', 'SwordSpike': 'SwordSpike',
              'SwordVolley': 'SwordRain', 'SafeBlast': 'SwordRain',   # 11-21 new skills reuse the summon body
              'EnergyBeam': 'Crescent'}   # 11-24 beam reuses the crescent charge/release body; Flurry removed (user)
for _aid, _sk in ARTHUR_ART.items():   # 11-21 repaint: release frame read from each manifest (was a fixed 12)
    _rf = json.loads((ART / 'Final/Arthur/Phase1/Skills' / _sk / 'Current_Manifest.json').read_text(encoding='utf-8')).get('release_frame', 12)
    SYNC.append(('Final/BP_Boss_Arthur', _aid, 'Final/Arthur', 'P1' + _sk, 'Final/Arthur/Phase1/Skills/' + _sk, int(_rf)))
for _el in ('Fire', 'Water', 'Wind', 'Lightning', 'Earth', 'Curse', 'Summon'):   # 11-21 lord chant bodies (key = end of the first 20)
    SYNC.append(('Ch2/BP_Boss_OrkLord', {'Summon': 'Totem'}.get(_el, _el), 'Ch2/OrcLord', 'Cast' + _el, 'Ch2/OrcLord/Cast/' + _el, 20))
MULTI = {'Ch2/BP_Ork_Shaman', 'Ch3/BP_GiantStoneGolem', 'Final/BP_Boss_Arthur', 'Ch2/BP_Boss_OrkLord'}   # per-attack anim function
HIT = {'Ch2/BP_Green_Slime': 'Ch2/GreenSlime', 'Ch3/BP_purple_Slime': 'Ch3/PurpleSlime'}


def manifest(folder):
    j = json.loads((ART / folder / 'Current_Manifest.json').read_text(encoding='utf-8'))
    ms = j['frame_ms']
    return ms if isinstance(ms, list) else [ms] * int(j.get('frames_per_direction', 1))


def fx_manifest(path):
    return json.loads((ART / path).read_text(encoding='utf-8'))


def fb(art_dir, action, d):
    name = art_dir.split('/')[-1]
    path = f'{FBR}{art_dir}/Flipbooks/FB_{name}_{action}_{d}'
    need(E.does_asset_exist(path), 'missing ' + path)
    return u.load_asset(path)


def fx(art_dir, name, d=None):
    path = f'{FBR}{art_dir}/FX/FB_{name}' + (f'_{d}' if d else '')
    need(E.does_asset_exist(path), 'missing ' + path)
    return u.load_asset(path)


report, rates = [], {}
# ---------------------------------------------------------------- flipbook speeds
for bp, aid, art_dir, action, mf, key in SYNC:
    w = float(D['attacks'][bp][aid]['WindupSeconds'])
    ms = manifest(mf)
    t_key = sum(ms[:key]) / 1000.0
    rate = max(0.25, min(4.0, t_key / max(w, 0.05)))
    rates[(bp, aid)] = (rate, ms)
    for d in 'RL':
        f = fb(art_dir, action, d)
        f.set_editor_property('frames_per_second', 100.0 * rate)
        need(E.save_loaded_asset(f, False), 'save fb')
    report.append(f'{bp.split("/")[1]}.{aid}: key {t_key:.2f}s / windup {w:.2f}s -> x{rate:.2f}')
# Arthur phase 2 bodies: same windup, their own key time
for _aid, _sk in ARTHUR_ART.items():
    w = float(D['attacks']['Final/BP_Boss_Arthur'][_aid]['WindupSeconds'])
    ms = manifest('Final/Arthur/Phase2/Skills/' + _sk)
    rate = max(0.25, min(4.0, (sum(ms[:12]) / 1000.0) / max(w, 0.05)))
    for d in 'RL':
        f = fb('Final/Arthur', 'P2' + _sk, d)
        f.set_editor_property('frames_per_second', 100.0 * rate)
        need(E.save_loaded_asset(f, False), 'save fb')
    report.append(f'Arthur P2 {_aid}: x{rate:.2f}')


# ---------------------------------------------------------------- BP wiring
def backup(rel):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)


def add_skill_anim(bp, rel, entries):
    """SkillAnimByAttack(Attack): Branch(AttackId == id) -> SetAttackAnim(SkillAnim<id>R/L) chain; called first in windup."""
    ev = G.get_graph_editor(B.find_event_graph(bp))
    probe = ev.add_call_function_node(BASE + '.SetAttackAnim')
    fb_t = bb.pin(probe, 'Right').get_pin_type()
    ev.remove_nodes([probe])
    for aid, _ in entries:
        for d in 'RL':
            bb.add_var(bp, ev, f'SkillAnim{aid}{d}', fb_t, '', 'Anim', editable=True)
    if not G.get_graph_editor_by_name(bp, 'OnAttackWindupStart'):
        bb.override(bp, 'OnAttackWindupStart')
    ws = bb.graph(bp, 'OnAttackWindupStart')
    attack_t = bb.pin(bb.entry_of(ws), 'Attack', True).get_pin_type()
    if not G.get_graph_editor_by_name(bp, 'SkillAnimByAttack'):
        bb.new_function(bp, 'SkillAnimByAttack', (('Attack', attack_t),), ())
    B.compile_blueprint(bp)
    ed = bb.graph(bp, 'SkillAnimByAttack')
    ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() != 'K2Node_FunctionEntry'])
    g = GB(ed, 0, 0)
    e = g._place(bb.entry_of(ed), True)
    brk = g.node(g.find_action('break', 'enemyattack'), False)
    link(e, 'Attack', brk, bb.input_pins(brk)[0])
    aidp = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
    prev = (e, 'then')
    for aid, _ in entries:
        eq = g.pure(KML + 'EqualEqual_NameName', B=aid)
        link(brk, aidp, eq, 'A')
        br = g.branch()
        link(prev[0], prev[1], br, 'execute')
        link(eq, 'ReturnValue', br, 'Condition')
        sa = g.call(BASE + '.SetAttackAnim')
        link(br, 'then', sa, 'execute')
        g.getv(f'SkillAnim{aid}R', sa, 'Right')
        g.getv(f'SkillAnim{aid}L', sa, 'Left')
        prev = (br, 'else')
    ws = bb.graph(bp, 'OnAttackWindupStart')
    we = bb.entry_of(ws)
    if not [n for n in ws.list_all_nodes() if 'SkillAnimByAttack' in bb.title(n).replace(' ', '')]:
        nxt = list(bb.pin(we, 'then', True).list_connected_pins())
        p = we.get_node_pos()
        gg = GB(ws, p.x + 80, p.y - 300)
        c = gg.call(bb.cls_path(bp) + '.SkillAnimByAttack')
        bb.pin(we, 'then', True).break_pin_links()
        link(we, 'then', c, 'execute')
        link(we, 'Attack', c, 'Attack')
        for q in nxt:
            link(c, 'then', q.get_owning_node(), str(q.get_pin_name()))
    bb.check_pending()
    B.compile_blueprint(bp)


by_bp = {}
for row in SYNC:
    by_bp.setdefault(row[0], []).append(row)
for rel, rows in by_bp.items():
    backup(rel)
    bp = bb.load(BPS + rel)
    if rel in MULTI:
        add_skill_anim(bp, rel, [(r[1], r) for r in rows])
    cdo = u.get_default_object(B.generated_class(bp))
    if rel in MULTI:
        for _, aid, art_dir, action, _, _ in rows:
            for d in 'RL':
                cdo.set_editor_property(f'SkillAnim{aid}{d}', fb(art_dir, action, d))
        first = rows[0]
        cdo.set_editor_property('AnimAttackR', fb(first[2], first[3], 'R'))
        cdo.set_editor_property('AnimAttackL', fb(first[2], first[3], 'L'))
    elif rel == 'Ch1/BP_Boss_Wolf':
        for _, aid, art_dir, action, _, _ in rows:
            for d in 'RL':
                cdo.set_editor_property(f'WolfAnim{action}{d}', fb(art_dir, action, d))
    elif rel != 'Ch1/BP_Wolf':
        _, aid, art_dir, action, _, _ = rows[0]
        cdo.set_editor_property('AnimAttackR', fb(art_dir, action, 'R'))
        cdo.set_editor_property('AnimAttackL', fb(art_dir, action, 'L'))
    if rel in HIT:
        cdo.set_editor_property('AnimHitR', fb(HIT[rel], 'Hit', 'R'))
        cdo.set_editor_property('AnimHitL', fb(HIT[rel], 'Hit', 'L'))
    # ---- FX timing
    if rel == 'Ch1/BP_Goblin':
        rate, ms = rates[(rel, 'Slash')]
        sl = fx_manifest('Ch1/GoblinWarrior/Effects/GoblinSlash/GoblinSlash_Manifest.json')
        bt = fx_manifest('Ch1/GoblinWarrior/Effects/GoblinBladeTrail/GoblinBladeTrail_Manifest.json')
        d1 = sum(ms[:sl['contact_reference_attack_frame']]) / 1000 / rate - sum(sl['frame_ms'][:sl['effect_contact_frame']]) / 1000
        d2 = sum(ms[:bt['attack_frames'][0]]) / 1000 / rate
        for k, v in (('AttackFXR', fx('Ch1/GoblinWarrior', 'GoblinSlash', 'R')), ('AttackFXL', fx('Ch1/GoblinWarrior', 'GoblinSlash', 'L')),
                     ('AttackFXDelay', max(0.0, d1)), ('AttackFX2R', fx('Ch1/GoblinWarrior', 'GoblinBladeTrail', 'R')),
                     ('AttackFX2L', fx('Ch1/GoblinWarrior', 'GoblinBladeTrail', 'L')), ('AttackFX2Delay', max(0.0, d2))):
            cdo.set_editor_property(k, v)
        report.append(f'Goblin FX slash {d1:.2f}s trail {d2:.2f}s')
    if rel == 'Ch1/BP_Wolf':
        rs, msa = rates[(rel, 'Slash')]
        rl, msl = rates[(rel, 'Leap')]
        claw = fx_manifest('Ch1/Wolf/Effects/WolfClaw/WolfClaw_Manifest.json')
        bite = fx_manifest('Ch1/Wolf/Effects/WolfBite/WolfBite_Manifest.json')
        dc = sum(msa[:claw['source_contact_frame']]) / 1000 / rs - sum(claw['frame_ms'][:claw['contact_frame']]) / 1000
        dbite = sum(msl[:bite['source_contact_frame']]) / 1000 / rl - sum(bite['frame_ms'][:bite['contact_frame']]) / 1000
        for k, v in (('AttackFXR', fx('Ch1/Wolf', 'WolfClaw', 'R')), ('AttackFXL', fx('Ch1/Wolf', 'WolfClaw', 'L')), ('AttackFXDelay', max(0.0, dc)),
                     ('LeapFXR', fx('Ch1/Wolf', 'WolfBite', 'R')), ('LeapFXL', fx('Ch1/Wolf', 'WolfBite', 'L')), ('LeapFXDelay', max(0.0, dbite)),
                     ('LandFX', fx('Ch1/Wolf', 'WolfLand'))):
            cdo.set_editor_property(k, v)
        report.append(f'Wolf FX claw {dc:.2f}s bite {dbite:.2f}s')
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(E.save_loaded_asset(bp, False), 'save ' + rel)
u.log_warning('[AnimSync] ' + ' | '.join(report) + ' | backup ' + str(bk))
