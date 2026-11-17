"""Author native32 shrine panels, then assemble variable rooms and runtime inputs."""
from pathlib import Path
import hashlib,json,shutil
from PIL import Image,ImageDraw
P=Path(__file__).resolve().parents[2];R=P/'ArtSource/Production/20261115/Shrine_Modular_v1';O=P/'Saved/ShrineIntegration_20261115'
OLD=P/'ArtSource/Production/20261105/FacilityRooms_ReviewFix_v2'
for d in ['Tiles','Native','Layout','Assemblies','Previews','Engine']:(R/d).mkdir(parents=True,exist_ok=True)
O.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snapshot():return {p.relative_to(P).as_posix():sha(p) for d in ['Content','Source','Config'] for p in (P/d).rglob('*') if p.is_file()}
if not (O/'before_hashes.json').exists():
    (O/'before_hashes.json').write_text(json.dumps(snapshot()),encoding='utf-8')
    for rel in ['Rooms/BP_Room_Shrine','Facilities/BP_StagRoomFacility','Layouts/BP_Layout_Shrine','Authoring/Tilemaps/TM_FacilityShrine','Data/Rooms/DA_Room_Shrine_01']:
        src=P/'Content/Game/Maps'/(rel+'.uasset');dest=O/'Backup'/src.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest)
    originals=list(OLD.rglob('*Stag*.png'))+list((P/'ArtSource/Production/20261115/Shop_CenteredGroup_v12').rglob('*.png'))
    (O/'art_before.json').write_text(json.dumps({str(p):sha(p) for p in originals}),encoding='utf-8')
tiles={};records={}
def tile(name,im):
    assert im.size==(32,32);file=R/'Tiles'/(name+'.png');im.save(file);tiles[name]=Image.open(file).convert('RGBA');records[name]={'file':'Tiles/'+file.name,'native_px':[32,32],'sha256':sha(file)}
# Same restrained pixel/edge language as the approved shop, in the original shrine stone/moss colors.
tones=['#777459','#7d795d','#726f56','#79765b'];mortar='#5d5b45'
steps=[[(0,0)],[(0,32),(24,36),(60,30),(98,32)],[(0,64),(16,60),(54,68),(92,64)],[(0,96),(32,100),(72,92),(108,96)],[(0,128)]]
joints=[(45,94),(23,78),(52,108),(34,84)]
def boundary(k,x):return next(y for start,y in reversed(steps[k]) if x>=start)
def floor_pixel(x,y):
    x%=128;y%=128;band=next(k for k in range(4) if boundary(k,x)<=y<boundary(k+1,x))
    if y==0 or any(y==boundary(k,x) for k in range(1,4)):return mortar
    for k in range(1,4):
        for i,(xx,yy) in enumerate(steps[k][1:],1):
            if x==xx and min(steps[k][i-1][1],yy)<=y<=max(steps[k][i-1][1],yy):return mortar
    a,b=joints[band]
    if x in [a,b]:return mortar
    for sx,sy in [(13,13),(64,48),(116,82),(45,115)]:
        if (x-sx,y-sy) in [(0,0),(1,0),(1,1),(2,1),(3,1),(3,2),(3,3),(4,3)]:return mortar
    return tones[(band+int(a<x<b)*2)%4]
for row in range(4):
    for col in range(4):
        im=Image.new('RGBA',(32,32));d=ImageDraw.Draw(im)
        for y in range(32):
            for x in range(32):d.point((x,y),fill=floor_pixel(col*32+x,row*32+y))
        tile(f'Floor_{row}_{col}',im)
# A coping top, shadow, two shallow stone courses and a foot all fit in one32px wall.
c={'ink':'#302f24','lit':'#b2a17b','top':'#9c8f6c','top_shade':'#766d50','under':'#45442f','face':'#67664b','joint':'#44442f','wear':'#85815d','foot_lit':'#93875f','foot':'#79734f'}
profile=['ink','lit','top','top','top_shade','under']+['face']*9+['joint']+['face']*10+['joint','foot_lit','foot','foot','under','joint']
assert len(profile)==32
def wall(v):
    im=Image.new('RGBA',(32,32));d=ImageDraw.Draw(im)
    for y,k in enumerate(profile):d.line((0,y,31,y),fill=c[k])
    for lo,hi,x in [(6,14,9 if v=='A' else 23),(16,25,24 if v=='A' else 11)]:
        d.line((x,lo,x,hi),fill=c['joint']);d.point((x+3,lo+4),fill=c['wear'])
    d.line((3,2,9,2),fill='#aaa47b');d.line((4,3,8,3),fill='#687737');d.line((4,4,6,4),fill='#596731')
    return im
