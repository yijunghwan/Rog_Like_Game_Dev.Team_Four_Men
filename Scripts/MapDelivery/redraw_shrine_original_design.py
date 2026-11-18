"""Recreate shrine art from independent native panels and new generated prop sources."""
from pathlib import Path
import hashlib,json,math,shutil
import numpy as np
from PIL import Image,ImageDraw
P=Path(__file__).resolve().parents[2];R=P/'ArtSource/Production/20261115/Shrine_OriginalDesign_Redraw_v2';O=P/'Saved/ShrineRedraw_20261115'
for d in ['Tiles','Raw','Native','Engine','Layout','Previews']:(R/d).mkdir(parents=True,exist_ok=True)
O.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if not (O/'before_hashes.json').exists():
    files=[p for folder in ['Content','Source','Config'] for p in (P/folder).rglob('*') if p.is_file()]
    (O/'before_hashes.json').write_text(json.dumps({p.relative_to(P).as_posix():sha(p) for p in files}),encoding='utf-8')
    for p in files:
        rel=p.relative_to(P).as_posix()
        if '/FacilityRooms/Shrine/Modular/' in rel or rel in ['Content/Game/Maps/Rooms/BP_Room_Shrine.uasset','Content/Game/Maps/Facilities/BP_StagRoomFacility.uasset','Content/Game/Maps/Layouts/BP_Layout_Shrine.uasset','Content/Game/Maps/Authoring/Tilemaps/TM_FacilityShrine.uasset']:
            dest=O/'Backup'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    originals=[p for folder in ['ArtSource/Production/20261115/Shrine_Modular_v1','ArtSource/Production/20261115/Shop_CenteredGroup_v12','ArtSource/Production/20261105/FacilityRooms_ReviewFix_v2'] for p in (P/folder).rglob('*.png')]
    (O/'art_before.json').write_text(json.dumps({str(p):sha(p) for p in originals}),encoding='utf-8')
# Only the NPC is reused. No previous room/prop bitmap is read to create the new artwork.
gen=json.loads((R/'generation.json').read_text(encoding='utf-8'));native={};normalization={}
for name,box in [('Pool',(128,80)),('Pillar',(40,72)),('Fern',(48,56)),('Rock',(64,56)),('Roots',(144,104))]:
    src=Path(gen['assets'][name]['generated_path']);shutil.copyfile(src,R/'Raw'/(name+'.png'));im=Image.open(src).convert('RGBA');a=im.getchannel('A').point(lambda v:255 if v>=220 else 0);im.putalpha(a);bbox=a.getbbox();assert bbox,name
    im=im.crop(bbox);factor=min(box[0]/im.width,box[1]/im.height);im=im.resize((round(im.width*factor),round(im.height*factor)),Image.Resampling.NEAREST)
    a=im.getchannel('A');im=im.convert('RGB').quantize(colors=48,dither=Image.Dither.NONE).convert('RGBA');im.putalpha(a)
    if name=='Roots':
        ramp=[(52,30,20),(91,50,25),(126,73,35),(162,103,52),(196,141,76)]
        for y in range(im.height):
            for x in range(im.width):
                r,g,b,a=im.getpixel((x,y));lum=(r+g+b)/3
                if a and r>g*1.2 and lum>38:im.putpixel((x,y),ramp[min(4,max(0,int((lum-35)/35)))]+(a,))
    im.save(R/'Native'/(name+'.png'));native[name]=im
    normalization[name]={'new_imagegen_source':str(src),'native_size':list(im.size),'alpha_threshold':220,'proportional_resize':factor,'palette':48}
# Ivy is a new independent native overlay, with old shrine's yellow-lime greens.
ivy=Image.new('RGBA',(76,92));d=ImageDraw.Draw(ivy)
for branch in [[(13,1),(24,15),(22,35),(36,53),(31,77)],[(47,0),(43,23),(58,40),(53,62),(64,87)]]:
    d.line(branch,fill='#332b1a',width=3);d.line(branch,fill='#6a5b28',width=1)
    for j,(x,y) in enumerate(branch[1:]):
        for side in [-1,1]:
            xx=x+side*5;yy=y-3
            d.polygon([(xx-7,yy-3),(xx-3,yy-8),(xx+3,yy-6),(xx+6,yy-1),(xx+4,yy+5),(xx,yy+3),(xx-4,yy+6)],fill='#343b19')
            d.polygon([(xx-5,yy-2),(xx-2,yy-6),(xx+2,yy-4),(xx+4,yy),(xx+1,yy+3),(xx-1,yy+1),(xx-3,yy+3)],fill='#7e8a2d')
            d.line((xx-2,yy-4,xx+1,yy-2),fill='#acb447',width=2)
