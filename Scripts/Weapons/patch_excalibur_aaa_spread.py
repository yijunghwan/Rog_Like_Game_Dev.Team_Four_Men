"""Restore approved AAA1S 1.5-1.95 s impact wave, independent of action cleanup."""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SSpreadFix_20261021';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
CLIP=a.ART+'/Flipbooks/FB_AAA1SBurst'
def signature(gr):
 return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()))for p in n.list_all_pins())),sort_keys=True)for n in a.G.get_graph_editor(gr).list_all_nodes())
def insert_after(node,call):
 tail=node.find_output_pin('then');old=list(tail.list_connected_pins());tail.break_pin_links();a.need(tail.try_create_connection(call.find_input_pin('execute')),'New visual hook')
 for p in old:a.need(call.find_output_pin('then').try_create_connection(p),'Original continuation')
try:
 a.need(not(OUT/'patch.json').exists(),'Completed receipt exists; do not repeat')
 assets={r:a.bp(r)for r in ['Attack','OwnerEffects','Visual']}
 files={r:P/'Content'/Path(bp.get_path_name().split('.')[0].removeprefix('/Game/')).with_suffix('.uasset')for r,bp in assets.items()}
 protected={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()and f not in files.values()}
 for f in[P/'VERSION',P/'유물_작업검증.md']:protected[str(f.relative_to(P))]=sha(f)
 before={r:{gr.get_name():signature(gr)for gr in a.B.list_graphs(bp)}for r,bp in assets.items()}
 for r,f in files.items():
  dest=OUT/'Before'/f.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists():a.need(sha(dest)==sha(f),'Keep existing backup '+r)
  else:shutil.copy2(f,dest)
 # Edit Attack before compiling any cyclic dependency. Reuse its existing
 # Kind14 branch, so A1S and its entire original execution chain are untouched.
 attack=assets['Attack'];ed=a.G.get_graph_editor_by_name(attack,'StartSecondHit')
 branch=next(n for n in ed.list_all_nodes()if n.get_name()=='K2Node_IfThenElse_3')
 condition=branch.find_input_pin('Condition').list_connected_pins();a.need(len(condition)==1,'Existing AAA branch condition')
 equal=condition[0].get_owning_node();literal=equal.find_input_pin('B').list_connected_pins();a.need(len(literal)==1 and str(literal[0].get_owning_node().find_input_pin('Value').get_pin_value())=='14','Existing Kind14 only')
 tail=branch.find_output_pin('then');old=list(tail.list_connected_pins());a.need(len(old)==1,'AAA existing branch continuation');tail.break_pin_links()
 g=object.__new__(a.Graph);g.asset=attack;g.name='StartSecondHit';g.ed=ed;g.cursor=a.V(branch,'then');g.used_result=False
 g.method('OwnerEffects','EmitEffect',target=g.get('Effects'),Kind=15,Location=g.get('Origin'),Direction='1,0,0',Scale=g.div(g.get('Radius'),80),Lifetime=.45,WorldClock=False)
 for p in old:a.need(g.cursor.handle().try_create_connection(p),'Original AAA second hit continuation')
 # Original texture/sprites/flipbook stay unchanged. Reuse its exact eight keys
 # with the approved .45-second one-shot timing instead of changing shared FPS.
 original=unreal.load_asset(a.ART+'/Flipbooks/FB_knight_impact_v01');a.need(original and original.get_num_frames()==8,'Approved eight-frame impact')
 a.need(not unreal.load_asset(CLIP),'Unexpected existing burst flipbook')
 clip=unreal.AssetToolsHelpers.get_asset_tools().create_asset('FB_AAA1SBurst',a.ART+'/Flipbooks',unreal.PaperFlipbook,unreal.PaperFlipbookFactory());a.need(clip,'Burst flipbook')
 clip.set_editor_property('key_frames',original.get_editor_property('key_frames'));clip.set_editor_property('frames_per_second',8/.45)
 visual=assets['Visual'];a.need('InitializeAAA1SBurst'not in before['Visual'],'Unexpected visual helper')
 a.declare(visual,'InitializeAAA1SBurst');a.compile_bp(visual)
 g=a.Graph(visual,'InitializeAAA1SBurst');g.branch(g.get('EffectOnly'));g.branch(g.eq(g.get('EffectKind'),15))
 trail=g.get('Trail');g.engine('PaperFlipbookComponent.SetFlipbook',self=trail,NewFlipbook=clip);g.engine('PaperFlipbookComponent.SetLooping',self=trail,bNewLooping=False);g.engine('PaperFlipbookComponent.Stop',self=trail)
 g.engine('PaperFlipbookComponent.SetPlaybackPosition',self=trail,NewPosition=0,bFireEvents=False)
 g.engine('SceneComponent.SetRelativeScale3D',self=trail,NewScale3D=g.math('MakeVector',X=g.get('EffectScale'),Y=g.get('EffectScale'),Z=g.mul(g.get('EffectScale'),.62)))
 camera=a.V(g.api('ARPlayerCharacter.GetTopDownCamera',self=g.owner()));rot=a.V(g.engine('SceneComponent.K2_GetComponentRotation',self=camera))
 facing=g.math('MakeRotFromXZ',X=g.math('GetRightVector',InRot=rot),Z=g.math('GetUpVector',InRot=rot))
 g.engine('SceneComponent.K2_SetWorldRotation',self=trail,NewRotation=facing,bSweep=False,bTeleport=True)
 g.engine('PaperFlipbookComponent.SetSpriteColor',self=trail,NewColor=g.math('MakeColor',R=1,G=1,B=1,A=1));g.engine('SceneComponent.SetVisibility',self=trail,bNewVisibility=True,bPropagateToChildren=False)
 for i,node in enumerate(g.ed.list_all_nodes()):node.set_node_pos(unreal.IntPoint((i//4)*420,(i%4)*240))
 a.compile_bp(visual)
 # Existing effect initialization happens first. This override applies only to
 # unused Kind15; all previous Kind1..14 handling remains unchanged.
 fx=assets['OwnerEffects'];ed=a.G.get_graph_editor_by_name(fx,'EmitEffect')
 initialize=[n for n in ed.list_all_nodes()if str(n.get_node_title()).replace(' ','')=='InitializeEffect'];a.need(len(initialize)==1,'Original initialization')
 node=ed.add_call_function_node(a.function_path('Visual','InitializeAAA1SBurst'));target=initialize[0].find_input_pin('self').list_connected_pins();a.need(len(target)==1,'Original spawned visual target')
 a.need(target[0].try_create_connection(node.find_input_pin('self')),'Same effect actor');insert_after(initialize[0],node)
 allowed={'Attack':['StartSecondHit'],'OwnerEffects':['EmitEffect'],'Visual':['InitializeAAA1SBurst']}
 for r,bp in assets.items():
  a.compile_bp(bp);bad=[gr.get_name()for gr in a.B.list_graphs(bp)if gr.get_name()in before[r]and gr.get_name()not in allowed[r]and signature(gr)!=before[r][gr.get_name()]];a.need(not bad,'Unrelated graph change '+r+str(bad))
 a.save(clip)
 for bp in assets.values():a.save(bp)
 a.need(all((P/k).exists()and sha(P/k)==v for k,v in protected.items()),'Protected files changed')
 report=dict(success=True,changedGraphs=allowed,hashes={str(f.relative_to(P)):sha(f)for f in files.values()},newClip=CLIP,clipFrames=clip.get_num_frames(),clipDuration=clip.get_total_duration(),protectedFiles=len(protected),unchangedGraphs={r:sum(n not in allowed[r]for n in before[r])for r in assets},damageChanged=False,fieldChanged=False,kind=15,source='Existing approved knight_impact_v01 exact sprite keys; 1.5-1.95 seconds, screen Y .62 like HTML',independent=True)
 (OUT/'patch.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:
 (OUT/'patch_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
