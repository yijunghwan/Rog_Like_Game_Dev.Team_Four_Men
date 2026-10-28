"""Real PIE, mapped F and Slate pointer tests; never save gameplay or test data."""
import json
import time
import traceback
from pathlib import Path
import unreal

OUT=Path(unreal.Paths.project_dir())/'Saved/FacilityPresentation_20261024'
state={'started':time.monotonic(),'checks':[],'events':[],'phase':'waiting','deadline':0}
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
Q=unreal.MapFacilityEditorTestLibrary

def check(ok,message):
    assert ok,message
    state['checks'].append(message)

def prop(obj,key):return obj.get_editor_property(key)
def npcs():return unreal.GameplayStatics.get_all_actors_of_class(state['world'],unreal.MapFacilityNPC)
def room():return prop(state['manager'],'CurrentRoom')
def load(kind):
    m=state['manager']
    coord=next(c for c,t in zip(prop(m,'RoomCoords'),prop(m,'RoomTypes')) if t.value==kind)
    m.call_method('LoadRoom',(coord,state['direction']))
def approach(distance=120):
    p=state['player']
    p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
    p.set_actor_location(unreal.Vector(distance,0,p.get_actor_location().z),False,True)
    state['interaction'].refresh_interaction_candidate()
def raw_key(key):
    Q.send_key(key,True)
    yield .08
    Q.send_key(key,False)
    yield .4
def open_f():
    Q.focus_viewport()
    yield from raw_key('F')
def closed(message):
    check(not state['ui_manager'].is_screen_open() and not unreal.GameplayStatics.is_game_paused(state['world']) and not state['player'].is_gameplay_input_blocked(),message)
def click(ui,x,y):check(Q.click_design_point(ui,unreal.Vector2D(x,y)),'Pointer click handled at '+str((x,y)))
def snapshot():
    h=state['ui_manager'].get_hud_snapshot()
    items=state['player'].get_loadout_component().get_loadout_inventory()
    result={'inventory':[(str(prop(i,'instance_id')),prop(i,'definition').get_path_name(),prop(i,'kind').value) for i in items],'shield':prop(h,'shield')}
    for field in ('health','mana','stamina'):
        value=prop(h,field)
        result[field]=(prop(value,'current'),prop(value,'maximum'))
    return result
def action(name,item):state['events'].append((str(name),str(prop(item,'key'))))
def view(i,owned=False):
    v=unreal.MapFacilityItemView()
    for key,value in [('key',('Owned' if owned else 'Goods')+str(i)),('icon',unreal.load_asset('/Game/Map/Facilities/UI/T_Gold_Icon')),('name','표시 시험 '+str(i)),('description',('긴 설명은 고정된 크기 안에서 줄바꿈과 스크롤로 표시합니다.\n'*30)),('skill_description',('스킬 설명을 표시하는 시험 문장입니다.\n'*25)),('price','120')]:v.set_editor_property(key,value)
    return v
def screenshot(name):
    if 'NullRHI' not in unreal.SystemLibrary.get_command_line():
        Q.capture_screen(str(OUT/(name+'.png')))