angles=[('N',0),('E',-90),('S',180),('W',90)]
for v in ['A','B']:
    im=wall(v)
    for direction,angle in angles:tile(f'Wall_{direction}_{v}',im.rotate(angle))
nw=Image.new('RGBA',(32,32))
for y in range(32):
    for x in range(32):nw.putpixel((x,y),tiles['Wall_N_A' if y<=x else 'Wall_W_A'].getpixel((x,y)))
for name,angle in [('NW',0),('NE',-90),('SE',180),('SW',90)]:tile('Corner_'+name,nw.rotate(angle))
for side in ['A','B']:
    im=wall('A');d=ImageDraw.Draw(im);x0,x1=(29,31) if side=='A' else (0,2)
    d.rectangle((x0,6,x1,25),fill=c['top_shade']);d.line((x0,6,x0,25),fill=c['foot_lit']);d.line((x0,15,x1,15),fill=c['joint'])
    for direction,angle in angles:tile(f'DoorEnd_{direction}_{side}',im.rotate(angle))
# Optional wall panels are local variants. Roots end at identical heights and stay within the wall band.
for v in ['A','B']:
    im=wall(v);d=ImageDraw.Draw(im);path=[(0,14),(5,14),(10,10),(16,10),(23,15),(31,14)] if v=='A' else [(0,14),(7,14),(12,18),(19,17),(24,12),(31,14)]
    d.line(path,fill='#393020',width=6);d.line(path,fill='#765232',width=4);d.line([(x,y-1) for x,y in path],fill='#a67d4b',width=1)
    d.line([(12,11),(10,6),(7,3)],fill='#765232',width=2);tile('Wall_N_Root_'+v,im)
    im=wall(v);d=ImageDraw.Draw(im)
    for x,y in [(8,8),(16,12),(21,7),(13,19),(23,23)]:
        d.polygon([(x-4,y),(x-2,y-3),(x+2,y-2),(x+3,y+1),(x,y+3)],fill='#344128');d.line((x-2,y-1,x+1,y-1),fill='#819141');d.line((x-2,y,x+1,y),fill='#647733')
    tile('Wall_N_Ivy_'+v,im)
# Central stone pool uses existing transparent native parts; its pixels are simplified together, never scaled.
plan=json.loads((P/'Saved/FacilityPropDepth_20261105/parts.json').read_text(encoding='utf-8'))['rooms']['Stag']
source_images={}
for p in plan['parts']:
    src=P/p['source_file'];source_images[str(src)]=Image.open(src).convert('RGBA')
