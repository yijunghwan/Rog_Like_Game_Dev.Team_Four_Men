"""Unreal Editor Python (editor closed), 2026-11-26 third batch.
 1 Phase-2 knockback broke player movement (user '밀어내는거를 맞으면 맵 밖으로 나간 거처럼 움직임이 이상해진다'). PIE trace
   (KNOCK_CHECK=1): after LaunchCharacter the player stays in MOVE_Falling forever (Z is held on the play plane, so it never lands;
   velocity keeps growing). Evt_P2KnockClamp (0.4 s after the push): first SetMovementMode(player CharacterMovement, Walking),
   then the existing room clamp.
 2 Arthur sword rain every 3 s (user '검의 비 소환은 3초마다'): RainAutoMin = RainAutoMax = 3 (phase 2 still x P2 time scale 0.7).
 3 Orc water slow 40 % -> 30 % (user '오크 물 스킬이 맞으면 슬로우가 너무 쌔 30%로'): BP_WaterBounceBall / BP_ShamanWaterOrb /
   BP_LordWaterOrb SlowPercent -40 -> -30, BP_Boss_OrkLord WaterSlowPercent (water ground zone) -40 -> -30.
 4 Arthur speeds 20 % below the original (user '아서 속도 관련 20%정도 느리게'): WhirlLungeSpeed 2400 -> 1920 (Excel: move 400,
   Crescent/Volley 896, Feather 1098 via the balance apply run first in this script).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KSL, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

exec(compile((Path(__file__).parent / 'apply_enemy_balance.py').read_text(encoding='utf-8'), 'apply_enemy_balance.py', 'exec'),
     {'__name__': '__main__'})
bb.TAG[0] = '[Fix1126c]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Fix1126cBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_Boss_Arthur', 'Ch2/BP_WaterBounceBall', 'Ch2/BP_ShamanWaterOrb', 'Ch2/BP_LordWaterOrb', 'Ch2/BP_Boss_OrkLord'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def cdo(bp):
    return u.get_default_object(B.generated_class(bp))


def save(bp):
    B.compile_blueprint(bp)
    need(not bb.errors(bp), bp.get_name() + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + bp.get_name())


# 1 knock -> walking
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
kc = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and t(n) == 'Evt_P2KnockClamp']
need(len(kc) == 1, 'Evt_P2KnockClamp')
iv = [q.get_owning_node() for q in bb.pin(kc[0], 'then', True).list_connected_pins()][0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(iv, 'Is Valid', True).list_connected_pins()]
need(nxt and not any('SetMovementMode' in t(o) for o, _ in nxt), 'already built')
bb.pin(iv, 'Is Valid', True).break_pin_links()
g = GB(ev, iv.get_node_pos().x + 100, iv.get_node_pos().y - 400)
pc = g.pure('/Script/Engine.GameplayStatics.GetPlayerCharacter', PlayerIndex=0)
gcs = g.pure('/Script/Engine.Actor.K2_GetComponentsByClass', ComponentClass=u.CharacterMovementComponent.static_class())
link(pc, 'ReturnValue', gcs, 'self')
ag = g.pure(ARR + 'Array_Get')
link(gcs, 'ReturnValue', ag, 'TargetArray')
sm = g.call('/Script/Engine.CharacterMovementComponent.SetMovementMode', NewMovementMode='MOVE_Walking', NewCustomMode=0)
link(ag, bb.output_pins(ag)[0], sm, 'self')
link(iv, 'Is Valid', sm, 'execute')
for o, op in nxt:
    link(sm, 'then', o, op)
bb.check_pending()
B.compile_blueprint(ar)
c = cdo(ar)
c.set_editor_property('RainAutoMin', 3.0)
c.set_editor_property('RainAutoMax', 3.0)
c.set_editor_property('WhirlLungeSpeed', 1920.0)
save(ar)
done.append('knock clamp -> walking; rain 3 s; WhirlLungeSpeed 1920')

# 3 water slow
for r in ('Ch2/BP_WaterBounceBall', 'Ch2/BP_ShamanWaterOrb', 'Ch2/BP_LordWaterOrb'):
    bp = u.load_asset(BPS + r)
    B.compile_blueprint(bp)
    old = cdo(bp).get_editor_property('SlowPercent')
    cdo(bp).set_editor_property('SlowPercent', -30.0)
    save(bp)
    done.append(f'{r} SlowPercent {old} -> -30')
lord = u.load_asset(BPS + 'Ch2/BP_Boss_OrkLord')
old = cdo(lord).get_editor_property('WaterSlowPercent')
cdo(lord).set_editor_property('WaterSlowPercent', -30.0)
save(lord)
done.append(f'lord WaterSlowPercent {old} -> -30')
u.log_warning('[Fix1126c] ' + ' | '.join(done) + f' backup {bk}')
