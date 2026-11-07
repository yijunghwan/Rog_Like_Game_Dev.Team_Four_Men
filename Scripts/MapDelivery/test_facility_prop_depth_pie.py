"""Real saved rooms, held weapon, per-prop sides and collision; transient PIE only."""
from pathlib import Path
import sys,json,os,math,unreal
P=Path(unreal.Paths.project_dir());O=P/'Saved/FacilityPropDepth_20261105'
sys.path.insert(0,str(P/'Scripts/MapDelivery'))
import test_facility_room_panels_pie as b
h,f,d=b.h,b.f,b.d;b.O=O;h.O=O;os.environ['AR_UI_RUN_NAME']='FacilityPropDepth'
spec=json.loads((O/'parts.json').read_text(encoding='utf-8'));records=[]
def note(**v):records.append(v);(O/'visual_details.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
def props(n):return {c.get_name():c for c in n.get_components_by_class(unreal.PaperSpriteComponent)}
def suite():
 yield from b.suite()
 r,w,p=h.state['runtime'],h.state['world'],h.state['player'];camera=p.get_component_by_class(unreal.CameraComponent)
 load=p.get_loadout_component()
 if not any(i.kind==unreal.ARLoadoutItemKind.WEAPON for i in load.get_loadout_inventory()):
  da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn');q=load.begin_loadout_acquisition(da);load.commit_loadout_acquisition(q.token);yield .3
 h.ck(any(i.kind==unreal.ARLoadoutItemKind.WEAPON for i in load.get_loadout_inventory()),'actual held weapon preserved')
 visual=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.Actor) if a.get_class().get_name().endswith('_Visual_C'))
 for kind,roomkind in [('Fox',unreal.ARMapRoomKind.SHOP),('Lake',unreal.ARMapRoomKind.EVOLUTION),('Stag',unreal.ARMapRoomKind.SHRINE)]:
  target=next(v.coord for v in r.get_layout().rooms if r.get_room_definition_at(v.coord).room_kind==roomkind)
  yield from b.visit(target);yield .4
  h.state['tilemap']=r.get_current_host().get_owner().get_component_by_class(unreal.PaperTileMapComponent)
  n=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.MapFacilityNPC)[0];cs=props(n)
  back=n.get_editor_property('BackSprite');p.set_actor_tick_enabled(False);p.set_actor_enable_collision(False)
  for part in spec['rooms'][kind]['parts']:
   c=cs['Prop_'+part['name']];h.ck(c.get_attach_parent()==back,kind+' '+part['name']+' actual facing attachment')
   # Check the two depth cases independently of navigability, then test real approaches below.
   for behind,y in [(True,part['ground_y']-12),(False,part['ground_y']+12)]:
    p.set_actor_location(b.point(240,y),False,True);yield .08
    h.ck(c.is_visible()==(behind or not part['overlay']),kind+' '+part['name']+' overlay visibility '+str(behind))
    h.ck(('M_FacilityOccluder' in c.get_material(0).get_path_name())==behind,kind+' '+part['name']+' material '+str(behind))
    h.ck((c.get_editor_property('translucency_sort_priority')>0)==behind,kind+' '+part['name']+' order '+str(behind))
  p.set_actor_enable_collision(True);camera.set_editor_property('ortho_width',1100)
  cases={'Fox':[('CratesBehind',(140,150),(140,235)),('CratesFront',(140,315),(140,240)),('JarsBehind',(347,185),(347,255)),('CounterFront',(240,330),(240,240))],
   'Lake':[('RockSWBehind',(70,370),(70,430)),('RockSWFront',(70,451),(70,421))],
   'Stag':[('OuterRockBehind',(320,258),(320,307)),('OuterRockFront',(320,340),(320,300)),('PoolFront',(240,330),(240,240))]}[kind]
  for label,start,end in cases:
   at=b.sweep(start,end,True,kind+' '+label+' solid approach');yield .15
   for angle in ([0,90,180,-90] if label in ['CratesBehind','CounterFront'] else [0]):
    rot=camera.get_world_rotation();right=unreal.MathLibrary.get_right_vector(rot);up=unreal.MathLibrary.get_up_vector(rot);a=math.radians(angle)
    p.set_aim_world_location(p.get_actor_location()+(right*math.cos(a)-up*math.sin(a))*1000);p.call_method('UpdateBodyPresentation');visual.call_method('ResetIdle');visual.call_method('UpdateBlade');yield .15
    file=O/f'{kind}_{label}_{angle}.png';h.Q.capture_screen(str(file));yield .08
    note(kind=kind,label=label,angle=angle,location=str(p.get_actor_location()),screenshot=str(file),components=[{'name':c.get_name(),'visible':c.is_visible(),'priority':c.get_editor_property('translucency_sort_priority'),'location':str(c.get_world_location())} for name,c in cs.items() if name.startswith('Prop_')])
  p.set_actor_tick_enabled(True);camera.set_editor_property('ortho_width',1700);yield .2
  p.set_actor_hidden_in_game(True);visual.set_actor_hidden_in_game(True);yield .15;h.Q.capture_screen(str(O/(kind+'_Full.png')));yield .1
  p.set_actor_hidden_in_game(False);visual.set_actor_hidden_in_game(False);camera.set_editor_property('ortho_width',1100)
  b.sweep((240,330),(240,240),True,kind+' interaction approach');yield from b.open_reachable(n,kind+' per-prop regression')
 h.ck(unreal.GameplayStatics.get_player_character(w,0)==p,'same player throughout')
h.suite=suite