ivy.save(R/'Native/Ivy.png');native['Ivy']=ivy
# Geometry fields are shared across edges. Each32px tile is drawn and saved on its own canvas.
yy,xx=np.mgrid[0:256,0:256];rng=np.random.default_rng(483);seeds=[]
for sy in range(4):
    for sx in range(4):seeds.append((sx*64+int(rng.integers(12,54)),sy*64+int(rng.integers(12,54))))
dist=np.stack([(np.minimum(abs(xx-x),256-abs(xx-x))/128.)**6+(np.minimum(abs(yy-y),256-abs(yy-y))/128.)**6 for x,y in seeds]);ids=dist.argmin(axis=0)
joints=(ids!=np.roll(ids,1,0))|(ids!=np.roll(ids,1,1));tones=[(124,111,79,255),(124,111,79,255),(120,108,76,255),(126,113,81,255)]
tiles={};record={}
def save_tile(n,im):
    assert im.size==(32,32);file=R/'Tiles'/(n+'.png');im.save(file);tiles[n]=Image.open(file).convert('RGBA');record[n]={'file':'Tiles/'+file.name,'native_px':[32,32],'sha256':sha(file)}
for row in range(8):
    for col in range(8):
        im=Image.new('RGBA',(32,32))
        for y in range(32):
            for x in range(32):
                gx,gy=col*32+x,row*32+y;k=int(ids[gy,gx]);color=(90,79,52,255) if joints[gy,gx] else tones[k%4]
                # Moss grows in a few stone joints; no blanket green tint or bright outline on every slab.
                if k in [1,6,11] and ((gx+gy*3)%57<5) and any(joints[(gy+dy)%256,(gx+dx)%256] for dx,dy in [(0,0),(1,0),(-1,0),(0,1),(0,-1)]):color=(140,137,26,255)
                im.putpixel((x,y),color)
        save_tile(f'Floor_{row}_{col}',im)
ink='#3c281e';stone='#a18466';light='#ddbc92';mid='#b99c7c';shade='#76604f';moss='#99a321'
def rock(d,poly):
    d.polygon(poly,fill=ink);p=[(x,y-1) for x,y in poly];cx=sum(x for x,y in poly)/len(poly);cy=sum(y for x,y in poly)/len(poly)
    inside=[(round(cx+(x-cx)*.84),round(cy+(y-cy)*.84)) for x,y in poly];d.polygon(inside,fill=stone)
    # A broad warm top plane, stepped lip and short brown front face.
    x0=min(x for x,y in inside);x1=max(x for x,y in inside);y0=min(y for x,y in inside);y1=max(y for x,y in inside);ym=y0+(y1-y0)*.57
    top=[(x,y) for x,y in inside if y<=ym]+[(x1-2,round(ym)),(x0+2,round(ym)+1)]
    if len(top)>=3:d.polygon(top,fill=mid)
    d.line([(x0+2,y0+2),(x1-4,y0+1),(x1-2,y0+3)],fill=light,width=2)
    d.line([(x0+2,round(ym)+1),(x0+3,y1-1),(x1-3,y1)],fill=shade,width=2)
def wall(v):
    im=Image.new('RGBA',(32,32),'#281b11');d=ImageDraw.Draw(im)
    if v=='A':polys=[[(0,8),(4,2),(18,1),(24,6),(23,19),(16,23),(2,20),(-1,15)],[(24,2),(31,2),(34,8),(33,19),(25,20),(22,13)],[(18,23),(25,19),(31,22),(33,30),(22,32),(15,29)],[(0,24),(9,21),(16,25),(14,32),(0,32)]]
    else:polys=[[(0,3),(11,2),(17,8),(15,19),(4,22),(-2,17)],[(17,4),(26,2),(33,7),(33,23),(23,26),(16,20)],[(0,25),(8,22),(18,25),(19,32),(1,32)],[(22,28),(29,25),(34,29),(32,33),(22,33)]]
    for poly in polys:rock(d,poly)
    d.polygon([(4,3),(10,2),(14,5),(10,6),(7,5),(4,7),(2,6)],fill=moss);d.line((5,3,10,3),fill='#c1be40');return im
