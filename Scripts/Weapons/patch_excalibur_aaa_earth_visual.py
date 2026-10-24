"""Historical base pass. Current look requires patch_excalibur_aaa_embers.py.
Do not rerun this base alone over the user's later subtle-heat refinement.
"""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SEarthRework_20261021'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def signature(gr):
 return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()))for p in n.list_all_pins())),sort_keys=True)for n in a.G.get_graph_editor(gr).list_all_nodes())
def prefix(bp,name,callee,role):
 ed=a.G.get_graph_editor_by_name(bp,name);entry=ed.find_graph_entry_pin();old=list(entry.list_connected_pins());entry.break_pin_links();call=ed.add_call_function_node(a.function_path(role,callee));a.need(entry.try_create_connection(call.find_input_pin('execute')),'Prefix '+name)
 for p in old:a.need(call.find_output_pin('then').try_create_connection(p),'Keep '+name)
try:
 a.need((OUT/'gameplay.json').exists()and not(OUT/'visual.json').exists(),'Gameplay prerequisite/visual already applied')
 assets={r:a.bp(r)for r in ['Attack','Visual']}
 files={r:P/'Content'/Path(bp.get_path_name().split('.')[0].removeprefix('/Game/')).with_suffix('.uasset')for r,bp in assets.items()}
 before={r:{gr.get_name():signature(gr)for gr in a.B.list_graphs(bp)}for r,bp in assets.items()}
 protected={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()and f not in files.values()}
 for f in files.values():
  dest=OUT/'BeforeVisual'/f.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists():a.need(sha(dest)==sha(f),'Visual backup mismatch')
  else:shutil.copy2(f,dest)
 # Finish all Attack edits before extending/compiling the cyclic Visual class.
 attack=assets['Attack'];a.declare(attack,'EmitAAAGroundHeat');a.compile_bp(attack)
 g=a.Graph(attack,'EmitAAAGroundHeat');g.branch(g.eq(g.get('Kind'),14));g.branch(g.valid(g.get('Effects')))
 new=g.spawn('Visual',g.get('Origin'),Player=g.owner(),Effects=g.get('Effects'),Execution=g.fn_self(),EffectOnly=True,EffectKind=16,EffectStart=g.now(),EffectLifetime=.9,EffectWorldClock=False,EffectScale=g.div(g.mul(g.get('Radius'),2),80))
 g.branch(g.valid(new));g.method('Visual','InitializeEffect',target=new);g.method('Visual','InitializeAAA1SBurst',target=new)
 prefix(attack,'StartPrimaryHit','EmitAAAGroundHeat','Attack')
 # New material/surface only; never edit the original PNG/texture/sprite.
 M=unreal.MaterialEditingLibrary;matpath=a.ART+'/Materials/M_AAAEarth';a.need(not a.A.does_asset_exist(matpath),'Unexpected existing earth material')
 mat=a.TOOLS.create_asset('M_AAAEarth',a.ART+'/Materials',unreal.Material,unreal.MaterialFactoryNew())
 mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_TRANSLUCENT);mat.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT);mat.set_editor_property('two_sided',True)
 def expr(cls,**props):
  n=M.create_material_expression(mat,getattr(unreal,'MaterialExpression'+cls),0,0)
  for k,v in props.items():n.set_editor_property(k,v)
  return n
 uv=expr('TextureCoordinate');progress=expr('ScalarParameter',parameter_name='Progress',default_value=0);mode=expr('ScalarParameter',parameter_name='Burst',default_value=0)
 custom=expr('Custom',output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT4)
 ins=[]
 for name in ['UV','Progress','Burst']:
  item=unreal.CustomInput();item.set_editor_property('input_name',name);ins.append(item)
 custom.set_editor_property('inputs',ins)
 custom.set_editor_property('code',r'''
float2 cell=floor(UV*192.0)+0.5;
float2 q=(cell-96.0)/80.0;
float r=length(q), p=saturate(Progress);
float edge=1.0-smoothstep(0.985,1.015,r);
float grain=frac(sin(dot(floor(cell/3.0),float2(12.9898,78.233)))*43758.5453);
float fissure=abs(sin(q.x*13.0+sin(q.y*7.0)*1.4)*sin(q.y*11.0+sin(q.x*8.0)*1.1));
float crack=1.0-smoothstep(0.065,0.12,fissure);
float alpha; float3 color;
if(Burst<0.5) {
 float front=lerp(0.08,1.0,smoothstep(0.0,0.94,p));
 float heated=1.0-smoothstep(front-0.04,front+0.025,r);
 float rim=(1.0-smoothstep(0.025,0.06,abs(r-front)))*p;
 float glow=crack*(0.25+0.75*p);
 color=lerp(float3(0.12,0.018,0.008),float3(0.48,0.055,0.005),p);
 color=lerp(color,float3(1.0,0.30,0.015),glow*0.85);
 alpha=edge*heated*(0.12+0.18*p+glow*0.50)+rim*edge*0.15;
} else {
 float front=lerp(0.13,1.0,sqrt(p));
 float ring=1.0-smoothstep(0.025,0.055+0.055*(1.0-p),abs(r-front));
 float eruption=(1.0-smoothstep(front-0.06,front+0.03,r))*pow(1.0-p,1.5);
 float cinder=step(0.92,grain)*step(r,front)*step(front-0.25,r);
 color=lerp(float3(0.60,0.045,0.003),float3(1.0,0.42,0.025),ring);
 alpha=edge*(ring*(1.0-p)*0.9+eruption*(0.2+0.55*crack)+cinder*(1.0-p)*0.4);
}
alpha=ceil(saturate(alpha)*4.0)/4.0;
return float4(color,alpha);
''')
 for node,name in [(uv,'UV'),(progress,'Progress'),(mode,'Burst')]:a.need(M.connect_material_expressions(node,'',custom,name),'Material input '+name)
 rgb=expr('ComponentMask',r=True,g=True,b=True,a=False);alpha=expr('ComponentMask',r=False,g=False,b=False,a=True)
 for mask in [rgb,alpha]:a.need(any(M.connect_material_expressions(custom,'',mask,str(name))for name in ['Input',*M.get_material_expression_input_names(mask)]),'Material output mask')
 a.need(M.connect_material_property(rgb,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR),'Earth color');a.need(M.connect_material_property(alpha,'',unreal.MaterialProperty.MP_OPACITY),'Earth opacity')
 M.layout_material_expressions(mat);M.recompile_material(mat)
 original=unreal.load_asset(a.ART+'/Flipbooks/FB_knight_impact_v01').get_editor_property('key_frames')[0].get_editor_property('sprite')
 surface=a.TOOLS.duplicate_asset('S_AAAEarthSurface',a.ART+'/Sprites',original)
 geometry=surface.get_editor_property('render_geometry');geometry.set_editor_property('geometry_type',unreal.SpritePolygonMode.SOURCE_BOUNDING_BOX);surface.set_editor_property('render_geometry',geometry)
 surface.set_editor_property('pivot_mode',unreal.SpritePivotMode.CENTER_CENTER);surface.set_editor_property('default_material',mat);surface.set_editor_property('sprite_collision_domain',unreal.SpriteCollisionMode.NONE)
 clip=a.TOOLS.create_asset('FB_AAAEarthSurface',a.ART+'/Flipbooks',unreal.PaperFlipbook,unreal.PaperFlipbookFactory());key=unreal.PaperFlipbookKeyFrame();key.set_editor_property('sprite',surface);key.set_editor_property('frame_run',1);clip.set_editor_property('key_frames',[key]);clip.set_editor_property('frames_per_second',1)
 visual=assets['Visual'];a.variable(visual,'AAAEarthMaterial',unreal.MaterialInstanceDynamic.static_class());a.declare(visual,'UpdateAAAEarth');a.compile_bp(visual)
 g=a.Graph(visual,'InitializeAAA1SBurst');g.branch(g.get('EffectOnly'));g.branch(g.math('BooleanOR',A=g.eq(g.get('EffectKind'),15),B=g.eq(g.get('EffectKind'),16)))
 trail=g.get('Trail');g.engine('PaperFlipbookComponent.SetFlipbook',self=trail,NewFlipbook=clip);g.engine('PaperFlipbookComponent.Stop',self=trail);g.engine('PaperFlipbookComponent.SetLooping',self=trail,bNewLooping=False)
 g.engine('SceneComponent.SetRelativeScale3D',self=trail,NewScale3D=g.math('MakeVector',X=g.get('EffectScale'),Y=g.get('EffectScale'),Z=g.get('EffectScale')))
 g.engine('SceneComponent.K2_SetWorldRotation',self=trail,NewRotation=g.math('MakeRotator',Roll=-90),bSweep=False,bTeleport=True)
 instance=a.V(g.engine('PrimitiveComponent.CreateDynamicMaterialInstance',self=trail,ElementIndex=0,SourceMaterial=mat));g.set('AAAEarthMaterial',instance)
 burst=g.eq(g.get('EffectKind'),15)
 g.engine('MaterialInstanceDynamic.SetScalarParameterValue',self=g.get('AAAEarthMaterial'),ParameterName='Burst',Value=g.math('SelectFloat',A=1,B=0,bPickA=burst))
 g.engine('MaterialInstanceDynamic.SetScalarParameterValue',self=g.get('AAAEarthMaterial'),ParameterName='Progress',Value=0)
 g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=trail,NewTranslucentSortPriority=-1)
 g.engine('PaperFlipbookComponent.SetSpriteColor',self=trail,NewColor=g.math('MakeColor',R=1,G=1,B=1,A=1));g.engine('SceneComponent.SetVisibility',self=trail,bNewVisibility=True,bPropagateToChildren=False)
 g=a.Graph(visual,'UpdateAAAEarth');g.branch(g.get('EffectOnly'));g.branch(g.math('BooleanOR',A=g.eq(g.get('EffectKind'),15),B=g.eq(g.get('EffectKind'),16)));g.branch(g.valid(g.get('AAAEarthMaterial')))
 p=g.math('FClamp',Value=g.div(g.sub(g.now(),g.get('EffectStart')),g.get('EffectLifetime')),Min=0,Max=1)
 g.engine('MaterialInstanceDynamic.SetScalarParameterValue',self=g.get('AAAEarthMaterial'),ParameterName='Progress',Value=p)
 g.branch(g.eq(g.get('EffectKind'),16));invalid=g.branch(g.valid(g.get('Execution')));g.branch(g.get('Finished',g.get('Execution'),'Attack'));g.destroy();g.at(invalid);g.destroy()
 prefix(visual,'TickVisual','UpdateAAAEarth','Visual')
 allowed={'Attack':['StartPrimaryHit','EmitAAAGroundHeat'],'Visual':['InitializeAAA1SBurst','TickVisual','UpdateAAAEarth']}
 for role in assets:
  bp=a.bp(role);a.compile_bp(bp)
  for gr in a.B.list_graphs(bp):
   if gr.get_name()in before[role]and gr.get_name()not in allowed[role]:a.need(signature(gr)==before[role][gr.get_name()],'Unrelated visual graph '+role+'.'+gr.get_name())
 for asset in [mat,surface,clip]:a.save(asset)
 for role in assets:a.save(a.bp(role))
 a.need(all(sha(P/k)==v for k,v in protected.items()),'Protected visual files changed')
 (OUT/'visual.json').write_text(json.dumps(dict(success=True,allowedGraphs=allowed,hashes={str(f.relative_to(P)):sha(f)for f in files.values()},newAssets=[x.get_path_name()for x in [mat,surface,clip]],protectedFiles=len(protected),unchangedGraphs={r:sum(n not in allowed[r]for n in before[r])for r in assets},style='192px quantized full ground circle; dark red earth cracks .6-1.5 then orange circular ground eruption 1.5-1.95; original field reused',protected=protected),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'visual_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
