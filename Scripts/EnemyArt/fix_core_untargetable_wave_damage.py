"""Unreal Editor Python (editor closed): dungeon core cannot be hit at all, waves take its health (2026-11-21, user '던전 코어는
피격 범위를 아예 빼버리자 플레이어의 무적 관통스킬이 있어서 만약을 위해 빼고 웨이브가 클리어 될 때마다 최대체력의 10.01% 쯤을 깍고
나중에 시스템 담당자가 체력바 만든다해서 그런식으로 연출할 거야').

BP_Boss_DungeonCore only (no shared change):
  BeginPlay (after the existing chain head Parent BeginPlay): every PrimitiveComponent of the core -> SetCollisionEnabled(NoCollision)
    (no hit area for any player attack, including invulnerability-piercing Void hits that need to touch it), then
    CharacterMovement.DisableMovement (no collision -> it would fall through the floor). The existing invulnerability stays.
  Evt_CheckWave, right where a wave counts as cleared (Set bWaveActive false): IsValid(player 0) -> ApplyCombatDamage
    Attacker = player (the shared rules reject self damage), Target = core, BaseDamage = MaxHealth x WaveClearDamageRatio (0.1001),
    Attribute Void (passes the core's guaranteed invulnerability), guaranteed hit, no evasion / crit / amplification / on-hit /
    groggy / absorption, ignore defense + shield, DamageName Core_WaveClear (interval ignored) -> the normal wave chain.
    10 waves x 10.01 % = the 10th clear kills the core. The damage number component shows each cut.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, COMBAT, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreWaveDmg]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/CoreWaveDamageBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
need('WaveClearDamageRatio' not in [str(v) for v in B.list_member_variable_names(core)], 'already built')
bb.add_var(core, ev, 'WaveClearDamageRatio', bb.T('real'), 0.1001, 'Core', editable=True)
B.compile_blueprint(core)
ev = G.get_graph_editor(B.find_event_graph(core))
GETHC = '/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent'

# ---------------------------------------------------------------- BeginPlay: no collision, no movement
par = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction' and 'beginplay' in bb.title(n).replace(' ', '').lower()]
need(len(par) == 1, 'Parent BeginPlay')
par = par[0]
nexts = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(par, 'then', True).list_connected_pins()]
bb.pin(par, 'then', True).break_pin_links()
p = par.get_node_pos()
g = GB(ev, p.x, p.y - 700)
# enemies have no separate hurtbox: the Pawn capsule (+ the query-only sprite) is what player attacks overlap
gc = g.pure('/Script/Engine.Actor.K2_GetComponentsByClass', ComponentClass=u.PrimitiveComponent.static_class())
link(g.self_(), 'self', gc, 'self')
fe = g.macro('ForEachLoop')
link(par, 'then', fe, 'Exec')
link(gc, 'ReturnValue', fe, 'Array')
sc = g.call('/Script/Engine.PrimitiveComponent.SetCollisionEnabled', NewType='NoCollision')
link(fe, 'LoopBody', sc, 'execute')
link(fe, 'Array Element', sc, 'self')
dm = g.call('/Script/Engine.CharacterMovementComponent.DisableMovement')
link(fe, 'Completed', dm, 'execute')
g.getv('CharacterMovement', dm, 'self')
for tn, tp in nexts:
    link(dm, 'then', tn, tp)

# ---------------------------------------------------------------- Evt_CheckWave: damage on clear
ev = G.get_graph_editor(B.find_event_graph(core))
sets = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_VariableSet' and bb.title(n).endswith('bWaveActive')
        and str(n.find_input_pin('bWaveActive').get_pin_value()).lower() == 'false']
need(len(sets) == 1, 'Set bWaveActive=false (wave cleared): ' + str(len(sets)))
off = sets[0]
nexts = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(off, 'then', True).list_connected_pins()]
bb.pin(off, 'then', True).break_pin_links()
p = off.get_node_pos()
g = GB(ev, p.x + 40, p.y + 600)
pl = g.pure('/Script/Engine.GameplayStatics.GetPlayerCharacter', PlayerIndex=0)
iv = g.macro('IsValid')
link(off, 'then', iv, 'exec')
link(pl, 'ReturnValue', iv, 'InputObject')
dmg = g.call(COMBAT + 'ApplyCombatDamage')
link(iv, 'Is Valid', dmg, 'execute')
req = g.node('Utilities|Struct|MakeARCombatDamageRequest', False)
link(pl, 'ReturnValue', req, 'Attacker')
link(g.self_(), 'self', req, 'Target')
mx = g.pure('/Script/Action_RogueLike.ARHealthComponent.GetMaxHealth')
link(g.pure(GETHC), 'ReturnValue', mx, 'self')
amt = g.pure(KML + 'Multiply_DoubleDouble')
link(mx, 'ReturnValue', amt, 'A')
g.getv('WaveClearDamageRatio', amt, 'B')
link(amt, 'ReturnValue', req, 'BaseDamage')
for k, v in (('Attribute', 'Void'), ('bGuaranteedHit', True), ('bApplyEvasion', False), ('bCanCrit', False),
             ('bApplyAmplification', False), ('bIgnoreDefense', True), ('bIgnoreShield', True), ('bApplyOnHitEffects', False),
             ('bApplyGroggyDamage', False), ('bApplyAbsorption', False), ('DamageName', 'Core_WaveClear'),
             ('bIgnoreDamageNameInterval', True)):
    if bb.has_pin(req, k):
        lit(req, k, v)
    else:
        bb.log('request has no pin ' + k)
link(req, 'ARCombatDamageRequest', dmg, 'Request')
for tn, tp in nexts:
    link(dmg, 'then', tn, tp)
    link(iv, 'Is Not Valid', tn, tp)
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(A.save_loaded_asset(core, False), 'save core')
cdo = u.get_default_object(B.generated_class(core))
u.log_warning(f"[CoreWaveDmg] done ratio={cdo.get_editor_property('WaveClearDamageRatio')} waves={cdo.get_editor_property('WaveCount')} "
              f"maxHP={dict(cdo.get_editor_property('stats_component').get_editor_property('BaseStats')).get(u.ARStatType.MAX_HEALTH)} backup {bk}")
