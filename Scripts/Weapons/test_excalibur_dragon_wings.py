"""Transient PIE: X sigils, seven-second protection, wings, time and death cleanup."""
import json, math, time, traceback
from pathlib import Path
import unreal

P=Path(unreal.Paths.project_dir()).resolve(); OUT=P/'Saved/ExcaliburRaisedHold_20261029'
B=unreal.BlueprintEditorLibrary; EX='/Game/Game/Objects/Items/Weapons/Excalibur'
GM=B.generated_class(unreal.load_asset('/Game/Game/Tests/Blueprints/BP_TestPlayer'))
MOVE=unreal.load_asset('/Game/Game/Tests/Player/Basic_Input/IA_Move')
GPU='WingCapture' in unreal.SystemLibrary.get_command_line()
S={'phase':'startup','wall':time.monotonic(),'checks':[]};unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def check(ok,label,detail=None):
    S['checks'].append(dict(name=label,passed=bool(ok),detail=str(detail)))
    if not ok: raise RuntimeError(label+' '+str(detail))
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def rate():return unreal.ARTimeBlueprintLibrary.get_time_group_rate(S['p'],unreal.ARTimeGroup.WORLD)
def protection(expected,label):
    check(S['p'].get_stagger_component().is_super_armor_active()==expected,'super armor '+label)
    check(S['p'].get_status_effect_component().is_cc_immunity_active()==expected,'CC immunity '+label)
def sigils(expected,label):
    visual=prop(S['rt'],'Visual')
    for name in ['CastRing','Sigil']:check(prop(visual,name).is_visible()==expected,name+' '+label)
def verify_raised_pose(v,label):
    x,y,angle=S['curve31'][-1];expected=unreal.Vector(x,y,2)
    check((prop(v,'HandOffset')-expected).length()<.001,'original raised hand '+label,str(prop(v,'HandOffset')))
    check(abs((prop(v,'SwordAngle')-angle+180)%360-180)<.001,'original raised angle '+label,prop(v,'SwordAngle'))
def phase(name):S.update(phase=name,start=now())
def wings():return unreal.GameplayStatics.get_all_actors_of_class(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(),unreal.ExcaliburDragonWings)
def press():
    p=S['p'];rt=S['rt'];rt.call_method('GrantInheritanceUses',(1,))
    unreal.ARResourceBlueprintLibrary.restore_mana(p,1000,unreal.ARSourceInfo())
    t=unreal.GameplayTag();t.import_text('(TagName="Input.Skill.X")')
    status,_=p.get_loadout_component().handle_skill_input(t)
    check(status.result==unreal.ARRequestResult.SUCCESS,'X accepted',status.result)
def capture(name):
    if not GPU:return
    w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();c=S['capture'];p=S['p']
    c.get_owner().set_actor_location(p.get_actor_location()+unreal.Vector(0,0,1600),False,True)
    c.set_world_rotation(p.get_top_down_camera().get_world_rotation(),False,True)
    c.clear_show_only_components();c.show_only_actor_components(p)
    for a in wings():c.show_only_actor_components(a)
    for role in ['OwnerEffects','Visual','Attack']:
        cls=B.generated_class(unreal.load_asset(EX+'/Actors/BP_Excalibur_'+role))
        for a in unreal.GameplayStatics.get_all_actors_of_class(w,cls):c.show_only_actor_components(a)
    if name=='wing_ingame_cast_late':unreal.GameplayStatics.set_game_paused(w,True);S['capture_paused']=True
    c.capture_scene();S['pending_capture']=[name,0]
def finish(error=None):
    if S['phase']=='done':return
    S['phase']='done';(OUT/('pie_gpu.json' if GPU else 'pie_test.json')).write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],captures=S.get('capture_metadata',{})),ensure_ascii=False,indent=2),encoding='utf8')
    unreal.unregister_slate_post_tick_callback(callback)
    if GPU and 'capture' in S:S['capture'].set_editor_property('texture_target',None);unreal.RenderingLibrary.release_render_target2d(S['target'])
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
    S['shutdown_start']=time.monotonic()
    def shutdown(dt):
        if time.monotonic()-S['shutdown_start']<.6:return
        unreal.unregister_slate_post_tick_callback(S['shutdown']);unreal.SystemLibrary.quit_editor()
    S['shutdown']=unreal.register_slate_post_tick_callback(shutdown)
