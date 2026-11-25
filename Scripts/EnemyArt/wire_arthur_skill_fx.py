"""Unreal Editor Python (editor closed): Arthur skill FX first pass (2026-11-21, user '스킬 이펙트도 있을텐데'; FX imported 11-21 into
Final/Arthur/FX by import_enemy_fx_folder.py). Uses BP_EnemyBase.SpawnBodyFX / SpawnGroundFX (BP_EnemyLoopFX).
World-plane drawings: 32 px = 1 m, so a W px drawing covers W * 3.125 cm; scale = wanted diameter / (W * 3.125).

  PrepCrescent / PrepShadowHand (windup start): CrescentCharge / ShadowHandCharge on the body, looping for the windup.
  CastSlash: TeleportDepart on the body at the start; after each K2_TeleportTo: TeleportArrive on the body + BasicSlashWorld on the
    floor (ArthurMeleeReach diameter, turned to AttackDirection).
  Evt_AfterImage: SlashResidualWorld on the floor (same size / direction).
  Evt_WhirlHit (whirl slash): BlinkSlashWorld on the floor, WhirlRadius diameter, random turn each hit.
  CastStunWave: PullStunWaveWorld on the floor, StunRadius diameter.
  Evt_PullDo (pull moment): ShadowHandRelease on the body.
Each insertion goes right after the event / function entry (or after the teleport), the old chain continues unchanged.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, lit, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ArthurFX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/ArthurFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
FXP = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
PX = 3.125


def fb(name):
    a = u.load_asset(FXP + name)
    need(a, 'flipbook ' + name)
    return a


def insert_after(ed, node, pin, build):
    """node.pin -> build(g) chain (first, last) -> old targets."""
    old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(node, pin, True).list_connected_pins()]
    bb.pin(node, pin, True).break_pin_links()
    p = node.get_node_pos()
    g = GB(ed, p.x + 120, p.y - 420)
    first, last = build(g)
    link(node, pin, first, 'execute')
    for n, pn in old:
        link(last, 'then', n, pn)


def body(g, start=None, loop=None, life=0.0):
    n = g.call(BASE + '.SpawnBodyFX', Scale=1.0, OffsetX=0.0, OffsetY=0.0, Depth=2.0)
    if start:
        lit(n, 'StartFB', fb(start))
    if loop:
        lit(n, 'LoopFB', fb(loop))
    if isinstance(life, tuple):
        link(life[0], life[1], n, 'Life')
    else:
        lit(n, 'Life', life)
    return n


def ground(g, name, diameter_var, width_px, direction=None, mul=2.0):
    n = g.call(BASE + '.SpawnGroundFX', StartFB=fb(name), Life=0.0, StretchY=1.0)
    al = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
    link(g.self_(), 'self', al, 'self')
    link(al, 'ReturnValue', n, 'Location')
    sc = g.pure(KML + 'Multiply_DoubleDouble', B=mul / (width_px * PX))
    g.getv(diameter_var, sc, 'A')
    link(sc, 'ReturnValue', n, 'Scale')
    if direction == 'attack':
        g.getv('AttackDirection', n, 'Direction')
    elif direction == 'random':
        rv = g.pure(KML + 'RotateAngleAxis', InVect='1,0,0', Axis='0,0,1')
        r = g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=360.0)
        link(r, 'ReturnValue', rv, 'AngleDeg')
        link(rv, 'ReturnValue', n, 'Direction')
    return n


def fn_entry(name):
    ed = bb.graph(art, name)
    return ed, bb.entry_of(ed)


def evt(name):
    ed = G.get_graph_editor(B.find_event_graph(art))
    m = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == name]
    need(len(m) == 1, name)
    return ed, m[0]


done = []
# windup charges
for fname, loop in (('PrepCrescent', 'FB_Arthur_CrescentCharge'), ('PrepShadowHand', 'FB_Arthur_ShadowHandCharge')):
    ed, e = fn_entry(fname)

    def build(g, e=e, loop=loop):
        n = body(g, loop=loop, life=(bb.windup_time(g, e, 'Attack', BASE), 'Result'))
        return n, n
    insert_after(ed, e, 'then', build)
    done.append(fname)

# CastSlash: depart + after each teleport arrive / slash
ed, e = fn_entry('CastSlash')
tps = [n for n in ed.list_all_nodes() if bb.title(n).splitlines()[0].strip() == 'Teleport']   # K2_TeleportTo shows as 'Teleport'
need(tps, 'CastSlash teleport')
for tp in tps:
    def build(g):
        a = body(g, start='FB_Arthur_TeleportArrive')
        s = ground(g, 'FB_Arthur_BasicSlashWorld', 'ArthurMeleeReach', 224, 'attack')
        link(a, 'then', s, 'execute')
        return a, s
    insert_after(ed, tp, 'then', build)


def build_depart(g):
    n = body(g, start='FB_Arthur_TeleportDepart')
    return n, n


insert_after(ed, e, 'then', build_depart)
done.append(f'CastSlash x{len(tps)}')

for ev_name, build in (
        ('Evt_AfterImage', lambda g: (lambda n: (n, n))(ground(g, 'FB_Arthur_SlashResidualWorld', 'ArthurMeleeReach', 224, 'attack'))),
        ('Evt_WhirlHit', lambda g: (lambda n: (n, n))(ground(g, 'FB_Arthur_BlinkSlashWorld', 'WhirlRadius', 224, 'random'))),
        ('Evt_PullDo', lambda g: (lambda n: (n, n))(body(g, start='FB_Arthur_ShadowHandRelease')))):
    ed, e = evt(ev_name)
    insert_after(ed, e, 'then', build)
    done.append(ev_name)

ed, e = fn_entry('CastStunWave')
insert_after(ed, e, 'then', lambda g: (lambda n: (n, n))(ground(g, 'FB_Arthur_PullStunWaveWorld', 'StunRadius', 272)))
done.append('CastStunWave')

bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'Arthur errors ' + str(bb.errors(art)))
need(A.save_loaded_asset(art, False), 'save Arthur')
u.log_warning(f'[ArthurFX] done {done} backup {bk}')
