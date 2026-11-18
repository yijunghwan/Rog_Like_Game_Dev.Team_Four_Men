"""Saved main-map shop: art, dimensions, collisions, actual F/UI, doors and revisit. PIE only."""
from pathlib import Path
import json,math,os,sys,unreal as u
P=Path(u.Paths.project_dir());spec=Path(os.environ.get('AR_FACILITY_SPEC',str(P/'ArtSource/Production/20261115/Shop_CenteredGroup_v12/Engine/integration.json')));data=json.loads(spec.read_text(encoding='utf-8'));facility=data.get('facility','Shop');O=P/('Saved/'+data.get('run_name',facility+'Integration_20261115'));O.mkdir(parents=True,exist_ok=True)
os.environ['AR_UI_RUN_NAME']='Approved'+facility;os.environ['AR_UI_TEST_MAP']='/Game/Game/Maps/Main/LevelTestXY'
os.environ['AR_UI_TEST_WIDTH']='1280';os.environ['AR_UI_TEST_HEIGHT']='720'
sys.path[:0]=[str(P/'Scripts/Acquisition'),str(P/'Scripts/MapDelivery')]
import test_facility_dungeon_pie as dungeon
h,f=dungeon.h,dungeon.f;h.O=O
details=[]
def note(label,**kw):
    details.append({'label':label,**kw});(O/'pie_details.json').write_text(json.dumps(details,ensure_ascii=False,indent=2),encoding='utf-8')
def result(v):(O/'pie_result.json').write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
h.write_result=result
def point(x,y):
    t=h.state['tilemap'];a=t.get_tile_center_position(0,0,0,True);sx=t.get_tile_center_position(1,0,0,True)-a;sy=t.get_tile_center_position(0,1,0,True)-a
    v=a+sx*(13-y/32-.5)+sy*(x/32-.5);v.z=h.state['player'].get_actor_location().z;return v
def sweep(a,b,label):
    p=h.state['player'];p.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately();p.set_actor_location(point(*a),False,True);p.set_actor_location(point(*b),True,False)
    remain=(p.get_actor_location()-point(*b)).length();h.ck(remain>20,'실제 캡슐 통과 차단 '+label);note(label,remaining_cm=remain,actual=str(p.get_actor_location()));return p.get_actor_location()
