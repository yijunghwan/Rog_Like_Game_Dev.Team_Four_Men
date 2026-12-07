"""Unreal Editor Python (headless), 2026-12-04 user '밸런스 표대로 적용해봐' (pasted '록라 1차 밸런스 표') + answers:
 '공격력은 100으로 두고 계수로 데미지 결정을 한다', boss coefficients / 10, wolf bite 0.125, fire defense 0 (wind coef and
 elite placement counts unchanged).
Common: AttackPower 100 for every attacking enemy (bosses too), MoveSpeed 300 unless the table gives one, FireDefense 0.
Boss groggy = max HP / 3 (core: none). '강인함' = StaggerResistance; '경직 면역' = StaggerComponent bCanBeStaggered false.
Mob attack coefficients / attributes from the table; slime ground pools 0.05 magic (the SpawnGroundZone literal).
Bosses: every Attacks AttackPowerCoef and boss coefficient variable / 10 (BleedCoef, FireBurnCoef, CurseDamageCoef,
TornadoDamageCoef, LaserCoef, SlashCoef, BeamCoef). Arthur: HP / defenses not in the table - kept.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Balance1]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/Balance1Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
S = u.ARStatType
ATTR = {'Physical': u.ARDamageAttribute.PHYSICAL, 'Magic': u.ARDamageAttribute.MAGIC}
# rel: (HP, PhysDef, MagicDef, MoveSpeed, StaggerRes or 'immune', Groggy or None)
STATS = {
    'Ch1/BP_Goblin': (150, 0, 0, 300, 9, None),
    'Ch1/BP_Goblin_Archer': (100, 0, 0, 300, 0, None),
    'Ch1/BP_Blue_Slime': (100, 0, 0, 300, 0, None),
    'Ch1/BP_Wolf': (250, 25, 25, 400, 29, None),
    'Ch1/BP_Boss_Wolf': (1500, 50, 40, 550, 'immune', 500),
    'Ch2/BP_Ork': (450, 20, 20, 350, 19, None),
    'Ch2/BP_Ork_Archer': (350, 0, 0, 300, 9, None),
    'Ch2/BP_Green_Slime': (300, 0, 0, 300, 9, None),
    'Ch2/BP_Ork_Shaman': (750, 25, 30, 300, 29, None),
    'Ch2/BP_Boss_OrkLord': (5250, 50, 60, 350, 'immune', 1750),
    'Ch3/BP_StoneGolem': (1300, 50, 25, 350, 29, None),
    'Ch3/BP_Golem_Archer': (1000, 25, 50, 350, 19, None),
    'Ch3/BP_purple_Slime': (1000, 0, 0, 300, 19, None),
    'Ch3/BP_GiantStoneGolem': (2300, 50, 75, 300, 'immune', None),
    'Ch3/BP_Boss_DungeonCore': (20000, 100, 100, None, 'immune', 0),
    'Final/BP_Boss_Arthur': (None, None, None, None, 'immune', 'third'),
}
# mob attack coefficients (AttackId: (coef, attribute or None))
ATK = {
    'Ch1/BP_Goblin': {'Slash': (0.1, None)},
    'Ch1/BP_Goblin_Archer': {'Shoot': (0.1, None)},
    'Ch1/BP_Blue_Slime': {'Dash': (0.1, 'Magic')},
    'Ch1/BP_Wolf': {'Leap': (0.15, None), 'Slash': (0.125, None)},
    'Ch2/BP_Ork': {'Combo': (0.2, None)},
    'Ch2/BP_Ork_Archer': {'Shoot': (0.2, None)},
    'Ch2/BP_Green_Slime': {'Dash': (0.15, 'Magic')},
    'Ch2/BP_Ork_Shaman': {'Water': (0.2, 'Magic'), 'Lightning': (0.3, 'Magic'), 'Fire': (0.2, None)},
    'Ch3/BP_StoneGolem': {'Slash': (0.3, None)},
    'Ch3/BP_Golem_Archer': {'Shoot': (0.2, None)},
    'Ch3/BP_purple_Slime': {'Dash': (0.25, 'Magic')},
    'Ch3/BP_GiantStoneGolem': {'Slash': (0.4, None), 'Guard': (0.0, None)},
}
MOB_VARS = {'Ch2/BP_Ork_Shaman': {'FireballBurnCoef': 0.04}}
POOLS = {'Ch2/BP_Green_Slime': 0.05, 'Ch3/BP_purple_Slime': 0.05}
BOSS_VARS = {'Ch1/BP_Boss_Wolf': ['BleedCoef'], 'Ch2/BP_Boss_OrkLord': ['FireBurnCoef', 'CurseDamageCoef', 'TornadoDamageCoef'],
             'Ch3/BP_Boss_DungeonCore': ['LaserCoef'], 'Final/BP_Boss_Arthur': ['SlashCoef', 'BeamCoef']}
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '') if bb.title(n) else ''
done = []
for rel, (hp, pd, md, ms, sr, gr) in STATS.items():
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = bb.load(BPS + rel)
    c = u.get_default_object(B.generated_class(bp))
    sc = c.get_editor_property('stats_component')
    base = dict(sc.get_editor_property('BaseStats'))
    old = {k: base.get(k) for k in (S.MAX_HEALTH, S.ATTACK_POWER, S.PHYSICAL_DEFENSE, S.MAGIC_DEFENSE, S.FIRE_DEFENSE, S.MOVE_SPEED,
                                     S.STAGGER_RESISTANCE, S.MAX_GROGGY)}
    if hp is not None:
        base[S.MAX_HEALTH] = float(hp)
    base[S.ATTACK_POWER] = 100.0
    if pd is not None:
        base[S.PHYSICAL_DEFENSE] = float(pd)
    if md is not None:
        base[S.MAGIC_DEFENSE] = float(md)
    base[S.FIRE_DEFENSE] = 0.0
    if ms is not None:
        base[S.MOVE_SPEED] = float(ms)
    if sr != 'immune':
        base[S.STAGGER_RESISTANCE] = float(sr)
    if gr == 'third':
        base[S.MAX_GROGGY] = round(base[S.MAX_HEALTH] / 3.0)
    elif gr is not None:
        base[S.MAX_GROGGY] = float(gr)
    sc.set_editor_property('BaseStats', base)
    if sr == 'immune':
        sg = c.get_editor_property('stagger_component')
        if sg.get_editor_property('bCanBeStaggered'):
            sg.set_editor_property('bCanBeStaggered', False)
            done.append(rel + ' bCanBeStaggered -> False')
    new = {str(k).split('.')[-1]: base.get(k) for k in old}
    done.append(rel + ' ' + str({str(k).split('.')[-1]: v for k, v in old.items()}) + ' -> ' + str(new))
    atk = list(c.get_editor_property('Attacks'))
    boss = 'Boss' in rel
    for a in atk:
        aid = str(a.get_editor_property('AttackId'))
        oc = a.get_editor_property('AttackPowerCoef')
        if boss:
            a.set_editor_property('AttackPowerCoef', round(oc / 10.0, 4))
            done.append(f'  {aid} coef {oc} -> {round(oc / 10.0, 4)}')
        elif aid in ATK.get(rel, {}):
            cf, at = ATK[rel][aid]
            a.set_editor_property('AttackPowerCoef', cf)
            if at:
                a.set_editor_property('DamageAttribute', ATTR[at])
            done.append(f'  {aid} coef {oc} -> {cf}' + (f' {at}' if at else ''))
        else:
            done.append(f'  {aid} coef {oc} (not in table, kept)')
    c.set_editor_property('Attacks', atk)
    for v in BOSS_VARS.get(rel, []):
        ov = c.get_editor_property(v)
        c.set_editor_property(v, round(ov / 10.0, 4))
        done.append(f'  {v} {ov} -> {round(ov / 10.0, 4)}')
    for v, nv in MOB_VARS.get(rel, {}).items():
        ov = c.get_editor_property(v)
        c.set_editor_property(v, nv)
        done.append(f'  {v} {ov} -> {nv}')
    if rel in POOLS:
        ev = G.get_graph_editor(B.find_event_graph(bp))
        zs = [n for n in ev.list_all_nodes() if t(n) == 'SpawnGroundZone']
        need(len(zs) == 1, rel + ' pool node ' + str(len(zs)))
        bb.lit(zs[0], 'DamageCoef', POOLS[rel])
        bb.lit(zs[0], 'DamageAttribute', 'Magic')
        done.append(f'  pool DamageCoef -> {POOLS[rel]} Magic')
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
done.append('backup ' + str(bk))
u.log_warning('[Balance1] DONE\n' + '\n'.join(done))
