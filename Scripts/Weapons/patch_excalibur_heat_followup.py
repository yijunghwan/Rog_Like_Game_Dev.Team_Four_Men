"""Only repair blade-base heat coverage and 0..3s torch charge intensity."""
import sys,json,shutil,hashlib,traceback,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
from bp_authoring import *
OUT=P/'Saved/ExcaliburVfxFollowup_20261016';OUT.mkdir(parents=True,exist_ok=True)
targets=['Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset','Content/Game/Art/Items/Weapons/Excalibur/Materials/M_Excalibur_Blade.uasset']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def signature(gr):return sorted(json.dumps({'name':n.get_name(),'class':n.get_class().get_name(),'pins':sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(l.get_owning_node().get_name()+'.'+str(l.get_pin_name()) for l in p.list_connected_pins())) for p in n.list_all_pins())},sort_keys=True) for n in G.get_graph_editor(gr).list_all_nodes())
try:
 need(not (OUT/'patch.json').exists(),'Patch already applied; preserve original receipt')
 protected={str(p):sha(p) for base in ['Source','Config','Content'] for p in (P/base).rglob('*') if p.is_file() and p.relative_to(P).as_posix() not in targets};protected[str(P/'VERSION')]=sha(P/'VERSION')
 for rel in targets:
  dest=OUT/'Before'/rel;dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists():need(sha(dest)==sha(P/rel),'Existing backup differs; do not overwrite '+rel)
  else:shutil.copy2(P/rel,dest)
 asset=bp('Visual');before={gr.get_name():signature(gr) for gr in B.list_graphs(asset)}
 mat=unreal.load_asset(ART+'/Materials/M_Excalibur_Blade');M=unreal.MaterialEditingLibrary
 # Walk connected outputs; the editor expression catalog can contain stale nodes.
 expressions=[];seen=set();pending=[M.get_material_property_input_node(mat,p) for p in [unreal.MaterialProperty.MP_EMISSIVE_COLOR,unreal.MaterialProperty.MP_OPACITY]]
 while pending:
  n=pending.pop()
  if not n or n.get_path_name() in seen:continue
  seen.add(n.get_path_name());expressions.append(n);pending.extend(M.get_inputs_for_material_expression(mat,n))
 boundary=[n for n in expressions if n.get_class().get_name()=='MaterialExpressionConstant' and abs(n.get_editor_property('r')-.365)<.00001]
 need(len(boundary)==1,'Unique connected blade-base mask boundary: '+str(len(boundary)))
 codes={n.get_name():str(n.get_editor_property('code')) for n in expressions if n.get_class().get_name()=='MaterialExpressionCustom'}
 boundary[0].set_editor_property('r',20/64)
 # Keep the existing runtime/rune-count/buff setup and AAA heat contract.
 g=Graph(asset,'UpdateRunes');g.branch(g.valid(g.get('Runtime')));rt=g.cast(g.get('Runtime'),'Runtime');g.set('RuneCount',g.array_length(g.get('HeldSwords',rt,'Runtime')))
 g.branch(g.valid(g.get('Effects')));g.set('Heat',g.math('SelectFloat',A=1,B=0,bPickA=g.get('SwordHeat',g.get('Effects'),'OwnerEffects')))
 g.branch(g.valid(g.get('Execution')));g.branch(g.no(g.get('Finished',g.get('Execution'),'Attack')))
 other=g.branch(g.eq(g.get('MotionKind'),21));g.set('Heat',g.math('FClamp',Value=g.div(g.get('MotionTime'),3),Min=0,Max=1))
 # Charging gets its own smooth presentation even when an older torch buff exists;
 # no buff lifetime/stats change. Outside charge the original buff heat is retained.
 g.at(other).branch(g.eq(g.get('MotionKind'),14));g.set('Heat',g.math('FMax',A=g.get('Heat'),B=g.math('FClamp',Value=g.div(g.get('MotionTime'),1),Min=0,Max=1)))
 compile_bp(asset);unexpected=[gr.get_name() for gr in B.list_graphs(asset) if gr.get_name()!='UpdateRunes' and signature(gr)!=before.get(gr.get_name())];need(not unexpected,'Other BP graphs changed '+str(unexpected))
 need({n.get_name():str(n.get_editor_property('code')) for n in expressions if n.get_class().get_name()=='MaterialExpressionCustom'}==codes,'Rune custom mask unchanged')
 M.recompile_material(mat);save(mat);save(asset)
 need(all(sha(Path(p))==h for p,h in protected.items()),'Protected file changes')
 report={'success':True,'changed_assets':targets,'heat_boundary_before':.365,'heat_boundary_after':20/64,'torch_seconds':3,'AAA_heat_unchanged':True,'buff_gameplay_unchanged':True,'torch_charge_overrides_visual_buff_heat':True,'unchanged_graphs':len(before)-1,'rune_mask_unchanged':True,'protected_files':protected,'asset_hashes':{rel:sha(P/rel) for rel in targets}}
 (OUT/'patch.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');unreal.log('EXCALIBUR_HEAT_FOLLOWUP_OK')
except Exception:(OUT/'patch_error.txt').write_text(traceback.format_exc(),encoding='utf8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
