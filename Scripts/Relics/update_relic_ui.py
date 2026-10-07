"""Update relic DA short text/cooldown clocks; preserve every other authored field."""
import json,re,sys
from pathlib import Path
import unreal

ROOT=Path(unreal.Paths.project_dir()).resolve()
OUT=ROOT/'Saved/Relics/ui_cooldown_20261007'
OUT.mkdir(parents=True,exist_ok=True)
MANIFEST=json.loads((ROOT/'Scripts/Relics/relic_manifest.json').read_text(encoding='utf-8'))
ROWS=MANIFEST['relics']
FIELDS=['item_type_tag','item_id','additional_tags','display_name','detailed_description','icon',
        'runtime_behavior_class','default_stat_modifiers','ui_state_display_definitions',
        'evolution_group_id','evolution_stage','next_evolution_candidates']

def stable(value):
    if isinstance(value,(list,tuple)):return [stable(v) for v in value]
    if isinstance(value,unreal.Object):return value.get_path_name()
    if hasattr(value,'export_text'):return value.export_text()
    return str(value)

def read(asset):
    skills=asset.get_editor_property('skill_definitions')
    return dict(path=asset.get_path_name().split('.')[0],name=str(asset.get_editor_property('display_name')),
                short=str(asset.get_editor_property('short_description')),
                fields={p:stable(asset.get_editor_property(p)) for p in FIELDS},
                skills=[s.export_text() for s in skills],
                cooldown_groups=[str(s.cooldown_time_group) for s in skills])

registry=unreal.AssetRegistryHelpers.get_asset_registry()
registry.search_all_assets(synchronous_search=True)
assets=[]
for data in registry.get_assets_by_class(unreal.TopLevelAssetPath('/Script/Action_RogueLike','ARItemDefinition'),True):
    a=data.get_asset()
    if a.item_type_tag.export_text() in ['(TagName="Item.Type.ActiveRelic")','(TagName="Item.Type.PassiveRelic")']:assets.append(a)
assets.sort(key=lambda a:a.get_path_name())
current=[read(a) for a in assets]
before=OUT/'before.json'
if '--apply' not in sys.argv and '--check' not in sys.argv:
    if before.exists():raise RuntimeError('Baseline exists; use --apply/--check')
    before.write_text(json.dumps(current,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('RELIC_UI_INSPECT '+str(len(current))+' definitions')
else:
    baseline={r['path']:r for r in json.loads(before.read_text(encoding='utf-8'))}
    desired={r['definition_asset']:r['short_description'] for r in ROWS}
    desired.update(MANIFEST.get('extra_relic_short_descriptions',{}))
    if set(desired)!=set(baseline):raise RuntimeError('Short text coverage differs: '+str(set(baseline)^set(desired)))
    changed=[]
    for a,old in zip(assets,current):
        path=old['path'];saved=baseline[path]
        if old['fields']!=saved['fields']:raise RuntimeError('Protected DA fields changed: '+path)
        skills=a.get_editor_property('skill_definitions')
        normalized=lambda text:re.sub(r'CooldownTimeGroup=(?:World|Player)','CooldownTimeGroup=Player',text)
        if [normalized(s) for s in old['skills']]!=[normalized(s) for s in saved['skills']]:raise RuntimeError('Protected skill fields changed: '+path)
        differs=old['short']!=desired[path] or any(s.cooldown_time_group!=unreal.ARTimeGroup.PLAYER for s in skills)
        if '--apply' in sys.argv and differs:
            a.set_editor_property('short_description',desired[path])
            updated=[]
            for s in skills:
                s.set_editor_property('cooldown_time_group',unreal.ARTimeGroup.PLAYER);updated.append(s)
            a.set_editor_property('skill_definitions',updated)
            if not unreal.EditorAssetLibrary.save_loaded_asset(a,only_if_is_dirty=False):raise RuntimeError('Save failed: '+path)
            changed.append(path)
        got=read(a)
        if got['short']!=desired[path] or any(s.cooldown_time_group!=unreal.ARTimeGroup.PLAYER for s in a.skill_definitions):raise RuntimeError('Requested fields differ: '+path+' '+str(got['cooldown_groups']))
        if got['fields']!=saved['fields'] or [normalized(s) for s in got['skills']]!=[normalized(s) for s in saved['skills']]:raise RuntimeError('Unexpected field edit: '+path)
    report=dict(success=True,definitions=len(assets),skills=sum(len(r['skills']) for r in current),changed=changed,
                protected_fields_preserved=True,short_texts=desired)
    (OUT/('apply.json' if '--apply' in sys.argv else 'reload.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('RELIC_UI_VERIFIED '+str(len(assets))+' definitions')
