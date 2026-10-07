import sys,json,re
from pathlib import Path
import unreal
ROOT=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(ROOT/'Scripts/Relics'))
import create_relic_sets as s
s.base.CHECK_ONLY=True;s.base.preflight();s.main();runtime_count=0
for row in s.base.ROWS:
 row.update(s.base.relic_paths(row));item=s.base.load(row['definition_asset'],unreal.ARItemDefinition);texture=s.base.icon(row)
 assert item.get_editor_property('item_id')==row['item_id'],row['id']
 assert str(item.get_editor_property('short_description'))==row.get('short_description',row['effect']),row['id']
 labels=['Relic.Catalogue.132','Relic.'+row['id'],row['tier']]+(['Set.'+row['set']] if row['set']!='없음' else [])
 assert list(item.get_editor_property('additional_tags'))==labels,row['id']
 assert item.get_editor_property('icon')==texture,row['id']
 path=row.get('runtime_asset')
 if path and s.base.ASSETS.does_asset_exist(path):
  bp=s.base.load(path,unreal.Blueprint);assert s.B.compile_blueprint(bp),row['id'];assert item.get_editor_property('runtime_behavior_class')==s.B.generated_class(bp),row['id'];runtime_count+=1
 else:assert item.get_editor_property('runtime_behavior_class')==unreal.ARLoadoutItemInstance.static_class(),row['id']
 s.base.pickup(row,item,s.base.sprite(row,texture))
assets=[f for folder in ['Content/Game/Objects/Items/Relics','Content/Game/Art/Items/Relics'] for f in (ROOT/folder).rglob('*.uasset') if re.search(r'N[0-9]{3}(?:_Projectile|_Area|_Set(?:Context|_Projectile)?)?\.uasset$',f.name)]
assert len(assets)==676,len(assets);assert runtime_count==124,runtime_count
for sid,actor in s.ACTORS.items():
 assert s.B.compile_blueprint(actor),sid
 defaults=unreal.get_default_object(s.B.generated_class(actor));assert len(defaults.get_editor_property('MemberDefinitions'))==len(s.SETS[sid]),sid
 if sid=='S04':assert s.base.ASSETS.get_metadata_tag(actor,'SetChainExcludeOriginal')=='1';assert not any('DebugBranches' in str(p.get_pin_name()) for n in s.G.get_graph_editor_by_name(actor,'HandleSetHit').list_all_nodes() for p in n.list_all_pins())
(ROOT/'Saved/Relics/sets_reload_all.json').write_text(json.dumps({'success':True,'relics':132,'runtime':124,'data_only':8,'assets':676,'set_stages':24,'catalogue_valid':True},indent=2),encoding='utf-8')