def shot(name):h.Q.capture_screen(str(O/(name.replace('Shop_',facility+'_')+'.png')))
def sprites(n):return {c.get_name():c for c in n.get_components_by_class(u.PaperSpriteComponent)}
def suite():
    yield from f.settled();r,w,p=h.state['runtime'],h.state['world'],h.state['player']
    rooms=r.get_layout().rooms;target=next(v.coord for v in rooms if r.get_room_definition_at(v.coord).room_kind==getattr(u.ARMapRoomKind,facility.upper()))
    yield from dungeon.visit(target);yield from f.settled();yield .6
    host=r.get_current_host().get_owner();t=host.get_component_by_class(u.PaperTileMapComponent);h.state['tilemap']=t;tm=t.get_editor_property('tile_map')
    h.ck((tm.map_width,tm.map_height)==(13,23),'실제 상점23×13m')
    h.ck(tm.tile_width==32 and abs(tm.get_editor_property('pixels_per_unreal_unit')-.32)<1e-6,'실제32px/m')
    a=t.get_tile_center_position(0,0,0,True)
    h.ck(abs((t.get_tile_center_position(1,0,0,True)-a).length()-100)<.01,'실제 타일 간격100cm')
    npcs=u.GameplayStatics.get_all_actors_of_class(w,u.MapFacilityNPC);h.ck(len(npcs)==1,'독립 상인 한 명')
    npc=npcs[0];h.ck(npc.get_parent_actor() is None,'템플릿에 붙지 않은 NPC')
    context=npc.get_component_by_class(u.ARMapActorContextComponent);h.ck(str(context.get_editor_property('LogicalId'))=='Facility_'+facility,'기존 NPC 상태 식별자 유지')
    expect=point(*data['npc_pixel']);expect.z=npc.get_actor_location().z
    h.ck((npc.get_actor_location()-expect).length()<.05,'확정 여우 발 위치 일치')
    idle=npc.get_editor_property('Idle');h.ck(idle.get_num_frames()==8,'기존8프레임 대기 유지')
    cs=sprites(npc);keep={v['component'] for v in data['parts']}
    for name,c in cs.items():
        if name.startswith('Prop_') and name not in keep:h.ck(not c.is_visible(),'옛 소품 숨김 '+name)
    for part in data['parts']:
        c=cs[part['component']];sp=c.get_editor_property('source_sprite');h.ck(sp.get_path_name().endswith('SPR_'+part['name']+'.SPR_'+part['name']),'새 소품 연결 '+part['name'])
        h.ck(abs(sp.get_editor_property('pixels_per_unreal_unit')-.32)<1e-6,'소품32px/m '+part['name'])
    original_mask=next(v.entrance_mask for v in rooms if dungeon.coord(v.coord)==dungeon.coord(target));direction_type=type(host.get_editor_property('StageExitDirection'))
    # No yields inside this loop: the existing animation tick cannot rewrite a just-tested cell.
    for mask in range(16):
        for direction in range(4):host.call_method('SetDoorEnabled',(direction_type.cast(direction),bool(mask&(1<<direction))))
        for patch in data['door_patches']:
            cell=t.get_tile(patch['cell']%13,patch['cell']//13,0);want=patch['open'] if mask&(1<<patch['direction']) else patch['closed']
            h.ck(cell.get_editor_property('packed_tile_index')==want,'문16조합 타일 '+str((mask,patch['cell'])))
    for direction in range(4):host.call_method('SetDoorEnabled',(direction_type.cast(direction),bool(original_mask&(1<<direction))))
    yield .6
    occ=host.get_editor_property('RoomOcclusion').get_editor_property('ChildActor');h.ck(occ is not None and occ.get_class().get_name()=='BP_'+facility+'VisualOcclusion_C','상점 전용 외부/벽 가림')
    occmap=occ.get_component_by_class(u.PaperTileMapComponent).get_editor_property('tile_map');h.ck((occmap.map_width,occmap.map_height)==(45,55),'작은 방에 맞춘 외부 검은 영역')
    for cell in data.get('ivy_wall_cells',[]):h.ck(t.get_tile(cell['x'],cell['y'],0).get_editor_property('packed_tile_index')==cell['tile'],'작은 벽 넝쿨도 가림층과 같은 타일 사용')
    # Equip only in this transient run, to check player and held-weapon visibility together.
    load=p.get_loadout_component()
    if not any(v.kind==u.ARLoadoutItemKind.WEAPON for v in load.get_loadout_inventory()):
        da=u.load_asset('/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn');q=load.begin_loadout_acquisition(da);load.commit_loadout_acquisition(q.token)
    p.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately();camera=p.get_component_by_class(u.CameraComponent);old_width=camera.get_editor_property('ortho_width')
    p.set_actor_enable_collision(False);p.set_actor_location(point(368,208),False,True);p.set_actor_hidden_in_game(True)
    visuals=[v for v in u.GameplayStatics.get_all_actors_of_class(w,u.Actor) if v.get_class().get_name().endswith('_Visual_C')]
    for v in visuals:v.set_actor_hidden_in_game(True)
    camera.set_editor_property('ortho_width',1700);yield .5;shot('Shop_FullRoom');yield .1
    if data.get('connected_wall_edges'):
        for direction in range(4):host.call_method('SetDoorEnabled',(direction_type.cast(direction),False))
        yield .6;shot('Shop_Walls_AllClosed');yield .1
        camera.set_editor_property('ortho_width',1100)
        for name,focus in [('NW',(80,50)),('NE',(656,50)),('SW',(80,366)),('SE',(656,366))]:
            p.set_actor_location(point(*focus),False,True);yield .2;shot('Shop_WallCorner_'+name);yield .1
        for direction in range(4):host.call_method('SetDoorEnabled',(direction_type.cast(direction),True))
        yield .6
        for name,focus in [('North',(368,50)),('South',(368,366)),('West',(80,208)),('East',(656,208))]:
            p.set_actor_location(point(*focus),False,True);yield .2;shot('Shop_DoorFinish_'+name);yield .1
        for direction in range(4):host.call_method('SetDoorEnabled',(direction_type.cast(direction),bool(original_mask&(1<<direction))))
        p.set_actor_location(point(368,208),False,True);yield .6
    p.set_actor_hidden_in_game(False)
    for v in visuals:v.set_actor_hidden_in_game(False)
    p.set_actor_enable_collision(True);camera.set_editor_property('ortho_width',1400)
    note('player_sprite_materials',sprites=[{'actor':a.get_class().get_name(),'component':c.get_name(),'material':c.get_material(0).get_path_name() if c.get_material(0) else None,'blend':str(c.get_material(0).get_base_material().get_editor_property('blend_mode')) if c.get_material(0) else None,'priority':c.get_editor_property('translucency_sort_priority')} for a in [p]+visuals for c in a.get_components_by_class(u.PrimitiveComponent) if isinstance(c,(u.PaperSpriteComponent,u.PaperFlipbookComponent))])
    probes=data.get('collision_probes',[('Crates_Back',(240,170),(240,220)),('Counter_Front',(366,310),(366,206)),('Jars_Back',(480,180),(480,230)),('Basket_Front',(270,300),(270,220))])
    for name,start,end in probes:
        sweep(start,end,name);yield .2;shot('Shop_'+name);yield .1
    if data.get('render_full_source'):
        for name,start,end in [('NorthWall',(200,70),(200,0)),('SouthWall',(250,340),(250,416)),('WestWall',(70,280),(0,280)),('EastWall',(666,280),(736,280))]:sweep(start,end,name)
    if data.get('removed_wall_props'):
        for name in data['removed_wall_props']:h.ck(cs[name].get_editor_property('source_sprite') is None and not cs[name].is_visible(),'벽 장식 제거 '+name)
        root_box=next(c for c in npc.get_components_by_class(u.BoxComponent) if c.get_name()=='FacilityFootprint_4');h.ck(root_box.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION,'제거한 뿌리 충돌 없음')
        p.set_actor_location(point(64,100),False,True);p.set_actor_location(point(64,52),True,False);h.ck((p.get_actor_location()-point(64,52)).length()<1,'옛 뿌리 자리 실제 이동 가능')
    sweep(*data.get('f_approach',[(366,310),(366,206)]),'F 접근');npc.get_editor_property('Services').prepare_assets()
    for _ in range(400):
        p.get_interaction_component().refresh_interaction_candidate()
        if npc.get_editor_property('Services').is_ready() and p.get_interaction_component().get_current_candidate()==npc:break
        yield .05
    h.ck(p.get_interaction_component().get_current_candidate()==npc,'충돌 밖에서 F 후보 도달');yield .2
    h.ck(npc.is_prompt_visible(),'머리 위 F 표시');shot('Shop_F_Prompt');yield .1
    old_aim=p.get_aim_direction();rotation=camera.get_world_rotation();right=u.MathLibrary.get_right_vector(rotation);up=u.MathLibrary.get_up_vector(rotation)
    for angle in [0,90,180,-90]:
        a=math.radians(angle);p.set_aim_world_location(p.get_actor_location()+(right*math.cos(a)+up*math.sin(a))*1000)
        p.call_method('UpdateBodyPresentation')
        for v in visuals:v.call_method('ResetIdle');v.call_method('UpdateBlade')
        yield .18;shot('Shop_Counter_Aim_'+str(angle));yield .08
    p.set_aim_world_location(p.get_actor_location()+old_aim*1000)
    h.Q.focus_viewport();h.K.input_player_key(w,'F',True);yield .08;h.K.input_player_key(w,'F',False);yield .5
    h.ck(p.get_ui_manager_component().is_screen_open() and f.root() is not None,'F로 기존 상점 UI 열림');h.ck(u.GameplayStatics.is_game_paused(w),'상점 UI 중 일시정지');shot('Shop_UI');yield .1
    offers=[]
    if facility=='Shop':
        offers=[str(x.offer_id) for x in npc.get_editor_property('Services').get_record().offers] if hasattr(npc.get_editor_property('Services').get_record().offers[0],'offer_id') else []
    yield from f.close();camera.set_editor_property('ortho_width',old_width)
    entry=next(v for v in r.get_layout().rooms if dungeon.coord(v.coord)==dungeon.coord(target));direction=next(i for i in range(4) if entry.entrance_mask&(1<<i))
    door=host.get_editor_property('Door_'+['Up','Down','Left','Right'][direction]).get_editor_property('ChildActor');h.ck(door is not None,'실제 연결 문 액터')
    pos=door.get_actor_location();pos.z=p.get_actor_location().z;old_id=r.get_context().room_instance_id;p.set_actor_location(pos,False,True)
    yield .8;yield from f.settled();h.ck(r.get_context().room_instance_id!=old_id,'실제 문 겹침으로 다른 방 이동')
    yield from dungeon.visit(target);yield from f.settled();yield .4
    h.ck(len(u.GameplayStatics.get_all_actors_of_class(w,u.MapFacilityNPC))==1,'재방문 상인 중복 없음')
    h.ck(r.get_current_host().get_owner().get_component_by_class(u.PaperTileMapComponent).get_editor_property('tile_map').map_width==13,'재방문 새 상점 유지')
    note('completed',room=str(target),source_art=data.get('source_name','Shop_CenteredGroup_v12'),screen_m=[23,13],original_entrance_mask=original_mask,offers_before=offers)
h.suite=suite
