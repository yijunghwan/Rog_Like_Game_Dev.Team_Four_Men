"""Local0.3.3.1 visual patch. One saved BP; no source PNG/gameplay/HTML animation edits."""
import json,hashlib,shutil,sys,textwrap,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/LocalPatch_0_3_3_1';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();callback=None;started=time.monotonic()
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def snapshot(bp):
 return {gr.get_name():hashlib.sha256(json.dumps([dict(name=n.get_name(),title=str(n.get_node_title()),pins=[(str(p.get_pin_name()),str(p.get_pin_value()),[q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()])for p in n.list_all_pins()])for n in a.G.get_graph_editor(gr).list_all_nodes()],ensure_ascii=False,sort_keys=True).encode()).hexdigest()for gr in a.B.list_graphs(bp)}
def segment(file,start,end):
 s=(P/'Scripts/Weapons'/file).read_text(encoding='utf-8');return textwrap.dedent(s[s.index(start):s.index(end)]).strip()
def vis(g,c,v):g.engine('SceneComponent.SetVisibility',self=c,bNewVisibility=v,bPropagateToChildren=False)
visibility=vis
def apply(g,component,clip,frame,location,rotation,scale):g.method('Visual','ApplyApprovedThrustFrame',Component=g.get(component),Clip=clips[clip],Frame=frame,Location=location,Rotation=rotation,Scale=scale)
def patch():
 global clips
 a.need(not(OUT/'patch.json').exists(),'Already patched; never replay');visual=a.bp('Visual');file=P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset';before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()};before['VERSION']=sha(P/'VERSION')
 htmlroot=P.parent/'HTML';html={str(f.relative_to(htmlroot)):sha(f)for f in htmlroot.rglob('*')if f.is_file()};graphs=snapshot(visual);shutil.copy2(file,OUT/'BP_Excalibur_Visual.before.uasset');(OUT/'before.json').write_text(json.dumps(dict(files=before,html=html,graphs=graphs),ensure_ascii=False,indent=2),encoding='utf-8')
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary;primitives={str(lib.get_variable_name(lib.get_data(h))):lib.get_associated_object(lib.get_data(h))for h in sub.k2_gather_subobject_data_for_blueprint(visual)if isinstance(lib.get_associated_object(lib.get_data(h)),unreal.PrimitiveComponent)}
 material=unreal.load_asset(a.ART+'/Materials/M_Excalibur_PixelExposureStable');names={k:0 for k in ['ApprovedCoreBack','ApprovedCoreFront','ApprovedWrapBack','ApprovedWrapFront','ApprovedParticles','ApprovedCharge']};clips={c['id']:unreal.load_asset(a.ART+'/ApprovedThrust32/Flipbooks/FB_'+c['id'])for c in json.loads((P/'ArtSource/Items/Weapons/Excalibur/06_Thrust32_20261025/manifest.json').read_text())['clips']}
 for name,kind,default in [('WindFirstA1S','bool','false'),('ApprovedBladeCenter','vector',''),('ApprovedImageDown','vector',''),('ApprovedResidualAlpha','real','1'),('ApprovedWrapAlpha','real','1')]:a.variable(visual,name,kind,default)
 a.declare(visual,'PrepareLocalBasicWind');a.declare(visual,'UpdateLocalWindRelease');a.compile_bp(visual)
 g=a.Graph(visual,'UpdateApprovedThrustPose');source=g.get('WindSourceVisual');g.branch(g.valid(source));blade=g.get('Blade',source,'Visual');g.branch(g.valid(blade));camera=a.V(g.api('ARPlayerCharacter.GetTopDownCamera',self=g.owner()));rot=a.V(g.engine('SceneComponent.K2_GetComponentRotation',self=camera));up=g.math('GetUpVector',InRot=rot);normal=g.vscale(g.math('GetForwardVector',InRot=rot),-1);hand=a.V(g.engine('SceneComponent.K2_GetComponentLocation',self=blade));forward=g.vscale(a.V(g.engine('SceneComponent.GetUpVector',self=blade)),-1);bladeAcross=a.V(g.engine('SceneComponent.GetForwardVector',self=blade));center=g.vadd(hand,g.vscale(bladeAcross,g.mul(g.get('ApprovedUnitPixel'),.5)));down=g.math('Cross_VectorVector',A=normal,B=forward);g.set('ApprovedBladeCenter',center);g.set('ApprovedImageDown',down)
 ex=g.get('WindSourceExecution');aim=g.get('Aim',ex,'Attack');origin=g.actor_location(g.owner());reach=g.add(g.get('Radius',ex,'Attack'),g.div(g.get('Width',ex,'Attack'),2));projected=g.math('Dot_VectorVector',A=g.vsub(center,origin),B=aim);denom=g.math('FMax',A=.1,B=g.math('Dot_VectorVector',A=forward,B=aim));length=g.math('FMax',A=1,B=g.div(g.sub(reach,projected),denom));scale=g.div(length,27.5);g.set('ApprovedCoreLocation',g.vsub(center,g.vscale(down,g.mul(scale,.5))));g.set('ApprovedCoreRotation',g.math('MakeRotFromXY',X=forward,Y=normal));g.set('ApprovedCoreScale',scale);body=g.vadd(origin,g.vscale(up,g.mul(g.get('ApprovedUnitPixel'),-1.5)));tip=g.vadd(center,g.vscale(forward,length));delta=g.vsub(tip,body);distance=g.math('FMax',A=1,B=g.math('VSize',A=delta));g.set('ApprovedWrapLocation',body);g.set('ApprovedWrapRotation',g.math('MakeRotFromXY',X=g.vscale(delta,g.div(1,distance)),Y=normal));g.set('ApprovedWrapScale',g.div(distance,23))
 g=a.Graph(visual,'UpdateLocalWindRelease');release=g.math('FMax',A=0,B=g.div(g.sub(g.get('ApprovedBase'),.9),g.get('WindRate')));u=g.math('FClamp',Value=g.div(release,.06),Min=0,Max=1);g.set('ApprovedResidualAlpha',g.sub(1,g.mul(.25,u)));g.set('ApprovedWrapAlpha',g.sub(1,g.math('FClamp',Value=g.div(release,.08),Min=0,Max=1)))
 # Retain generation/full-frame/decay clocks; mark detached remnants by a smooth opacity handoff.
 build=segment('patch_approved_thrust32.py'," g=a.Graph(visual,'TickApprovedThrust')"," g=a.Graph(visual,'EmitApprovedThrust')")
 build=build.replace("for n in names:vis(g,g.get(n),False)","g.method('Visual','UpdateLocalWindRelease')\nfor n in names:vis(g,g.get(n),False)")
 build=build.replace("g.get('ApprovedCoreLocation'),g.get('ApprovedCoreRotation'),g.mul(g.get('ApprovedUnitPixel'),1.5)","g.vsub(g.get('ApprovedBladeCenter'),g.vscale(g.get('ApprovedImageDown'),g.mul(g.get('ApprovedUnitPixel'),.75))),g.get('ApprovedCoreRotation'),g.mul(g.get('ApprovedUnitPixel'),1.5)")
 exec(build,globals(),locals())
 g=a.Graph(visual,'ApplyApprovedThrustFrame');c=g.input('Component');g.engine('PaperFlipbookComponent.SetFlipbook',self=c,NewFlipbook=g.input('Clip'));g.engine('PaperFlipbookComponent.Stop',self=c);g.engine('SceneComponent.K2_SetWorldLocation',self=c,NewLocation=g.input('Location'),bSweep=False,bTeleport=True);g.engine('SceneComponent.K2_SetWorldRotation',self=c,NewRotation=g.input('Rotation'),bSweep=False,bTeleport=True);g.engine('SceneComponent.SetWorldScale3D',self=c,NewScale=g.math('MakeVector',X=g.input('Scale'),Y=g.input('Scale'),Z=g.input('Scale')));g.engine('PaperFlipbookComponent.SetPlaybackPositionInFrames',self=c,NewFramePosition=g.input('Frame'),bFireEvents=False)
 iswrap=g.math('BooleanOR',A=g.same(c,g.get('ApprovedWrapBack')),B=g.same(c,g.get('ApprovedWrapFront')));iscore=g.math('BooleanOR',A=g.same(c,g.get('ApprovedCoreBack')),B=g.same(c,g.get('ApprovedCoreFront')));alpha=g.math('SelectFloat',A=g.get('ApprovedWrapAlpha'),B=g.math('SelectFloat',A=g.get('ApprovedResidualAlpha'),B=1,bPickA=iscore),bPickA=iswrap);g.engine('PaperFlipbookComponent.SetSpriteColor',self=c,NewColor=g.math('MakeColor',R=1,G=1,B=1,A=alpha));vis(g,c,True)
 # First A1S is identified once at initialization, never by whatever combo starts later.
 build=segment('patch_excalibur_wind_lifecycle.py'," g=a.Graph(visual,'InitializeDetachedWind')"," g=a.Graph(visual,'EmitDetachedWinds')")
 build=build.replace("g.set('WindRate',g.math('FMax'", "g.set('WindFirstA1S',g.yes(g.eq(g.get('Kind',g.input('SourceExecution'),'Attack'),12),g.same(g.input('Component'),g.get('Trail',g.input('SourceVisual'),'Visual'))))\ng.set('WindRate',g.math('FMax'",1)
 build=build.replace("fade=g.math('FMax',A=.04,B=g.div(unit,rate))","fade=g.math('SelectFloat',A=.03,B=g.math('FMax',A=.04,B=g.div(unit,rate)),bPickA=g.get('WindFirstA1S'));hold=g.math('SelectFloat',A=.08,B=.1,bPickA=g.get('WindFirstA1S'))")
 build=build.replace('g.add(peakAt,.1)','g.add(peakAt,hold)');exec(build,globals(),locals())
 # Configure basic trail before the hit-only source path runs. Geometry remains the existing basic one.
 g=a.Graph(visual,'PrepareLocalBasicWind');g.branch(g.no(g.get('EffectOnly')));ex=g.get('Execution');g.branch(g.valid(ex));kind=g.get('Kind',ex,'Attack');g.branch(g.math('BooleanOR',A=g.eq(kind,1),B=g.eq(kind,2)));g.engine('PaperFlipbookComponent.SetFlipbook',self=g.get('Trail'),NewFlipbook=unreal.load_asset(a.ART+'/Flipbooks/FB_basic_slash_v03'));scalar=g.div(g.get('Radius',ex,'Attack'),80);g.engine('SceneComponent.SetRelativeScale3D',self=g.get('Trail'),NewScale3D=g.math('MakeVector',X=scalar,Y=scalar,Z=g.math('SelectFloat',A=g.mul(scalar,-1),B=scalar,bPickA=g.eq(kind,2))))
 build=segment('patch_excalibur_wind_lifecycle.py'," g=a.Graph(visual,'EmitDetachedWinds')"," g=a.Graph(attack,'ClearDetachedWinds')")
 build=build.replace("g.branch(g.no(g.get('Finished',ex,'Attack')))","g.branch(g.no(g.get('Finished',ex,'Attack')));routes=g.sequence(2);g.method('Visual','PrepareLocalBasicWind');g.at(routes[1])",1)
 build=build.replace("kind=g.get('Kind',ex,'Attack');rate=", "kind=g.get('Kind',ex,'Attack');normal=g.branch(g.math('BooleanOR',A=g.eq(kind,3),B=g.eq(kind,11)));g.method('Visual','EmitApprovedThrust');g.at(normal);rate=",1)
 build=build.replace("birth=g.get('HitAt',ex,'Attack')if at is None else at", "birth=g.math('SelectFloat',A=.17,B=g.get('HitAt',ex,'Attack'),bPickA=g.math('BooleanOR',A=g.eq(kind,1),B=g.eq(kind,2)))if at is None else at")
 exec(build,globals(),locals());a.compile_bp(visual)
 allowed={'UpdateApprovedThrustPose','TickApprovedThrust','ApplyApprovedThrustFrame','InitializeDetachedWind','TickDetachedWind','EmitDetachedWinds'};after=snapshot(visual);a.need(all(after[k]==v for k,v in graphs.items()if k not in allowed),'Unrelated Visual graphs unchanged');a.save(visual)
 changed=[k for k,v in before.items()if sha(P/k)!=v];a.need(changed==[str(file.relative_to(P))],'Only visual saved '+str(changed));a.need(all(sha(htmlroot/k)==v for k,v in html.items()),'HTML animation untouched')
 (OUT/'patch.json').write_text(json.dumps(dict(success=True,version='0.3.3.1',htmlVersion='0.3.3.0',changed=changed,visualHash=sha(file),protectedFiles=len(before)-1,allowedExistingGraphs=sorted(allowed),basicWindBirth=.17,firstA1S={'hold':.08,'decayStage':.03,'totalDecay':.12},thrustHold=.1,coreAxisRow=16.5,sourceBladeCenterX=16,residualAlpha=.75,residualBlendSeconds=.06,wrapReleaseSeconds=.08),ensure_ascii=False,indent=2),encoding='utf-8')
def tick(dt):
 global callback
 if time.monotonic()-started<3:return
 unreal.unregister_slate_post_tick_callback(callback)
 try:patch()
 except Exception:(OUT/'patch-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
 unreal.SystemLibrary.quit_editor()
callback=unreal.register_slate_post_tick_callback(tick)
