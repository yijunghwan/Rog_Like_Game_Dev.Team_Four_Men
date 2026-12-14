"""Read-only probe (2026-12-09): playback volume of non-enemy effects. For every asset that references a non-enemy SFX SoundWave,
walk the object (Blueprint CDO + its components, data assets) and collect FARPresentationSound / FARRelicSound (Sound, Volume) and
the relic table MasterVolume. Output Saved/SfxLoud/cuevol.json {sound path: [volumes]}."""
import json
from pathlib import Path
import unreal as u
P = Path(u.Paths.project_dir()).resolve()
meta = json.loads((P / 'Saved/SfxLoud/meta.json').read_text(encoding='utf-8'))
ar = u.AssetRegistryHelpers.get_asset_registry()
opt = u.AssetRegistryDependencyOptions(True, True, True, True, True)
found = {}
seen = set()


def walk(v, mult, depth):
    if depth > 6 or v is None:
        return
    if isinstance(v, (list, tuple, u.Array)):
        for x in v:
            walk(x, mult, depth + 1)
        return
    if isinstance(v, (dict, u.Map)):
        for x in v.values():
            walk(x, mult, depth + 1)
        return
    if isinstance(v, u.StructBase):
        nm = type(v).__name__
        if nm in ('ARPresentationSound', 'ARRelicSound'):
            s = v.get_editor_property('sound')
            if s:
                found.setdefault(s.get_path_name().split('.')[0], []).append(round(v.get_editor_property('volume') * mult, 3))
            return
        for a in dir(v):
            if a.startswith('_'):
                continue
            try:
                walk(v.get_editor_property(a), mult, depth + 1)
            except Exception:
                pass
        return
    if isinstance(v, u.Object) and not isinstance(v, (u.SoundBase, u.Texture, u.PaperSprite, u.PaperFlipbook, u.Material,
                                                       u.MaterialInterface, u.Blueprint, u.Class)):
        key = v.get_path_name()
        if key in seen:
            return
        seen.add(key)
        m = mult
        if type(v).__name__ == 'ARRelicSoundTable':
            m = mult * v.get_editor_property('master_volume')
        for a in dir(v):
            if a.startswith('_'):
                continue
            try:
                x = v.get_editor_property(a)
            except Exception:
                continue
            if isinstance(x, u.Object) and not x.get_path_name().startswith(key.split('.')[0]):
                if type(x).__name__ != 'ARRelicSoundTable':
                    continue
            walk(x, m, depth + 1)


refs = set()
for k in meta:
    if k.startswith('#') or '/Audio/Enemies/' in k:
        continue
    for r in ar.get_referencers(u.Name(k), opt) or []:
        refs.add(str(r))
for r in sorted(refs):
    a = u.load_asset(r)
    if a is None:
        continue
    if isinstance(a, u.Blueprint):
        cdo = u.get_default_object(a.generated_class())
        walk(cdo, 1.0, 0)
        for c in (cdo.get_components_by_class(u.ActorComponent) if isinstance(cdo, u.Actor) else []):
            walk(c, 1.0, 0)
    else:
        walk(a, 1.0, 0)
(P / 'Saved/SfxLoud/cuevol.json').write_text(json.dumps({'refs': sorted(refs), 'vol': found}, ensure_ascii=False, indent=0), encoding='utf-8')
u.log_warning(f'[CueVol] DONE refs {len(refs)} sounds {len(found)}')