def suite():
    w=state['world'];p=state['player'];u=state['ui_manager'];interact=state['interaction']
    initial=snapshot()
    check(not npcs(),'Start room has no facility NPC')
    for kind,name in ((3,'Shop'),(7,'Evolution'),(8,'Shrine')):
        load(kind)
        yield .4
        check(len(npcs())==1,name+' room owns exactly one facility')
        npc=npcs()[0]
        check(npc.get_parent_actor()==room() and npc.get_actor_location().length()<.1,name+' facility is owned by the room at its center')
        approach(500)
        yield .2
        check(not npc.is_prompt_visible(),name+' hides F outside existing interaction range')
        approach()
        yield .2
        check(interact.get_current_candidate()==npc and npc.is_prompt_visible(),name+' uses existing candidate and shows F when near')
        sprite=prop(npc,'npc_sprite');a=sprite.get_playback_position()
        yield .27
        check(abs(sprite.get_playback_position()-a)>.01,name+' idle flipbook advances')
        screenshot(name+'_World')
        yield .15
        yield from open_f()
        if kind==8:
            check(prop(npc,'active_ui') is None and not u.is_screen_open() and not unreal.GameplayStatics.is_game_paused(w),'Shrine F shows no UI, pause or healing operation')
            continue
        ui=prop(npc,'active_ui')
        check(ui is not None and ui.is_in_viewport() and u.get_current_context()==npc,name+' raw mapped F opens its UI')
        check(unreal.GameplayStatics.is_game_paused(w) and p.is_gameplay_input_blocked(),name+' pauses gameplay and blocks gameplay input')
        check(not npc.is_prompt_visible(),name+' hides F while UI is open')
        before=unreal.GameplayStatics.get_time_seconds(w)
        yield .25
        check(abs(unreal.GameplayStatics.get_time_seconds(w)-before)<.001,name+' world time stays paused while Slate ticks')
        check(interact.try_interact().result==unreal.ARRequestResult.BLOCKED,name+' duplicate interaction is blocked')
        ui.on_action_requested.add_callable(action)
        if kind==3:
            ui.set_shop_presentation([view(i) for i in range(12)],[view(i,True) for i in range(60)],'999')
            yield .25
            click(ui,481,201)
            yield .15
            check(ui.is_selling(),'Sell tab switches presentation')
            click(ui,361,281)
            yield .1
            click(ui,1582,836)
            check(state['events'][-1]==('Sell','Owned0'),'Sell click broadcasts selected key only')
            click(ui,237,201)
            yield .15
            check(not ui.is_selling(),'Buy tab switches presentation')
            click(ui,361,355)
            yield .1
            click(ui,1582,836)
            check(state['events'][-1]==('Buy','Goods1'),'Buy click broadcasts selected key only')
            count=len(state['events'])
            yield from raw_key('Enter')
            check(len(state['events'])==count+1 and state['events'][-1]==('Buy','Goods1'),'Focused action button supports keyboard activation')
            screenshot('Shop_UI')
            yield .2
            check(Q.scroll_design_point(ui,unreal.Vector2D(400,500),-4),'Product wheel is handled while paused')
            yield .3
            products=Q.scroll_offset(ui,'Products');inventory=Q.scroll_offset(ui,'Inventory')
            check(products>0 and inventory==0,'Product list scrolls independently')
            check(Q.scroll_design_point(ui,unreal.Vector2D(1000,600),-4),'Inventory wheel is handled while paused')
            yield .3
            check(Q.scroll_offset(ui,'Inventory')>0 and abs(Q.scroll_offset(ui,'Products')-products)<.01,'Inventory scroll preserves product position')
            yield from raw_key('Escape')
            closed('Shop Esc closes and resumes gameplay')
        else:
            ui.set_evolution_presentation(view(1),view(2))
            yield .2
            click(ui,962,294)
            check(state['events'][-1]==('Evolution','Goods1'),'Evolution click broadcasts equipped display key only')
            screenshot('Evolution_UI')
            yield .2
            click(ui,1691,983)
            yield .35
            closed('Evolution exit click closes and resumes gameplay')
        yield .15
        check(npc.is_prompt_visible(),name+' F returns after closing')
        yield from open_f()
        check(prop(npc,'active_ui') is not None,name+' reopens after closing')
        u.request_back()
        yield .35
        closed(name+' existing UI manager back request restores gameplay')
        yield from open_f()
        u.close_current_screen()
        yield .15
        closed(name+' external screen close restores gameplay')
        yield from open_f()
        load(0)
        yield .3
        closed(name+' room destruction closes its UI and resumes gameplay')
        check(not npcs(),name+' owned NPC is removed with room')
    state['resource_snapshots']={'before':initial,'after':snapshot()}
    check(state['resource_snapshots']['after']==initial,'UI requests and shrine interaction leave loadout and resources unchanged')
    load(0)
    yield .2
    check(not npcs(),'Normal room retains no facility')

def finish(ok,error=None):
    state['phase']='finished'
    unreal.unregister_slate_post_tick_callback(callback)
    filename='pie_gpu.json' if 'NullRHI' not in unreal.SystemLibrary.get_command_line() else 'pie.json'
    (OUT/filename).write_text(json.dumps({'success':ok,'error':error,'checks':state['checks'],'events':state['events'],'resource_snapshots':state.get('resource_snapshots'),'elapsed_seconds':time.monotonic()-state['started']},ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('FACILITY_PIE '+str({'success':ok,'checks':len(state['checks']),'error':error}))
    level.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()

def tick(delta):
    if state.get('busy') or state['phase']=='finished':return
    state['busy']=True
    try:
        if time.monotonic()-state['started']>180:raise RuntimeError('Facility PIE timeout')
        w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not w:return
        if state['phase']=='waiting':
            p=unreal.GameplayStatics.get_player_character(w,0)
            cls=unreal.load_class(None,'/Game/Map/BP_RoomManager.BP_RoomManager_C')
            managers=unreal.GameplayStatics.get_all_actors_of_class(w,cls)
            if p is None or not managers or unreal.GameplayStatics.get_time_seconds(w)<1:return
            state.update(world=w,player=p,manager=managers[0],phase='testing',suite=suite(),interaction=p.get_interaction_component(),ui_manager=p.get_ui_manager_component())
            state['direction']=type(prop(room(),'StageExitDirection')).NONE
        if time.monotonic()<state['deadline']:return
        state['deadline']=time.monotonic()+next(state['suite'])
    except StopIteration:finish(True)
    except Exception:finish(False,traceback.format_exc())
    finally:state['busy']=False

try:
    unreal.EditorLoadingAndSavingUtils.load_map('/Game/LevelTestXY')
    ds=unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
    if isinstance(ds,tuple):ds=next(x for x in ds if not isinstance(x,bool))
    unreal.WorldPartitionBlueprintLibrary.load_actors([d.guid for d in ds])
    callback=unreal.register_slate_post_tick_callback(tick)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    level.editor_request_begin_play()
except Exception:
    (OUT/'pie.json').write_text(json.dumps({'success':False,'error':traceback.format_exc()},ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
