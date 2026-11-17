"""Prepare the approved native modules and backup owned shop assets before import."""
from pathlib import Path
import hashlib,importlib.util,json,shutil
from PIL import Image,ImageOps
P=Path(__file__).resolve().parents[2];R=P/'ArtSource/Production/20261115/Shop_CenteredGroup_v12';OUT=R/'Engine';O=P/'Saved/ShopIntegration_20261115'
OUT.mkdir(exist_ok=True);O.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if not (O/'before_hashes.json').exists():
    spec=importlib.util.spec_from_file_location('snap',P/'Saved/shop_spatial_plan_check.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    (O/'before_hashes.json').write_text(json.dumps(m.snapshot()),encoding='utf-8')
    for rel in ['Content/Game/Maps/Rooms/BP_Room_Shop.uasset','Content/Game/Maps/Facilities/BP_FoxRoomFacility.uasset','Content/Game/Maps/Layouts/BP_Layout_Shop.uasset','Content/Game/Maps/Authoring/Tilemaps/TM_FacilityShop.uasset','Content/Game/Maps/Data/Rooms/DA_Room_Shop_01.uasset']:
        target=O/'Backup'/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(P/rel,target)
    (O/'art_before.json').write_text(json.dumps({str(p):sha(p) for p in R.rglob('*.png')}),encoding='utf-8')
old=P/'ArtSource/Production/20261105/FacilityRooms_ReviewFix_v2/Atlases'
legacy=Image.open(old/'Fox_Runtime_GameXY.png').convert('RGBA');doors=Image.open(old/'Fox_Doors_GameXY.png').convert('RGBA')
main=Image.new('RGBA',(576,180));occ=Image.new('RGBA',main.size)
main.paste(legacy.crop((0,0,576,72)))
for i in range(4,32):occ.paste(legacy.crop(((i%16)*36,(i//16)*36,(i%16+1)*36,(i//16+1)*36)),((i%16)*36,(i//16)*36))
def stamp(atlas,i,im):
    # Every approved terrain input is an individual32px source tile. Extrusion is sampling padding only.
    im=im.transpose(Image.Transpose.ROTATE_270);tile=Image.new('RGBA',(36,36));tile.paste(im,(2,2))
    tile.paste(im.crop((0,0,1,32)).resize((2,32)),(0,2));tile.paste(im.crop((31,0,32,32)).resize((2,32)),(34,2))
    tile.paste(im.crop((0,0,32,1)).resize((32,2)),(2,0));tile.paste(im.crop((0,31,32,32)).resize((32,2)),(2,34))
    for xx,yy,sx,sy in [(0,0,0,0),(34,0,31,0),(0,34,0,31),(34,34,31,31)]:tile.paste(im.getpixel((sx,sy)),(xx,yy,xx+2,yy+2))
    atlas.paste(tile,((i%16)*36,(i//16)*36))
meta=json.loads((R/'tiles_manifest.json').read_text(encoding='utf-8'));names=list(meta['tiles']);index={n:32+i for i,n in enumerate(names)}
for n,i in index.items():
    im=Image.open(R/meta['tiles'][n]['file']).convert('RGBA');assert im.size==(32,32);stamp(main,i,im)
    if not n.startswith('Floor'):stamp(occ,i,im)
ivy=Image.open(R/'Native/WallIvy_32.png').convert('RGBA')
for n,im in [('WallIvy',ivy),('WallIvyMirror',ivy.transpose(Image.Transpose.FLIP_LEFT_RIGHT))]:
    # A local32px wall variant avoids hiding a separate overlay behind the wall's depth mask.
    decorated=Image.open(R/'Tiles/Wall_N_B.png').convert('RGBA');decorated.alpha_composite(im);decorated.save(OUT/(n+'.png'))
    index[n]=len(index)+32;stamp(main,index[n],decorated);stamp(occ,index[n],decorated)
main.save(OUT/'Shop_Modular_GameXY.png');occ.save(OUT/'Shop_Modular_Occlusion_GameXY.png')
layout=json.loads((R/'Layout/room_grids.json').read_text(encoding='utf-8'));closed=layout['AllClosed'];opened=layout['AllDoors']
W,H=23,13;EW,EH=H,W
def engine_cell(x,y):return H-1-y,x
cells=[0]*(EW*EH)
for sy,row in enumerate(closed):
    for sx,n in enumerate(row):ex,ey=engine_cell(sx,sy);cells[ey*EW+ex]=index[n]
for sx,n in [(2,'WallIvy'),(20,'WallIvyMirror')]:
    ex,ey=engine_cell(sx,0);cells[ey*EW+ex]=index[n]
patches=[]
# Existing engine directions Up,Down,Left,Right correspond to screen W,E,S,N.
for direction,coords in [(0,[(0,5),(0,6),(0,7)]),(1,[(22,5),(22,6),(22,7)]),(2,[(10,12),(11,12),(12,12)]),(3,[(10,0),(11,0),(12,0)])]:
    for sx,sy in coords:
        ex,ey=engine_cell(sx,sy);patches.append({'direction':direction,'cell':ey*EW+ex,'open':index[opened[sy][sx]],'closed':index[closed[sy][sx]]})
    sx,sy=coords[1];stamp(doors,direction*8+7,Image.open(R/'Tiles'/(opened[sy][sx]+'.png')).convert('RGBA'))
doors.save(OUT/'Shop_Doors_GameXY.png')
placement=json.loads((R/'Layout/central_placements.json').read_text(encoding='utf-8'));npc=placement['fox']['foot_room_px'];assert npc==[366,206]
parts=[]
slots={'StallRear':'Prop_RearStall','LeftStock':'Prop_Crates','RightStock':'Prop_Jars','StallFront':'Prop_Counter','LeftGround':'Prop_Basket'}
depth={'StallRear':212,'LeftStock':232,'RightStock':244,'StallFront':244,'LeftGround':252}
orders={'StallRear':910,'LeftStock':920,'RightStock':930,'StallFront':950,'LeftGround':960}
for p in placement['props']:
    im=Image.open(R/'Native'/(p['name']+'.png'));b=im.getbbox();x,y=p['content_origin_px'];frame=[x-b[0],y-b[1]]
    parts.append({'name':p['name'],'component':slots[p['name']],'file':'Native/'+p['name']+'.png','frame_origin':frame,'ground_y':depth[p['name']],'order':orders[p['name']]})
rx,ry,_,_=placement['rug']['room_rect_px'];parts.append({'name':'Rug','component':'Prop_Scrolls','file':'Native/Rug_10x4m.png','frame_origin':[rx,ry],'ground_y':272,'order':-4000})
footprints=list(placement['rug']['footprint_rects_art_only'].values())+[[288,204,448,212]]
spec={'root_source':str(R),'screen_m':[W,H],'engine_tiles':[EW,EH],'pixel_density':32,'tile_indices':index,'tile_count':len(index)+32,
      'cells_closed':cells,'door_patches':patches,'ivy_cells':[],
      'ivy_wall_cells':[{'x':12,'y':2,'tile':index['WallIvy']},{'x':12,'y':20,'tile':index['WallIvyMirror']}],
      'npc_pixel':npc,'npc_world_offset_cm':[(208-npc[1])*3.125,(npc[0]-368)*3.125,0],
      'parts':parts,'footprints':footprints,'environment_source_tiles':36,'legacy_header_tiles':32,
      'atlas':str(OUT/'Shop_Modular_GameXY.png'),'occlusion_atlas':str(OUT/'Shop_Modular_Occlusion_GameXY.png'),'door_atlas':str(OUT/'Shop_Doors_GameXY.png')}
(OUT/'integration.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf-8')
assert len(cells)==299 and len(patches)==12 and all(len(Image.open(R/r['file']).getbands())==4 for r in parts)
print(json.dumps({'backed_up':True,'terrain_native_sources':36,'total_tile_indices':spec['tile_count'],'engine_tiles':[EW,EH],'props':len(parts),'footprints':len(footprints)}))
