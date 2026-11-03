"""Sample actual equipped Paper2D idle poses; no gameplay asset is saved."""
from pathlib import Path
import json,sys,math
import unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/UIReadability_20261102';O.mkdir(exist_ok=True)
sys.path.insert(0,str(P/'Scripts/Acquisition'))
def pose_data(v):
    r={}
    for name in ('grip_offset','size','pivot'):
        xy=v.get_editor_property(name);r[name]=[xy.x,xy.y]
    r['angle_degrees']=v.get_editor_property('AngleDegrees');r['in_front']=v.get_editor_property('bInFront');r['valid']=v.get_editor_property('bValid')
    return r
def suite():
    s=h.state;p=s['player'];w=s['world'];H=h.H;L=p.get_loadout_component();R={'families':{},'success':False}
    for _ in range(150):
        if s['runtime'].get_current_host() and not s['runtime'].is_busy():break
        yield .1
    pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_actor_tick_enabled(False);p.set_actor_tick_enabled(False)
    sprite=p.get_editor_property('Sprite');camera=p.get_top_down_camera()
    right=unreal.MathLibrary.get_right_vector(camera.get_world_rotation());up=unreal.MathLibrary.get_up_vector(camera.get_world_rotation())
    hud=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunHUDWidget,False)[0];H.resize_play_view(hud,1280,720);yield .5
    for family in ('SealedCaliburn','Caliburn','Excalibur'):
        da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family)
        token=L.begin_loadout_acquisition(da);rt,status=L.commit_loadout_acquisition(token.token);h.ck(rt is not None,'실제 무기 장착 '+family);yield .3
        visual=rt.get_editor_property('Visual');visual.set_actor_tick_enabled(False)
        blade=visual.get_editor_property('Blade');rows=[]
        for direction in range(8):
            angle=math.radians(-90+direction*45);aim=right*math.cos(angle)-up*math.sin(angle)
            p.set_aim_world_location(p.get_actor_location()+aim*1000)
            p.call_method('UpdateBodyPresentation');yield .25
            # Inactive presentation gaps naturally snap the existing smoothing function.
            visual.call_method('ResetIdle');visual.call_method('UpdateBlade');yield .12
            pose=H.sample_weapon_preview_pose(p,blade,sprite,bool(visual.get_editor_property('IdleGripFront')))
            data=pose_data(pose);h.ck(data['valid'],'장착 자세 투영 '+family+' '+str(direction));rows.append(data)
            h.Q.capture_screen(str(O/('World_'+family+'_'+str(direction)+'.png')));yield .12
        R['families'][family]={'poses':rows,'turn_speed':visual.get_editor_property('IdleTurnSpeed'),
           'skills':[{'id':str(v.skill_id),'name':str(v.skill_display_name),'description':str(v.skill_description)} for v in da.get_editor_property('skill_definitions')],
           'stats':[{'stat':str(v.stat_type),'value':v.value} for v in da.get_editor_property('default_stat_modifiers')]}
        visual.set_actor_tick_enabled(True)
    p.set_actor_tick_enabled(True);pc.set_actor_tick_enabled(True)
    R['success']=True;(O/'weapon_preview_poses.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
import test_run_ui_pie as h
h.suite=suite
