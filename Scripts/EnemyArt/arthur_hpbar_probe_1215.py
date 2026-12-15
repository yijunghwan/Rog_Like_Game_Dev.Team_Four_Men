"""2026-12-15 read-only: Arthur phase-2 health bar ratio vs real HP (user: P2 bar looks empty but needs many more hits)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS
import unreal as u
W = lambda s: u.log_warning('[AHB] ' + s)
bp = bb.load(BPS + 'Final/BP_Boss_Arthur')
cdo = u.get_default_object(B.generated_class(bp))
for p in ('Phase2HpRatio', 'Phase2GroggyTime', 'bPhase2'):
    try: W(f'{p} = {cdo.get_editor_property(p)}')
    except Exception as e: W(f'{p} err')
objs = list(cdo.get_components_by_class(u.ActorComponent))
SDS = u.get_engine_subsystem(u.SubobjectDataSubsystem); BFL = u.SubobjectDataBlueprintFunctionLibrary
for h in SDS.k2_gather_subobject_data_for_blueprint(bp):
    o = BFL.get_object(BFL.get_data(h))
    if o: objs.append(o)
for c in objs:
    if 'HealthBar' in c.get_class().get_name():
        for p in ('HealthBarProfile', 'PhaseProfile', 'bShowEnemyHealthBar'):
            v = c.get_editor_property(p)
            if hasattr(v, 'get_editor_property'):
                W(f'{c.get_name()}.{p} = {v.get_path_name()} min={v.get_editor_property("HealthDisplayMinPercent")} max={v.get_editor_property("HealthDisplayMaxPercent")}')
            else: W(f'{c.get_name()}.{p} = {v}')
    if 'Health' in c.get_class().get_name() and 'Bar' not in c.get_class().get_name():
        for p in ('MaxHealth', 'DefaultMaxHealth', 'StartingHealth'):
            try: W(f'{c.get_name()}.{p} = {c.get_editor_property(p)}')
            except Exception: pass
    try:
        d = c.get_editor_property('BaseStats'); W(f'{c.get_name()} MAX_HEALTH={d.get(u.ARStatType.MAX_HEALTH)} DR={d.get(u.ARStatType.OVERALL_DAMAGE_REDUCTION)} EVA={d.get(u.ARStatType.EVASION)} PDEF={d.get(u.ARStatType.PHYSICAL_DEFENSE)}')
    except Exception: pass
# graph: anything touching health / max health / damage reduction / heal
keys = ('Heal', 'Health', 'DamageReduction', 'Restore', 'Invul', 'StatModifier')
for gr in B.list_graphs(bp):
    for n in G.get_graph_editor(gr).list_all_nodes():
        t = bb.title(n).replace('\n', ' ')
        if any(k in t for k in keys):
            vals = {str(p.get_pin_name()): str(p.get_pin_value()) for p in n.list_all_pins() if str(p.get_pin_value()) not in ('', 'None', 'false', '0.0', '0')}
            W(f'{gr.get_name()} | {t[:70]} | {dict(list(vals.items())[:8])}')
W('DONE')
