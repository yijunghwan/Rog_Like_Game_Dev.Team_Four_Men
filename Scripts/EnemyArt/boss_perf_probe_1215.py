"""2026-12-15 read-only: per-BP perf hints for floor 3/4 bosses: tick events, timers (interval/looping), SpawnActor classes,
costly calls (GetAllActors, overlaps, traces, CreateDynamicMaterial, ForEach) and their graph."""
import os, sys, json
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G, BPS
import unreal as u
P = Path(u.Paths.project_dir()).resolve()
RELS = ['Ch3/BP_Boss_DungeonCore', 'Ch3/BP_CoreBlast', 'Ch3/BP_CoreLaser', 'Ch3/BP_CoreManaBullet', 'Final/BP_Boss_Arthur',
        'Final/BP_ArthurBeam', 'Final/BP_ArthurCrescent', 'Final/BP_ArthurRainSword', 'Final/BP_ArthurSword',
        'Base/BP_BossBase', 'Base/BP_EnemyBase', 'Base/BP_EnemyProjectile', 'Base/BP_BossTelegraph', 'Base/BP_EnemyTelegraph',
        'Base/BP_EnemyTelegraphLine', 'Base/BP_BossBulletWave', 'Base/BP_EnemyFX', 'Base/BP_EnemyLoopFX', 'Base/BP_LingerBlast',
        'Base/BP_EnemyHitbox']
KEYS = ('Tick', 'GetAllActors', 'Overlap', 'Trace', 'DynamicMaterial', 'ForEach', 'SetTimer', 'SpawnActor', 'Delay', 'GetActorOfClass',
        'SpawnSound', 'PlaySound', 'Niagara', 'Decal', 'Flipbook')
out = {}
for rel in RELS:
    bp = bb.load(BPS + rel)
    if not bp:
        continue
    cdo = u.get_default_object(B.generated_class(bp))
    info = {'graphs': {}}
    try:
        info['tick_enabled'] = bool(cdo.get_editor_property('primary_actor_tick').get_editor_property('start_with_tick_enabled'))
        info['tick_interval'] = float(cdo.get_editor_property('primary_actor_tick').get_editor_property('tick_interval'))
    except Exception as e:
        info['tick_err'] = str(e)[:80]
    for gr in B.list_graphs(bp):
        rows = []
        for n in G.get_graph_editor(gr).list_all_nodes():
            t = bb.title(n)
            if not any(k.lower() in t.replace(' ', '').lower() for k in KEYS):
                continue
            extra = {}
            for p in n.list_all_pins():
                pn = str(p.get_pin_name())
                if pn in ('Time', 'bLooping', 'Looping', 'Duration', 'Class', 'InitialStartDelay') and not p.list_connected_pins():
                    extra[pn] = str(p.get_pin_value())[-60:]
                elif pn in ('Time', 'Class') and p.list_connected_pins():
                    extra[pn] = '<-' + bb.title(p.list_connected_pins()[0].get_owning_node())[:40]
            rows.append(t[:70] + (' ' + json.dumps(extra, ensure_ascii=False) if extra else ''))
        if rows:
            info['graphs'][gr.get_name()] = rows
    out[rel] = info
(P / 'Saved/BossPerfProbe_1215.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
u.log_warning('[PerfProbe] DONE ' + str(len(out)))
