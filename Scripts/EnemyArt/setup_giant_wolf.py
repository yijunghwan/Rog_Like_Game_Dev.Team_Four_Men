"""Unreal Editor Python (editor closed): werewolf boss -> giant wolf + roar skill + bleed chance + no boss phases
(2026-11-15, user '늑대인간을 그냥 거대 늑대로 쓰고 지금 스킬에 맞는 이미지로', '거대 늑대 스케일 25% 줄이자',
'페이즈 개념 없애고 2페이즈가 기본 상태로'(4보스 전부), '포효는 스킬로 반복 사용', '늑대는 20% 확률로 출혈로 다시',
'도약 도착 시간 빠르게, 도약 넓이 키우고').

Backup first. BP_Boss_Wolf:
  images = the regular wolf flipbooks (no new art): Idle/Move/Hit, LandFX = FB_WolfLand; actor (root) scale 1.5 = giant 2.0 - 25 %
  (whole actor so the feet stay on the floor). New function WolfSkillAnim(Attack) called first in OnAttackWindupStart:
  Bite/ClawFrenzy -> wolf Attack, Leap/GroundSlam -> wolf Leap, Dash -> wolf Move, Roar -> wolf Attack (via SetAttackAnim and
  flipbook vars WolfAnim*).
  Roar = new attack entry (copy of the attack template, AttackId Roar, coef 0, range 0..3000) + skill gate entry;
  OnAttackRelease: entry -> Branch(AttackId == Roar) -> CastRoar | else the old chain. RoarBuffDuration -1 (permanent) -> 6 s.
  Evt_Bleed: condition bDashing -> RandomBoolWithWeight(BleedChance 0.2) (every hit).
  LeapDuration 0.2, LeapLandRadius 240, DashSpeed 2600, DashMaxSeconds 3.0 (the last two were rolled back by a stale sheet).
All 4 bosses: bPhase2 = true from the start, Phase2HpRatio 0 (no phase change / phase groggy).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[GiantWolf]'
P = Path(u.Paths.project_dir()).resolve()
BOSSES = ('Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur')
bk = P / ('Saved/GiantWolfBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in BOSSES:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
ART = '/Game/Game/Art/Characters/Enemies/Ch1/Wolf/'
fb = lambda n: u.load_asset(ART + 'Flipbooks/FB_Wolf_' + n)  # noqa: E731
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
WOLF = bb.cls_path(wolf)
names = [str(v) for v in B.list_member_variable_names(wolf)]
need('WolfAnimLeapR' not in names, 'already built')
ev = G.get_graph_editor(B.find_event_graph(wolf))

# ---------------------------------------------------------------- vars
probe = ev.add_call_function_node(BASE + '.SetAttackAnim')
FB_T = bb.pin(probe, 'Right').get_pin_type()
ev.remove_nodes([probe])
for n in ('WolfAnimBiteR', 'WolfAnimBiteL', 'WolfAnimLeapR', 'WolfAnimLeapL', 'WolfAnimRunR', 'WolfAnimRunL'):
    bb.add_var(wolf, ev, n, FB_T, '', 'Wolf', editable=True)
bb.add_var(wolf, ev, 'BleedChance', bb.T('real'), 0.2, 'Wolf', editable=True)
bb.new_function(wolf, 'WolfSkillAnim', (('Attack', bb.pin(bb.entry_of(bb.graph(wolf, 'OnAttackWindupStart')), 'Attack', True).get_pin_type()),), ())
B.compile_blueprint(wolf)

# ---------------------------------------------------------------- WolfSkillAnim
ed = bb.graph(wolf, 'WolfSkillAnim')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(e, 'Attack', brk, bb.input_pins(brk)[0])
aid = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
prev = (e, 'then')
for ids, anim in ((('Bite', 'ClawFrenzy', 'Roar'), 'Bite'), (('Leap', 'GroundSlam'), 'Leap'), (('Dash',), 'Run')):
    cond = None
    for i in ids:
        eq = g.pure(KML + 'EqualEqual_NameName', B=i)
        link(brk, aid, eq, 'A')
        if cond is None:
            cond = (eq, 'ReturnValue')
        else:
            o = g.pure(KML + 'BooleanOR')
            link(cond[0], cond[1], o, 'A')
            link(eq, 'ReturnValue', o, 'B')
            cond = (o, 'ReturnValue')
    br = g.branch()
    link(prev[0], prev[1], br, 'execute')
    link(cond[0], cond[1], br, 'Condition')
    sa = g.call(BASE + '.SetAttackAnim')
    link(br, 'then', sa, 'execute')
    g.getv(f'WolfAnim{anim}R', sa, 'Right')
    g.getv(f'WolfAnim{anim}L', sa, 'Left')
    prev = (br, 'else')
ws = bb.graph(wolf, 'OnAttackWindupStart')
we = bb.entry_of(ws)
nxt = list(bb.pin(we, 'then', True).list_connected_pins())
need(len(nxt) == 1, 'OnAttackWindupStart entry chain')
p = we.get_node_pos()
g = GB(ws, p.x + 100, p.y - 300)
call = g.call(WOLF + '.WolfSkillAnim')
bb.pin(we, 'then', True).break_pin_links()
link(we, 'then', call, 'execute')
link(we, 'Attack', call, 'Attack')
link(call, 'then', nxt[0].get_owning_node(), str(nxt[0].get_pin_name()))

# ---------------------------------------------------------------- Roar routing
rel_ed = bb.graph(wolf, 'OnAttackRelease')
re_ = bb.entry_of(rel_ed)
nxt = list(bb.pin(re_, 'then', True).list_connected_pins())
need(len(nxt) == 1, 'OnAttackRelease entry chain')
p = re_.get_node_pos()
g = GB(rel_ed, p.x + 100, p.y - 400)
brk = g.node(g.find_action('break', 'enemyattack'), False)
link(re_, 'Attack', brk, bb.input_pins(brk)[0])
aid = [x for x in bb.output_pins(brk) if x.startswith('AttackId')][0]
eq = g.pure(KML + 'EqualEqual_NameName', B='Roar')
link(brk, aid, eq, 'A')
br = g.branch()
bb.pin(re_, 'then', True).break_pin_links()
link(re_, 'then', br, 'execute')
link(eq, 'ReturnValue', br, 'Condition')
link(br, 'else', nxt[0].get_owning_node(), str(nxt[0].get_pin_name()))
cr = g.call(WOLF + '.CastRoar')
link(br, 'then', cr, 'execute')

# ---------------------------------------------------------------- bleed: 20 % chance on any hit
ev = G.get_graph_editor(B.find_event_graph(wolf))
gets = [n for n in ev.list_all_nodes() if bb.title(n).replace(' ', '') in ('GetbDashing', 'bDashing')
        and any('AND' in bb.title(q.get_owning_node()) for pp in n.list_all_pins() for q in pp.list_connected_pins())]
need(len(gets) == 1, 'bleed bDashing getter')
tgt = [q for pp in gets[0].list_all_pins() for q in pp.list_connected_pins()][0]
p = gets[0].get_node_pos()
g = GB(ev, p.x, p.y)
rb = g.pure(KML + 'RandomBoolWithWeight')
g.getv('BleedChance', rb, 'Weight')
ev.remove_nodes([gets[0]])
link(rb, 'ReturnValue', tgt.get_owning_node(), str(tgt.get_pin_name()))
bb.check_pending()
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'wolf errors: ' + str(bb.errors(wolf)))

# ---------------------------------------------------------------- defaults
cdo = u.get_default_object(B.generated_class(wolf))
for k, v in (('AnimIdleR', 'Idle_R'), ('AnimIdleL', 'Idle_L'), ('AnimMoveR', 'Move_R'), ('AnimMoveL', 'Move_L'), ('AnimHitR', 'Hit_R'),
             ('AnimHitL', 'Hit_L'), ('AnimAttackR', 'Attack_R'), ('AnimAttackL', 'Attack_L'), ('WolfAnimBiteR', 'Attack_R'),
             ('WolfAnimBiteL', 'Attack_L'), ('WolfAnimLeapR', 'Leap_R'), ('WolfAnimLeapL', 'Leap_L'), ('WolfAnimRunR', 'Move_R'),
             ('WolfAnimRunL', 'Move_L')):
    cdo.set_editor_property(k, fb(v))
cdo.set_editor_property('LandFX', u.load_asset(ART + 'FX/FB_WolfLand'))
cdo.set_editor_property('HitAnimSeconds', 0.42)
cdo.get_editor_property('capsule_component').set_editor_property('relative_scale3d', u.Vector(1.5, 1.5, 1.5))
for k, v in (('LeapDuration', 0.2), ('LeapLandRadius', 240.0), ('DashSpeed', 2600.0), ('DashMaxSeconds', 3.0),
             ('RoarBuffDuration', 6.0), ('BleedChance', 0.2)):
    cdo.set_editor_property(k, v)
attacks = list(cdo.get_editor_property('Attacks'))
if 'Roar' not in [str(a.get_editor_property('AttackId')) for a in attacks]:
    tmpl = attacks[0].export_text()
    s = cdo.get_editor_property('Attacks')[0]
    need(s.import_text(tmpl), 'copy attack')
    for k, v in (('AttackId', u.Name('Roar')), ('MinRange', 0.0), ('MaxRange', 3000.0), ('Cooldown', 18.0), ('WindupSeconds', 0.6),
                 ('RecoverySeconds', 1.0), ('AttackPowerCoef', 0.0), ('HalfAngle', 0.0)):
        s.set_editor_property(k, v)
    for k, v in (('DamageName', u.Name('Wolf_Roar')), ('bAimOnRelease', False)):
        try:
            s.set_editor_property(k, v)
        except Exception:
            pass
    attacks.append(s)
    cdo.set_editor_property('Attacks', attacks)
ids = [str(x) for x in cdo.get_editor_property('SkillIds')]
if 'Roar' not in ids:
    cdo.set_editor_property('SkillIds', [u.Name(x) for x in ids + ['Roar']])
    cdo.set_editor_property('SkillFirstDelays', list(cdo.get_editor_property('SkillFirstDelays')) + [8.0])
    cdo.set_editor_property('SkillLocks', list(cdo.get_editor_property('SkillLocks')) + [1.5])
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'wolf errors 2: ' + str(bb.errors(wolf)))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save wolf')
log('wolf done')

# ---------------------------------------------------------------- no phases: all bosses start in phase 2
for rel in BOSSES:
    bp = bb.load(BPS + rel)
    c = u.get_default_object(B.generated_class(bp))
    c.set_editor_property('bPhase2', True)
    c.set_editor_property('Phase2HpRatio', 0.0)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors')
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
u.log_warning('[GiantWolf] done, backup ' + str(bk))
