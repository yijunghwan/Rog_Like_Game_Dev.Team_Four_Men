"""Read-only probe (2026-12-09): every Blueprint PlaySound/SpawnSound node -> sound + VolumeMultiplier pin; relic sound table
volumes. Output Saved/SfxLoud/play.json."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, G
import unreal as u
P = Path(u.Paths.project_dir()).resolve()
out = {'nodes': [], 'relic': []}
ar = u.AssetRegistryHelpers.get_asset_registry()
for ad in ar.get_assets_by_path('/Game/Game', recursive=True):
    if str(ad.asset_class_path.asset_name) != 'Blueprint':
        continue
    try:
        bp = ad.get_asset()
        for gr in B.list_graphs(bp):
            for n in G.get_graph_editor(gr).list_all_nodes():
                tt = (bb.title(n) or '').replace(' ', '')
                if not ('Sound' in tt and ('Play' in tt or 'Spawn' in tt)):
                    continue
                d = {'bp': str(ad.package_name), 'node': tt.splitlines()[0]}
                for p in n.list_all_pins():
                    pn = str(p.get_pin_name())
                    if pn in ('Sound', 'VolumeMultiplier', 'AttenuationSettings'):
                        d[pn] = (p.get_default_object_path() if hasattr(p, 'get_default_object_path') else '') or p.get_pin_value()
                        d[pn + '_linked'] = len(p.list_connected_pins()) > 0
                out['nodes'].append(d)
    except Exception as e:
        out['nodes'].append({'bp': str(ad.package_name), 'err': str(e)[:100]})
t = u.load_asset('/Game/Game/Objects/Items/Relics/Presentation/Audio/DA_RelicSounds.DA_RelicSounds')
m = t.get_editor_property('MasterVolume') if t else 1.0
for k, v in (t.get_editor_property('Sounds').items() if t else []):
    snd = v.get_editor_property('Sound')
    out['relic'].append({'id': str(k), 'sound': snd.get_path_name() if snd else None, 'vol': v.get_editor_property('Volume') * m})
(P / 'Saved/SfxLoud/play.json').write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding='utf-8')
u.log_warning(f"[SfxPlay] DONE {len(out['nodes'])} nodes {len(out['relic'])} tables")
