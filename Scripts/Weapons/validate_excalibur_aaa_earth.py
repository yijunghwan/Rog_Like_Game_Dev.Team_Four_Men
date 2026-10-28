"""Final read-only validation of earth rework, scope, field and runtime cases."""
import hashlib,json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SEarthRework_20261021'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
checks=[]
def check(ok,name):
 checks.append(dict(name=name,passed=bool(ok)))
 if not ok:raise RuntimeError(name)
def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))
try:
 game=read('gameplay.json');vis=read('visual.json');field=read('field_surface.json');layers=read('layers.json')
 expected={**game['hashes'],**vis['hashes'],**layers['hashes']}
 for rel,value in expected.items():check(sha(P/rel)==value,'Final saved '+Path(rel).name)
 for role in ['Attack','Visual','GroundField']:a.compile_bp(a.bp(role));check(True,'Reload compile '+role)
 protected={k:v for k,v in game['protected'].items()if k not in expected}
 check(all(sha(P/k)==v for k,v in protected.items()),'Original protected files unchanged')
 art=[path.split('.')[0].removeprefix('/Game/')for path in vis['newAssets']+[field['newAsset']]]
 allowed_new={'Content/'+path+'.uasset'for path in art}
 original=set(protected)|set(expected)
 existing={str(f.relative_to(P)).replace('\\','/')for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
 original={k.replace('\\','/')for k in original}
 check(existing-original==allowed_new,'Only four approved new procedural presentation assets')
 ed=a.G.get_graph_editor_by_name(a.bp('Attack'),'InitializeExecution');lit=next(n for n in ed.list_all_nodes()if n.get_name()=='K2Node_CallFunction_39')
 check(str(lit.find_input_pin('Value').get_pin_value())=='125','Plant base radius 125cm')
 ed=a.G.get_graph_editor_by_name(a.bp('GroundField'),'PulseDamage');proto=next(n for n in ed.list_all_nodes()if n.get_name()=='K2Node_MakeStruct_3')
 check(float(str(proto.find_input_pin('SpellPowerCoefficient').get_pin_value()))==0,'Legacy field request has zero direct coefficient')
 check(str(proto.find_input_pin('bApplyOnHitEffects').get_pin_value())=='false','No field direct on-hit')
 ed=a.G.get_graph_editor_by_name(a.bp('Attack'),'PerformHit');check(sum(str(n.get_node_title()).replace(' ','')=='ApplyAAAGroundBurn'for n in ed.list_all_nodes())==1,'Ground damage route bypasses direct damage and applies one burn')
 native=0
 for scenario in ['Normal','OuterRing','LateEntryExit','Cancelled','DoubleRange']:
  r=read(scenario+'/aaa_post.json');check(r['success']and all(c['passed']for c in r['checks']),'Runtime '+scenario);native+=len(r['checks'])
 gpu=read('GPULayers/report.json');check(gpu['success']and gpu['filesUnchanged'],'Final GPU capture successful without game saves')
 for row in gpu['captures']:
  warm=[e for e in row['effects']if e['kind']==16];burst=[e for e in row['effects']if e['kind']==15]
  check(len(warm)==int(.6<row['time']<1.5),'Preheat timing '+str(round(row['time'],2)))
  check(len(burst)==int(1.5<row['time']<1.95),'Eruption timing '+str(round(row['time'],2)))
  for e in warm+burst:check(e['sort']<0 and e['flipbook']=='FB_AAAEarthSurface','Earth layer below player '+str(round(row['time'],2)))
  if row['fields']:check(row['heatedGround']['radius']==250 and row['heatedGround']['visible']and row['heatedGround']['sort']==-2,'Persistent full-radius heated ground '+str(round(row['time'],2)))
 result=dict(success=True,checks=checks,nativeChecks=native,captures=len(gpu['captures']),protectedFiles=len(protected),newAssets=sorted(allowed_new),finalHashes=expected,assetsSaved=False)
except Exception:result=dict(success=False,checks=checks,error=traceback.format_exc());unreal.log_error(result['error'])
(OUT/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
unreal.SystemLibrary.quit_editor()
