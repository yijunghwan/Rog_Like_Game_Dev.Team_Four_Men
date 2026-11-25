"""Unreal Editor Python (editor closed): monster FX timing / position from the review composites (2026-11-25, user
'Enemy_Animation_Review.html ... 여기 기준으로 이미지 연출 싹 교체'). Source of truth: ArtSource/Characters/Enemies/Production/
Composite_Recipes.py (cue = clip, body frame / event / hits / phase, offset px from the body pivot, back = behind the body) +
Enemy_Animation_Review_Catalog.json (body frame times, release, hits, phases).

Game time of a body frame f = cum_ms(f) x windup / cum_ms(key) (the attack body is synced so its key frame = release).
Offsets: the FX sprite pivot = manifest pivot - offset (R) / + mirrored x (L), so BP_EnemyFX at the body places it like the review.
Depth: back -0.4, front +0.4.
  orc warrior   slot3 Melee/Slash @21 back, slot4 Melee/Windup @13 (15,-49)
  stone golem   slot3 Melee/Slash @21 back (the review uses the slash, not the thrust)
  giant golem   slot3 Melee/Slash @23 back, slot4 Melee/Windup @15 (19,-50) (Slash only); GuardHit BlockFlash (5,-43) on the body,
                ParryShock behind the body
  wolf leader   slot3 Melee/Bite @first hit (10,-21) (Bite only)
  slimes        slot3 Charge/LaunchDust @phase Launch (-7,0) back, slot4 Charge/StopDust @phase Land (7,0) back (not attached)
  archers       Shot/Release at the shot (12,-11) goblin, (19,-23) orc / golem
  goblin        no windup glint (not in the review) -> slot3 cleared (slash / trail stay on the art contact timing)
"""
import json
import os
import shutil
import sys
import time
from itertools import accumulate
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, lit  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[RecipeFX]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
AS = P / 'ArtSource/Characters/Enemies'
ART = '/Game/Game/Art/Characters/Enemies/'
D = json.loads((P / 'Saved/EnemyAnimRun/balance_apply.json').read_text(encoding='utf-8'))
CAT = {c['id']: c for c in json.loads((AS / 'Production/Enemy_Animation_Review_Catalog.json').read_text(encoding='utf-8'))['animations']}
REL = ['Ch1/BP_Goblin', 'Ch2/BP_Ork', 'Ch3/BP_StoneGolem', 'Ch3/BP_GiantStoneGolem', 'Ch1/BP_Boss_Wolf', 'Ch1/BP_Blue_Slime',
       'Ch2/BP_Green_Slime', 'Ch3/BP_purple_Slime']
bk = P / ('Saved/RecipeFXBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in REL:
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
out = []


def clip_time(actor, body, rel, aid, mark):
    c = CAT[f'{actor}/{body}']
    starts = [0, *accumulate(c['ms'])]
    key = c['release'] if c['release'] is not None else (c['hits'][0] if c['hits'] else len(c['ms']) - 1)
    if isinstance(mark, int):
        f = mark
    elif mark == 'hits':
        f = c['hits'][0]
    elif mark.startswith('phase:'):
        f = next(p['start'] for p in c['phases'] if p['name'] == mark[6:])
    else:
        f = key
    w = float(D['attacks'][rel][aid]['WindupSeconds'])
    return round(starts[f] * w / max(starts[key], 1), 3)


def manifest(folder):
    return json.loads((AS / folder / 'Current_Manifest.json').read_text(encoding='utf-8'))


def place(fb_path, folder, offset):
    """move the FX sprite pivots so the clip pivot lands at `offset` (px, R facing) from the body pivot."""
    m = manifest(folder)
    dx, dy = offset
    n = 0
    for d in ('R', 'L', ''):
        f = u.load_asset(ART + fb_path + ('_' + d if d else ''))
        if not f:
            continue
        base = ((m.get('pivot_by_direction') or {}).get(d) if d else None) or m.get('pivot')
        x = base[0] + dx if d == 'L' else base[0] - dx
        for k in f.get_editor_property('key_frames'):
            s = k.get_editor_property('sprite')
            s.set_editor_property('custom_pivot_point', u.Vector2D(x, base[1] - dy))
            need(A.save_loaded_asset(s, False), s.get_name())
        n += 1
    need(n, 'flipbook ' + fb_path)


def lr(p):
    return u.load_asset(ART + p + '_R'), u.load_asset(ART + p + '_L')


def one(p):
    a = u.load_asset(ART + p)
    need(a, p)
    return a


def slots(rel, values):
    bp = bb.load(BPS + rel)
    cdo = u.get_default_object(B.generated_class(bp))
    for k, v in values.items():
        cdo.set_editor_property(k, v)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel)
    need(A.save_loaded_asset(bp, False), 'save ' + rel)


# orc warrior
rel, actor = 'Ch2/BP_Ork', 'Ch2/OrcWarrior'
place('Ch2/OrcWarrior/FX/FB_OrcWarrior_AxeSlash', 'Ch2/OrcWarrior/Effects/Melee/Slash', (0, 0))
place('Ch2/OrcWarrior/FX/FB_OrcWarrior_AxeWindup', 'Ch2/OrcWarrior/Effects/Melee/Windup', (15, -49))
r, l = lr('Ch2/OrcWarrior/FX/FB_OrcWarrior_AxeSlash')
w = one('Ch2/OrcWarrior/FX/FB_OrcWarrior_AxeWindup')
t3, t4 = clip_time(actor, 'Attack', rel, 'Combo', 21), clip_time(actor, 'Attack', rel, 'Combo', 13)
slots(rel, {'AttackFX3R': r, 'AttackFX3L': l, 'AttackFX3Delay': t3, 'AttackFX3Depth': -0.4,
            'AttackFX4R': w, 'AttackFX4L': w, 'AttackFX4Delay': t4, 'AttackFX4Depth': 0.4})
