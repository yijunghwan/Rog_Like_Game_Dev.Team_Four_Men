"""Rendered main-map resource HUD regression. Changes PIE stats only; saves no assets.

Launch UnrealEditor with /Game/Game/Maps/Main/LevelTestXY and -ExecutePythonScript=...
Results and real screenshots: Saved/ResourceBar500_20261123. Closes its test editor.
"""
from pathlib import Path
import unreal as u
import time,json,traceback,gc

OUT=Path(u.Paths.project_dir())/'Saved/ResourceBar500_20261123'
OUT.mkdir(exist_ok=True)
S=dict(phase='boot',at=time.monotonic(),index=0,checks=[],measurements=[])
CASES=[(50,48),(80,48),(100,60),(200,85),(267,101.75),(300,110),(400,135),(499,159.75),(500,160),(600,160)]
SAMPLES=[([m,m,m],[w,w,w]) for m,w in CASES]+[([500,300,100],[160,110,60]),([100,500,200],[60,160,85])]
NAMES=['Health','Mana','Stamina']
KINDS=[u.ARStatType.MAX_HEALTH,u.ARStatType.MAX_MANA,u.ARStatType.MAX_STAMINA]
SOURCE=u.ARSourceInfo();SOURCE.set_editor_property('SourceId','HUD.ResourceBarGrowth')
u.EditorPythonScripting.set_keep_python_script_alive(True)
u.get_default_object(u.load_class(None,'/Script/UnrealEd.EditorPerformanceSettings')).set_editor_property('bThrottleCPUWhenNotForeground',False)

def report(error=None):
    (OUT/'pie-result.json').write_text(json.dumps(dict(success=not error,checks=S['checks'],measurements=S['measurements'],error=error,assets_saved=False),ensure_ascii=False,indent=2),encoding='utf-8')
def check(ok,name):
    S['checks'].append(dict(name=name,passed=bool(ok)))
    assert ok,name
def widget(name):return u.ARRunUIAuthoringLibrary.find_named_widget(S['hud'],name)
def finish(error=None):report(error);S.update(phase='stopping',at=time.monotonic())

def tick(dt):
    try:
        now=time.monotonic()
        if S['phase']=='stopping':
            S.update(phase='closing',at=now)
            u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();return
        if S['phase']=='closing':
            if now-S['at']<1:return
            u.unregister_slate_post_tick_callback(callback)
            for key in ('world','p','hud'):S.pop(key,None)
            gc.collect();u.EditorPythonScripting.set_keep_python_script_alive(False);u.SystemLibrary.quit_editor();return
        if S['phase']=='boot':
            if now-S['at']<8:return
            S['phase']='starting';u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();return
        world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if S['phase']=='starting':
            p=u.GameplayStatics.get_player_pawn(world,0);widgets=u.WidgetLibrary.get_all_widgets_of_class(world,u.ARRunHUDWidget,False)
            if not p or not widgets:return
            S.update(world=world,p=p,hud=widgets[0],phase='next',at=now+2)
            for cmd in ('t.IdleWhenNotForeground 0','Slate.bAllowThrottling 0'):u.SystemLibrary.execute_console_command(world,cmd,u.GameplayStatics.get_player_controller(world,0))
            return
        if S['phase']=='next':
            if now-S['at']<.15:return
            if S['index']==len(SAMPLES):finish();return
            maxima,_=SAMPLES[S['index']];p=S['p']
            for kind,value in zip(KINDS,maxima):
                spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',kind);spec.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT)
                spec.set_editor_property('Value',value-p.get_stats_component().get_base_stat(kind));u.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
                check(abs(p.get_stats_component().get_final_stat(kind)-value)<.001,'Real maximum set '+str(kind)+' '+str(value))
            p.get_health_component().restore_health_with_cause(99999,SOURCE,u.ARHealthRestoreCause.ABSORPTION)
            u.ARResourceBlueprintLibrary.restore_mana(p,99999,SOURCE);u.ARResourceBlueprintLibrary.restore_stamina(p,99999,SOURCE)
            p.get_health_component().clear_shields()
            shield=u.ARShieldSpec();shield.set_editor_property('Amount',150.);shield.set_editor_property('Duration',30.);shield.set_editor_property('Source',SOURCE);p.get_health_component().apply_shield(shield)
            S.update(phase='measure',at=now);return
        if S['phase']=='measure' and now-S['at']>.15:
            maxima,widths=SAMPLES[S['index']];actual=[]
            for prefix,value,expected in zip(NAMES,maxima,widths):
                width=widget(prefix+'Layers').get_editor_property('slot').get_size().x;actual.append(width)
                check(abs(width-expected)<.001,prefix+' maximum '+str(value)+' width '+str(expected))
                label=str(widget(prefix+'Value').get_text());check(label==f'{value}/{value}',prefix+' value synchronized '+label)
            track=widget('HealthLayers').get_editor_property('slot');label=widget('ShieldValue').get_editor_property('slot')
            check(abs(label.get_position().x-(track.get_position().x+track.get_size().x+5))<.001,'Shield number follows resized HP endpoint')
            shield_width=u.ARRunUIAuthoringLibrary.get_widget_rect(widget('ShieldBar'));hp_width=u.ARRunUIAuthoringLibrary.get_widget_rect(widget('HealthBar'))
            check(abs(shield_width.z-hp_width.z)<.1 and abs(shield_width.w-hp_width.w)<.1,'Shield preserves HP coverage')
            S['measurements'].append(dict(maxima=maxima,widths=actual))
            if S['index'] in (2,5,8,10):
                u.SystemLibrary.execute_console_command(world,'Shot showui filename="'+str(OUT/('resource-'+str(S['index'])+'.png'))+'"',u.GameplayStatics.get_player_controller(world,0))
            S.update(index=S['index']+1,phase='next',at=now)
    except Exception:finish(traceback.format_exc())

callback=u.register_slate_post_tick_callback(tick)
