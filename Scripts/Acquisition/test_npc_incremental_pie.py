"""Real offer-click stability, frame evidence, fresh reroll bindings and one-time purchase."""
from pathlib import Path
import sys,json,os,unreal
P=Path(unreal.Paths.project_dir()).resolve()
(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
sys.path.insert(0,str(P/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
NAME=os.environ.get('AR_UI_RUN_NAME','NPCIncremental')
evidence={'frames':[]}
def tiles():
 result=[]
 for b in h.descendants(h.named(f.root(),'FacilityPage')):
  if not isinstance(b,unreal.Button):continue
  text=[str(x.get_text()) for x in h.descendants(b) if isinstance(x,unreal.TextBlock)]
  if len(text)>=2 and any('골드' in t or t in ['품절','후보 없음'] for t in text):result.append(b)
 return result
def identities():return [x.get_path_name() for x in h.descendants(h.named(f.root(),'FacilityPage'))]

def offer_title():
 return h.H.find_named_widget(f.root(),'OfferTitle') or h.named(f.root(),'FacilityOfferName')
def frame(cycle,index):
 labels=[]
 for x in h.descendants(h.named(f.root(),'FacilityPage')):
  if isinstance(x,unreal.TextBlock) and x.get_text():
   r=h.H.get_widget_rect(x);labels.append({'text':str(x.get_text()),'rect':[r.x,r.y,r.z,r.w]})
 tips=[]
 for tip in unreal.WidgetLibrary.get_all_widgets_of_class(h.state['world'],unreal.ARRunTooltip,False):
  if h.H.is_widget_presented(tip):
   title=h.H.find_named_widget(tip,'TooltipTitle')
   if title:tips.append(str(title.get_text()))
 evidence['frames'].append({'cycle':cycle,'frame':index,'labels':labels,'reported_tooltips':tips})
 if cycle<3:h.shot(f'{NAME}_{cycle}_{index}')
def suite():
 yield from f.settled()
 p=h.state['player'];w=h.state['world']
 f.setstat(unreal.ARStatType.MONEY,10000)
 npc=f.spawn('Shop');yield from f.open_f(npc)
 s=f.service(npc);before_money=f.money();stable=identities();buttons=tiles()
 h.ck(len(buttons)==6,'six saved shop offer tiles')
 rect=h.H.get_widget_rect(h.named(f.root(),'FacilityOuterFrame'))
 for i in range(18):
  b=buttons[i%6];name=[str(x.get_text()) for x in h.descendants(b) if isinstance(x,unreal.TextBlock)][0]
  h.ck(h.H.click_widget(b,'LeftMouseButton'),'native offer click '+str(i))
  yield 0  # All NPC value changes share the next Slate refresh.
  h.ck(identities()==stable,'selection preserves every facility widget '+str(i))
  h.ck(str(offer_title().get_text())==name,'detail updates to selected offer '+str(i))
  for j in range(3):frame(i,j);yield 0
  h.ck(identities()==stable,'next frames preserve widget identity '+str(i))
  after=h.H.get_widget_rect(h.named(f.root(),'FacilityOuterFrame'))
  h.ck(all(abs(a-b)<.1 for a,b in zip([rect.x,rect.y,rect.z,rect.w],[after.x,after.y,after.z,after.w])),'panel placement stable '+str(i))
 h.ck(f.money()==before_money,'selection did not purchase or spend money')
 old_tiles=[b.get_path_name() for b in tiles()];rec=s.get_record();price=s.reroll_price()
 yield from h.click(f.button('상품 리롤'))
 h.ck(s.get_record().rerolls==rec.rerolls+1 and f.money()==before_money-price,'reroll actual cost and count')
 h.ck([b.get_path_name() for b in tiles()]==old_tiles,'reroll preserves cells and updates actual offer values')
 next_record=s.get_record();groups={str(g.id):g.kind for g in s.get_editor_property('Settings').groups}
 buy_index=next(i for i,o in enumerate(next_record.offers) if not o.sold and not o.empty and groups[str(o.group_id)]!=unreal.ARShopProduct.REMOVAL)
 h.ck(h.H.click_widget(tiles()[buy_index],'LeftMouseButton'),'selection after reroll')
 yield .1
 chosen_record=s.get_record();chosen=chosen_record.offers[buy_index]
 chosen_id=h.gid(chosen.id);chosen_price=int(chosen.price);before_money=f.money();buy=f.button('구매')
 h.ck(h.H.click_widget(buy,'LeftMouseButton'),'first native buy click')
 h.H.click_widget(buy,'LeftMouseButton')
 yield .3
 final_record=s.get_record();sold=next(o for o in final_record.offers if h.gid(o.id)==chosen_id)
 evidence['purchase']={'id':chosen_id,'price':chosen_price,'before':before_money,'after':f.money(),'sold':sold.sold}
 h.ck(sold.sold and f.money()==before_money-chosen_price,'double click buys once with fresh selected binding')
 yield from h.key('I');h.ck(f.root().is_inventory_page(),'NPC inventory opens')
 yield from h.key('Escape');h.ck(not f.root().is_inventory_page(),'NPC inventory returns')
 h.ck(unreal.GameplayStatics.is_game_paused(w),'NPC pause remains')
 yield from f.close()
 (h.O/(NAME+'-evidence.json')).write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
h.suite=suite
