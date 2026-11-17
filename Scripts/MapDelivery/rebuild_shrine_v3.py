"""New shrine panels and separate designed prop modules; no previous room pixels used."""
from pathlib import Path
import hashlib,json,math,os,shutil
from PIL import Image,ImageDraw,ImageFilter
P=Path(__file__).resolve().parents[2];R=Path(os.environ.get('AR_SHRINE_ART_ROOT',str(P/'ArtSource/Production/20261115/Shrine_OriginalDesign_Rebuilt_v3')))
for d in ['Raw','Native','Tiles','Engine','Layout','Previews']:(R/d).mkdir(parents=True,exist_ok=True)
gen=json.loads((R/'generation.json').read_text(encoding='utf-8'));N={};norm={};NN=Image.Resampling.NEAREST
boxes={'PoolRear':(128,42),'PoolFront':(128,48),'PoolWater':(112,46),'Pillar':(42,72),'Fern':(48,56),'Rock':(64,56),'Roots':(144,104),'Ivy':(70,88)}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name,bounds in boxes.items():
    entry=gen['assets'][name];src=Path(entry['generated_path']);raw=R/'Raw'/(name+'.png');shutil.copyfile(src,raw)
    im=Image.open(raw).convert('RGBA');threshold=245;a=im.getchannel('A').point(lambda v:255 if v>=threshold else 0);im.putalpha(a);bb=a.getbbox();assert bb,name
    im=im.crop(bb);factor=min(bounds[0]/im.width,bounds[1]/im.height);size=(max(1,round(im.width*factor)),max(1,round(im.height*factor)));im=im.resize(size,NN)
    a=im.getchannel('A');scaled=im.copy()
    if name=='PoolWater':
        palette=Image.new('P',(1,1));water_colors=[(18,101,109),(28,137,143),(38,157,159),(78,186,183),(128,213,201)];palette.putpalette([v for color in water_colors for v in color]+[0]*(768-len(water_colors)*3));im=im.convert('RGB').quantize(palette=palette,dither=Image.Dither.NONE).convert('RGBA')
    else:im=im.convert('RGB').quantize(colors=32,dither=Image.Dither.NONE).convert('RGBA')
    im.putalpha(a)
    if name=='Pillar':
        # Reserve the original amber material; stone-heavy palette reduction otherwise erases the tiny light.
        amber=[(164,83,18),(211,119,18),(248,171,32),(255,219,105),(255,244,185)]
        for y in range(im.height):
            for x in range(im.width):
                r,g,b,alpha=scaled.getpixel((x,y))
                if alpha and r>170 and g>80 and r>g*1.2 and b<90:
                    color=min(amber,key=lambda c:(c[0]-r)**2+(c[1]-g)**2+(c[2]-b)**2);im.putpixel((x,y),color+(alpha,))
    im.save(R/'Native'/(name+'.png'));N[name]=im;norm[name]={'file':'Native/'+name+'.png','new_generated_path':str(src),'native_size':list(size),'alpha_bbox_before':list(bb),'alpha_threshold':threshold,'uniform_scale':factor,'native_palette_max':37 if name=='Pillar' else 32}
# Geometry shared by local tile edges: irregular rectangular slabs, no full-room image to cut.
profiles=[[(0,0),(35,0),(35,4),(90,4),(90,-3),(153,-3),(153,3),(213,3),(213,0)],
          [(0,3),(27,3),(27,-3),(83,-3),(83,2),(137,2),(137,-4),(198,-4),(198,3)],
          [(0,-2),(44,-2),(44,4),(111,4),(111,-2),(172,-2),(172,3),(228,3),(228,-2)],
          [(0,2),(19,2),(19,-3),(74,-3),(74,3),(145,3),(145,-4),(205,-4),(205,2)]]
seams=[[27,91,174,238],[54,134,207],[16,106,184],[65,155,236]]
def boundary(k,x):return k*64+next(y for xx,y in reversed(profiles[k%4]) if x>=xx)
def floor_pixel(x,y):
    x%=256;y%=256;band=next(k for k in range(-1,5) if boundary(k,x)<=y<boundary(k+1,x));local=y-boundary(band,x)
    joint=y==boundary(band,x)
    for k in range(-1,5):
        prof=profiles[k%4]
        for j in range(1,len(prof)):
            xx,yy=prof[j];py=prof[j-1][1]
            if x==xx and k*64+min(yy,py)<=y<=k*64+max(yy,py):joint=True
    shift=0 if local<18 else 2 if local<38 else -1 if local<51 else 1
    xs=[(v+shift)%256 for v in seams[band%4]]
    if x in xs:joint=True
    if joint:
        return (139,137,27,255) if band%4 in [1,3] and (x*3+y)%103<3 else (90,79,52,255)
    stone_id=(band+sum(v<x for v in xs))%4
    return [(124,111,79,255),(123,110,78,255),(127,113,81,255),(121,109,77,255)][stone_id]
