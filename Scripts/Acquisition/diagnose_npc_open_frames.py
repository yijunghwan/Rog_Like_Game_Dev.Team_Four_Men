"""Read-only saved map/seed and transient real-F rapid-open frame evidence."""
from pathlib import Path
import sys,json,os,unreal
P=Path(unreal.Paths.project_dir()).resolve()
(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
sys.path.insert(0,str(P/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
evidence={'frames':[],'cycles':[]}
def sample(kind,cycle,frame):
 p=h.state['player'];ui=p.get_ui_manager_component();c=p.get_component_by_class(unreal.ARRunUIComponent);root=c.get_root()
 d={'kind':kind,'cycle':cycle,'frame':frame,'open':ui.is_screen_open(),'root':root.get_path_name() if root else None}
 if root:
  for name in ['ScreenCanvas','FacilityPage','InventoryPage','PageTitle']:
   item=h.H.find_named_widget(root,name)
   if item:
    rect=h.H.get_widget_rect(item);d[name]={'rect':[rect.x,rect.y,rect.z,rect.w],'visible':str(item.get_visibility()),'presented':h.H.is_widget_presented(item)}
 evidence['frames'].append(d)
 if frame in (0,1,2,9):h.shot(f'NPCOpenFrames_{kind}_{cycle}_{frame}')
def suite():
 yield from f.settled()
 p=h.state['player'];w=h.state['world'];r=h.state['runtime']
 evidence['map']={'manager':r.get_owner().get_path_name(),'initial_seed':r.get_editor_property('initial_seed'),'initial_floor':r.get_editor_property('initial_floor').get_path_name(),'room_count':len(r.get_layout().rooms)}
 h.ck(evidence['map']['initial_seed']==1,'saved dungeon initial seed1 confirmed')
 for kind in ['Shop','Evolution','Shrine']:
  npc=f.spawn(kind);f.service(npc).prepare_assets()
  p.set_actor_location(npc.get_actor_location(),False,False)
  for _ in range(900):
   p.get_interaction_component().refresh_interaction_candidate()
   if f.service(npc).is_ready() and p.get_interaction_component().get_current_candidate()==npc:break
   yield .03
  h.ck(f.service(npc).is_ready(),'NPC ready '+kind)
  for cycle in range(2):
   h.Q.focus_viewport();h.K.input_player_key(w,'F',True);h.K.input_player_key(w,'F',False)
   for frame in range(10):
    sample(kind,cycle,frame)
    if frame in (2,4,6):h.Q.send_key('F',True);h.Q.send_key('F',False)
    yield 0
   h.ck(p.get_ui_manager_component().is_screen_open(),'rapid F keeps one screen '+kind)
   evidence['cycles'].append({'kind':kind,'cycle':cycle,'root':f.root().get_path_name()})
   yield from f.close()
  npc.set_map_actor_active(False)
 (h.O/'NPCOpenFrames-evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
h.suite=suite
