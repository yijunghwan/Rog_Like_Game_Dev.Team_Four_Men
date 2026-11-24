"""Rendered regression for shield coverage and flash/evasion material ownership. No map save."""
from pathlib import Path
import unreal as u
import time,json,traceback

ROOT=Path(u.Paths.project_dir()).resolve()
OUT=ROOT/'Saved/HUDHitFix_0712';OUT.mkdir(exist_ok=True)
STAGE=json.loads((OUT/'mode.json').read_text(encoding='utf-8'))['stage']
S=dict(phase='boot',at=time.monotonic(),checks=[],case=0)
SOURCE=u.ARSourceInfo();SOURCE.set_editor_property('SourceId','HUD0712.OverlapRegression')
u.EditorPythonScripting.set_keep_python_script_alive(True)
u.get_default_object(u.load_class(None,'/Script/UnrealEd.EditorPerformanceSettings')).set_editor_property('bThrottleCPUWhenNotForeground',False)

def config(obj,name,value):obj.set_editor_property(name,value,u.PropertyAccessChangeNotifyMode.NEVER)
def check(ok,name,detail=None):
    S['checks'].append(dict(passed=bool(ok),name=name,detail=detail))
    if STAGE=='after' and not ok:raise AssertionError(name+' '+str(detail))
def report(error=None):
    (OUT/(STAGE+'-result.json')).write_text(json.dumps(dict(success=not error,phase=S['phase'],checks=S['checks'],error=error),ensure_ascii=False,indent=2,default=str),encoding='utf-8')
def stat(actor,kind,value):
    spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',kind);spec.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);spec.set_editor_property('Value',value-actor.get_stats_component().get_base_stat(kind))
    u.ARStatsBlueprintLibrary.apply_stat_modifier(actor,spec)
def damage(actor):
    req=u.ARCombatDamageRequest()
    for k,v in dict(Attacker=S['enemy'] if actor==S['p'] else S['p'],Target=actor,BaseDamage=1.,bApplyEvasion=False,bCanCrit=False,bIgnoreDefense=True,bApplyAmplification=False,bApplyOnHitEffects=False,Source=SOURCE).items():req.set_editor_property(k,v)
    return u.ARCombatBlueprintLibrary.apply_combat_damage(actor,req)
def evasion():
    spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',u.ARStatType.EVASION);spec.set_editor_property('Operation',u.ARStatModifierOperation.FLAT);spec.set_editor_property('Duration',.5);spec.set_editor_property('bGuaranteeEvasion',True)
    u.ARStatsBlueprintLibrary.apply_stat_modifier(S['p'],spec)
def hud(name):return u.ARRunUIAuthoringLibrary.find_named_widget(S['hud'],name)
def shot(name):
    u.SystemLibrary.execute_console_command(S['world'],'Shot showui filename="'+str(OUT/(STAGE+'-'+name+'.png'))+'"',u.GameplayStatics.get_player_controller(S['world'],0))
def shield(amount):
    h=S['p'].get_health_component();h.clear_shields()
    if amount:
        spec=u.ARShieldSpec();spec.set_editor_property('Amount',float(amount));spec.set_editor_property('Duration',30.);spec.set_editor_property('Source',SOURCE);h.apply_shield(spec)
def restored(actor,original,name):
    body=actor.get_component_by_class(u.PaperFlipbookComponent);m=body.get_material(0)
    weight=m.get_scalar_parameter_value('FlashAmount') if isinstance(m,u.MaterialInstanceDynamic) else 0
    check(m==original,name,dict(material=m.get_path_name(),original=original.get_path_name(),flash=weight))
    check(weight==0,name+' has no residual white',weight)