out.append(f'orc slash {t3}s windup {t4}s')
# stone golem
rel, actor = 'Ch3/BP_StoneGolem', 'Ch3/GolemKnight'
place('Ch3/GolemKnight/FX/FB_GolemKnight_KnightSlash', 'Ch3/GolemKnight/Effects/Melee/Slash', (0, 0))
r, l = lr('Ch3/GolemKnight/FX/FB_GolemKnight_KnightSlash')
t3 = clip_time(actor, 'Attack', rel, 'Slash', 21)
slots(rel, {'AttackFX3R': r, 'AttackFX3L': l, 'AttackFX3Delay': t3, 'AttackFX3Depth': -0.4})
out.append(f'golem slash {t3}s')
# giant golem
rel, actor = 'Ch3/BP_GiantStoneGolem', 'Ch3/GiantGolemKnight'
place('Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_GiantSlash', 'Ch3/GiantGolemKnight/Effects/Melee/Slash', (0, 0))
place('Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_GreatSwordWindup', 'Ch3/GiantGolemKnight/Effects/Melee/Windup', (19, -50))
place('Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_ShieldShock', 'Ch3/GiantGolemKnight/Effects/Guard/ParryShock', (0, 0))
r, l = lr('Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_GiantSlash')
w = one('Ch3/GiantGolemKnight/FX/FB_GiantGolemKnight_GreatSwordWindup')
t3, t4 = clip_time(actor, 'Attack', rel, 'Slash', 23), clip_time(actor, 'Attack', rel, 'Slash', 15)
slots(rel, {'AttackFX3R': r, 'AttackFX3L': l, 'AttackFX3Delay': t3, 'AttackFX3Depth': -0.4,
            'AttackFX4R': w, 'AttackFX4L': w, 'AttackFX4Delay': t4, 'AttackFX4Depth': 0.4})
gg = bb.load(BPS + rel)
for gr in B.list_graphs(gg):
    for n in G.get_graph_editor(gr).list_all_nodes():
        tt = bb.title(n).replace(' ', '')
        if 'SpawnBodyFX' in tt and 'BlockFlash' in str(bb.pin(n, 'StartFB').get_pin_value()):
            lit(n, 'OffsetX', 5 * 3.125)
            lit(n, 'OffsetY', 43 * 3.125)
        if 'PlayAttackFX' in tt and 'ShieldShock' in str(bb.pin(n, 'Right').get_pin_value()):
            lit(n, 'Depth', -0.4)
bb.check_pending()
B.compile_blueprint(gg)
need(not bb.errors(gg) and A.save_loaded_asset(gg, False), 'giant save')
out.append(f'giant slash {t3}s windup {t4}s, block flash / parry shock placed')
# wolf leader bite
rel, actor = 'Ch1/BP_Boss_Wolf', 'Ch1/WolfLeader'
place('Ch1/WolfLeader/FX/FB_WolfLeader_BossBite', 'Ch1/WolfLeader/Effects/Melee/Bite', (10, -21))
t3 = clip_time(actor, 'BiteCombo', rel, 'Bite', 'hits')
slots(rel, {'AttackFX3Delay': t3, 'AttackFX3Depth': 0.4})
out.append(f'wolf leader bite {t3}s')
# slimes
for rel, actor, name in (('Ch1/BP_Blue_Slime', 'Ch1/BlueSlime', 'BlueSlime'), ('Ch2/BP_Green_Slime', 'Ch2/GreenSlime', 'GreenSlime'),
                         ('Ch3/BP_purple_Slime', 'Ch3/PurpleSlime', 'PurpleSlime')):
    place(f'{actor}/FX/FB_{name}_LaunchDust', f'{actor}/Effects/Charge/LaunchDust', (-7, 0))
    place(f'{actor}/FX/FB_{name}_StopDust', f'{actor}/Effects/Charge/StopDust', (7, 0))
    t3 = clip_time(actor, 'Charge', rel, 'Dash', 'phase:Launch')
    t4 = clip_time(actor, 'Charge', rel, 'Dash', 'phase:Land')
    slots(rel, {'AttackFX3Delay': t3, 'AttackFX3Depth': -0.4, 'AttackFX4Delay': t4, 'AttackFX4Depth': -0.4})
    out.append(f'{name} dust {t3}/{t4}s')
# archers (flash at the shot)
for actor, name, off in (('Ch1/GoblinArcher', 'GoblinArcher', (12, -11)), ('Ch2/OrcArcher', 'OrcArcher', (19, -23)),
                         ('Ch3/GolemArcher', 'GolemArcher', (19, -23))):
    place(f'{actor}/FX/FB_{name}_ShotFlash', f'{actor}/Effects/Shot/Release', off)
out.append('archer flash placed')
# goblin: no windup glint in the review
slots('Ch1/BP_Goblin', {'AttackFX3R': None, 'AttackFX3L': None})
out.append('goblin glint removed')
u.log_warning('[RecipeFX] ' + ' | '.join(out) + f' backup {bk}')
