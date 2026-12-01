"""Actual saved LevelTestXY pillar placement, sweeps, navigation and depth. No saves."""
from pathlib import Path
import sys,json,time
import unreal as u
import os
P=Path(u.Paths.project_dir());O=P/os.environ.get('AR_PILLAR_VALIDATION_OUT','Saved/PillarPlacement_20261113');O.mkdir(parents=True,exist_ok=True)
sys.path[:0]=[str(P/'Scripts/Acquisition'),str(P/'Scripts/MapDelivery')]
import test_facility_dungeon_pie as dungeon
from room_variant_layouts import layouts,world_point
h,f=dungeon.h,dungeon.f
ROOT='/Game/Game/Maps/Variants';ART=ROOT+'/Art/Pillars';evidence={}
def result(value):
    (O/'pie-result.json').write_text(json.dumps({**value,**evidence},ensure_ascii=False,indent=2),encoding='utf-8')
h.write_result=result
def shot(name):
    h.Q.capture_screen(str(O/(name+'.png')))
    yield .2
def suite():
    yield from f.settled()
    r,p,w=h.state['runtime'],h.state['player'],h.state['world']
    u.GameplayStatics.get_player_controller(w,0).set_ignore_move_input(True)
    room=layouts()['Cliff_0'];floor=r.get_layout()
    h.ck(len(floor.rooms)==15,'기본 층15개 유지')
    targets=[v.coord for v in floor.rooms if str(r.get_room_definition_at(v.coord).variant_id)=='Cliff_0']
    h.ck(bool(targets),'고정 시드의 실제 기둥방 존재')
    yield from dungeon.visit(targets[0]);yield from dungeon.clear();yield 1.5
    host=r.get_current_host().get_owner();tm=host.get_editor_property('TileMap')
    cls=u.load_class(None,ART+'/BP_SquarePillar.BP_SquarePillar_C')
    actors=[a for a in u.GameplayStatics.get_all_actors_of_class(w,cls) if not a.get_editor_property('hidden')]
    h.ck(len(actors)==8,'실제 기둥8개 · 가로4개×세로2줄')
    evidence['actor_locations']=[str(a.get_actor_location()) for a in actors]
    h.ck((tm.get_editor_property('tile_map').map_width,tm.get_editor_property('tile_map').map_height)==(19,33),'33×19m 방 유지')
    def point(x,y,z=None):
        v=tm.get_tile_center_position(x,y,0,True)
        return u.Vector(v.x,v.y,p.get_actor_location().z if z is None else z)
    for y in range(1,32):
        for x in range(1,18):
            h.ck(0<=tm.get_tile(x,y,0).get_editor_property('packed_tile_index')<=3,'예전 기둥 벽 고리 제거 '+str((x,y)))
    # 2026-11-26: footprint size comes from room_variant_layouts (2×2 now; the centre may fall between tiles).
    def centre(x,y,width,height,z=None):
        return (point(x,y,z)+point(x+width-1,y+height-1,z))*.5
    ax,ay=point(1,0)-point(0,0),point(0,1)-point(0,0)
    for i,(x,y,width,height) in enumerate(room['pillars']):
        at=centre(x,y,width,height,0);actor=min(actors,key=lambda a:(a.get_actor_location()-at).length())
        h.ck((actor.get_actor_location()-at).length()<.1,'기둥 발밑과 배치 좌표 일치 '+str(i))
        visual=actor.get_component_by_class(u.PaperTileMapComponent)
        # Pillar tile map: one padding tile, then the footprint at tiles 1..height (x) and 1..width (y).
        center=(visual.get_tile_center_position(1,1,0,True)+visual.get_tile_center_position(height,width,0,True))*.5
        evidence.setdefault('render_centers',[]).append(dict(index=i,actor=str(at),render=str(center),local=str((visual.get_tile_center_position(1,1,0,False)+visual.get_tile_center_position(height,width,0,False))*.5),rotation=str(visual.get_editor_property('relative_rotation')),location=str(visual.get_editor_property('relative_location')),tilemap=visual.get_editor_property('tile_map').get_path_name()))
        h.ck(abs(center.x-at.x)<.1 and abs(center.y-at.y)<.1,'그림 받침과 충돌 중심 정렬 '+str(i))
        h.ck(visual.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION,'그림 자체의 별도 충돌 없음 '+str(i))
        h.ck(abs(visual.get_editor_property('tile_map').get_editor_property('pixels_per_unreal_unit')-.32)<1e-6,'기둥32px/m '+str(i))
        for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)]:
            end=centre(x,y,width,height);start=end+ax*(dx*3)+ay*(dy*3)
            p.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately()
            p.set_actor_location(start,False,True);p.set_actor_location(end,True,False)
            h.ck((p.get_actor_location()-end).length()>100,'실제 캡슐 네 방향 차단 '+str((i,dx,dy)))
        start,end=point(x-2,y),point(x+width+1,y)
        path=u.NavigationSystemV1.find_path_to_location_synchronously(w,start,end,p)
        h.ck(path is not None and path.is_valid() and not path.is_partial() and len(path.path_points)>2,'실제 내비 기둥 우회 '+str(i))
    for a,b in [((9,1),(9,31)),((1,16),(17,16))]:
        start,end=point(*a),point(*b)
        p.set_actor_location(start,False,True);p.set_actor_location(end,True,False)
        h.ck((p.get_actor_location()-end).length()<.1,'중앙 십자 통로 이동 '+str((a,b)))
    for x,y in room['doors'].values():
        h.ck(x in [0,18] or y in [0,32],'문 벽 중앙 유지')
    anchors=[host.get_editor_property('Spawn_'+n).get_world_location() for n in ['Up','Down','Left','Right']]
    h.ck(abs(anchors[0].x-anchors[1].x)<.1 and abs(anchors[2].y-anchors[3].y)<.1,'미니맵 직교 축 유지')
    view=p.get_component_by_class(u.ARRunUIComponent).get_mini_map()
    h.ck(any(n.current and dungeon.coord(n.coordinate)==dungeon.coord(targets[0]) for n in view.nodes),'미니맵 현재 방 유지')
    load=p.get_loadout_component();definition=u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur')
    q=load.begin_loadout_acquisition(definition);load.commit_loadout_acquisition(q.token)
    camera=p.get_top_down_camera();original_width=camera.get_editor_property('ortho_width')
    p.set_actor_location(u.Vector(0,0,p.get_actor_location().z),False,True)
    camera.set_editor_property('ortho_width',4000);yield 3.
    yield from shot('Pillars_FullRoom')
    a=min(actors,key=lambda a:abs(a.get_actor_location().x-400)+abs(a.get_actor_location().y+400))
    at=a.get_actor_location();camera.set_editor_property('ortho_width',1300)
    visual=a.get_component_by_class(u.PaperTileMapComponent)
    body=p.get_component_by_class(u.PaperFlipbookComponent)
    for suffix,offset,side,faded in [('Behind',240,0,True),('Front',-240,0,False),('Behind_Clear',240,250,False)]:
        p.set_actor_location(u.Vector(at.x+offset,at.y+side,p.get_actor_location().z),False,True);yield .2
        expected='TranslucentUnlitSpriteMaterial' if faded else 'MaskedUnlitSpriteMaterial'
        h.ck(visual.get_material(0).get_name()==expected and abs(visual.get_tile_map_color().a-(.45 if faded else 1))<.01,
             '플레이어를 가리는 기둥만 반투명 '+suffix)
        camera_rotation=u.GameplayStatics.get_player_camera_manager(w,0).get_camera_rotation()
        depth=u.MathLibrary.dot_vector_vector(visual.get_world_location()-body.get_world_location(),u.MathLibrary.get_forward_vector(camera_rotation))
        h.ck(abs(depth-(2 if offset<0 else -2))<.05,'발 위치에 맞춘 기둥 렌더 깊이 '+suffix)
        yield from shot('Pillar_'+suffix)
    p.set_actor_location(u.Vector(at.x+240,at.y,p.get_actor_location().z),False,True);yield .2
    telegraph_class=u.load_class(None,'/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyTelegraph.BP_EnemyTelegraph_C')
    cdo=u.get_default_object(telegraph_class);old={k:cdo.get_editor_property(k) for k in ['Duration','Radius','HalfAngle']}
    try:
        for k,v in [('Duration',300.),('Radius',250.),('HalfAngle',180.)]:cdo.set_editor_property(k,v)
        telegraph=h.K.spawn_probe_actor(w,telegraph_class,u.Transform(location=u.Vector(at.x,at.y,85)))
    finally:
        for k,v in old.items():cdo.set_editor_property(k,v)
    telegraph.set_actor_tick_enabled(False);telegraph.get_editor_property('MID').set_scalar_parameter_value('Progress',.5)
    yield .4;yield from shot('Pillar_Effect_Masked')
    a.set_actor_hidden_in_game(True);yield .2;yield from shot('Pillar_Effect_Open')
    h.ck(u.SystemLibrary.is_valid(telegraph),'기둥 가림은 공격표시 액터·판정을 삭제하지 않음')
    a.set_actor_hidden_in_game(False);telegraph.destroy_actor()
    # Capture again after both material permutations have rendered and warmed.
    p.set_actor_location(u.Vector(0,0,p.get_actor_location().z),False,True)
    camera.set_editor_property('ortho_width',4000);yield 1.
    yield from shot('Pillars_FullRoom')
    camera.set_editor_property('ortho_width',original_width)
    p.set_actor_location(u.Vector(0,0,p.get_actor_location().z),False,True)
    other=next(v.coord for v in floor.rooms if str(r.get_room_definition_at(v.coord).variant_id)!='Cliff_0')
    yield from dungeon.visit(other)
    h.ck(not [a for a in u.GameplayStatics.get_all_actors_of_class(w,cls) if not a.get_editor_property('hidden')],'기둥방 이탈 시 이전 기둥 숨김·정리')
    yield from dungeon.visit(targets[0]);yield .2
    h.ck(len([a for a in u.GameplayStatics.get_all_actors_of_class(w,cls) if not a.get_editor_property('hidden')])==8,'재입장 시 기둥8개·중복 없음')
h.suite=suite