def tick(dt):
    try:
        now=time.monotonic()
        if (OUT/'quit').exists():
            u.unregister_slate_post_tick_callback(callback)
            u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play()
            u.EditorPythonScripting.set_keep_python_script_alive(False);u.SystemLibrary.quit_editor();return
        if S['phase'] in ('done','failed'):return
        if S['phase']=='boot':
            if now-S['at']<3:return
            S['phase']='loading'
            u.SystemLibrary.execute_console_command(u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world(),'ModelContextProtocol.StartServer')
            u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation')
            u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S.update(phase='setup',at=now);return
        w=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
        if not w:return
        if S['phase']=='setup':
            p=u.GameplayStatics.get_player_pawn(w,0)
            widgets=u.WidgetLibrary.get_all_widgets_of_class(w,u.ARRunHUDWidget,False)
            if not p or not widgets:return
            c=p.get_component_by_class(u.ARPlayerHitFeedbackComponent)
            if not c or not c.get_vignette():return
            enemies=u.GameplayStatics.get_all_actors_of_class(w,u.ARCombatTestDummy)
            if not enemies:return
            enemy=enemies[0]
            for other in enemies[1:]:other.destroy_actor()
            enemy.set_actor_location(p.get_actor_location()+u.Vector(180,0,0),False,False)
            stat(p,u.ARStatType.MAX_HEALTH,200);p.get_health_component().restore_health_with_cause(9999,SOURCE,u.ARHealthRestoreCause.ABSORPTION)
            body=p.get_component_by_class(u.PaperFlipbookComponent)
            S.update(world=w,p=p,comp=c,sprite=body,original=body.get_material(0),enemy=enemy,hud=widgets[0],phase='start',at=now)
            for cmd in ('t.IdleWhenNotForeground 0','Slate.bAllowThrottling 0','Slate.AllowSlateToSleep 0'):u.SystemLibrary.execute_console_command(w,cmd,u.GameplayStatics.get_player_controller(w,0))
            return
        if S['phase']=='start' and now-S['at']>4:
            damage(S['p']);S['initial_flash']=S['sprite'].get_material(0);evasion();S.update(phase='overlap',at=now);return
        if S['phase']=='overlap' and now-S['at']>.9:
            restored(S['p'],S['original'],'Flash then evasion restores actual original')
            check(isinstance(S['initial_flash'],u.MaterialInstanceDynamic),'Overlap begins with active flash MID')
            if isinstance(S['initial_flash'],u.MaterialInstanceDynamic):check(S['initial_flash'].get_scalar_parameter_value('FlashAmount')==0,'Retired flash MID neutralized')
            shot('flash-restored');S.update(phase='cases',case=0,at=now);return
        if S['phase']=='cases':
            if now-S['at']<.35:return
            i=S['case']
            if i<3:
                shield([80,500,0][i]);S.update(phase='shield',at=now);return
            if i==3:
                shield(0);damage(S['p']);S.update(phase='pause',at=now);u.GameplayStatics.set_game_paused(w,True);return
            if i==4:
                damage(S['p']);config(S['comp'],'bFlashSprite',False);S.update(phase='disabled',at=now);return
            if i==5:
                config(S['comp'],'bFlashSprite',True);evasion();S.update(phase='evasion_first',at=now);return
            if i==6:
                S.update(phase='rapid',at=now,last_hit=0);return
            if i==7:
                ec=S['enemy'].get_component_by_class(u.ARDamageNumberComponent);config(ec,'bFlashSprite',True);config(S['enemy'],'HitAnimation',None)
                S['enemy_original']=S['enemy'].get_component_by_class(u.PaperFlipbookComponent).get_material(0)
                damage(S['enemy']);S.update(phase='enemy',at=now);return
            if i==8:
                evasion();S.update(phase='evasion_tail',at=now);return
            S['phase']='done';report();return
        if S['phase']=='shield' and now-S['at']>.15:
            amount=[80,500,0][S['case']];bar=hud('ShieldBar');hp=hud('HealthBar')
            if amount:
                br=u.ARRunUIAuthoringLibrary.get_widget_rect(bar);hr=u.ARRunUIAuthoringLibrary.get_widget_rect(hp)
                check(abs(br.y-hr.y)<.1 and abs(br.w-hr.w)<.1,'Shield covers same vertical HP extent '+str(amount),dict(shield=str(br),hp=str(hr)))
                check(abs(br.x-hr.x)<.1 and abs(br.z-hr.z)<.1,'Shield shares full HP track width '+str(amount))
                check(abs(bar.get_editor_property('percent')-min(1,amount/200))<.001,'Shield width clamped '+str(amount))
                check(str(hud('ShieldValue').get_text())=='+'+str(amount),'Shield numeric amount retained '+str(amount))
                check(bar.get_editor_property('FillColorAndOpacity').a==1,'Shield fill opaque '+str(amount))
            else:check(bar.get_visibility()==u.SlateVisibility.COLLAPSED,'Zero shield hidden')
            shot('shield-'+str(amount));S.update(phase='cases',case=S['case']+1,at=now);return
        if S['phase']=='pause' and now-S['at']>.2:
            restored(S['p'],S['original'],'Pause restores flash');u.GameplayStatics.set_game_paused(w,False);S.update(phase='cases',case=4,at=now);return
        if S['phase']=='disabled' and now-S['at']>.2:
            restored(S['p'],S['original'],'Checkbox off restores flash');S.update(phase='cases',case=5,at=now);return
        if S['phase']=='evasion_first' and now-S['at']>.1:
            damage(S['p']);S.update(phase='evasion_first_end',at=now);return
        if S['phase']=='evasion_first_end' and now-S['at']>.8:
            restored(S['p'],S['original'],'Evasion then flash restores original');S.update(phase='cases',case=6,at=now);return
        if S['phase']=='rapid':
            if now-S['at']<1:
                if now-S['last_hit']>.07:damage(S['p']);S['last_hit']=now
            elif now-S['at']>1.4:
                restored(S['p'],S['original'],'Repeated hits restore original');S.update(phase='cases',case=7,at=now)
            return
        if S['phase']=='enemy' and now-S['at']>.3:
            restored(S['enemy'],S['enemy_original'],'Enemy flash restores original');S.update(phase='cases',case=8,at=now);return
        if S['phase']=='evasion_tail' and now-S['at']>.45:
            damage(S['p']);S.update(phase='evasion_tail_end',at=now);return
        if S['phase']=='evasion_tail_end' and now-S['at']>.5:
            restored(S['p'],S['original'],'Evasion expires during active flash');S.update(phase='cases',case=9,at=now);return
    except Exception:
        S['phase']='failed';report(traceback.format_exc());u.log_error(traceback.format_exc())

callback=u.register_slate_post_tick_callback(tick)