tiles={};meta={}
def tile(name,im):
    assert im.size==(32,32);file=R/'Tiles'/(name+'.png');im.save(file);tiles[name]=Image.open(file).convert('RGBA');meta[name]={'file':'Tiles/'+file.name,'native_px':[32,32],'sha256':sha(file)}
for row in range(8):
    for col in range(8):
        if gen.get('native_terrain'):im=Image.open(R/'AuthoredTiles'/f'Floor_{row}_{col}.png').convert('RGBA')
        else:
            im=Image.new('RGBA',(32,32))
            for y in range(32):
                for x in range(32):im.putpixel((x,y),floor_pixel(col*32+x,row*32+y))
        tile(f'Floor_{row}_{col}',im)
# Each wall input is a newly generated SINGLE panel, never an assembled room or wall sheet.
wall_inputs={}
for name in ['WallA','WallB','CornerNW','DoorEndN']:
    if gen.get('native_terrain'):wall_inputs[name]=Image.open(R/'AuthoredTiles'/(name+'.png')).convert('RGBA')
    else:
        src=Path(gen['assets'][name]['generated_path']);shutil.copyfile(src,R/'Raw'/(name+'.png'));im=Image.open(src).convert('RGBA').resize((32,32),NN)
        im=im.convert('RGB').quantize(colors=16,dither=Image.Dither.NONE).convert('RGBA');im.putalpha(255);wall_inputs[name]=im
if gen.get('connected_wall_edges') and not gen.get('native_terrain'):
    # Generated stone detail stays inside a native shared cap/face/plinth connection profile.
    material=[(221,189,151),(190,159,124),(169,136,103),(139,107,78),(105,80,56),(91,70,48)]
    palette=Image.new('P',(1,1));palette.putpalette([v for c in material for v in c]+list(material[-1])*250)
    profile=[material[1],material[0],material[1],material[3]]+[material[2]]*15+[material[4]]+[material[3]]*7+[material[4],material[1],material[2],(95,78,53),(124,111,79)]
    assert len(profile)==32
    for name,source in wall_inputs.items():
        im=source.convert('RGB').quantize(palette=palette,dither=Image.Dither.NONE).convert('RGB').filter(ImageFilter.ModeFilter(3)).convert('RGBA')
        if name=='WallB':im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        for y in range(32):
            for x in range(32):
                depth=min(x,y) if name=='CornerNW' else y
                if depth>=19:im.putpixel((x,y),profile[depth]+(255,))
                if name=='CornerNW':
                    if x==31 or y==31:im.putpixel((x,y),profile[depth]+(255,))
                elif x in [0,31]:im.putpixel((x,y),profile[y]+(255,))
        # A few front-course joints remain filled stone; they never open into black.
        if name!='CornerNW':
            d=ImageDraw.Draw(im)
            for x in ([9,24] if name=='WallB' else [15]):d.line((x,20,x,26),fill=material[4]+(255,))
        if name=='DoorEndN':ImageDraw.Draw(im).line((30,1,30,27),fill=material[1]+(255,))
        wall_inputs[name]=im
for v in ['A','B']:
    for di,angle in [('N',0),('E',-90),('S',180),('W',90)]:tile('Wall_'+di+'_'+v,wall_inputs['Wall'+v].rotate(angle))
for di,angle in [('NW',0),('NE',-90),('SE',180),('SW',90)]:tile('Corner_'+di,wall_inputs['CornerNW'].rotate(angle))
for side in ['A','B']:
    im=wall_inputs['DoorEndN'] if side=='A' else wall_inputs['DoorEndN'].transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    for di,angle in [('N',0),('E',-90),('S',180),('W',90)]:tile('DoorEnd_'+di+'_'+side,im.rotate(angle))
