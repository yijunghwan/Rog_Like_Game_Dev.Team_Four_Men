"""Inspect existing NPC label geometry on rapid real offer-selection clicks; no NPC changes."""
from pathlib import Path
import sys,json,unreal
P=Path(unreal.Paths.project_dir()).resolve()
(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
sys.path.insert(0,str(P/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
frames=[]
def sample(cycle,frame):
 page=h.named(f.root(),'FacilityPage');rows=[]
 for item in h.descendants(page):
  if isinstance(item,unreal.TextBlock) and item.get_text():
   r=h.H.get_widget_rect(item)
   rows.append({'text':str(item.get_text()),'rect':[r.x,r.y,r.z,r.w],'presented':h.H.is_widget_presented(item)})
 frames.append({'cycle':cycle,'frame':frame,'labels':rows})
 if cycle<3:h.shot(f'NPCButtonFrames_{cycle}_{frame}')
def suite():
 yield from f.settled()
 npc=f.spawn('Shop');yield from f.open_f(npc)
 money=f.money();record=f.service(npc).get_record()
 for cycle in range(8):
  page=h.named(f.root(),'FacilityPage')
  buttons=[]
  for b in h.descendants(page):
   if not isinstance(b,unreal.Button):continue
   labels=[str(x.get_text()) for x in h.descendants(b) if isinstance(x,unreal.TextBlock)]
   if len(labels)>=2 and any('골드' in text for text in labels):buttons.append(b)
  h.ck(len(buttons)==6,'six offer tiles identified by name and price labels')
  b=buttons[cycle%6]
  h.ck(h.H.click_widget(b,'LeftMouseButton'),'actual offer selection '+str(cycle))
  for frame in range(4):sample(cycle,frame);yield 0
  h.ck(h.state['player'].get_ui_manager_component().is_screen_open(),'screen remains open after selection')
 h.ck(f.money()==money,'diagnosis did not purchase or reroll')
 (h.O/'NPCButtonFrames-evidence.json').write_text(json.dumps(frames,ensure_ascii=False,indent=2),encoding='utf-8')
 yield from f.close()
h.suite=suite
