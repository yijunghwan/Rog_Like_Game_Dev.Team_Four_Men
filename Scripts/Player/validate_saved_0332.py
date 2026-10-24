"""Reload saved presentation assets and inspect bindings without saving."""
import unreal,json,sys,traceback
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/LocalPatch_0_3_3_2';sys.path.insert(0,str(P/'Scripts/Player'));from blueprint_tools import *
R='/Game/Game/Objects/Characters/Player';ART='/Game/Game/Art/Characters/Player/GroundDust';checks=[]
def ck(ok,name):
 checks.append(dict(name=name,passed=bool(ok)))
 if not ok:raise RuntimeError(name)
try:
 manifest=json.loads((P/'ArtSource/Characters/Player/GroundDust_v01_20261025/manifest.json').read_text());material=unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial');ck(material is not None and material.get_path_name().startswith('/Paper2D/TranslucentUnlitSpriteMaterial.'),'Dedicated translucent material reference')
 for seq in manifest['sequences']:
  mode=seq['mode'];dr=seq['direction'];di=manifest['order'].index(dr);clip=A.load_asset(ART+'/Flipbooks/FB_Dust_'+mode+'_'+dr);ck(clip.get_editor_property('default_material')==material,'Flipbook alpha '+seq['id'])
  for f in range(8):
   sprite=A.load_asset(ART+'/Sprites/'+f'S_Dust_{mode}_{dr}_{f:02}');pivot=sprite.get_editor_property('custom_pivot_point');uv=sprite.get_editor_property('source_uv');size=sprite.get_editor_property('source_dimension');ck(size.x==32 and size.y==32,'Native sprite32 '+seq['id']+' '+str(f));ck(abs(pivot.x-uv.x-seq['pivot'][0])<.001 and abs(pivot.y-uv.y-seq['pivot'][1])<.001,'Atlas-adjusted fixed pivot '+seq['id']+' '+str(f));ck(not sprite.get_editor_property('bSnapPivotToPixelGrid'),'Half-pixel pivot preserved '+seq['id']+' '+str(f))
 player=A.load_asset(R+'/BP_Player_Pixel');inter=A.load_asset(R+'/Animation/BPI_PlayerPresentation');dust=A.load_asset(R+'/FX/BP_PlayerGroundDust');visual=A.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual')
 for bp in [player,inter,dust,visual]:compile_bp(bp);ck(True,'Reload/compile '+bp.get_name())
 cdo=unreal.get_default_object(B.generated_class(player));ck(cdo.get_editor_property('bUseRollSpeedStat'),'Roll speed mode persisted');ck(abs(cdo.get_calculated_roll_duration()-.5)<.001,'Roll .5 persisted');ck(unreal.SystemLibrary.does_implement_interface(cdo,B.generated_class(inter)),'Real presentation interface implemented')
 old=unreal.get_default_object(unreal.load_class(None,'/Game/Game/Tests/Player/BP_test_Player.BP_test_Player_C'));ck(not old.get_editor_property('bUseRollSpeedStat'),'Legacy test pawn opts out');ck(not unreal.SystemLibrary.does_implement_interface(old,B.generated_class(inter)),'Legacy test pawn no new interface dependency')
 ed=G.get_graph_editor(B.find_graph(visual,'ApplyPlayerDepthLayer'));ck(any(n.get_class().get_name()=='K2Node_Message' for n in ed.list_all_nodes()),'Actual BPI message, no player cast')
 ed=G.get_graph_editor(B.find_graph(dust,'InitializeDust'));ck(any(n.find_input_pin('Material').is_valid() and n.find_input_pin('ElementIndex').is_valid() for n in ed.list_all_nodes()),'Runtime dust component material binding')
 (O/'saved-assets.json').write_text(json.dumps(dict(success=True,checks=checks,assetsSaved=False),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:
 (O/'saved-assets.json').write_text(json.dumps(dict(success=False,checks=checks,error=traceback.format_exc(),assetsSaved=False),ensure_ascii=False,indent=2),encoding='utf-8');raise