def floor(x,y):return f'Floor_{y%8}_{x%8}'
def grid(w,h,mask):
    assert w%2==h%2==1 and w>=19 and h>=11;g=[[floor(x,y) for x in range(w)] for y in range(h)]
    for x in range(1,w-1):g[0][x]='Wall_N_'+('A' if x%2 else 'B');g[-1][x]='Wall_S_'+('A' if x%2 else 'B')
    for y in range(1,h-1):g[y][0]='Wall_W_'+('A' if y%2 else 'B');g[y][-1]='Wall_E_'+('A' if y%2 else 'B')
    for x,y,s in [(0,0,'NW'),(w-1,0,'NE'),(0,h-1,'SW'),(w-1,h-1,'SE')]:g[y][x]='Corner_'+s
    for bit,di,x,y,ends in [(1,'N',w//2,0,[(w//2-1,0,'A'),(w//2+1,0,'B')]),(2,'E',w-1,h//2,[(w-1,h//2-1,'A'),(w-1,h//2+1,'B')]),(4,'S',w//2,h-1,[(w//2+1,h-1,'A'),(w//2-1,h-1,'B')]),(8,'W',0,h//2,[(0,h//2+1,'A'),(0,h//2-1,'B')])]:
        if mask&bit:
            g[y][x]=floor(x,y)
            for a,b,s in ends:g[b][a]='DoorEnd_'+di+'_'+s
    return g
parts=[]
def part(name,component,source,origin,ground,order,mirror=False):
    im=N[source].transpose(Image.Transpose.FLIP_LEFT_RIGHT) if mirror else N[source];file='Native/'+name+'.png'
    if name!=source:im.save(R/file)
    parts.append({'name':name,'component':component,'file':file,'frame_origin':list(origin),'ground_y':ground,'order':order})
part('PoolWater','Prop_SpringWater','PoolWater',(368-N['PoolWater'].width//2,173),196,-4000)
part('PoolRear','Prop_PoolRear','PoolRear',(304,158),200,920)
part('PoolFront','Prop_PoolFront','PoolFront',(304,194),242,950)
pw,ph=N['Pillar'].size;lx=304-pw+11;rx=432-11
part('LeftPillar','Prop_LeftPillar','Pillar',(lx,222-ph),222,910,mirror=True);part('RightPillar','Prop_RightPillar','Pillar',(rx,222-ph),222,930)
part('Fern','Prop_Fern','Fern',(243,218-N['Fern'].height),218,900)
part('OuterRock','Prop_OuterRock','Rock',(428,265-N['Rock'].height),265,960)
part('RootsNW','Prop_RootsNW','Roots',(16,3),107,870);part('IvyNE','Prop_IvyNE','Ivy',(736-N['Ivy'].width-14,2),90,880)
if gen.get('remove_wall_props'):parts=[p for p in parts if p['name'] not in ['RootsNW','IvyNE']]
npc=[368,196];stag_path=P/'ArtSource/Production/20261024/npc-idle-interaction-v1/Native/Stag/Stag_00.png';stag=Image.open(stag_path).convert('RGBA')
def draw_group(out,dx=0,dy=0,w=23):
    for p in sorted(parts,key=lambda p:p['order']):
        if p['order']>940:continue
        x,y=p['frame_origin'];x=x+(w-23)*32 if p['name']=='IvyNE' else x if p['name']=='RootsNW' else x+dx;y=y if p['name'] in ['RootsNW','IvyNE'] else y+dy
        out.alpha_composite(Image.open(R/p['file']),(x,y))
    out.alpha_composite(stag,(npc[0]-48+dx,npc[1]-80+dy))
    for p in sorted(parts,key=lambda p:p['order']):
        if p['order']>940:out.alpha_composite(Image.open(R/p['file']),(p['frame_origin'][0]+dx,p['frame_origin'][1]+dy))
def assemble(w,h,mask):
    g=grid(w,h,mask);im=Image.new('RGBA',(w*32,h*32))
    for y,row in enumerate(g):
        for x,n in enumerate(row):im.alpha_composite(tiles[n],(x*32,y*32))
    draw_group(im,(w-23)*16,(h-13)*16,w);return im,g
grids={}
for mask,name in [(15,'AllDoors'),(0,'AllClosed'),(6,'NorthWestClosed')]:
    im,g=assemble(23,13,mask);grids[name]=g;im.save(R/'Previews'/('Shrine_'+name+'_1x.png'));im.resize((1472,832),NN).save(R/'Previews'/('Shrine_'+name+'_2x.png'))
for w,h in [(19,11),(31,17)]:assemble(w,h,15)[0].save(R/'Previews'/f'Shrine_{w}x{h}_1x.png')
# Separate proof views are built from modules before the full-room export is used in game.
proof=Image.new('RGBA',(256,160),'#261c15')
for y in range(5):
    for x in range(8):
        n='Corner_NW' if (x,y)==(0,0) else 'Corner_NE' if (x,y)==(7,0) else 'Wall_N_'+('A' if x%2 else 'B') if y==0 else 'Wall_W_'+('A' if y%2 else 'B') if x==0 else 'Wall_E_'+('A' if y%2 else 'B') if x==7 else floor(x,y)
        proof.alpha_composite(tiles[n],(x*32,y*32))
proof.resize((768,480),NN).save(R/'Previews/Terrain_Sample_3x.png')
group=Image.new('RGBA',(736,416));draw_group(group);group.crop((222,110,508,275)).resize((858,495),NN).save(R/'Previews/Central_Assembly_3x.png')
alpha=Image.new('RGBA',(1200,550),'#4a3161')
for i,name in enumerate(boxes):
    im=N[name].resize((N[name].width*2,N[name].height*2),NN);x=(i%4)*300;y=(i//4)*275;alpha.alpha_composite(im,(x+(300-im.width)//2,y+(275-im.height)//2))
alpha.save(R/'Previews/New_Props_Alpha_Proof.png')
gallery=Image.new('RGBA',(256,math.ceil(len(tiles)/8)*32),'#261c15')
for i,t in enumerate(tiles.values()):gallery.alpha_composite(t,((i%8)*32,(i//8)*32))
gallery.resize((768,gallery.height*3),NN).save(R/'Previews/Tiles_3x.png')
indices={n:i+32 for i,n in enumerate(tiles)};total=len(indices)+32;main=Image.new('RGBA',(576,math.ceil(total/16)*36));occ=Image.new('RGBA',main.size);doors=Image.new('RGBA',(576,72))
def stamp(atlas,i,im):
    im=im.transpose(Image.Transpose.ROTATE_270);a=Image.new('RGBA',(36,36));a.paste(im,(2,2))
    for x,y,r,s in [(0,2,(0,0,1,32),(2,32)),(34,2,(31,0,32,32),(2,32)),(2,0,(0,0,32,1),(32,2)),(2,34,(0,31,32,32),(32,2))]:a.paste(im.crop(r).resize(s),(x,y))
    for x,y,sx,sy in [(0,0,0,0),(34,0,31,0),(0,34,0,31),(34,34,31,31)]:a.paste(im.getpixel((sx,sy)),(x,y,x+2,y+2))
    atlas.paste(a,((i%16)*36,(i//16)*36))
for i in range(32):
    im=tiles[floor(i%8,i//8)] if i<4 else tiles['Wall_N_A'];stamp(main,i,im)
    if i>=4:stamp(occ,i,im)
for n,i in indices.items():
    stamp(main,i,tiles[n])
    if not n.startswith('Floor'):stamp(occ,i,tiles[n])
cells=[0]*299
for y,row in enumerate(grids['AllClosed']):
    for x,n in enumerate(row):cells[x*13+12-y]=indices[n]
patches=[]
for di,coords in [(0,[(0,5),(0,6),(0,7)]),(1,[(22,5),(22,6),(22,7)]),(2,[(10,12),(11,12),(12,12)]),(3,[(10,0),(11,0),(12,0)])]:
    for x,y in coords:patches.append({'direction':di,'cell':x*13+12-y,'open':indices[grids['AllDoors'][y][x]],'closed':indices[grids['AllClosed'][y][x]]})
    x,y=coords[1]
    for frame in range(8):
        im=tiles[floor(x,y)].copy();d=ImageDraw.Draw(im);gap=round(frame*32/7)
        if gap<32:d.rectangle((gap//2,0,31-gap//2,31),fill='#281d14');d.line((gap//2,0,gap//2,31),fill='#b59a7b')
        stamp(doors,di*8+frame,im)
for a,n in [(main,'Main'),(occ,'Occlusion'),(doors,'Doors')]:a.save(R/'Engine'/('Shrine_'+n+'_GameXY.png'))
footprints=[[312,204,424,242],[lx+4,207,lx+pw-4,223],[rx+4,207,rx+pw-4,223],[436,249,485,265],[32,32,99,71]]
if gen.get('remove_wall_props'):footprints=footprints[:4]
data={'facility':'Shrine','npc_kind':'Stag','room_kind':8,'source_name':R.name,'run_name':gen.get('run_name','ShrineRebuild_20261115'),'render_full_source':True,'root_source':str(R),'screen_m':[23,13],'engine_tiles':[13,23],'pixel_density':32,'tile_indices':indices,'tile_count':total,'cells_closed':cells,'door_patches':patches,'ivy_cells':[],'ivy_wall_cells':[],'npc_pixel':npc,'npc_world_offset_cm':[(208-npc[1])*3.125,(npc[0]-368)*3.125,0],'parts':parts,'footprints':footprints,'collision_probes':[['LeftPillar_Back',[lx+pw//2,150],[lx+pw//2,216]],['Pool_Front',[368,300],[368,215]],['RightPillar_Back',[rx+pw//2,150],[rx+pw//2,216]],['OuterRock_Front',[450,310],[450,258]]],'f_approach':[[368,300],npc],'atlas':str(R/'Engine/Shrine_Main_GameXY.png'),'occlusion_atlas':str(R/'Engine/Shrine_Occlusion_GameXY.png'),'door_atlas':str(R/'Engine/Shrine_Doors_GameXY.png')}
if gen.get('connected_wall_edges'):data['connected_wall_edges']=True
if gen.get('remove_wall_props'):data['removed_wall_props']=['Prop_RootsNW','Prop_IvyNE'];data['removed_footprints']=['FacilityFootprint_4']
(R/'Engine/integration.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');(R/'Layout/room_grids.json').write_text(json.dumps(grids),encoding='utf-8');(R/'tiles_manifest.json').write_text(json.dumps({'tiles':meta,'whole_room_sliced':False,'new_art_only':True,'authoring':'individual native32 panels before assembly'},indent=2),encoding='utf-8');(R/'native_manifest.json').write_text(json.dumps(norm,indent=2),encoding='utf-8')
assert len(tiles)==84 and len(parts)==(7 if gen.get('remove_wall_props') else 9)
assert gen['assets']['PoolRear']['generated_path']!=gen['assets']['PoolFront']['generated_path']
assert N['PoolWater'].getpixel((N['PoolWater'].width//2,N['PoolWater'].height//2))[3]==255
assert N['PoolFront'].getpixel((N['PoolFront'].width//2,2))[3]==0,'front rim must leave the NPC/water centre open'
for w,h in [(19,11),(23,13),(31,17)]:
    for mask in range(16):
        g=grid(w,h,mask);assert len(g)==h and len(g[0])==w
        assert sum(n.startswith('Floor') for n in g[0])==bool(mask&1);assert sum(row[-1].startswith('Floor') for row in g)==bool(mask&2);assert sum(n.startswith('Floor') for n in g[-1])==bool(mask&4);assert sum(row[0].startswith('Floor') for row in g)==bool(mask&8)
wall_joins=0
if gen.get('connected_wall_edges'):
    for name,im in tiles.items():
        if name.startswith('Floor'):continue
        assert all(im.getpixel((x,y))[3]==255 and max(im.getpixel((x,y))[:3])>80 for y in range(32) for x in range(32)),'black or transparent wall gap '+name
    for w,h in [(19,11),(23,13),(31,17)]:
        for mask in range(16):
            g=grid(w,h,mask)
            for y,row in enumerate(g):
                for x,n in enumerate(row):
                    if n.startswith('Floor'):continue
                    for dx,dy in [(1,0),(0,1)]:
                        if x+dx>=w or y+dy>=h:continue
                        other=g[y+dy][x+dx]
                        if other.startswith('Floor'):continue
                        a,b=tiles[n],tiles[other]
                        edge_a=[a.getpixel((31,i) if dx else (i,31)) for i in range(32)]
                        edge_b=[b.getpixel((0,i) if dx else (i,0)) for i in range(32)]
                        assert edge_a==edge_b,('wall edge mismatch',n,other,w,h,mask)
                        wall_joins+=1
    old=P/'ArtSource/Production/20261115/Shrine_OriginalDesign_Rebuilt_v3'
    for file in (old/'Native').glob('*.png'):assert sha(file)==sha(R/'Native'/file.name),'prop changed '+file.name
    if not gen.get('native_terrain'):
        for file in (old/'Tiles').glob('Floor_*.png'):assert sha(file)==sha(R/'Tiles'/file.name),'floor changed '+file.name
(R/'verification.json').write_text(json.dumps({'success':True,'native32_panels':84,'new_independent_generated_modules':len({e['generated_path'] for e in gen['assets'].values()}),'parts_assembled':9,'existing_npc_only':True,'whole_room_sliced':False,'pool_generated_as_separate_modules':True,'size_and_door_combinations':48,'ppu':.32,'wall_edges_checked':wall_joins,'no_black_wall_gaps':bool(gen.get('connected_wall_edges'))}),encoding='utf-8')
print('SHRINE_V3_BUILT',len(tiles),'new panels',len(parts),'new prop parts','48 combinations checked')
