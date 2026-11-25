"""Unreal Editor Python (editor closed): Arthur 2026-11-21 art - phase transition + phase 2 body swap (user '이미지 수정된거 찾아서
갈아끼워줘', '추가된 거도 있어', '아서 2페 전환부도 있고', '게임을 그림에 맞춤').

Run after import_enemy_anim_flipbooks.py (ENEMY_ANIM_ONLY=Arthur) and sync_enemy_attack_anims.py (phase-1 skill bodies wired
through SkillAnimByAttack / SkillAnim<id>R/L, phase-2 bodies speed-matched).
BP_Boss_Arthur:
  TransformFlipbook = FB_Arthur_PhaseTransition (42 frames, 7.65 s, one direction), Phase2GroggyTime 3 -> 7.65 (transform =
    invulnerable + still for the whole drawing).
  New vars SkillAnimP2<id>R/L (phase-2 skill bodies) and AnimP2HoverR/L.
  OnPhase2Start (after the existing chain): SkillAnim<id>R/L <- SkillAnimP2<id>R/L for the 8 skills, idle / move anims <- P2 hover.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurArt]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
FB = '/Game/Game/Art/Characters/Enemies/Final/Arthur/Flipbooks/'
SKILLS = {'Slash': 'BasicSlash', 'Backstab': 'BlinkStrike', 'Crescent': 'Crescent', 'ShadowHand': 'ShadowHand',
          'SlashStorm': 'SlashGrid', 'SwordRain': 'SwordRain', 'SwordSpike': 'SwordSpike', 'SwordVolley': 'SwordRain', 'SafeBlast': 'SwordRain',
          'EnergyBeam': 'Crescent'}   # 11-24: Flurry removed, EnergyBeam added
bk = P / ('Saved/ArthurArtBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)


def fb(name):
    need(A.does_asset_exist(FB + name), 'missing ' + FB + name)
    return u.load_asset(FB + name)


base = bb.load(BPS + 'Base/BP_EnemyBase')
base_vars = [str(v) for v in B.list_member_variable_names(base)]
idle = [v for v in base_vars if v.startswith('Anim') and 'Idle' in v]
move = [v for v in base_vars if v.startswith('Anim') and ('Move' in v or 'Walk' in v)]
need(len(idle) == 2 and len(move) == 2, f'idle/move anim vars: {idle} {move}')

art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
names = [str(v) for v in B.list_member_variable_names(art)]
need(all(f'SkillAnim{a}R' in names for a in SKILLS), 'phase-1 skill anim vars missing - run sync_enemy_attack_anims.py first')
FB_T = bb.pin(bb.entry_of(bb.graph(art, 'SkillAnimByAttack')), 'Attack', True).get_pin_type() if False else None
probe = ev.add_call_function_node(bb.cls_path(base) + '.SetAttackAnim')
FB_T = bb.pin(probe, 'Right').get_pin_type()
ev.remove_nodes([probe])
for aid in SKILLS:
    for d in 'RL':
        bb.add_var(art, ev, f'SkillAnimP2{aid}{d}', FB_T, '', 'Anim', editable=True)
for d in 'RL':
    bb.add_var(art, ev, f'AnimP2Hover{d}', FB_T, '', 'Anim', editable=True)
B.compile_blueprint(art)

ed, entry, parent = bb.override(art, 'OnPhase2Start')
# find the end of the existing chain (follow 'then' from the parent call)
tail, tail_pin = parent, 'then'
while True:
    t = tail.find_output_pin('then')
    if not t.is_valid():                       # e.g. the SafeBlast ForEachLoop at the end -> continue from Completed
        t = tail.find_output_pin('Completed')
    tail_pin = str(t.get_pin_name()) if t.is_valid() else 'then'
    nxt = t.list_connected_pins() if t.is_valid() else []
    if not nxt:
        break
    tail = nxt[0].get_owning_node()
p = tail.get_node_pos()
g = GB(ed, p.x + 360, p.y)
prev = tail
pairs = [(f'SkillAnim{aid}{d}', f'SkillAnimP2{aid}{d}') for aid in SKILLS for d in 'RL']
pairs += [(v, 'AnimP2Hover' + v[-1]) for v in idle + move]
# re-run safe: skip swaps that are already in OnPhase2Start
have = {bb.title(n).replace('Set ', '').strip() for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_VariableSet'}
pairs = [(dst, src) for dst, src in pairs if dst not in have]
for dst, src in pairs:
    s = g.set(dst)
    chain(prev, s, tail_pin if prev is tail else 'then')
    g.getv(src, s, dst)
    prev = s
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))

cdo = u.get_default_object(B.generated_class(art))
for aid, sk in SKILLS.items():
    for d in 'RL':
        cdo.set_editor_property(f'SkillAnimP2{aid}{d}', fb(f'FB_Arthur_P2{sk}_{d}'))
for d in 'RL':
    cdo.set_editor_property(f'AnimP2Hover{d}', fb(f'FB_Arthur_P2Hover_{d}'))
cdo.set_editor_property('TransformFlipbook', fb('FB_Arthur_PhaseTransition'))
cdo.set_editor_property('Phase2GroggyTime', 7.65)
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f'[ArthurArt] done idle={idle} move={move} swaps={len(pairs)} transform=FB_Arthur_PhaseTransition 7.65 s backup {bk}')
