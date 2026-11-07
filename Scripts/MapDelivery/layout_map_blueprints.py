"""Plan visual-only Blueprint layout from a read-only graph snapshot."""
from pathlib import Path
from collections import defaultdict,deque
import json,math
P=Path(__file__).resolve().parents[2];O=P/'Saved/BlueprintLayout_20261105'
TITLES={'UpdateFacilityDepth':'플레이어 앞뒤에 맞춰 시설 재질·정렬 적용','Refresh':'현재 방의 벽·문을 시각 가림층에 반영','RemapTile':'원본 타일 번호·뒤집기를 유지해 가림 타일로 변환','EnsureExterior':'방 크기가 바뀔 때 검은 외곽 타일 생성','SetDoorEnabled':'연결된 방향은 통로, 연결 없는 방향은 연속 벽','GetTileIndexByPosition':'위치에 맞는 방 타일 선택','UpdateRoomOcclusion':'방 타일을 자식 가림 액터에 전달','GenerateRoomTiles':'방 크기와 타일 생성','EventGraph':'이벤트 진입과 갱신','UserConstructionScript':'에디터 구성'}
def out(p):return 'EGPD_OUTPUT' in p['direction']
def execution(p):return p['type'].startswith('(PinCategory="exec"')
def size(n):
 ins=[p for p in n['pins'] if not out(p)];outs=[p for p in n['pins'] if out(p)]
 longest=lambda ps:max([len(p['name'])*7 for p in ps]+[0])
 title=max([len(t)*8 for t in n['title'].splitlines()]+[0]);value=max([min(50,len(p['value'].rsplit('/',1)[-1]))*7 for p in ins if p['value'] and not p['links']]+[0])
 width=max(210,title+60,longest(ins)+longest(outs)+110,value+100)
 if n['type']=='K2Node_Knot':return 80,48
 height=72+max(len(ins),len(outs))*32
 return math.ceil(width/16)*16,math.ceil(height/16)*16
