"""Unreal Editor Python (editor closed): BP_Boss_Wolf uses the wolf boss art WolfLeader (2026-11-15, user '늑대 보스 이미지로',
'거대 늑대 스케일 25% 줄이자'). Run after import_enemy_anim_flipbooks.py with ENEMY_ANIM_ONLY=WolfLeader.

Replaces the regular-wolf images that setup_giant_wolf.py put in. Backup first.
  Idle/Move = WolfLeader Idle/Move, Hit = Idle (no hit art yet), base Attack anim = BiteCombo.
  WolfSkillAnim(Attack) rebuilt: Bite -> BiteCombo, ClawFrenzy -> SlashCast, GroundSlam -> ClawCombo, Leap -> LeapP2 (phase-2 leap
  with the slam; every boss is in phase 2 now), Dash -> Run, Roar -> Roar.
  Size: the art is a 160x128 giant; actor scale back to 1.0 and Sprite scale 0.75 (-25 %, feet pivot stays on the floor).
  LandFX cleared (regular-wolf-sized dust).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, log, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfBossArt]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfBossArtBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
FB = '/Game/Game/Art/Characters/Enemies/Ch1/WolfLeader/Flipbooks/FB_WolfLeader_'
fb = lambda n: need(u.EditorAssetLibrary.does_asset_exist(FB + n), 'missing ' + n) or u.load_asset(FB + n)  # noqa: E731
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
ev = G.get_graph_editor(B.find_event_graph(wolf))
names = [str(v) for v in B.list_member_variable_names(wolf)]
probe = ev.add_call_function_node(BASE + '.SetAttackAnim')
FB_T = bb.pin(probe, 'Right').get_pin_type()
ev.remove_nodes([probe])
SKILL_ANIM = (('Bite', 'BiteCombo'), ('ClawFrenzy', 'SlashCast'), ('GroundSlam', 'ClawCombo'), ('Leap', 'LeapP2'), ('Dash', 'Run'),
              ('Roar', 'Roar'))
for _, a in SKILL_ANIM:
    for d in 'RL':
        if f'WolfAnim{a}{d}' not in names:
            bb.add_var(wolf, ev, f'WolfAnim{a}{d}', FB_T, '', 'Wolf', editable=True)
for old in ('WolfAnimBiteR', 'WolfAnimBiteL', 'WolfAnimLeapR', 'WolfAnimLeapL', 'WolfAnimRunR', 'WolfAnimRunL'):
    pass  # names reused below where they match (Run); unused ones removed after the graph is rebuilt
B.compile_blueprint(wolf)
ed = bb.graph(wolf, 'WolfSkillAnim')
e = bb.entry_of(ed)
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() != 'K2Node_FunctionEntry'])
g = GB(ed, 0, 0)
g._place(e, True)
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(e, 'Attack', brk, bb.input_pins(brk)[0])
aid = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
prev = (e, 'then')
for sid, a in SKILL_ANIM:
    eq = g.pure(KML + 'EqualEqual_NameName', B=sid)
    link(brk, aid, eq, 'A')
    br = g.branch()
    link(prev[0], prev[1], br, 'execute')
    link(eq, 'ReturnValue', br, 'Condition')
    sa = g.call(BASE + '.SetAttackAnim')
    link(br, 'then', sa, 'execute')
    g.getv(f'WolfAnim{a}R', sa, 'Right')
    g.getv(f'WolfAnim{a}L', sa, 'Left')
    prev = (br, 'else')
bb.check_pending()
B.compile_blueprint(wolf)
for old in ('WolfAnimBiteR', 'WolfAnimBiteL', 'WolfAnimLeapR', 'WolfAnimLeapL'):
    if old in names:
        try:
            G.get_graph_editor(B.find_event_graph(wolf)).remove_member_variable(old)
        except Exception as ex:
            log(f'{old}: {ex}')
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors: ' + str(bb.errors(wolf)))
cdo = u.get_default_object(B.generated_class(wolf))
for k, v in (('AnimIdleR', 'Idle_R'), ('AnimIdleL', 'Idle_L'), ('AnimMoveR', 'Move_R'), ('AnimMoveL', 'Move_L'), ('AnimHitR', 'Idle_R'),
             ('AnimHitL', 'Idle_L'), ('AnimAttackR', 'BiteCombo_R'), ('AnimAttackL', 'BiteCombo_L')):
    cdo.set_editor_property(k, fb(v))
for _, a in SKILL_ANIM:
    for d in 'RL':
        cdo.set_editor_property(f'WolfAnim{a}{d}', fb(f'{a}_{d}'))
cdo.set_editor_property('LandFX', None)
cdo.get_editor_property('capsule_component').set_editor_property('relative_scale3d', u.Vector(1, 1, 1))
sp = cdo.get_editor_property('sprite')
sp.set_editor_property('relative_scale3d', u.Vector(0.75, 0.75, 0.75))
sp.set_flipbook(fb('Idle_R'))
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors 2: ' + str(bb.errors(wolf)))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
c2 = u.get_default_object(B.generated_class(bb.load(BPS + 'Ch1/BP_Boss_Wolf')))
u.log_warning(f"[WolfBossArt] done idle={c2.get_editor_property('AnimIdleR').get_name()} sprite scale="
              f"{c2.get_editor_property('sprite').get_editor_property('relative_scale3d')} actor scale="
              f"{c2.get_editor_property('capsule_component').get_editor_property('relative_scale3d')} backup {bk}")
