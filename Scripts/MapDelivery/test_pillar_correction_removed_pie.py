"""Check the saved rollback without modifying character assets or saving PIE fixtures."""
from pathlib import Path
import os,sys,json
import unreal as u
P=Path(u.Paths.project_dir());O=P/'Saved/PillarCorrectionRemoval_20261117'
os.environ.update(AR_UI_RUN_NAME='PillarCorrectionRemoved',AR_UI_TEST_MAP='/Game/Game/Maps/Main/LevelTestXY',AR_UI_TEST_WIDTH='1280',AR_UI_TEST_HEIGHT='720')
sys.path[:0]=[str(P/'Scripts/Acquisition'),str(P/'Scripts/MapDelivery')]
import test_facility_dungeon_pie as d
from room_variant_layouts import layouts,world_point
h,f=d.h,d.f;h.O=O;details={}
def result(v):(O/'pie-result.json').write_text(json.dumps({**v,**details},ensure_ascii=False,indent=2),encoding='utf-8')
h.write_result=result
ART='/Game/Game/Maps/Variants/Art/Pillars/'
def suite():
 yield from f.settled();yield .3
 r,p,w=h.state['runtime'],h.state['player'],h.state['world'];body=p.get_component_by_class(u.PaperFlipbookComponent)
 original=body.get_material(0);priority=body.get_editor_property('translucency_sort_priority')
 u.GameplayStatics.get_player_controller(w,0).set_ignore_move_input(True)
 target=next(v.coord for v in r.get_layout().rooms if str(r.get_room_definition_at(v.coord).variant_id)=='Cliff_0')
 cls=u.load_class(None,ART+'BP_SquarePillar.BP_SquarePillar_C')
 yield from d.visit(target);yield from d.clear();yield .4
 def check_room(label):
  poles=u.GameplayStatics.get_all_actors_of_class(w,cls)
  h.ck(len(poles)==8,'Eight approved pillars '+label)
  h.ck(not any(a.get_class().get_name()=='BP_PillarDepthManager_C' for a in u.GameplayStatics.get_all_actors_of_class(w,u.Actor)),'No room-only character correction '+label)
  h.ck(body.get_material(0)==original and body.get_editor_property('translucency_sort_priority')==priority,'Character material and order untouched '+label)
  layout=u.GameplayStatics.get_all_actors_of_class(w,u.load_class(None,'/Game/Game/Maps/Variants/BP_Layout_Cliff_0.BP_Layout_Cliff_0_C'))[0]
  boxes=[c for c in layout.get_components_by_class(u.BoxComponent) if abs(c.get_editor_property('box_extent').x-150)<.01 and abs(c.get_editor_property('box_extent').y-150)<.01]
  h.ck(len(boxes)==8,'Eight original ground blockers '+label)
  for pole in poles:
   at=pole.get_actor_location()
   h.ck(any(abs(c.get_world_location().x-at.x)<.1 and abs(c.get_world_location().y-at.y)<.1 for c in boxes),'No 75cm collision offset '+str(at))
   for dx,dy in [(-1,0),(1,0),(0,-1),(0,1)]:
    p.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately()
    p.set_actor_location(u.Vector(at.x+dx*400,at.y+dy*400,p.get_actor_location().z),False,True)
    p.set_actor_location(u.Vector(at.x,at.y,p.get_actor_location().z),True,False)
    h.ck((p.get_actor_location()-u.Vector(at.x,at.y,p.get_actor_location().z)).length()>175,'Original four-sided blocking '+str((at,dx,dy)))
  return poles
 poles=check_room('Entry')
 p.set_actor_location(u.Vector(0,0,p.get_actor_location().z),False,True);p.get_top_down_camera().set_editor_property('ortho_width',4000.)
 yield 1.;h.Q.capture_screen(str(O/'Pillars_NoCorrection.png'));yield .2
 start=next(v.coord for v in r.get_layout().rooms if r.get_room_definition_at(v.coord).room_kind==u.ARMapRoomKind.START)
 yield from d.visit(start);yield .2
 h.ck(body.get_material(0)==original and body.get_editor_property('translucency_sort_priority')==priority,'No correction restoration needed on exit')
 yield from d.visit(target);yield .2;check_room('Reentry')
 details['pillars']=len(poles);details['body_material']=original.get_path_name()
h.suite=suite
