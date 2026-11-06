"""Diagnosis only: actual failed NPC clicks/page return and first-frame text measurements."""
from pathlib import Path
import sys,json,os,unreal
P=Path(unreal.Paths.project_dir()).resolve()
(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
sys.path.insert(0,str(P/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
NAME=os.environ.get('AR_UI_RUN_NAME','NPCReflow')
data={'frames':[],'settings':[]}
def sample(kind,cycle,index):
 root=f.root();rows=[]
 page=h.H.find_named_widget(root,'FacilityPage')
 for item in h.descendants(page):
  if isinstance(item,(unreal.TextBlock,unreal.ARRunRichText)):
   text=str(item.get_text())
   if not text:continue
   r=h.H.get_widget_rect(item);desired=item.get_desired_size()
   rows.append({'object':item.get_path_name(),'class':item.get_class().get_name(),'text':text,'desired':[desired.x,desired.y],'rect':[r.x,r.y,r.z,r.w]})
 data['frames'].append({'kind':kind,'cycle':cycle,'frame':index,'labels':rows})
 if cycle<2:h.shot(f'{NAME}_{kind}_{cycle}_{index}')
def suite():
 yield from f.settled()
 p=h.state['player'];w=h.state['world']
 f.setstat(unreal.ARStatType.MAX_HEALTH,200)
 current=p.get_health_component().get_current_health()
 if current>100:f.hurt(current-100)
 for kind in ['Shrine','Shop','Evolution']:
  f.setstat(unreal.ARStatType.MONEY,62 if kind=='Shrine' else 0)
  if kind=='Evolution':
   da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn')
   load=p.get_loadout_component();pending=load.begin_loadout_acquisition(da);load.commit_loadout_acquisition(pending.token)
  npc=f.spawn(kind);yield from f.open_f(npc);service=f.service(npc)
  settings=service.get_editor_property('Settings')
  data['settings'].append({'kind':kind,'money':f.money(),'heal_price':settings.heal_price,'health':p.get_health_component().get_current_health(),'maximum':p.get_health_component().get_max_health()})
  for cycle in range(4):
   if kind=='Evolution':
    yield from h.key('I')
    h.ck(h.Q.send_key('Escape',True),'native NPC page back');h.Q.send_key('Escape',False)
   else:
    before_widgets=[x.get_path_name() for x in h.descendants(h.named(f.root(),'FacilityPage'))]
    button=f.button('회복' if kind=='Shrine' else '상품 리롤')
    h.ck(h.H.click_widget(button,'LeftMouseButton'),'native failure button '+kind)
   for frame in range(6):sample(kind,cycle,frame);yield 0
   if kind!='Evolution':
    h.ck(service.get_last_result().reason=='NotEnoughMoney','actual failure reason '+kind)
    h.ck([x.get_path_name() for x in h.descendants(h.named(f.root(),'FacilityPage'))]==before_widgets,'failed action preserves all '+kind+' widgets')
   h.ck(unreal.GameplayStatics.is_game_paused(w),'NPC pause retained '+kind)
  yield from f.close()
 (h.O/(NAME+'-evidence.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
h.suite=suite
