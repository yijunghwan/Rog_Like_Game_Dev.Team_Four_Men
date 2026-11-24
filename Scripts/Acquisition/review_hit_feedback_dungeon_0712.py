"""Actual dungeon PIE review, native input and damage paths. Never saves the map."""
from pathlib import Path
import unreal as u
import time,json,traceback
P=Path(u.Paths.project_dir()).resolve();O=P/'Saved/HUDHitPatch_0712';SH=O/'DungeonScreens';SH.mkdir(exist_ok=True)
S=dict(phase='boot',start=time.monotonic(),last=0,stamp=0,mode='idle',capture=False,width=1280,height=720,checks=[])
SOURCE=u.ARSourceInfo();SOURCE.set_editor_property('SourceId','HUD0712.DungeonReview')
u.EditorPythonScripting.set_keep_python_script_alive(True)
u.get_default_object(u.load_class(None,'/Script/UnrealEd.EditorPerformanceSettings')).set_editor_property('bThrottleCPUWhenNotForeground',False)
def config(obj,name,value):obj.set_editor_property(name,value,u.PropertyAccessChangeNotifyMode.NEVER)
def stat(actor,kind,value):
    spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',kind);spec.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);spec.set_editor_property('Value',value-actor.get_stats_component().get_base_stat(kind));return u.ARStatsBlueprintLibrary.apply_stat_modifier(actor,spec)
def damage(target,amount=18,**extras):
    req=u.ARCombatDamageRequest()
    for k,v in dict(Attacker=S['g'] if target==S['p'] else S['p'],Target=target,BaseDamage=float(amount),bCanCrit=False,bIgnoreDefense=True,bApplyEvasion=False,bApplyAmplification=False,bApplyOnHitEffects=False,Source=SOURCE,**extras).items():req.set_editor_property(k,v)
    return u.ARCombatBlueprintLibrary.apply_combat_damage(S['world'],req)
def report(error=None):
    (O/'dungeon-review.json').write_text(json.dumps(dict(success=not error,error=error,checks=S['checks'],mode=S['mode'],world=str(S.get('world')),savedAssets=False),ensure_ascii=False,indent=2,default=str),encoding='utf-8')
def shot(label):
    path=str(SH/(label+'.png'));u.SystemLibrary.execute_console_command(S['world'],'Shot showui filename="'+path+'"',u.GameplayStatics.get_player_controller(S['world'],0))
def pulse():
    p=S['p'];c=S['c'];h=p.get_health_component();g=S['g'];v=c.get_vignette()
    h.clear_shields();h.restore_health_with_cause(99999,SOURCE,u.ARHealthRestoreCause.ABSORPTION);v.clear_pulse();stat(p,u.ARStatType.ABSORPTION,0)
    for n in ('bFlashSprite','bShowDamageNumbers','bDamageVignette','bHealingVignette'):config(c,n,True)
    mode=S['mode']
    if mode=='damage':damage(p,min(18,h.get_max_health()*.2))
    elif mode in ('heal','absorption'):
        for n in ('bFlashSprite','bShowDamageNumbers','bDamageVignette'):config(c,n,False)
        damage(p,min(30,h.get_max_health()*.3));v.clear_pulse()
        if mode=='heal':h.restore_health(15,SOURCE)
        else:
            before=h.get_current_health();stat(p,u.ARStatType.ABSORPTION,1000);damage(g,10,bApplyAbsorption=True)
            S['checks'].append(dict(name='Dungeon real absorption excluded',passed=h.get_current_health()>before and v.get_pulse_alpha()==0))
    elif mode=='shield':
        spec=u.ARShieldSpec();spec.set_editor_property('Amount',h.get_max_health()*3);spec.set_editor_property('Duration',10.);spec.set_editor_property('Source',SOURCE);h.apply_shield(spec)
    elif mode in ('miss','immune'):
        spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',u.ARStatType.EVASION if mode=='miss' else u.ARStatType.OVERALL_DAMAGE_REDUCTION);spec.set_editor_property('Operation',u.ARStatModifierOperation.FLAT);spec.set_editor_property('Duration',.45);spec.set_editor_property('bGuaranteeEvasion' if mode=='miss' else 'bGuaranteeInvulnerability',True);u.ARStatsBlueprintLibrary.apply_stat_modifier(g,spec)
        if mode=='miss':
            req=u.ARCombatDamageRequest()
            for k,val in dict(Attacker=p,Target=g,BaseDamage=10.,bApplyEvasion=True,bCanCrit=False,bApplyOnHitEffects=False,Source=SOURCE).items():req.set_editor_property(k,val)
            u.ARCombatBlueprintLibrary.apply_combat_damage(S['world'],req)
        else:damage(g,10)
    elif mode=='enemy':damage(g,14)

