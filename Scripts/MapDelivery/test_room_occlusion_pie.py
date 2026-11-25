"""Compare real enemy telegraphs with/without the saved map occlusion. PIE only."""
from pathlib import Path
import json,sys,os,math,struct,unreal
P=Path(unreal.Paths.project_dir());O=P/'Saved/MapOcclusion_20261105';sys.path.insert(0,str(P/'Scripts/MapDelivery'))
import test_facility_room_panels_pie as b
h,f,d=b.h,b.f,b.d;b.O=O;os.environ['AR_UI_RUN_NAME']='MapOcclusion'
records=[]
def record(**v):records.append(v);(O/'visual_cases.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
def shot(name):
 file=O/(name+'.png')
 for attempt in range(4):
  previous=file.stat().st_mtime_ns if file.exists() else 0
  h.Q.focus_viewport();yield .15;h.Q.capture_screen(str(file));yield .4
  if not file.exists() or file.stat().st_mtime_ns==previous:continue
  iw,ih=struct.unpack('>II',file.read_bytes()[16:24]);vw,vh=unreal.GameplayStatics.get_player_controller(h.state['world'],0).get_viewport_size()
  if abs(iw-vw)<=12 and abs(ih-vh)<=65:return
 raise AssertionError('게임 뷰포트 캡처 실패 '+name)
def projection(pc,v):
 q=pc.project_world_location_to_screen(v,False)
 if isinstance(q,unreal.Vector2D):return [q.x,q.y]
 return next([a.x,a.y] for a in q if isinstance(a,unreal.Vector2D))
def spawn_indicator(w,shape,at,face,radius=450):
 name='BP_EnemyTelegraph' if shape=='Circle' else 'BP_EnemyTelegraphLine'
 cls=unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Blueprints/Base/'+name+'.'+name+'_C');tr=unreal.Transform(location=at,rotation=unreal.Rotator(0,math.degrees(math.atan2(face.y,face.x)) if shape!='Circle' else 0,0))
 values=[('Duration',300.),('Facing',face)]+([('Radius',radius),('HalfAngle',180.)] if shape=='Circle' else [('Length',1000.),('Width',180.)])
 cdo=unreal.get_default_object(cls);old={k:cdo.get_editor_property(k) for k,v in values}
 try:
  for key,value in values:cdo.set_editor_property(key,value)
  a=h.K.spawn_probe_actor(w,cls,tr)
 finally:
  for key,value in old.items():cdo.set_editor_property(key,value)
 a.set_actor_tick_enabled(False);a.get_editor_property('MID').set_scalar_parameter_value('Progress',.5);return a
def suite():
 yield 2.5;yield from f.settled()
 r,w,p=h.state['runtime'],h.state['world'],h.state['player'];pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_ignore_move_input(True)
 for label,kind,cases in [('Normal',unreal.ARMapRoomKind.NORMAL,[(s,i) for i in range(4) for s in ['Circle','Line']]),('Boss',unreal.ARMapRoomKind.BOSS,[('Circle',1)]),('Shop',unreal.ARMapRoomKind.SHOP,[('Line',1)]),('Evolution',unreal.ARMapRoomKind.EVOLUTION,[('Circle',1),('Water',0)]),('Shrine',unreal.ARMapRoomKind.SHRINE,[('Circle',1)])]:
  target=next(v.coord for v in r.get_layout().rooms if r.get_room_definition_at(v.coord).room_kind==kind);yield from b.visit(target);yield from d.clear();yield .8
  host=r.get_current_host().get_owner();t=host.get_component_by_class(unreal.PaperTileMapComponent);h.state['tilemap']=t
  child=host.get_editor_property('RoomOcclusion').get_editor_property('ChildActor');h.ck(child is not None,label+' 전용 가림 액터 생성')
  view=child.get_component_by_class(unreal.PaperTileMapComponent);tm=t.get_editor_property('tile_map');width,height=tm.get_editor_property('map_width'),tm.get_editor_property('map_height')
  first=t.get_tile_center_position(0,0,0,True);last=t.get_tile_center_position(width-1,height-1,0,True);center=(first+last)*.5;center.z=p.get_actor_location().z
  anchor=view.get_tile_center_position(16,16,0,True)-first
  record(label=label,anchor=[anchor.x,anchor.y,anchor.z],source=str(t.get_editor_property('relative_rotation')),view=str(view.get_editor_property('relative_rotation')))
  h.ck(abs(anchor.x)<.01 and abs(anchor.y)<.01 and abs(anchor.z-.5)<.01,label+' 원래 벽 좌표와 시각 높이0.5cm')
  h.ck(view.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION,label+' 표시 타일 이동·전투 충돌 없음')
  h.ck(not t.is_visible() and view.is_visible(),label+' 바닥과 벽을 표시 타일맵 한 개로 렌더링')
  h.ck(view.get_editor_property('tile_map').get_editor_property('map_width')==width+32,label+' 방 크기에 맞춘 외부 검은 타일')
  p.set_actor_enable_collision(False);p.set_actor_hidden_in_game(True);p.set_actor_location(center,False,True);p.get_component_by_class(unreal.CameraComponent).set_editor_property('ortho_width',max(width,height)*100+1000);yield .5
  low=unreal.Vector(min(first.x,last.x)-50,min(first.y,last.y)-50,0);high=unreal.Vector(max(first.x,last.x)+50,max(first.y,last.y)+50,0)
  corners=[projection(pc,unreal.Vector(x,y,0)) for x in [low.x,high.x] for y in [low.y,high.y]];viewport=list(pc.get_viewport_size())
  for shape,edge in cases:
   name=f'{label}_{shape}_{edge}';yield from shot(name+'_Clean')
   if shape=='Water':at=b.point(120,150);face=unreal.Vector(1,0,0);radius=85
   else:
    gx,gy=[(0,height//2),(width-1,height//2),(width//2,0),(width//2,height-1)][edge];wall=t.get_tile_center_position(gx,gy,0,True);face=wall-center;face.z=0;face=face/face.length();at=wall-face*(350 if label in ['Shop','Evolution','Shrine'] else 120);radius=450
   at.z=85;a=spawn_indicator(w,'Circle' if shape=='Water' else shape,at,face,radius);yield .2
   t.set_visibility(True,False);child.set_actor_hidden_in_game(True);yield .2;yield from shot(name+'_Before')
   t.set_visibility(False,False);child.set_actor_hidden_in_game(False);yield .2;yield from shot(name+'_After')
   h.ck(unreal.SystemLibrary.is_valid(a),name+' 기존 적 표시 액터 유지');record(case=name,room=label,shape=shape,corners=corners,viewport=viewport,at=[at.x,at.y,at.z],width=width,height=height)
   a.destroy_actor();yield .2
  p.set_actor_hidden_in_game(False);p.set_actor_enable_collision(True)
  if label in ['Shop','Evolution','Shrine']:
   b.sweep((240,325) if label!='Evolution' else (240,290),(240,240) if label!='Evolution' else (240,230),True,label+' 기존 시설 충돌 유지');yield .2;yield from b.open_reachable(unreal.GameplayStatics.get_all_actors_of_class(w,unreal.MapFacilityNPC)[0],label+' 가림 적용 후')
 h.ck(unreal.GameplayStatics.get_player_character(w,0)==p,'맵 이동 후 원래 플레이어 유지')
h.suite=suite
