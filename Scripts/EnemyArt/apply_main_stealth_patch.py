"""Unreal Editor Python (editor closed), 2026-12-01 merge of main 0.9.0 into hhc: BP_EnemyBase kept the hhc version, so the
main stealth branch (Scripts/Relics/patch_enemy_stealth_v6.py) is re-applied on top. That script finds the hub getter by the
Korean menu name '월드서브시스템|GetARRelicCombatHub', which does not resolve in this commandlet; this wrapper looks the action
name up in the available node list and runs the original script with only that name replaced.
"""
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
src = (P / 'Scripts/Relics/patch_enemy_stealth_v6.py').read_text(encoding='utf-8')
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase')
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'RefreshTarget')
names = [str(s) for s in g.list_available_nodes([])]
hits = sorted([s for s in names if s.replace(' ', '').endswith('|GetARRelicCombatHub') or s.replace(' ', '').endswith('|GetRelicCombatHub')], key=len)
u.log_warning('[StealthWrap] all hub ' + ' | '.join([s for s in names if 'RelicCombatHub' in s.replace(' ', '') and not s.startswith('Class|')][:10]))
u.log_warning('[StealthWrap] candidates ' + ' | '.join(hits[:8]))
if not hits:
    raise RuntimeError('hub getter action not found')
old = "'월드서브시스템|GetARRelicCombatHub'"
if old not in src:
    raise RuntimeError('original action name not in script')
exec(compile(src.replace(old, repr(hits[0])), 'patch_enemy_stealth_v6.py', 'exec'), {'__name__': '__main__'})