def plan_graph(g):
 nodes={n['id']:n for n in g['nodes']};sizes={k:size(n) for k,n in nodes.items()};succ=defaultdict(list);pred=defaultdict(list);data=defaultdict(list);inputs=defaultdict(list)
 for key,n in nodes.items():
  for pin in n['pins']:
   if not out(pin):continue
   for link in pin['links']:
    target=link.split('.',1)[0]
    if target not in nodes:continue
    if execution(pin):succ[key].append((target,pin['name']));pred[target].append(key)
    else:data[key].append(target);inputs[target].append(key)
 execs={k for k,n in nodes.items() if any(execution(p) for p in n['pins'])};pure=set(nodes)-execs
 roots=sorted((k for k in execs if not pred[k]),key=lambda k:(nodes[k]['type'] not in ['K2Node_FunctionEntry','K2Node_Event'],nodes[k]['y'],nodes[k]['x'],k))
 pending=deque((k,None,'시작') for k in roots);paths=[];seen=set()
 while pending or execs-seen:
  if not pending:pending.append((sorted(execs-seen)[0],None,'미연결 실행 경로'))
  key,anchor,label=pending.popleft()
  if key in seen:continue
  path=[]
  while key not in seen:
   seen.add(key);path.append(key);targets=[v for v in succ[key] if v[0] not in seen]
   if not targets:break
   # Pin order preserves Then before Else and LoopBody before Completed.
   for target,pin in targets[1:]:pending.append((target,key,pin))
   key=targets[0][0]
  paths.append((path,anchor,label))
 order={k:i for i,k in enumerate(k for path,_,_ in paths for k in path)};owned=defaultdict(list)
 for key in pure:
  queue=deque([(key,0)]);visited={key};found=[]
  while queue:
   at,dist=queue.popleft()
   for to in data[at]:
    if to in execs:found.append((dist,order[to],to))
    elif to not in visited:visited.add(to);queue.append((to,dist+1))
  owned[min(found)[2] if found else None].append(key)
 positions={};rects={};rows=[];top=0
 def put(key,x,y):
  x,y=round(x/16)*16,round(y/16)*16;positions[key]=[x,y];w,h=sizes[key];rects[key]=(x,y,w,h)
 def block(key,start,y):
  members=set(owned[key]);ranks={};active=set()
  def rank(k):
   if k in ranks:return ranks[k]
   if k in active:return 0
   active.add(k);ranks[k]=max([rank(v)+1 for v in inputs[k] if v in members and v!=k]+[0]);active.remove(k);return ranks[k]
  levels=defaultdict(list)
  for k in members:levels[rank(k)].append(k)
  widths={r:max(sizes[k][0] for k in ks) for r,ks in levels.items()};gridw=sum(widths.values())+max(0,len(widths)-1)*100;bw=max(sizes[key][0],gridw)
  put(key,start+bw-sizes[key][0],y);xx=start;bottom=y+sizes[key][1]
  for r in sorted(levels):
   yy=y+sizes[key][1]+112
   for k in sorted(levels[r],key=lambda k:(nodes[k]['type']!='K2Node_VariableGet',nodes[k]['y'],nodes[k]['x'],k)):
    put(k,xx,yy);yy+=sizes[k][1]+80;bottom=max(bottom,yy-80)
   xx+=widths[r]+100
  return start+bw,bottom
 for path,anchor,label in paths:
  start=rects[anchor][0]+rects[anchor][2]+192 if anchor in rects else 0;xx=start;bottom=top;members=[]
  for key in path:
   xx,end=block(key,xx,top);xx+=176;bottom=max(bottom,end);members += [key]+owned[key]
  rows.append(dict(label=label,anchor=anchor,nodes=members));top=bottom+320
 if owned[None]:
  xx=0;yy=top;rowheight=0;members=[]
  for key in sorted(owned[None]):
   w,h=sizes[key]
   if xx>1800:xx=0;yy+=rowheight+120;rowheight=0
   put(key,xx,yy);xx+=w+140;rowheight=max(rowheight,h);members.append(key)
  rows.append(dict(label='공유 입력 / 독립 계산',anchor=None,nodes=members))
 comments=[]
 labelmap={'then':'조건 참 / 계속','else':'조건 거짓','LoopBody':'반복 본문','Completed':'반복 완료','미연결 실행 경로':'미연결 실행 경로','시작':'실행 흐름'}
 for i,row in enumerate(rows):
  if len(row['nodes'])<3:continue
  rs=[rects[k] for k in row['nodes']];x=min(v[0] for v in rs)-64;y=min(v[1] for v in rs)-104;right=max(v[0]+v[2] for v in rs)+64;bottom=max(v[1]+v[3] for v in rs)+64
  label=labelmap.get(row['label'],row['label']);title=(TITLES.get(g['name'],g['name'])+' · '+label) if i==0 else f'{i+1:02} · {label}'
  if g['name']=='UpdateFacilityDepth':title='위치 확인 → 플레이어가 앞: 기본 재질·낮은 정렬' if i==0 else '플레이어가 뒤: 가림 재질·높은 정렬'
  comments.append(dict(text=title,x=x,y=y,width=right-x,height=bottom-y))
 # No node rectangle may overlap another node, including data subgraphs.
 for i,(a,ra) in enumerate(rects.items()):
  for b,rb in list(rects.items())[i+1:]:
   ax,ay,aw,ah=ra;bx,by,bw,bh=rb
   assert ax+aw<=bx or bx+bw<=ax or ay+ah<=by or by+bh<=ay,(g['name'],a,b)
 assert set(positions)==set(nodes)
 return dict(positions=positions,sizes=sizes,comments=comments)
def main():
 source=json.loads((O/'audit.json').read_text(encoding='utf-8'));result={path:{key:plan_graph(g) for key,g in bp['graphs'].items() if len(g['nodes'])>1} for path,bp in source.items()}
 (O/'plan.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print('LAYOUT_PLAN',len(result),sum(map(len,result.values())),sum(len(g['positions']) for v in result.values() for g in v.values()))
if __name__=='__main__':main()
