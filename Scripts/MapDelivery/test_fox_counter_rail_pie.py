"""Current facility regression, then fox idle frames and rear-rail layer ordering."""
from pathlib import Path
import os,sys,json,unreal
P=Path(unreal.Paths.project_dir());O=P/'Saved/FoxCounterRail_20261105'
sys.path.insert(0,str(P/'Scripts/MapDelivery'))
import test_facility_prop_depth_pie as base
h,b=base.h,base.b;base.O=O;b.O=O;h.O=O;os.environ['AR_UI_RUN_NAME']='FoxCounterRail'
def suite():
 yield from base.suite()
 r,w,p=h.state['runtime'],h.state['world'],h.state['player']
 target=next(v.coord for v in r.get_layout().rooms if r.get_room_definition_at(v.coord).room_kind==unreal.ARMapRoomKind.SHOP)
 yield from b.visit(target);yield .3
 h.state['tilemap']=r.get_current_host().get_owner().get_component_by_class(unreal.PaperTileMapComponent)
 n=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.MapFacilityNPC)[0];cs=base.props(n)
 rail,counter,npc=cs['Prop_CounterRail'],cs['Prop_Counter'],n.get_editor_property('NPCSprite')
 p.set_actor_tick_enabled(False);p.set_actor_enable_collision(False)
 for y in [180,220,245,310]:
  p.set_actor_location(b.point(240,y),False,True);yield .15
  order=[v.get_editor_property('translucency_sort_priority') for v in [rail,npc,counter]]
  h.ck(order[0]<order[1]<order[2],'rear rail < fox < tabletop at player row '+str(y))
 h.ck(npc.get_flipbook().get_num_frames()==8,'original eight idle frames')
 p.set_actor_location(b.point(240,245),False,True);p.set_actor_hidden_in_game(True)
 visual=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.Actor) if a.get_class().get_name().endswith('_Visual_C'));visual.set_actor_hidden_in_game(True)
 p.get_component_by_class(unreal.CameraComponent).set_editor_property('ortho_width',800)
 npc.stop();records=[]
 for frame in range(8):
  npc.set_playback_position_in_frames(frame,False);yield .18
  h.ck(npc.get_playback_position_in_frames()==frame,'fox frame '+str(frame))
  file=O/f'Fox_Idle_{frame:02}.png';h.Q.capture_screen(str(file));yield .08
  records.append({'frame':frame,'screenshot':str(file)})
 (O/'idle_frames.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
 npc.play();p.set_actor_hidden_in_game(False);visual.set_actor_hidden_in_game(False);p.set_actor_enable_collision(True);p.set_actor_tick_enabled(True)
 b.sweep((240,330),(240,240),True,'counter collision after rail fix');yield from b.open_reachable(n,'fox rail F/UI')
h.suite=suite