for v in ['A','B']:
    for side,angle in [('N',0),('E',-90),('S',180),('W',90)]:save_tile('Wall_'+side+'_'+v,wall(v).rotate(angle))
corner=Image.new('RGBA',(32,32),'#281b11');d=ImageDraw.Draw(corner)
for poly in [[(3,7),(7,2),(20,1),(28,7),(29,20),(21,28),(8,27),(1,19)],[(25,26),(31,20),(35,26),(33,34),(25,33)],[(0,27),(7,26),(12,31),(10,36),(-2,34)]]:rock(d,poly)
d.polygon([(3,7),(7,3),(17,3),(20,6),(15,8),(10,6),(7,11)],fill=moss)
for side,angle in [('NW',0),('NE',-90),('SE',180),('SW',90)]:save_tile('Corner_'+side,corner.rotate(angle))
for side in ['A','B']:
    im=wall('A');d=ImageDraw.Draw(im);x=29 if side=='A' else 1;d.line((x,7,x,25),fill=shade,width=2);d.point((x,9),fill=light)
    for di,angle in [('N',0),('E',-90),('S',180),('W',90)]:save_tile('DoorEnd_'+di+'_'+side,im.rotate(angle))
def floor(x,y):return f'Floor_{y%8}_{x%8}'
def grid(w,h,mask):
    assert w%2==h%2==1 and w>=19 and h>=11;g=[[floor(x,y) for x in range(w)] for y in range(h)]
    for x in range(1,w-1):g[0][x]='Wall_N_'+('A' if x%2 else 'B');g[-1][x]='Wall_S_'+('A' if x%2 else 'B')
    for y in range(1,h-1):g[y][0]='Wall_W_'+('A' if y%2 else 'B');g[y][-1]='Wall_E_'+('A' if y%2 else 'B')
    for x,y,n in [(0,0,'NW'),(w-1,0,'NE'),(0,h-1,'SW'),(w-1,h-1,'SE')]:g[y][x]='Corner_'+n
    for bit,di,x,y,ends in [(1,'N',w//2,0,[(w//2-1,0,'A'),(w//2+1,0,'B')]),(2,'E',w-1,h//2,[(w-1,h//2-1,'A'),(w-1,h//2+1,'B')]),(4,'S',w//2,h-1,[(w//2+1,h-1,'A'),(w//2-1,h-1,'B')]),(8,'W',0,h//2,[(0,h//2+1,'A'),(0,h//2-1,'B')])]:
        if mask&bit:
            g[y][x]=floor(x,y)
            for a,b,s in ends:g[b][a]='DoorEnd_'+di+'_'+s
    return g
parts=[]
def prop(name,component,im,origin,ground,order):
    f='Native/'+name+'.png';im.save(R/f);parts.append({'name':name,'component':component,'file':f,'frame_origin':origin,'ground_y':ground,'order':order})
pool=native['Pool'];pw,ph=pool.size;poolxy=[368-pw//2,244-ph]
arr=np.array(pool);water=(arr[:,:,1]>arr[:,:,0]*1.25)&(arr[:,:,2]>arr[:,:,0]*1.2)&(arr[:,:,3]>0);wy,wx=np.where(water);assert len(wy)>20
water_mid=int((wy.min()+wy.max())/2);npc=[368,poolxy[1]+water_mid]
prop('PoolRear','Prop_PoolRear',pool,poolxy,poolxy[1]+water_mid,920)
front=pool.copy();a=front.getchannel('A');da=ImageDraw.Draw(a);da.rectangle((0,0,pw,water_mid+3),fill=0);front.putalpha(a);prop('PoolFront','Prop_PoolFront',front,poolxy,240,950)
pi=native['Pillar'];px,py=pi.size
prop('LeftPillar','Prop_LeftPillar',pi,[poolxy[0]-px+15,222-py],222,910)
prop('RightPillar','Prop_RightPillar',pi,[poolxy[0]+pw-15,222-py],222,930)
fern=native['Fern'];prop('Fern','Prop_Fern',fern,[243,205-fern.height],205,900)
rr=native['Rock'];prop('OuterRock','Prop_OuterRock',rr,[427,268-rr.height],268,960)
roots=native['Roots'];prop('RootsNW','Prop_RootsNW',roots,[18,1],roots.height,870)
prop('IvyNE','Prop_IvyNE',ivy,[736-76-22,1],92,880)
def assembled(w,h,mask):
    g=grid(w,h,mask);out=Image.new('RGBA',(w*32,h*32));dx=(w-23)*16;dy=(h-13)*16
    for y,row in enumerate(g):
        for x,n in enumerate(row):out.alpha_composite(tiles[n],(x*32,y*32))
    for p in sorted(parts,key=lambda p:p['order']):
        if p['order']>940:continue
        x,y=p['frame_origin'];x=x+(w-23)*32 if p['name']=='IvyNE' else x if p['name']=='RootsNW' else x+dx;y=y if p['name'] in ['RootsNW','IvyNE'] else y+dy;out.alpha_composite(Image.open(R/p['file']),(x,y))
    stag=Image.open(P/'ArtSource/Production/20261024/npc-idle-interaction-v1/Native/Stag/Stag_00.png').convert('RGBA');out.alpha_composite(stag,(npc[0]-48+dx,npc[1]-80+dy))
    for p in sorted(parts,key=lambda p:p['order']):
        if p['order']>940:out.alpha_composite(Image.open(R/p['file']),(p['frame_origin'][0]+dx,p['frame_origin'][1]+dy))
    return out,g
grids={}
for mask,n in [(15,'AllDoors'),(0,'AllClosed'),(6,'NorthWestClosed')]:
    im,g=assembled(23,13,mask);grids[n]=g;im.save(R/'Previews'/('Shrine_'+n+'_1x.png'));im.resize((1472,832),Image.Resampling.NEAREST).save(R/'Previews'/('Shrine_'+n+'_2x.png'))
for w,h in [(19,11),(31,17)]:assembled(w,h,15)[0].save(R/'Previews'/f'Shrine_{w}x{h}_1x.png')
gallery=Image.new('RGBA',(8*32,math.ceil(len(tiles)/8)*32),'#211b18')
for i,im in enumerate(tiles.values()):gallery.alpha_composite(im,((i%8)*32,(i//8)*32))
gallery.resize((gallery.width*3,gallery.height*3),Image.Resampling.NEAREST).save(R/'Previews/Tiles_3x.png')
index={n:i+32 for i,n in enumerate(tiles)};total=len(index)+32;size=(576,math.ceil(total/16)*36);main=Image.new('RGBA',size);occ=Image.new('RGBA',size);doors=Image.new('RGBA',(576,72))
def stamp(atlas,i,im):
    im=im.transpose(Image.Transpose.ROTATE_270);a=Image.new('RGBA',(36,36));a.paste(im,(2,2))
    for x,y,r,s in [(0,2,(0,0,1,32),(2,32)),(34,2,(31,0,32,32),(2,32)),(2,0,(0,0,32,1),(32,2)),(2,34,(0,31,32,32),(32,2))]:a.paste(im.crop(r).resize(s),(x,y))
    for x,y,sx,sy in [(0,0,0,0),(34,0,31,0),(0,34,0,31),(34,34,31,31)]:a.paste(im.getpixel((sx,sy)),(x,y,x+2,y+2))
    atlas.paste(a,((i%16)*36,(i//16)*36))
# The32 compatibility slots and all door animation artwork are new too; only collision contracts are inherited.
for i in range(32):
    im=tiles[floor(i%8,i//8)] if i<4 else tiles['Wall_N_A'];stamp(main,i,im)
    if i>=4:stamp(occ,i,im)
for n,i in index.items():
    stamp(main,i,tiles[n])
    if not n.startswith('Floor'):stamp(occ,i,tiles[n])
cells=[0]*299
for y,row in enumerate(grids['AllClosed']):
    for x,n in enumerate(row):cells[x*13+12-y]=index[n]
patches=[]
for di,coords in [(0,[(0,5),(0,6),(0,7)]),(1,[(22,5),(22,6),(22,7)]),(2,[(10,12),(11,12),(12,12)]),(3,[(10,0),(11,0),(12,0)])]:
    for x,y in coords:patches.append({'direction':di,'cell':x*13+12-y,'open':index[grids['AllDoors'][y][x]],'closed':index[grids['AllClosed'][y][x]]})
    x,y=coords[1]
    for frame in range(8):
        im=tiles[floor(x,y)].copy();d=ImageDraw.Draw(im);gap=round(frame*32/7)
        if gap<32:d.rectangle((gap//2,0,31-gap//2,31),fill='#251c12');d.line((gap//2,0,gap//2,31),fill='#a68a68')
        stamp(doors,di*8+frame,im)
main.save(R/'Engine/Shrine_Modular_GameXY.png');occ.save(R/'Engine/Shrine_Modular_Occlusion_GameXY.png');doors.save(R/'Engine/Shrine_Doors_GameXY.png')
lx,ly=parts[2]['frame_origin'];rx,ry=parts[3]['frame_origin'];footprints=[[poolxy[0]+10,210,poolxy[0]+pw-10,242],[lx+4,207,lx+px-4,223],[rx+4,207,rx+px-4,223],[434,251,481,268],[32,33,102,70]]
data={'facility':'Shrine','npc_kind':'Stag','room_kind':8,'source_name':R.name,'run_name':'ShrineRedraw_20261115','render_full_source':True,'root_source':str(R),'screen_m':[23,13],'engine_tiles':[13,23],'pixel_density':32,'tile_indices':index,'tile_count':total,'cells_closed':cells,'door_patches':patches,'ivy_cells':[],'ivy_wall_cells':[],'npc_pixel':npc,'npc_world_offset_cm':[(208-npc[1])*3.125,(npc[0]-368)*3.125,0],'parts':parts,'footprints':footprints,'collision_probes':[['LeftPillar_Back',[lx+px//2,154],[lx+px//2,216]],['Pool_Front',[368,300],[368,215]],['RightPillar_Back',[rx+px//2,154],[rx+px//2,216]],['OuterRock_Front',[450,310],[450,258]]],'f_approach':[[368,300],npc],'atlas':str(R/'Engine/Shrine_Modular_GameXY.png'),'occlusion_atlas':str(R/'Engine/Shrine_Modular_Occlusion_GameXY.png'),'door_atlas':str(R/'Engine/Shrine_Doors_GameXY.png')}
(R/'Engine/integration.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');(R/'Layout/room_grids.json').write_text(json.dumps(grids),encoding='utf-8');(R/'tiles_manifest.json').write_text(json.dumps({'tiles':record,'whole_room_sliced':False,'all_terrain_new':True,'palette_basis':'original warm tan stone / yellow olive floor / yellow-lime moss'},indent=2),encoding='utf-8');(R/'native_manifest.json').write_text(json.dumps(normalization,indent=2),encoding='utf-8')
assert len(tiles)==84 and all(Image.open(R/p['file']).getbbox() for p in parts)
for w,h in [(19,11),(23,13),(31,17)]:
    for mask in range(16):
        g=grid(w,h,mask);assert len(g)==h and len(g[0])==w;assert sum(n.startswith('Floor') for n in g[0])==bool(mask&1);assert sum(row[-1].startswith('Floor') for row in g)==bool(mask&2);assert sum(n.startswith('Floor') for n in g[-1])==bool(mask&4);assert sum(row[0].startswith('Floor') for row in g)==bool(mask&8)
(R/'verification.json').write_text(json.dumps({'success':True,'new_native_tiles':84,'new_independent_generated_assets':5,'new_native_ivy':True,'old_npc_only':True,'room_sliced':False,'variable_size_door_checks':48}),encoding='utf-8')
print('SHRINE_REDRAW_READY',len(tiles),'new panels',len(parts),'props','npc',npc,'floor/stone colors kept from original')
