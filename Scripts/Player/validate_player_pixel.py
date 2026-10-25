"""Reload-only asset/graph/native-source validation; no asset saves."""
import hashlib,json,sys
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import B,G,A,OUT,need,compile_bp
ROOT='/Game/Game/Objects/Characters/Player';ART='/Game/Game/Art/Characters/Player/PixelV04';PACK=P/'ArtSource/Characters/Player/Player_Animation_Pack_20261017'
m=json.loads((PACK/'07_Metadata/manifest.json').read_text(encoding='utf-8'));checks=0
def check(ok,label):
 global checks
 need(ok,label);checks+=1
bp=A.load_asset(ROOT+'/BP_Player_Pixel');inter=A.load_asset(ROOT+'/Animation/BPI_PlayerBodyAnimation');compile_bp(inter);compile_bp(bp)
check(B.get_blueprint_parent_class(bp)==unreal.ARPlayerCharacter.static_class(),'Direct native parent, not test-player inheritance')
cdo=unreal.get_default_object(B.generated_class(bp));check(unreal.SystemLibrary.does_implement_interface(cdo,B.generated_class(inter)),'BPI implemented')
check(cdo.get_editor_property('auto_possess_player')==unreal.AutoReceiveInput.DISABLED,'No automatic possession')
movement=cdo.get_component_by_class(unreal.CharacterMovementComponent)
reference=unreal.get_default_object(B.generated_class(A.load_asset('/Game/Game/Tests/Player/BP_test_Player')))
reference_movement=reference.get_component_by_class(unreal.CharacterMovementComponent)
check(movement.get_editor_property('plane_constraint_origin')==reference_movement.get_editor_property('plane_constraint_origin'),'Floor-compatible movement plane, not native Z=0')
check(cdo.get_editor_property('move_action')==reference.get_editor_property('move_action'),'Existing move input retained')
check(cdo.get_stats_component().get_final_stat(unreal.ARStatType.MOVE_SPEED)>0,'Positive movement speed stat')
count=0;books=0;export=OUT/'ExportedAtlases';export.mkdir(exist_ok=True)
for clip in m['clips']:
 name=clip['id'];tex=A.load_asset(ART+'/Textures/T_Player_'+name);check(tex is not None,'Atlas '+name)
 check(hashlib.sha256((PACK/clip['atlas']).read_bytes()).hexdigest()==A.get_metadata_tag(tex,'SourceAtlasSHA256'),'Exact source '+name)
 check(tex.blueprint_get_size_x()==32*clip['framesPerDirection']and tex.blueprint_get_size_y()==32*len(clip['directions']),'Atlas dimensions '+name)
 check(tex.get_editor_property('filter')==unreal.TextureFilter.TF_NEAREST,'Nearest pixels '+name)
 check(tex.get_editor_property('mip_gen_settings')==unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,'No mips '+name)
 check(tex.get_editor_property('never_stream'),'No stream blur '+name)
 frames=cdo.get_editor_property('Frames_'+name);check(len(frames)==len(clip['directions']),'Body array '+name)
 for di,d in enumerate(clip['directions']):
  fb=frames[di];keys=fb.get_editor_property('key_frames');check(len(keys)==clip['framesPerDirection'],'Frames '+name+d['direction']);check(fb.get_editor_property('frames_per_second')==clip['fps'],'FPS '+name);books+=1
  for f,key in enumerate(keys):
   s=key.get_editor_property('sprite');uv=s.get_editor_property('source_uv');size=s.get_editor_property('source_dimension')
   check(uv.x==f*32 and uv.y==di*32,'Native UV '+s.get_name());check(size.x==32 and size.y==32,'Native cell '+s.get_name());check(s.get_editor_property('source_texture')==tex,'Atlas reference '+s.get_name());check(abs(s.get_editor_property('pixels_per_unreal_unit')-.32)<1e-7,'Pixel scale '+s.get_name());check(s.get_editor_property('pivot_mode')==unreal.SpritePivotMode.CENTER_CENTER,'Centered atlas-region pivot '+s.get_name());check(key.get_editor_property('frame_run')==1,'No retiming '+s.get_name());count+=1
 task=unreal.AssetExportTask();task.set_editor_property('object',tex);task.set_editor_property('filename',str(export/(name+'.png')));task.set_editor_property('automated',True);task.set_editor_property('prompt',False);task.set_editor_property('replace_identical',True);task.set_editor_property('exporter',unreal.TextureExporterPNG());check(unreal.Exporter.run_asset_export_task(task),'Native PNG export '+name)
events={str(x.name)for x in B.list_events(bp)if x.is_implemented}
for e in ['ReceiveBeginPlay','ReceiveTick','ReceiveRollStarted','ReceiveRollEnded','ReceiveRollCancelled','ReceiveCharacterDeath','ReceiveDamageApplied','ReceiveActionCancelled','ReceiveEndPlay']:check(e in events,'Connected event '+e)
registry=unreal.AssetRegistryHelpers.get_asset_registry();options=unreal.AssetRegistryDependencyOptions();deps=[str(x)for x in registry.get_dependencies(ROOT+'/BP_Player_Pixel',options)]
check(not any('Action_RogueLikeEditor'in x or'/Scripts/'in x for x in deps),'No authoring helper runtime dependency')
report={'success':True,'checks':checks,'bodyFrames':count,'flipbooks':books,'atlasTextures':len(m['clips']),'events':sorted(events),'dependencies':deps,'validation':'Reload and compile, native UV/fps/settings, export source atlases; no GPU screenshot','assetsSavedByValidation':False}
(OUT/'asset_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');unreal.log('PLAYER_PIXEL_ASSETS_OK '+json.dumps(report))