def tick(dt):
    try:
        now=time.monotonic()
        if S['phase']=='boot':
            if now-S['start']<1:return
            u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Maps/Main/LevelTestXY');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S.update(phase='startup',start=now);return
        world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if S['phase']=='startup':
            p=u.GameplayStatics.get_player_pawn(world,0)
            if not p or now-S['start']<2:return
            c=p.get_component_by_class(u.ARPlayerHitFeedbackComponent)
            if not c or not c.get_vignette():return
            ws=u.WidgetLibrary.get_all_widgets_of_class(world,u.ARRunHUDWidget,False)
            if not ws:return
            for command in ('t.IdleWhenNotForeground 0','Slate.bAllowThrottling 0','Slate.AllowSlateToSleep 0'):
                u.SystemLibrary.execute_console_command(world,command,u.GameplayStatics.get_player_controller(world,0))
            transform=u.Transform();transform.set_editor_property('translation',p.get_actor_location()+u.Vector(160,80,0))
            g=u.ARMapRuntimeTestLibrary.spawn_probe_actor(world,u.load_class(None,'/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin.BP_Goblin_C'),transform)
            assert g,'Production goblin probe'
            if g.get_controller():
                g.get_controller().set_actor_tick_enabled(False)
                brain=g.get_controller().get_component_by_class(u.BrainComponent)
                if brain:brain.stop_logic('HUD visual review')
            stat(g,u.ARStatType.MAX_HEALTH,99999);g.get_health_component().restore_health(99999,SOURCE)
            l=p.get_loadout_component();preview=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn'));l.commit_loadout_acquisition(preview.token)
            S.update(phase='review',world=world,p=p,c=c,g=g,hud=ws[0],last=now)
            S['checks'].append(dict(name='Actual dungeon player/enemy components',passed=g.get_component_by_class(u.ARDamageNumberComponent) is not None))
            report();return
        if S['phase']!='review':return
        cmd=O/'dungeon-command.json'
        if cmd.exists() and cmd.stat().st_mtime>S['stamp']:
            S['stamp']=cmd.stat().st_mtime;data=json.loads(cmd.read_text(encoding='utf-8'));S['mode']=data.get('mode','idle');S['capture']=data.get('capture',False)
            if 'width' in data:
                S.update(width=int(data['width']),height=int(data['height']));u.ARRunUIAuthoringLibrary.resize_play_view(S['hud'],S['width'],S['height'])
            if data.get('walk'):
                S.update(walk_start=S['p'].get_actor_location(),walk_time=now);u.ARMapRuntimeTestLibrary.input_player_key(world,'W',True)
        if S.get('walk_time') and now-S['walk_time']>.7:
            u.ARMapRuntimeTestLibrary.input_player_key(world,'W',False);delta=(S['p'].get_actor_location()-S['walk_start']).length()
            S['checks'].append(dict(name='Actual W input moves player',passed=delta>10,centimeters=delta));S['walk_time']=0;shot('dungeon_walk');report()
        if now-S['last']>.8:
            pulse();S['last']=now
            if S['capture']:S['pending']=S['mode']+'_'+str(S['width'])+'x'+str(S['height']);S['capture']=False
            value=u.ARRunUIAuthoringLibrary.find_named_widget(S['hud'],'HealthValue')
            S['checks'].append(dict(name='Dungeon HP text matches live health',passed=str(value.get_text())==f"{S['p'].get_health_component().get_current_health():.0f}/{S['p'].get_health_component().get_max_health():.0f}",display=str(value.get_text())))
            report();return
        if S.get('pending'):
            shot('dungeon_'+S['pending']);S['pending']=None
    except Exception:
        error=traceback.format_exc();S['phase']='failed';report(error);u.log_error(error);u.unregister_slate_post_tick_callback(callback)
callback=u.register_slate_post_tick_callback(tick)
