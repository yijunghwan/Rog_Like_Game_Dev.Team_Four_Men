"""Read-only saved-package checks. No compile, import, property edit or save."""
from pathlib import Path
import unreal as u
import json,traceback
P=Path(u.Paths.project_dir()).resolve();O=P/'Saved/HUDHitPatch_0712';checks=[];enemies=[]
def check(value,name,detail=None):
    checks.append(dict(name=name,passed=bool(value),detail=detail))
    if not value:raise AssertionError(name+' '+str(detail))
def components(bp):
    subsystem=u.get_engine_subsystem(u.SubobjectDataSubsystem);lib=u.SubobjectDataBlueprintFunctionLibrary
    return [lib.get_object_for_blueprint(lib.get_data(h),bp) for h in subsystem.k2_gather_subobject_data_for_blueprint(bp)]
try:
    profile=u.load_asset('/Game/Game/Foundation/Data/DA_HitFeedback');check(profile is not None,'Saved feedback profile')
    check(len(profile.get_editor_property('player_digits'))==10,'Ten player digits')
    for key in ('minus','miss','invulnerable','masked_flash','translucent_flash','vignette_material'):check(profile.get_editor_property(key) is not None,'Profile reference '+key)
    player=u.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel')
    check(sum(isinstance(c,u.ARPlayerHitFeedbackComponent) for c in components(player) if c)==1,'One dedicated player component')
    for path in u.EditorAssetLibrary.list_assets('/Game/Game/Objects/Characters/Enemies/Blueprints',True,False):
        if '/BP_' not in str(path):continue
        bp=u.load_asset(str(path))
        if not isinstance(bp,u.Blueprint):continue
        cls=u.BlueprintEditorLibrary.generated_class(bp)
        if not cls or not isinstance(u.get_default_object(cls),u.ARBaseEnemy):continue
        count=sum(isinstance(c,u.ARDamageNumberComponent) for c in components(bp) if c)
        enemies.append(dict(asset=str(path),components=count));check(count==1,'One enemy component '+bp.get_name(),count)
    dummy=u.load_asset('/Game/Game/Tests/Blueprints/BP_CombatTestDummy')
    comp=next(c for c in components(dummy) if isinstance(c,u.ARDamageNumberComponent));check(not comp.get_editor_property('bFlashSprite'),'Dummy legacy flash exclusive')
    hud=u.load_asset('/Game/Game/UI/Widgets/WBP_RunHUD')
    tree=u.get_default_object(u.UMGToolSet).call_method('GetWidgets',(hud,))
    widgets={i.get_editor_property('widget').get_name():i.get_editor_property('widget') for i in tree.get_editor_property('widgets') if i.get_editor_property('widget')}
    check(widgets['ShieldBar'].get_parent()==widgets['HealthLayers'],'Shield overlays full HP track directly')
    check('FILL' in str(widgets['ShieldBar'].get_editor_property('slot').get_editor_property('VerticalAlignment')),'Shield fills HP height')
    check(widgets['HealthLayers'].get_editor_property('Clipping')==u.WidgetClipping.CLIP_TO_BOUNDS,'Shield bounded by health track')
    result=dict(success=True,checks=checks,enemies=enemies,savedAssets=False)
except Exception:result=dict(success=False,error=traceback.format_exc(),checks=checks,enemies=enemies,savedAssets=False)
(O/'asset-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
if not result['success']:raise RuntimeError(result['error'])
