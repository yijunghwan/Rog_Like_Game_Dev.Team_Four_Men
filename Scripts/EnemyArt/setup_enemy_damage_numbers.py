"""Unreal Editor Python (editor closed): damage numbers on every enemy (2026-11-19, user '피해 받으면 데미지 표기되게 하는거
만들었다는데 몬스터에 다 적용해줘').

Uses the existing common component UARDamageNumberComponent ('피해 숫자 표시', Presentation, made by the weapon/presentation
owner, no C++ change). Added once to Base/BP_EnemyBase (all enemies inherit it) with Profile = Foundation/Data/DA_CombatPresentation.
Height / MaximumNumbers stay at the component defaults (55 cm, 32). Enemy BPs that already own one are reported and skipped.
Report: Saved/EnemyDamageNumbers_<time>/report.json
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[DamageNumbers]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
L = u.SubobjectDataBlueprintFunctionLibrary
out_dir = P / ('Saved/EnemyDamageNumbers_' + time.strftime('%Y%m%d_%H%M%S'))
out_dir.mkdir(parents=True, exist_ok=True)
BASE_FILE = P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.uasset'
shutil.copy2(BASE_FILE, out_dir)
profile = u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation.DA_CombatPresentation')
need(profile, 'DA_CombatPresentation')
COMP = u.ARDamageNumberComponent


def number_comps(bp):
    found = []
    for h in S.k2_gather_subobject_data_for_blueprint(bp):
        d = L.get_data(h)
        o = L.get_associated_object(d)
        if isinstance(o, COMP):
            found.append((str(L.get_variable_name(d)), L.is_inherited_component(d) if hasattr(L, 'is_inherited_component') else None))
    return found


enemy_paths = [p for p in A.list_assets(BPS, recursive=True, include_folder=False) if p.split('.')[-1].startswith('BP_')]
base = bb.load(BPS + 'Base/BP_EnemyBase')
base_cls = B.generated_class(base)
report = {'already': {}, 'enemies': [], 'not_enemy_children': []}
for p in enemy_paths:
    bp = u.load_asset(p)
    if not isinstance(bp, u.Blueprint):
        continue
    gc = B.generated_class(bp)
    if gc != base_cls and not u.MathLibrary.class_is_child_of(gc, base_cls):
        report['not_enemy_children'].append(p)
        continue
    have = number_comps(bp)
    if have:
        report['already'][p] = have
# targets: the enemy parent + damageable actors that are not enemy children (totem has its own HP, user '몬스터에 다 적용')
TARGETS = ['Base/BP_EnemyBase', 'Ch2/BP_OrkTotem']
added = []
for rel in TARGETS:
    bp = bb.load(BPS + rel)
    if number_comps(bp):
        continue  # re-run safe
    pre = [p for p in report['already'] if (BPS + rel) in p]
    need(not pre, rel + ' already has one')
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', out_dir)
    handles = S.k2_gather_subobject_data_for_blueprint(bp)
    h, why = S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=handles[0], new_class=COMP, blueprint_context=bp))
    need(not str(why), rel + ' add component: ' + str(why))
    S.rename_subobject(h, u.Text('DamageNumber'))
    tmpl = L.get_associated_object(L.get_data(h))
    tmpl.set_editor_property('Profile', profile)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)
    added.append(rel)
report['added_now'] = added

errs = {}
for p in enemy_paths:
    bp = u.load_asset(p)
    if not isinstance(bp, u.Blueprint) or p in report['not_enemy_children']:
        continue
    B.compile_blueprint(bp)
    e = bb.errors(bp)
    if e:
        errs[p] = e
    report['enemies'].append({'bp': p.split('.')[0], 'number_components': [c[0] for c in number_comps(bp)]})
report['compile_errors'] = errs
report['totem_number_components'] = [c[0] for c in number_comps(bb.load(BPS + 'Ch2/BP_OrkTotem'))]
report['profile'] = profile.get_path_name()
(out_dir / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
u.log_warning(f'[DamageNumbers] done enemies={len(report["enemies"])} already={len(report["already"])} '
              f'non_children={len(report["not_enemy_children"])} errors={len(errs)} -> {out_dir}')
