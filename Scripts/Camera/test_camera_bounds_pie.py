"""Real rendered dungeon camera checks; temporary room component, no package saves."""
from pathlib import Path
import sys, json, unreal
P=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(P/'Scripts/Acquisition'))
import test_run_ui_pie as h
h.O=P/'Saved/CameraResponsibility_20261109';h.O.mkdir(exist_ok=True)
samples=[]

def runtime_value(obj,key,value):
    # Editor notifications rerun the room's construction script and replace its
    # host component. These are runtime-only test values, as from a BP setter.
    obj.set_editor_property(key,value,unreal.PropertyAccessChangeNotifyMode.NEVER)

def capture(name):
    h.Q.capture_screen(str(h.O/(name+'.png')))

def check_corners(bounds,cam,label):
    tf=bounds.get_world_transform();ext=bounds.get_unscaled_box_extent()
    rot=cam.get_world_rotation();origin=cam.get_world_location()
    right=unreal.MathLibrary.get_right_vector(rot);up=unreal.MathLibrary.get_up_vector(rot);forward=unreal.MathLibrary.get_forward_vector(rot)
    aspect=cam.get_editor_property('aspect_ratio');width=cam.get_editor_property('ortho_width')
    values=[]
    for x in [-1,1]:
        for y in [-1,1]:
            ray=origin+right*(x*width/2)+up*(y*width/aspect/2)
            point=ray+forward*((tf.translation.z-ray.z)/forward.z)
            local=unreal.MathLibrary.inverse_transform_location(tf,point)
            h.ck(abs(local.x)<=ext.x+.15 and abs(local.y)<=ext.y+.15,label+' screen corner inside authored rectangle')
            values.append([local.x,local.y])
    hud=unreal.WidgetLibrary.get_all_widgets_of_class(h.state['world'],unreal.ARRunHUDWidget,False)[0]
    frame=h.H.get_camera_rect(hud);viewport=h.H.get_widget_rect(hud)
    pc=unreal.GameplayStatics.get_player_controller(h.state['world'],0)
    actual=[]
    for x in [frame.x-viewport.x+1,frame.x-viewport.x+frame.z-1]:
        for y in [frame.y-viewport.y+1,frame.y-viewport.y+frame.w-1]:
            ray,direction=pc.deproject_screen_position_to_world(x,y)
            point=ray+direction*((tf.translation.z-ray.z)/direction.z)
            local=unreal.MathLibrary.inverse_transform_location(tf,point)
            (h.O/'projection-debug.json').write_text(json.dumps(dict(label=label,frame=[frame.x,frame.y,frame.z,frame.w],viewport=[viewport.x,viewport.y,viewport.z,viewport.w],screen=[x,y],ray=str(ray),direction=str(direction),local=str(local),component_camera=str(origin),width=width,aspect=aspect),indent=2),encoding='utf-8')
            h.ck(abs(local.x)<=ext.x+1 and abs(local.y)<=ext.y+1,label+' real camera-manager screen corner inside rectangle')
            actual.append([local.x,local.y])
    samples.append(dict(label=label,width=width,camera=str(origin),corners=values,rendered_corners=actual))

