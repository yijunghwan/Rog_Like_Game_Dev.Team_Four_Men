"""Reload saved refinement and verify real rendering/cancellation evidence."""
import hashlib,json,re,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SEmbersRefine_20261021'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT;checks=[]
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def check(ok,name):
 checks.append(dict(name=name,passed=bool(ok)))
 a.need(ok,name)
def nodes(bp,fn):return list(a.G.get_graph_editor_by_name(bp,fn).list_all_nodes())
try:
 receipt=json.loads((OUT/'patch.json').read_text(encoding='utf-8'));check(receipt['success'],'Saved patch receipt')
 check(all(sha(P/k)==v for k,v in receipt['hashes'].items()),'Three saved assets retain final SHA')
 check(all(sha(P/k)==v for k,v in receipt['protected'].items()),'Other 4572 game/Source/Config/version files unchanged')
 visual=a.bp('Visual');field=a.bp('GroundField')
 for bp in [visual,field]:a.compile_bp(bp);check(True,'Reload compile '+bp.get_name())
 check(not any('DestroyActor'in str(n.get_node_title()).replace(' ','')for n in nodes(visual,'UpdateAAAEarth')),'Prefix no longer destroys actor then returns to playback')
 check(sum('IsValid'in str(n.get_node_title()).replace(' ','')for n in nodes(visual,'TickVisual'))>=2,'Shared tick has valid self/Trail guards')
 mat=unreal.load_asset(a.ART+'/Materials/M_AAAEarth');M=unreal.MaterialEditingLibrary;pending=[M.get_material_property_input_node(mat,p)for p in [unreal.MaterialProperty.MP_EMISSIVE_COLOR,unreal.MaterialProperty.MP_OPACITY]];seen=set();codes=[]
 while pending:
  n=pending.pop()
  if not n or n.get_path_name()in seen:continue
  seen.add(n.get_path_name());pending.extend(M.get_inputs_for_material_expression(mat,n))
  if n.get_class().get_name()=='MaterialExpressionCustom':codes.append(str(n.get_editor_property('code')))
 check(codes==[(P/'Scripts/Weapons/Shaders/AAASwordHeat.hlsl').read_text(encoding='utf-8')],'Saved material matches subtle heat shader')
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
 h=next(h for h in sub.k2_gather_subobject_data_for_blueprint(field)if str(lib.get_variable_name(lib.get_data(h)))=='AAAGroundSurface')
 check(not lib.get_associated_object(lib.get_data(h)).is_visible(),'Replacement floor default hidden')
 gpu=json.loads((OUT/'GPU/report.json').read_text(encoding='utf-8'))
 check(gpu['success']and gpu['filesUnchanged'],'D3D12 complete composition saved no game files')
 rows=gpu['captures'];check(len(rows)==9,'Nine actual GPU times captured')
 for i,r in enumerate(rows):
  check((OUT/'GPU'/r['file']).stat().st_size>1000,'GPU image '+str(i))
  if .6<r['time']<1.5:check(abs(r['heat']-(r['time']-.6)/.9)<.09,'Blade heat follows plant-to-burst '+str(i))
  if 'heatedGround'in r:check(not r['heatedGround']['visible'],'No persistent replacement floor '+str(i))
 for scenario in ['Normal','Cancelled']:
  result=json.loads((OUT/scenario/'aaa_post.json').read_text(encoding='utf-8'))
  check(result['success']and all(c['passed']for c in result['checks']),scenario+' actual damage/effect lifetime regression')
 for logfile in ['gpu.log','normal.log','cancel.log']:
  log=(OUT/logfile).read_text(encoding='utf-8',errors='replace')
  errors=[line for line in log.splitlines()if re.search(r'PIE: Error|Blueprint Runtime Error|LogScript: Warning:.*(?:Trail|접근|None)|LogMaterial: Warning:.*Failed to compile',line)]
  check(not errors,logfile+' no localized Trail/PIE/material runtime errors: '+str(errors[:2]))
 check(all(sha(P/k)==v for k,v in receipt['hashes'].items()),'Reload/compile validation did not save assets')
 (OUT/'validation.json').write_text(json.dumps(dict(success=True,checks=checks,protectedFiles=receipt['protectedFiles'],scope='Saved Blueprint reload/compile; controlled D3D12 textured-ground composition; normal and cancel native input; not user map or Shipping'),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'validation_error.json').write_text(json.dumps(dict(success=False,checks=checks,error=traceback.format_exc()),ensure_ascii=False,indent=2),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