def tick(dt):
    try:
        if S['phase']=='done':return
        if time.monotonic()-S['wall']>120:raise RuntimeError('timeout '+S['phase'])
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if GPU and S.get('pending_capture'):
            S['pending_capture'][1]+=1;S['capture'].capture_scene()
            if S['pending_capture'][1]>=3:
                name=S['pending_capture'][0];unreal.RenderingLibrary.export_render_target(world,S['target'],str(OUT),name+'.png');S.pop('pending_capture')
                if 'rt' in S:
                    v=prop(S['rt'],'Visual');S.setdefault('capture_metadata',{})[name]={n:dict(visible=prop(v,n).is_visible(),sprite=prop(v,n).get_sprite().get_path_name(),color=str(prop(prop(v,n),'sprite_color')),material=prop(v,n).get_material(0).get_path_name()) for n in ['CastRing','Sigil']}
                if S.pop('capture_paused',False):unreal.GameplayStatics.set_game_paused(world,False)
        if S['phase']=='startup':
            p=unreal.GameplayStatics.get_player_pawn(world,0)
            if not p:return
            if GPU:
                c=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SceneCapture2D)[0].get_component_by_class(unreal.SceneCaptureComponent2D)
                target=unreal.RenderingLibrary.create_render_target2d(world,768,768,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.05,.07,.09,1),False,False)
                for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=400,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=False,capture_on_movement=False,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():c.set_editor_property(k,v)
                flags=[]
                for n in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
                    f=unreal.EngineShowFlagsSetting();f.set_editor_property('show_flag_name',n);f.set_editor_property('enabled',False);flags.append(f)
                c.set_editor_property('show_flag_settings',flags);S.update(capture=c,target=target)
            S['p']=p;phase('settle');return
        p=S['p'];t=now()-S['start']
        if S['phase']=='settle' and t>.4:
            pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(EX+'/DA/DA_Excalibur'))
            rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token)
            check(rt and rt.is_registered(),'Excalibur equipped');S['rt']=rt;S['fx']=prop(rt,'Effects');S['baseline']=rate();protection(False,'before cast');phase('equip_settle');return
        if S['phase']=='equip_settle' and t>.3:
            v=prop(S['rt'],'Visual');hand=prop(v,'HandOffset');S['held_before']=unreal.Vector(hand.x,hand.y,hand.z);S['angle_before']=prop(v,'SwordAngle');S['curve31']=[(q.x,q.y,q.z) for q in prop(v,'Curve31')];capture('wing_ingame_before');press();phase('cast');return
        if S['phase']=='cast':
            ws=wings()
            if t>.15 and not S.get('cast_checked'):
                check(len(ws)==1,'one weapon wing actor',len(ws));check(abs(rate()-.001)<.0001,'world near stop during cast',rate());check(not prop(S['fx'],'Inherited'),'original inheritance still pending')
                wing=next(c for c in ws[0].get_components_by_class(unreal.PaperSpriteComponent) if c.get_name()=='Wing')
                S['wing']=wing;S['early_alpha']=prop(wing,'sprite_color').a;check(S['early_alpha']<.5,'wing begins transparent',S['early_alpha']);S['cast_checked']=True
                v=prop(S['rt'],'Visual');hand=prop(v,'HandOffset');S['raise_early']=(hand.x,hand.y,prop(v,'SwordAngle'));capture('wing_ingame_raise_mid')
            if t>.4 and not S.get('raised_checked'):
                v=prop(S['rt'],'Visual');verify_raised_pose(v,'after lifting');hand=prop(v,'HandOffset');S['raised_pose']=(hand.x,hand.y,prop(v,'SwordAngle'))
                check(sum(abs(a-b) for a,b in zip(S['raise_early'],S['raised_pose']))>.1,'original lifting motion changes before hold')
                capture('wing_ingame_raised');S['raised_checked']=True
            if t>1.15 and not S.get('late_checked'):
                check(prop(S['wing'],'sprite_color').a>.99,'wing fully visible before cast finishes',prop(S['wing'],'sprite_color').a);sigils(True,'late initial cast');protection(True,'existing cast protections')
                v=prop(S['rt'],'Visual');verify_raised_pose(v,'through end of cast');check(abs((prop(v,'SwordAngle')-S['raised_pose'][2]+180)%360-180)<.001,'raised pose stays fixed from lift completion to cast completion')
                check((prop(v,'HandOffset')-S['held_before']).length()>2 or abs((prop(v,'SwordAngle')-S['angle_before']+180)%360-180)>10,'raised pose differs from resting sword')
                check(abs(prop(prop(v,'CastRing'),'sprite_color').a-1)<.001,'outer magic ring retains full brightness');check(abs(prop(prop(v,'Sigil'),'sprite_color').a-.22)<.001,'central crest stays visible at lower contrast')
                check(prop(v,'Blade').is_visible() and prop(v,'IdleGripHand').is_visible(),'blade and contact hand remain visible throughout cast')
                motes=[c for c in ws[0].get_components_by_class(unreal.PaperSpriteComponent) if c.get_name().startswith('Mote') and c.is_visible()];check(len(motes)>0,'wing reveal motes visible while stationary',len(motes));capture('wing_ingame_cast_late');S['late_checked']=True
            if t>1.6:
                check(prop(S['fx'],'Inherited'),'inheritance activated after cast');check(abs(rate()-S['baseline']*.4)<.002,'original inheritance world rate',rate());check(len(ws)==1,'wings retained during inheritance');sigils(False,'after cast');protection(True,'during inheritance');S['deadline']=prop(S['fx'],'InheritanceDeadline')
                v=prop(S['rt'],'Visual');check(prop(v,'MotionKind')==0,'sword returns to normal pose after cast');check(abs((prop(v,'SwordAngle')-S['raised_pose'][2]+180)%360-180)>10 or (prop(v,'HandOffset')-unreal.Vector(S['raised_pose'][0],S['raised_pose'][1],2)).length()>2,'raised sword released after cast completion')
                handle,ok,*rest=unreal.ARCombatBlueprintLibrary.apply_crowd_control(p,unreal.ARCrowdControlType.STUN,1.,False,unreal.ARSourceInfo());check(not ok,'inheritance rejects new stun')
                S['di']=0;phase('directions');return
        if S['phase']=='directions':
            camera=p.get_top_down_camera();rot=camera.get_world_rotation();right=unreal.MathLibrary.get_right_vector(rot);up=unreal.MathLibrary.get_up_vector(rot)
            a=S['di']*math.pi/4;direction=up*math.cos(a)+right*math.sin(a)
            p.set_aim_world_location(p.get_actor_location()+direction*1000)
            if t<.15:return
            expected=['N','NE','E','SE','S','SW','W','NW'][S['di']]
            check(prop(p,'VisualDirection')==S['di'],'body direction '+expected,prop(p,'VisualDirection'))
            check(S['wing'].get_sprite().get_name()=='S_DragonWings_'+expected,'wing direction '+expected,S['wing'].get_sprite().get_name())
            if S['di']==4:capture('wing_ingame_idle')
            if S['di']<7:S['di']+=1;phase('directions')
            else:phase('move')
            return
        if S['phase']=='move':
            systems=[o for o in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem) if not o.get_name().startswith('Default__')]
            systems[0].inject_input_vector_for_action(MOVE,unreal.Vector(1,0,0),[],[])
            if t>.6:
                motes=[c for c in wings()[0].get_components_by_class(unreal.PaperSpriteComponent) if c.get_name().startswith('Mote') and c.is_visible()]
                check(len(motes)>0,'gold motes appear during movement',len(motes));capture('wing_ingame_move');phase('wait_expiry');return
        if S['phase']=='wait_expiry':
            if now()<S['deadline']-.15:
                if now()>S['deadline']-.35 and not S.get('near_expiry'):
                    protection(True,'near seven-second expiry');S['near_expiry']=True
                return
            if now()<S['deadline']+.15:return
            check(not prop(S['fx'],'Inherited'),'inheritance naturally expires at seven Player seconds');protection(False,'after natural expiry');check(not wings(),'wings cleaned up on inheritance end');check(abs(rate()-S['baseline'])<.002,'world time restored after inheritance',rate());phase('wait_recoil');return
        if S['phase']=='wait_recoil':
            if now()<prop(S['fx'],'RecoilDeadline')+.15:return
            press();phase('cancel');return
        if S['phase']=='cancel' and t>.25:
            check(len(wings())==1 and abs(rate()-.001)<.0001,'second cast begins');p.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL);phase('cancelled');return
        if S['phase']=='cancelled' and t>.15:
            check(not wings(),'cancel removes wings');check(abs(rate()-S['baseline'])<.002,'cancel restores time',rate());sigils(False,'after cast cancellation');protection(False,'after cast cancellation');press();phase('overlap_start');return
        if S['phase']=='overlap_start' and t>1.65:
            protection(True,'before early end')
            S['other_armor'],ok=p.get_stagger_component().add_super_armor(unreal.ARSuperArmorSpec());check(ok,'independent armor applied')
            S['other_cc'],ok=p.get_status_effect_component().add_cc_immunity(unreal.ARCCImmunitySpec());check(ok,'independent CC immunity applied')
            S['fx'].call_method('EndInheritance',(False,));protection(True,'other source survives inheritance end')
            check(p.get_stagger_component().remove_super_armor(S['other_armor']),'remove other armor handle');check(p.get_status_effect_component().remove_cc_immunity(S['other_cc']),'remove other CC handle');protection(False,'own handles removed on early end');phase('overlap_done');return
        if S['phase']=='overlap_done' and t>.15:
            press();phase('death_start');return
        if S['phase']=='death_start' and t>1.65:
            check(len(wings())==1 and prop(S['fx'],'Inherited'),'death fixture inheritance active');protection(True,'before actual death')
            enemy=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy)[0]
            req=unreal.ARCombatDamageRequest();req.set_editor_property('attacker',enemy);req.set_editor_property('target',p);req.set_editor_property('base_damage',999999);req.set_editor_property('bApplyEvasion',False);req.set_editor_property('bApplyOnHitEffects',False);req.set_editor_property('bApplyGroggyDamage',False);req.set_editor_property('bIgnoreDefense',True);req.set_editor_property('bIgnoreShield',True)
            result=unreal.ARCombatBlueprintLibrary.apply_combat_damage(p,req);check(prop(result,'bKilledTarget'),'lethal damage applied',result);phase('dead');return
        if S['phase']=='dead' and t>.15:
            check(p.get_health_component().is_dead(),'player really died');check(not wings(),'death removes wings');check(abs(rate()-S['baseline'])<.002,'death restores time',rate());protection(False,'after actual death');finish();return
    except Exception:finish(traceback.format_exc())

callback=unreal.register_slate_post_tick_callback(tick)
try:
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    floor=level.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-50));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(1000,1000,1))
    level.spawn_actor_from_class(unreal.PlayerStart,unreal.Vector(0,0,98))
    level.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(6000,0,98))
    if GPU:level.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,1600),unreal.Rotator(pitch=-90,yaw=0))
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    unreal.GameplayStatics.get_all_actors_of_class(world,unreal.WorldSettings)[0].set_editor_property('default_game_mode',GM)
    unreal.SystemLibrary.execute_console_command(world,'t.MaxFPS 60')
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()
except Exception:finish(traceback.format_exc())