def suite():
    p=h.state['player'];r=h.state['runtime'];w=h.state['world'];ui=p.get_ui_manager_component()
    for _ in range(200):
        if r.get_current_host() and not r.is_busy():break
        yield .1
    room=r.get_current_host().get_owner();cam=p.get_top_down_camera()
    follow=p.get_component_by_class(unreal.ARCameraFollowComponent)
    h.ck(follow.get_camera_bounds() is None,'saved start-room template remains opt-out')
    original=cam.get_editor_property('ortho_width');original_rotation=cam.get_world_rotation()
    h.ck(follow.add_zoom_input(1),'unbounded room accepts player-owned camera wheel')
    yield .5
    h.ck(cam.get_editor_property('ortho_width')<original,'unbounded room zoom works')
    bounds=h.K.create_camera_bounds_probe(room)
    h.ck(bounds is not None,'temporary component added without changing the room asset')
    bounds.set_box_extent(unreal.Vector(750,750,100),False)
    bounds.set_world_location(unreal.Vector(0,0,0),False,False)
    for key,value in [('minimum_view_width',768.),('maximum_view_width',1400.),('wheel_step',128.),('zoom_interpolation_speed',8.)]:runtime_value(follow,key,value)
    follow.add_zoom_input((follow.get_target_view_width()-1024.)/128.)
    yield 1.5
    runtime_value(cam,'constrain_aspect_ratio',True);runtime_value(cam,'aspect_ratio',16/9)
    h.ck(unreal.SystemLibrary.is_valid(r.get_current_host()),'runtime settings preserve the original room host component')
    follow.set_camera_bounds(bounds,True)
    h.ck(follow.get_camera_bounds()==bounds,'actual room instance uses authored component')
    h.ck(abs(cam.get_editor_property('ortho_width')-1024)<.01,'player-owned zoom applied before geometry')
    h.ck(not bounds.get_editor_property('generate_overlap_events') and bounds.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION,'box does not obstruct gameplay')
    yield .5
    hud=unreal.WidgetLibrary.get_all_widgets_of_class(w,unreal.ARRunHUDWidget,False)[0]
    h.ck(h.H.resize_play_view(hud,1280,720),'game viewport brought forward at a known render size')
    yield 1.
    area=h.H.get_widget_rect(hud)
    h.ck(area.z>100 and area.w>100,'real game widget geometry exists before screen projection checks')
    h.Q.focus_viewport();yield .2
    initial_ui=h.H.get_camera_rect(hud)
    capture('01_default');yield .1
    z=p.get_actor_location().z
    for index,(x,y) in enumerate([(-500,-450),(500,-450),(500,450),(-500,450),(0,0)]):
        p.set_actor_location(unreal.Vector(x,y,z),False,False);yield .65
        check_corners(bounds,cam,'player position '+str(index))
    capture('02_edge_clamp');yield .1
    h.Q.focus_viewport();h.H.move_pointer(hud,unreal.Vector2D(320,180));yield .2
    before=follow.get_target_view_width()
    h.Q.scroll_design_point(hud,unreal.Vector2D(960,540),1.);yield .15
    h.ck(follow.get_target_view_width()<before,'real Slate mouse wheel reaches camera input')
    intermediate=cam.get_editor_property('ortho_width')
    h.ck(follow.get_target_view_width()<=intermediate<before,'wheel zoom interpolates toward target')
    yield 1.
    check_corners(bounds,cam,'wheel zoom')
    h.ck(follow.add_zoom_input(100),'large zoom request accepted');yield 1.5
    h.ck(abs(cam.get_editor_property('ortho_width')-768)<.1,'maximum enlargement limit')
    capture('03_zoom_in');yield .1
    check_corners(bounds,cam,'near limit')
    h.ck(follow.add_zoom_input(-100),'far zoom request accepted');yield 1.5
    h.ck(abs(cam.get_editor_property('ortho_width')-1400)<.1,'maximum reduction limit')
    check_corners(bounds,cam,'far limit')
    capture('04_zoom_out');yield .1
    after_ui=h.H.get_camera_rect(hud)
    h.ck(abs(initial_ui.z-after_ui.z)<1 and abs(initial_ui.w-after_ui.w)<1,'world zoom preserves HUD screen size')
    h.ck(ui.open_screen(unreal.ARUIScreen.INVENTORY,p).result==unreal.ARRequestResult.SUCCESS,'inventory opens')
    yield .25
    frozen=follow.get_target_view_width()
    h.ck(not follow.add_zoom_input(1),'inventory blocks camera input API')
    h.Q.scroll_design_point(p.get_component_by_class(unreal.ARRunUIComponent).get_root(),unreal.Vector2D(960,540),1.);yield .2
    h.ck(follow.get_target_view_width()==frozen,'inventory scroll cannot leak into zoom')
    p.get_component_by_class(unreal.ARRunUIComponent).force_close();yield .2
    unreal.GameplayStatics.set_game_paused(w,True)
    h.ck(not follow.add_zoom_input(1),'paused NPC/world cannot zoom')
    unreal.GameplayStatics.set_game_paused(w,False)
    runtime_value(follow,'allow_mouse_wheel_zoom',False)
    h.ck(not follow.add_zoom_input(1),'player wheel opt-out honored')
    runtime_value(follow,'allow_mouse_wheel_zoom',True)
    # Switch boundaries during a real in-flight zoom, preserving both current and target.
    follow.add_zoom_input(1.)
    current=cam.get_editor_property('ortho_width');target=follow.get_target_view_width()
    follow.set_camera_bounds(None,True)
    h.ck(abs(cam.get_editor_property('ortho_width')-current)<.001,'clearing geometry does not finish or reset in-flight zoom')
    h.ck(follow.get_target_view_width()==target,'clearing geometry preserves zoom target')
    follow.set_camera_bounds(bounds,True)
    h.ck(abs(cam.get_editor_property('ortho_width')-current)<.001,'assigning geometry does not finish or reset in-flight zoom')
    follow.add_zoom_input((follow.get_target_view_width()-1024.)/128.);yield 1.5
    cam.set_world_rotation(unreal.Rotator(pitch=-90,yaw=original_rotation.yaw+90,roll=0),False,False)
    yield .3
    check_corners(bounds,cam,'camera rotated ninety degrees')
    cam.set_world_rotation(original_rotation,False,False)
    runtime_value(cam,'aspect_ratio',4/3);yield .3
    check_corners(bounds,cam,'four by three view')
    bounds.set_box_extent(unreal.Vector(200,200,100),False);yield .25
    h.ck(not follow.does_view_fit_bounds(),'small room reports unavoidable outside margins')
    local=unreal.MathLibrary.inverse_transform_location(bounds.get_world_transform(),cam.get_world_location())
    h.ck(abs(local.x)<.1 and abs(local.y)<.1,'view larger than room centers both axes without jitter')
    bounds.set_box_extent(unreal.Vector(750,750,100),False);runtime_value(cam,'aspect_ratio',16/9)
    p.set_actor_location(unreal.Vector(0,0,z),False,False);follow.snap_to_target();yield .2
    carried_width=cam.get_editor_property('ortho_width');carried_target=follow.get_target_view_width()
    layout=r.get_layout();coord=r.get_context().room_key.coord
    edge=next(e for e in layout.edges if e.a==coord or e.b==coord)
    other=edge.b if edge.a==coord else edge.a
    direction=[(0,1),(0,-1),(-1,0),(1,0)].index((other.x-coord.x,other.y-coord.y))
    h.ck(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'real connected room transition accepted')
    for _ in range(150):
        if not r.is_busy():break
        yield .1
    yield .2
    h.ck(r.get_context().room_key.coord==other,'room transition actually completed rather than only accepting the request')
    h.ck(follow.get_camera_bounds() is None,'unbounded destination clears previous room constraint automatically')
    h.ck(abs(cam.get_editor_property('ortho_width')-carried_width)<.1,'destination preserves player zoom width')
    h.ck(follow.get_target_view_width()==carried_target,'destination preserves player zoom target')
    h.ck(follow.add_zoom_input(1),'wheel remains usable without destination bounds')
    h.ck(not unreal.SystemLibrary.is_valid(room),'departed physical room cleaned up')
    (h.O/'camera-samples.json').write_text(json.dumps(samples,ensure_ascii=False,indent=2),encoding='utf-8')

h.suite=suite
