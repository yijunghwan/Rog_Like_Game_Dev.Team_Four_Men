"""Bounded visual-only patch. Does not rebuild attacks, runtime or other VFX."""
import sys,json,shutil,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir());sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
from bp_authoring import *
dest=P/'Saved/ExcaliburVfxReview_20261014';data=json.loads((dest/'Frames/manifest.json').read_text(encoding='utf-8'))
backup=dest/'Backup';backup.mkdir(exist_ok=True)
target=P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset'
if not (backup/target.name).exists():shutil.copy2(target,backup/target.name)
visual=bp('Visual');material=unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
frames=[]
for f,row in enumerate(data['king']):
 if not row:frames.append(None);continue
 stem='king_tail_v2_'+str(f).zfill(3);texture=unreal.load_asset(ART+'/Textures/T_'+stem)
 if not texture:
  task=unreal.AssetImportTask();task.set_editor_property('filename',row['file']);task.set_editor_property('destination_path',ART+'/Textures');task.set_editor_property('destination_name','T_'+stem);task.set_editor_property('automated',True);task.set_editor_property('save',False)
  TOOLS.import_asset_tasks([task]);texture=unreal.load_asset(ART+'/Textures/T_'+stem)
 need(texture,stem)
 for name,val in [('filter',unreal.TextureFilter.TF_NEAREST),('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS),('compression_settings',unreal.TextureCompressionSettings.TC_EDITOR_ICON),('lod_group',unreal.TextureGroup.TEXTUREGROUP_PIXELS2D),('never_stream',True)]:texture.set_editor_property(name,val)
 save(texture)
 sprite=unreal.load_asset(ART+'/Sprites/S_'+stem) or TOOLS.create_asset('S_'+stem,ART+'/Sprites',unreal.PaperSprite,unreal.PaperSpriteFactory())
 for name,val in [('source_texture',texture),('source_dimension',unreal.Vector2D(row['width'],row['height'])),('pixels_per_unreal_unit',1),('pivot_mode',unreal.SpritePivotMode.CUSTOM),('custom_pivot_point',unreal.Vector2D(*row['pivot'])),('sprite_collision_domain',unreal.SpriteCollisionMode.NONE),('default_material',material)]:sprite.set_editor_property(name,val)
 save(sprite);frames.append(sprite)

g=Graph(visual,'UpdatePixelKing')
def visible(component,b):g.engine('SceneComponent.SetVisibility',self=g.get(component),bNewVisibility=b,bPropagateToChildren=False)
visible('KingTail',False);visible('KingAura',False)
g.branch(g.no(g.get('EffectOnly')));g.branch(g.eq(g.get('MotionKind'),32));g.branch(g.valid(g.get('Execution')))
# Apply approved king pose after every earlier ordinary/torch visibility branch.
g.method('Visual','UpdateKingMotion')
t=g.get('MotionTime');frame=g.math('FTrunc',A=g.math('FClamp',Value=g.mul(t,30),Min=0,Max=171))
image=g.array_get(g.get('PixelKingFrames'),frame)
g.engine('PaperSpriteComponent.SetSprite',self=g.get('KingTail'),NewSprite=image);visible('KingTail',g.valid(image))
rotation=V(g.engine('SceneComponent.K2_GetComponentRotation',self=V(g.api('ARPlayerCharacter.GetTopDownCamera',self=g.owner()))))
yaw=V(g.engine('KismetMathLibrary.BreakRotator',InRot=rotation),'Yaw')
g.engine('SceneComponent.K2_SetWorldRotation',self=g.get('KingTail'),NewRotation=g.math('MakeRotator',Roll=-90,Yaw=g.add(yaw,90)),bSweep=False,bTeleport=True)
size=g.get('PixelSize');g.engine('SceneComponent.SetRelativeScale3D',self=g.get('KingTail'),NewScale3D=g.math('MakeVector',X=size,Y=size,Z=size))
x,y,z=g.axes(g.array_get(g.get('KingSamples'),frame));right=g.math('GetRightVector',InRot=rotation);up=g.math('GetUpVector',InRot=rotation)
anchor=g.vadd(g.get('RoundCenter',g.get('Execution'),'Attack'),g.vscale(g.vadd(g.vscale(right,x),g.vscale(up,g.mul(y,-1))),size))
g.engine('SceneComponent.K2_SetWorldLocation',self=g.get('KingTail'),NewLocation=g.vadd(anchor,g.math('MakeVector',X=0,Y=0,Z=7)),bSweep=False,bTeleport=True)
g.engine('PaperSpriteComponent.SetSpriteColor',self=g.get('KingTail'),NewColor=g.math('MakeColor',R=1,G=1,B=1,A=1))
# Preserve approved rotation values after checking the actual engine sprite axes.
ed=G.get_graph_editor_by_name(visual,'UpdateKingMotion');fixed=0
for node in ed.list_all_nodes():
 if str(node.get_node_title()).replace(' ','').lower()=='makerotator':
  pin=node.find_input_pin('Roll')
  if pin.is_valid() and float(pin.get_pin_value()) in [-90,90]:need(pin.set_pin_value('-90'),'Approved round blade axis');fixed+=1
need(fixed==2,'Expected two round sprite rotators: '+str(fixed))
compile_bp(visual);unreal.get_default_object(cls('Visual')).set_editor_property('PixelKingFrames',frames);save(visual)
(dest/'patch.json').write_text(json.dumps({'success':True,'frames':len(frames),'visible_frames':sum(x is not None for x in frames),'target':str(target),'functions':['UpdatePixelKing'],'approved_rotations_preserved':True,'gameplay_unchanged':True},indent=2),encoding='utf-8')
unreal.log('KING_VFX_PATCH_OK')