samples=Image.new('RGB',(sum(im.width for im in source_images.values()),max(im.height for im in source_images.values())),tones[0]);xx=0
for im in source_images.values():samples.paste(im,(xx,0),im);xx+=im.width
palette=samples.quantize(colors=48,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
parts=[];offset=(128,-47);orders={'Fern':900,'LeftPillar':910,'PoolRear':920,'RightPillar':930,'PoolFront':950,'OuterRock':960}
for p in plan['parts']:
    src=P/p['source_file'];im=source_images[str(src)];mask=Image.new('L',im.size);d=ImageDraw.Draw(mask)
    for x0,y0,x1,y1 in p['geometry']:d.rectangle((x0,y0,x1-1,y1-1),fill=255)
    clean=im.convert('RGB').quantize(palette=palette,dither=Image.Dither.NONE).convert('RGBA');clean.putalpha(mask);box=mask.getbbox();assert box
    origin=[p['offset'][0]+offset[0]+box[0],p['offset'][1]+offset[1]+box[1]];clean=clean.crop(box);file='Native/'+p['name']+'.png';clean.save(R/file)
    parts.append({'name':p['name'],'component':'Prop_'+p['name'],'file':file,'frame_origin':origin,'ground_y':p['ground_y']+offset[1],'order':orders[p['name']]})
idle=P/'ArtSource/Production/20261024/npc-idle-interaction-v1/Native/Stag/Stag_00.png';deer=Image.open(idle).convert('RGBA');deer.save(R/'Native/Stag_00.png')
old_spec=json.loads((OLD/'Layout/manifest.json').read_text(encoding='utf-8'))['rooms']['Stag']
footprints=[[x0+offset[0],y0+offset[1],x1+offset[0],y1+offset[1]] for x0,y0,x1,y1 in old_spec['facility_collision_px']+[[298,296,345,308]]]
def floor_name(x,y):return f'Floor_{y%4}_{x%4}'
def grid(w,h,mask):
    assert w%2==h%2==1 and w>=19 and h>=11
    g=[[floor_name(x,y) for x in range(w)] for y in range(h)]
    for x in range(1,w-1):g[0][x]='Wall_N_'+('A' if x%2 else 'B');g[h-1][x]='Wall_S_'+('A' if x%2 else 'B')
    for y in range(1,h-1):g[y][0]='Wall_W_'+('A' if y%2 else 'B');g[y][w-1]='Wall_E_'+('A' if y%2 else 'B')
    for x,y,n in [(0,0,'NW'),(w-1,0,'NE'),(0,h-1,'SW'),(w-1,h-1,'SE')]:g[y][x]='Corner_'+n
    for x in [2,3,4]:g[0][x]='Wall_N_Root_'+('A' if x%2==0 else 'B')
    for x in [w-4,w-3]:g[0][x]='Wall_N_Ivy_'+('A' if x%2 else 'B')
    for bit,di,x,y,ends in [(1,'N',w//2,0,[(w//2-1,0,'A'),(w//2+1,0,'B')]),(2,'E',w-1,h//2,[(w-1,h//2-1,'A'),(w-1,h//2+1,'B')]),(4,'S',w//2,h-1,[(w//2+1,h-1,'A'),(w//2-1,h-1,'B')]),(8,'W',0,h//2,[(0,h//2+1,'A'),(0,h//2-1,'B')])]:
        if mask&bit:
            g[y][x]=floor_name(x,y)
            for xx,yy,s in ends:g[yy][xx]='DoorEnd_'+di+'_'+s
    return g
def assemble(w,h,mask):
    g=grid(w,h,mask);im=Image.new('RGBA',(w*32,h*32))
    for y,row in enumerate(g):
        for x,n in enumerate(row):im.alpha_composite(tiles[n],(x*32,y*32))
    dx=(w-23)*16;dy=(h-13)*16
    for p in sorted(parts,key=lambda p:p['order']):
        if p['order']>940:continue
        im.alpha_composite(Image.open(R/p['file']),(p['frame_origin'][0]+dx,p['frame_origin'][1]+dy))
    return im,g
# The imported idle frame is96px with its foot at(48,80), while its original room foot is(240,240).
npc=[368,193];deer_frame=[npc[0]-48,npc[1]-80]
def composed(w,h,mask):
    im,g=assemble(w,h,mask);dx=(w-23)*16;dy=(h-13)*16;im.alpha_composite(deer,(deer_frame[0]+dx,deer_frame[1]+dy))
    for p in sorted(parts,key=lambda p:p['order']):
        if p['order']>940:im.alpha_composite(Image.open(R/p['file']),(p['frame_origin'][0]+dx,p['frame_origin'][1]+dy))
    return im,g
grids={}
for mask,name in [(15,'AllDoors'),(0,'AllClosed'),(6,'NorthWestClosed')]:
    im,g=composed(23,13,mask);grids[name]=g;im.save(R/'Previews'/('Shrine_'+name+'_1x.png'));im.resize((1472,832),Image.Resampling.NEAREST).save(R/'Previews'/('Shrine_'+name+'_2x.png'))
for w,h in [(19,11),(31,17)]:composed(w,h,15)[0].save(R/'Previews'/f'Shrine_{w}x{h}_1x.png')
(R/'Layout/room_grids.json').write_text(json.dumps(grids),encoding='utf-8');(R/'tiles_manifest.json').write_text(json.dumps({'tiles':records,'tile_px':[32,32],'perimeter_rows':1,'whole_room_sliced':False},indent=2),encoding='utf-8')
gallery=Image.new('RGBA',(8*32,5*32),'#171a17')
for i,im in enumerate(tiles.values()):gallery.alpha_composite(im,((i%8)*32,(i//8)*32))
gallery.resize((1024,640),Image.Resampling.NEAREST).save(R/'Previews/Tiles_4x.png')
# Reusable engine atlas with legacy header for inherited door animation indices.
index={n:32+i for i,n in enumerate(tiles)};main=Image.new('RGBA',(576,180));occ=Image.new('RGBA',main.size)
legacy=Image.open(OLD/'Atlases/Stag_Runtime_GameXY.png').convert('RGBA');main.paste(legacy.crop((0,0,576,72)))
for i in range(4,32):occ.paste(legacy.crop(((i%16)*36,(i//16)*36,(i%16+1)*36,(i//16+1)*36)),((i%16)*36,(i//16)*36))
def stamp(atlas,i,im):
    im=im.transpose(Image.Transpose.ROTATE_270);a=Image.new('RGBA',(36,36));a.paste(im,(2,2))
    for x,y,rect,size in [(0,2,(0,0,1,32),(2,32)),(34,2,(31,0,32,32),(2,32)),(2,0,(0,0,32,1),(32,2)),(2,34,(0,31,32,32),(32,2))]:a.paste(im.crop(rect).resize(size),(x,y))
    for x,y,sx,sy in [(0,0,0,0),(34,0,31,0),(0,34,0,31),(34,34,31,31)]:a.paste(im.getpixel((sx,sy)),(x,y,x+2,y+2))
    atlas.paste(a,((i%16)*36,(i//16)*36))
for n,i in index.items():
    stamp(main,i,tiles[n])
    if not n.startswith('Floor'):stamp(occ,i,tiles[n])
main.save(R/'Engine/Shrine_Modular_GameXY.png');occ.save(R/'Engine/Shrine_Modular_Occlusion_GameXY.png');door=Image.open(OLD/'Atlases/Stag_Doors_GameXY.png').convert('RGBA')
cells=[0]*299
for y,row in enumerate(grids['AllClosed']):
    for x,n in enumerate(row):cells[x*13+12-y]=index[n]
patches=[]
for di,coords in [(0,[(0,5),(0,6),(0,7)]),(1,[(22,5),(22,6),(22,7)]),(2,[(10,12),(11,12),(12,12)]),(3,[(10,0),(11,0),(12,0)])]:
    for x,y in coords:patches.append({'direction':di,'cell':x*13+12-y,'open':index[grids['AllDoors'][y][x]],'closed':index[grids['AllClosed'][y][x]]})
    x,y=coords[1];stamp(door,di*8+7,tiles[grids['AllDoors'][y][x]])
door.save(R/'Engine/Shrine_Doors_GameXY.png')
data={'facility':'Shrine','npc_kind':'Stag','room_kind':8,'source_name':R.name,'root_source':str(R),'screen_m':[23,13],'engine_tiles':[13,23],'pixel_density':32,'tile_indices':index,'tile_count':len(index)+32,'cells_closed':cells,'door_patches':patches,'ivy_cells':[],'ivy_wall_cells':[],
      'npc_pixel':npc,'npc_world_offset_cm':[(208-npc[1])*3.125,(npc[0]-368)*3.125,0],'parts':parts,'footprints':footprints,
      'collision_probes':[['LeftPillar_Back',[310,140],[310,205]],['Pool_Front',[368,300],[368,208]],['RightPillar_Back',[420,140],[420,210]],['OuterRock_Front',[450,310],[450,255]]],'f_approach':[[368,300],[368,193]],
      'atlas':str(R/'Engine/Shrine_Modular_GameXY.png'),'occlusion_atlas':str(R/'Engine/Shrine_Modular_Occlusion_GameXY.png'),'door_atlas':str(R/'Engine/Shrine_Doors_GameXY.png')}
(R/'Engine/integration.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
assert len(tiles)==40 and len(cells)==299 and len(patches)==12
for w,h in [(19,11),(23,13),(31,17)]:
    for mask in range(16):
        g=grid(w,h,mask);assert len(g)==h and all(len(row)==w for row in g)
        assert sum(n.startswith('Floor') for n in g[0])==int(bool(mask&1));assert sum(row[-1].startswith('Floor') for row in g)==int(bool(mask&2))
        assert sum(n.startswith('Floor') for n in g[-1])==int(bool(mask&4));assert sum(row[0].startswith('Floor') for row in g)==int(bool(mask&8))
(R/'verification.json').write_text(json.dumps({'success':True,'native_panels':40,'variable_sizes':[[19,11],[23,13],[31,17]],'door_combinations':48,'room_sliced':False,'ppu':.32,'npc_idle_preserved':True}),encoding='utf-8')
print('SHRINE_PREPARED',len(tiles),'tiles',len(parts),'props','48 variable-size door combinations')
