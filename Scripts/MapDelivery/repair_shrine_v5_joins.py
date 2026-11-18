"""Retouch cut joints in v5 border pixels; keep the existing art and every tile core."""
from pathlib import Path
import json,math,heapq,shutil
import numpy as np
from PIL import Image,ImageDraw
P=Path(__file__).resolve().parents[2];V=P/'ArtSource/Production/20261115/Shrine_Terrain_Redraw_v5';R=P/'ArtSource/Production/20261115/Shrine_V5_JoinRepair_v7'
for d in ['AuthoredTiles','Previews']:(R/d).mkdir(parents=True,exist_ok=True)
D=R/'AuthoredTiles';NN=Image.Resampling.NEAREST;W=256
gen=json.loads((V/'generation.json').read_text(encoding='utf-8'));gen.update(run_name='ShrineConnections_20261115',remove_wall_props=True,native_terrain=True,connected_wall_edges=True,preserve_v5_quality=True,shared_terrain_geometry=False)
(R/'generation.json').write_text(json.dumps(gen,ensure_ascii=False,indent=2),encoding='utf-8')
tiles={};source={};dark=np.zeros((W,W),bool)
for r in range(8):
    for c in range(8):
        im=Image.open(V/'NativeTerrain'/f'Floor_{r%2}_{c%2}.png').convert('RGBA')
        if (r//2+c//2)%2:im=im.transpose(Image.Transpose.ROTATE_180)
        if r//4%2:im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if c//4%2:im=im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        if (r,c) in [(0,4),(3,6),(6,1),(7,7)]:im.alpha_composite(Image.open(V/'NativeTerrain/Moss.png'),(4,8))
        source[r,c]=im.copy();tiles[r,c]=im.copy();a=np.asarray(im).astype(int)
        dark[r*32:(r+1)*32,c*32:(c+1)*32]=(a[:,:,0]+a[:,:,1])<186
yy,xx=np.mgrid[0:W,0:W];band=(xx%32<4)|(xx%32>=28)|(yy%32<4)|(yy%32>=28)
def pixel(x,y,src=False):
    x%=W;y%=W;return (source if src else tiles)[y//32,x//32].getpixel((x%32,y%32))
def put(x,y,color):
    x%=W;y%=W;tiles[y//32,x//32].putpixel((x%32,y%32),color)
def distance(a,b):
    dx=abs(a[0]-b[0]);dy=abs(a[1]-b[1]);return math.hypot(min(dx,W-dx),min(dy,W-dy))
neighbors=[(dx,dy,math.hypot(dx,dy)) for dx in [-1,0,1] for dy in [-1,0,1] if dx or dy]
# Endpoints are taken where the original joint exits the protected tile core.
anchors=[]
for r in range(8):
    for c in range(8):
        for side in range(4):
            pts=[]
            for i in range(4,28):
                x,y,dx,dy=[(4,i,-1,0),(27,i,1,0),(i,4,0,-1),(i,27,0,1)][side];gx=c*32+x;gy=r*32+y
                if dark[gy,gx] and any(dark[(gy+dy+o*dx)%W,(gx+dx+o*dy)%W] for o in [-1,0,1]):pts.append((i,gx,gy,dx,dy))
            groups=[]
            for p in pts:
                if not groups or p[0]>groups[-1][-1][0]+1:groups.append([p])
                else:groups[-1].append(p)
            for g in groups:
                _,x,y,dx,dy=g[len(g)//2];anchors.append(((x,y),((x+dx)%W,(y+dy)%W)))
heal=band.copy()&dark
for dx,dy,_ in neighbors:heal|=band&np.roll(np.roll(dark,dy,0),dx,1)
for y,x in zip(*np.where(heal)):
    options=[]
    for radius in range(1,9):
        for dy in range(-radius,radius+1):
            for dx in range(-radius,radius+1):
                a,b=(x+dx)%W,(y+dy)%W
                if not dark[b,a] and not heal[b,a]:options.append((dx*dx+dy*dy,pixel(a,b,True)))
        if options:break
    assert options,(x,y);put(x,y,min(options,key=lambda p:p[0])[1])
new=np.zeros((W,W),bool);paths=[]
def route(start,goal):
    heap=[(distance(start,goal),0.,start)];cost={start:0.};parent={}
    while heap:
        _,g,p=heapq.heappop(heap)
        if g>cost[p]+1e-8:continue
        if p==goal:
            out=[p]
            while p!=start:p=parent[p];out.append(p)
            return out[::-1]
        for dx,dy,step in neighbors:
            q=((p[0]+dx)%W,(p[1]+dy)%W)
            if not band[q[1],q[0]]:continue
            v=g+step
            if v<cost.get(q,1e9):cost[q]=v;parent[q]=p;heapq.heappush(heap,(v+distance(q,goal),v,q))
    raise AssertionError(('no joint route',start,goal))
def add_path(path):
    paths.append(path)
    for x,y in path:new[y,x]=True
unused=set(range(len(anchors)))
def match(left,right):
    if not left or not right:return
    dp={(-1,-1):(0.,None)}
    for i,a in enumerate(left):
        for j,b in enumerate(right):
            options=[(dp[p][0],p) for p in [(i-1,j-1),(i-1,j),(i,j-1)] if p in dp]
            cost,prev=min(options);dp[i,j]=(cost+distance(anchors[a][1],anchors[b][1]),prev)
    key=(len(left)-1,len(right)-1)
    while key!=(-1,-1):
        i,j=key;a,b=left[i],right[j];add_path(route(anchors[a][1],anchors[b][1]));unused.discard(a);unused.discard(b);key=dp[key][1]
for r in range(8):
    for c in range(8):
        left=sorted([i for i,(p,e) in enumerate(anchors) if p[0]//32==c and p[1]//32==r and p[0]%32==27 and e[0]==(p[0]+1)%W],key=lambda i:anchors[i][0][1])
        right=sorted([i for i,(p,e) in enumerate(anchors) if p[0]//32==(c+1)%8 and p[1]//32==r and p[0]%32==4 and e[0]==(p[0]-1)%W],key=lambda i:anchors[i][0][1]);match(left,right)
        top=sorted([i for i,(p,e) in enumerate(anchors) if p[0]//32==c and p[1]//32==r and p[1]%32==27 and e[1]==(p[1]+1)%W],key=lambda i:anchors[i][0][0])
        bottom=sorted([i for i,(p,e) in enumerate(anchors) if p[0]//32==c and p[1]//32==(r+1)%8 and p[1]%32==4 and e[1]==(p[1]-1)%W],key=lambda i:anchors[i][0][0]);match(top,bottom)
cross=new.copy();hubs={}
for i in unused:
    p,e=anchors[i];x,y=p;cx=x//32;cy=y//32
    if e[0]!=x:hub=((cx*32+(32 if x%32==27 else 0))%W,(cy*32+(32 if y%32>=16 else 0))%W)
    else:hub=((cx*32+(32 if x%32>=16 else 0))%W,(cy*32+(32 if y%32==27 else 0))%W)
    hubs.setdefault(hub,[]).append(i);add_path(route(e,hub))
for hub,ids in hubs.items():
    if len(ids)>1:continue
    target=min(((distance(hub,(x,y)),(x,y)) for y,x in zip(*np.where(cross))),key=lambda p:p[0])[1];add_path(route(hub,target))
pruned=0;small_cycles=0
def trim_tips():
    global pruned
    while True:
        graph=(dark&~band)|new;degree=sum(np.roll(np.roll(graph,dy,0),dx,1).astype(int) for dx,dy,_ in neighbors);tips_mask=new&(degree<2)
        if not tips_mask.any():return graph,degree
        pruned+=int(tips_mask.sum());new[tips_mask]=False
while True:
    graph,degree=trim_tips();cut=None
    candidates=sorted([(x,y) for y,x in zip(*np.where(new&(degree==2)))],key=lambda p:bool(dark[p[1],p[0]]))
    for p in candidates:
        near=[((p[0]+dx)%W,(p[1]+dy)%W) for dx,dy,_ in neighbors if graph[(p[1]+dy)%W,(p[0]+dx)%W]]
        todo=[(near[0],0)];seen={p,near[0]};found=False
        for q,depth in todo:
            if q==near[1]:found=True;break
            if depth>=50:continue
            for dx,dy,_ in neighbors:
                v=((q[0]+dx)%W,(q[1]+dy)%W)
                if v not in seen and graph[v[1],v[0]]:seen.add(v);todo.append((v,depth+1))
        if found:cut=p;break
    if cut is None:break
    new[cut[1],cut[0]]=False;small_cycles+=1
palette=sorted({pixel(x,y,True) for y,x in zip(*np.where(dark))});joint_color=min(palette,key=lambda c:sum((c[k]-[83,80,53][k])**2 for k in range(3)))
for y,x in zip(*np.where(new)):put(x,y,joint_color)
# Check that every new line reaches an original joint and never ends in a seam strip.
joint=(dark&~band)|new
degree=sum(np.roll(np.roll(joint,dy,0),dx,1).astype(int) for dx,dy,_ in neighbors)
tips=int(np.sum(new&(degree<2)));assert tips==0,('new seam tips',tips)
preserved=[]
for r in range(8):
    for c in range(8):
        im=tiles[r,c];old=source[r,c]
        assert im.crop((4,4,28,28)).tobytes()==old.crop((4,4,28,28)).tobytes()
        im.save(D/f'Floor_{r}_{c}.png');preserved.append(sum(im.getpixel((x,y))==old.getpixel((x,y)) for y in range(32) for x in range(32)))
for name in ['WallA','WallB','DoorEndN']:shutil.copyfile(V/'AuthoredTiles'/(name+'.png'),D/(name+'.png'))
n=Image.open(D/'WallA.png');north=n.transpose(Image.Transpose.FLIP_LEFT_RIGHT);west=n.transpose(Image.Transpose.TRANSPOSE);corner=Image.new('RGBA',(32,32))
for y in range(32):
    for x in range(32):corner.putpixel((x,y),(north if x>=y else west).getpixel((x,y)))
corner.save(D/'CornerNW.png')
report={'success':True,'source':'v5 NativeTerrain pixels','core_24x24_unchanged':True,'straight_walls_unchanged':True,'new_joint_tips':tips,'anchors':len(anchors),'paths':len(paths),'small_cycle_cuts':small_cycles,'preserved_floor_pixels_min':min(preserved),'preserved_floor_pixels_mean':float(np.mean(preserved)),'no_new_materials':True,'wall_corner_uses_existing_wall_faces':True}
(R/'repair_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(report)
