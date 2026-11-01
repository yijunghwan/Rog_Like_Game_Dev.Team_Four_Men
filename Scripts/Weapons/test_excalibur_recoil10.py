"""Reload saved assets, verify real X expiry and ten Player-second recoil in transient PIE."""
import sys,json,time,traceback,hashlib
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Recoil10_20261030'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
S={'phase':'startup','wall':time.monotonic(),'checks':[]};callback=None
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def check(ok,label,detail=None):
    S['checks'].append(dict(name=label,passed=bool(ok),detail=str(detail)))
    if not ok:raise RuntimeError(label+' '+str(detail))
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def taken():return S['p'].get_stats_component().get_final_stat(unreal.ARStatType.OVERALL_DAMAGE_TAKEN_INCREASE)
def finish(error=None):
    S['error']=error
    report={k:v for k,v in S.items() if k in ['phase','checks','error','recoil_start','inherit_start']};report['success']=error is None
    (OUT/'runtime.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    if callback:unreal.unregister_slate_post_tick_callback(callback)
    unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
    try:
        if time.monotonic()-S['wall']>120:raise RuntimeError('Timeout '+S['phase'])
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if S['phase']=='startup':
            ps=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter)
            if not ps:return
            p=ps[0];S['p']=p;p.set_actor_tick_enabled(False);p.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
            pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token)
            check(rt is not None,'Actual loadout acquisition');S.update(rt=rt,fx=prop(rt,'Effects'),baseline=taken())
            rt.call_method('GrantInheritanceUses',(1,));tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.X")');result,_=p.get_loadout_component().handle_skill_input(tag);check(result.result==unreal.ARRequestResult.SUCCESS,'Real X input');S['phase']='cast';return
        rt,fx=S['rt'],S['fx']
        if S['phase']=='cast' and prop(fx,'Inherited'):
            check(9.8<prop(fx,'InheritanceDeadline')-now()<=10,'Inheritance stays10');S.update(phase='inheritance',inherit_start=now());return
        if S['phase']=='inheritance' and not prop(fx,'Inherited'):
            check(9.8<now()-S['inherit_start']<10.3,'Natural inheritance expiry10');remaining=prop(fx,'RecoilDeadline')-now();check(9.8<remaining<=10,'Recoil deadline10',remaining)
            check(abs(taken()-S['baseline']-100)<.01,'Recoil damage taken stays +100');check(prop(rt,'Charges')==0,'Recoil empties charges')
            check(abs(unreal.ARTimeBlueprintLibrary.get_time_group_rate(S['p'],unreal.ARTimeGroup.WORLD)-1)<.001,'World rate restored')
            rt.call_method('PublishUIState');states=rt.get_item_ui_states();recoil=[s for s in states if str(unreal.GameplayTagLibrary.get_tag_name(prop(s,'StateId')))=='Item.State.Excalibur.Recoil']
            check(len(recoil)==1 and abs(prop(recoil[0],'MaximumValue')-10)<.001,'HUD recoil maximum10',states)
            old=prop(fx,'RecoilDeadline');fx.call_method('EndInheritance',(True,));check(prop(fx,'RecoilDeadline')==old,'Duplicate end does not extend recoil')
            S.update(phase='recoil',recoil_start=now(),late=False);return
        if S['phase']=='recoil':
            t=now()-S['recoil_start']
            if t>7.5 and not S['late']:
                check(prop(fx,'RecoilDeadline')>now(),'Recoil still active after old7');check(abs(taken()-S['baseline']-100)<.01,'Debuff remains beyond7');S['late']=True
            if t<10.2:return
            check(prop(fx,'RecoilDeadline')<=now(),'Deadline expired at10');check(abs(taken()-S['baseline'])<.01,'Damage taken modifier expired at10')
            fx.call_method('ActivateInheritance');fx.call_method('EndInheritance',(True,));check(9.8<prop(fx,'RecoilDeadline')-now()<=10,'Early round-style end also10')
            fx.call_method('HandleOwnerDeath');check(prop(fx,'RecoilDeadline')==0 and abs(taken()-S['baseline'])<.01,'Owner death cleanup clears recoil')
            fx.call_method('ActivateInheritance');fx.call_method('EndInheritance',(False,));check(prop(fx,'RecoilDeadline')==0 and abs(taken()-S['baseline'])<.01,'Cancellation does not add recoil');finish()
    except Exception:finish(traceback.format_exc())
try:
    for role in ['Runtime','OwnerEffects']:a.compile_bp(a.bp(role))
    fx=a.bp('OwnerEffects')
    for n in ['RecoilDeadline','InheritanceDeadline','Inherited']:a.B.set_blueprint_variable_instance_editable(fx,n,True)
    a.compile_bp(fx)
    a.compile_bp(unreal.load_asset(a.ROOT+'/UI/WBP_ExcaliburState'))
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False);unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(0,0,100))
    callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
