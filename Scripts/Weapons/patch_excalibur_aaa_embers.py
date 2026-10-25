"""Subtle sword-energy tint, no replacement floor, and safe Trail tick lifetime."""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SEmbersRefine_20261021';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def signature(gr):
 return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()))for p in n.list_all_pins())),sort_keys=True)for n in a.G.get_graph_editor(gr).list_all_nodes())
try:
 a.need(not(OUT/'patch.json').exists(),'Refinement already saved')
 assets={r:a.bp(r)for r in ['Visual','GroundField']};mat=unreal.load_asset(a.ART+'/Materials/M_AAAEarth')
 files={str(P/'Content'/Path(x.get_path_name().split('.')[0].removeprefix('/Game/')).with_suffix('.uasset'))for x in [*assets.values(),mat]}
 protected={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()and str(f)not in files}
 for f in[P/'VERSION',P/'유물_작업검증.md']:protected[str(f.relative_to(P))]=sha(f)
 for file in files:
  f=Path(file);dest=OUT/'Before'/f.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists():a.need(sha(dest)==sha(f),'Existing refinement backup differs')
  else:shutil.copy2(f,dest)
 before={r:{gr.get_name():signature(gr)for gr in a.B.list_graphs(bp)}for r,bp in assets.items()}
 # Reuse the code-native material; no raster generation/resizing or player edit.
 M=unreal.MaterialEditingLibrary;pending=[M.get_material_property_input_node(mat,p)for p in [unreal.MaterialProperty.MP_EMISSIVE_COLOR,unreal.MaterialProperty.MP_OPACITY]];seen=set();customs=[]
 while pending:
  n=pending.pop()
  if not n or n.get_path_name()in seen:continue
  seen.add(n.get_path_name());pending.extend(M.get_inputs_for_material_expression(mat,n))
  if n.get_class().get_name()=='MaterialExpressionCustom':customs.append(n)
 a.need(len(customs)==1,'Unique earth shader');customs[0].set_editor_property('code',(P/'Scripts/Weapons/Shaders/AAASwordHeat.hlsl').read_text(encoding='utf-8'));M.recompile_material(mat)
 visual=assets['Visual']
 # Do not destroy an actor from a prefix helper and then continue the caller's
 # TickVisual against its already-destroyed Trail. Common lifetime cleanup ends
 # the effect at the original TickVisual destruction exit instead.
 g=a.Graph(visual,'UpdateAAAEarth');g.branch(g.get('EffectOnly'));g.branch(g.math('BooleanOR',A=g.eq(g.get('EffectKind'),15),B=g.eq(g.get('EffectKind'),16)));g.branch(g.valid(g.get('Trail')));g.branch(g.valid(g.get('AAAEarthMaterial')))
 p=g.math('FClamp',Value=g.div(g.sub(g.now(),g.get('EffectStart')),g.math('FMax',A=g.get('EffectLifetime'),B=.001)),Min=0,Max=1)
 g.engine('MaterialInstanceDynamic.SetScalarParameterValue',self=g.get('AAAEarthMaterial'),ParameterName='Progress',Value=p)
 g.branch(g.eq(g.get('EffectKind'),16));invalid=g.branch(g.valid(g.get('Execution')));g.branch(g.get('Finished',g.get('Execution'),'Attack'))
 for cursor in [g.cursor,invalid]:
  g.at(cursor);g.set('EffectLifetime',0);g.engine('SceneComponent.SetVisibility',self=g.get('Trail'),bNewVisibility=False,bPropagateToChildren=False)
 # Guard the shared playback path after the prefix as well, including teardown.
 ed=a.G.get_graph_editor_by_name(visual,'TickVisual');call=next(n for n in ed.list_all_nodes()if str(n.get_node_title()).replace(' ','')=='UpdateAAAEarth');tail=call.find_output_pin('then');old=list(tail.list_connected_pins());tail.break_pin_links()
 g=object.__new__(a.Graph);g.asset=visual;g.name='TickVisual';g.ed=ed;g.cursor=a.V(call,'then');g.used_result=False
 g.branch(g.valid(g.fn_self()));bad=g.branch(g.valid(g.get('Trail')))
 for pin in old:a.need(g.cursor.handle().try_create_connection(pin),'Guard original playback')
 g.at(bad);g.destroy()
 # Existing heat buff and 2S t/3 behavior are preserved; AAA presentation starts
 # heating when planted and reaches full at its 1.5-second release.
 ed=a.G.get_graph_editor_by_name(visual,'UpdateRunes');motion=next(n for n in ed.list_all_nodes()if n.find_output_pin('MotionTime').is_valid())
 divisions=[n for n in ed.list_all_nodes()if n.find_input_pin('A').is_valid()and any(str(p.get_pin_name())=='MotionTime'for p in n.find_input_pin('A').list_connected_pins())]
 def denominator(n):
  p=n.find_input_pin('B')
  if not p.is_valid():return None
  links=list(p.list_connected_pins())
  return str(links[0].get_owning_node().find_input_pin('Value').get_pin_value())if links else str(p.get_pin_value())
 div=next(n for n in divisions if float(denominator(n)or -1)==1)
 g=object.__new__(a.Graph);g.asset=visual;g.name='UpdateRunes';g.ed=ed;g.cursor=None;g.used_result=False
 div.find_input_pin('A').break_pin_links();div.find_input_pin('B').break_pin_links()
 a.put(div,'A',g.sub(a.V(motion,'MotionTime'),.6));a.put(div,'B',.9)
 # Disable the replacement lava floor; the original flame field is unchanged.
 field=assets['GroundField'];g=a.Graph(field,'UpdateAAAGroundSurface');g.engine('SceneComponent.SetVisibility',self=g.get('AAAGroundSurface'),bNewVisibility=False,bPropagateToChildren=False)
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
 h=next(h for h in sub.k2_gather_subobject_data_for_blueprint(field)if str(lib.get_variable_name(lib.get_data(h)))=='AAAGroundSurface');lib.get_associated_object(lib.get_data(h)).set_visibility(False)
 allowed={'Visual':['UpdateAAAEarth','TickVisual','UpdateRunes'],'GroundField':['UpdateAAAGroundSurface']}
 for role,bp in assets.items():
  a.compile_bp(bp)
  for gr in a.B.list_graphs(bp):
   if gr.get_name()not in allowed[role]:a.need(signature(gr)==before[role][gr.get_name()],'Unrelated graph '+role+'.'+gr.get_name())
 for x in [mat,*assets.values()]:a.save(x)
 a.need(all(sha(P/k)==v for k,v in protected.items()),'Protected game file changed')
 (OUT/'patch.json').write_text(json.dumps(dict(success=True,hashes={str(Path(f).relative_to(P)):sha(Path(f))for f in files},allowedGraphs=allowed,protectedFiles=len(protected),protected=protected,playerNativePixels='32x32 unchanged',vfxCanvas='Existing 192x192, same world pixel scale; no claim of a 32x32 VFX image',visibleRadiusFactor=.67,heatAlphaMax=.147,persistentReplacementFloor=False,heatWindow=[.6,1.5],gameplayChanged=False,trailFix='No DestroyActor in prefix; valid self/Trail guard before original playback'),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'patch_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
