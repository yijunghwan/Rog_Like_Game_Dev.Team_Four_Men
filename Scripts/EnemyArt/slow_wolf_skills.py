"""Unreal Editor Python (editor closed), 2026-11-26 user '늑대도 스킬 자체 속도 아주 조금만 느리게'.
Wolf leader skill speeds x0.9: every BP_Boss_Wolf float variable whose name ends in 'Speed' (dash / leap / lunge ...; the roar
buff percents and Excel ComboLungeSpeed excluded - that one is set in Excel), and the shockwave projectile BP_WolfSlash speed.
Values before / after are logged.
"""
import unreal as u

B = u.BlueprintEditorLibrary
A = u.EditorAssetLibrary
R = '/Game/Game/Objects/Characters/Enemies/Blueprints/'
out = []
wolf = u.load_asset(R + 'Ch1/BP_Boss_Wolf')
c = u.get_default_object(B.generated_class(wolf))
names = set()
for bp_ in (wolf, u.load_asset(R + 'Base/BP_BossBase'), u.load_asset(R + 'Base/BP_EnemyBase')):
    names |= {str(v).split('.')[-1] for v in B.list_member_variable_names(bp_)}
for n in sorted(names):
    if not n.endswith('Speed') or n in ('ComboLungeSpeed',) or 'Percent' in n:
        continue
    try:
        v = c.get_editor_property(n)
    except Exception:
        continue
    if isinstance(v, float) and v > 0:
        c.set_editor_property(n, round(v * 0.9, 1))
        out.append(f'{n} {v} -> {round(v * 0.9, 1)}')
B.compile_blueprint(wolf)
assert A.save_loaded_asset(wolf, False)
ws = u.load_asset(R + 'Base/BP_WolfSlash')
wc = u.get_default_object(B.generated_class(ws))
v = wc.get_editor_property('speed')
wc.set_editor_property('speed', round(v * 0.9, 1))
B.compile_blueprint(ws)
assert A.save_loaded_asset(ws, False)
out.append(f'BP_WolfSlash speed {v} -> {round(v * 0.9, 1)}')
u.log_warning('[WolfSlow] ' + ' | '.join(out))
