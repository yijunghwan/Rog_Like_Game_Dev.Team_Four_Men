"""Create a separate pixel player, interface and v04 Paper2D assets.

No test pawn, map, game mode, weapon or runtime C++ is modified. Existing
assets in the new namespace must have our marker before they may be resumed.
"""
import hashlib,json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import *
ROOT='/Game/Game/Objects/Characters/Player';BP_PATH=ROOT+'/BP_Player_Pixel'
BPI_PATH=ROOT+'/Animation/BPI_PlayerBodyAnimation';ART='/Game/Game/Art/Characters/Player/PixelV04'
PACK=P/'ArtSource/Characters/Player/Player_Animation_Pack_20261017';REV='pixel-occlusion-v04-20261017'
MAN=json.loads((PACK/'07_Metadata/manifest.json').read_text(encoding='utf-8'))
REQUESTS=['Slash','ReverseSlash','Thrust','Plant','Charge','Cast'];FLIPS={};CREATED=[]
def mark(asset):A.set_metadata_tag(asset,'PlayerPixelRevision',REV);save(asset);CREATED.append(asset.get_path_name())
def ours(path):
    if not A.does_asset_exist(path):return None
    asset=A.load_asset(path);need(A.get_metadata_tag(asset,'PlayerPixelRevision')==REV,'Do not overwrite unrelated asset '+path);return asset
def import_art():
    material=unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
    for clip in MAN['clips']:
        name=clip['id'];source=PACK/clip['atlas'];sha=hashlib.sha256(source.read_bytes()).hexdigest();texpath=ART+'/Textures/T_Player_'+name
        texture=ours(texpath)
        if not texture:
            task=unreal.AssetImportTask()
            for k,v in dict(filename=str(source),destination_path=ART+'/Textures',destination_name='T_Player_'+name,automated=True,replace_existing=False,save=False).items():task.set_editor_property(k,v)
            unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);texture=A.load_asset(texpath);need(texture,'Import '+name)
            for k,v in dict(filter=unreal.TextureFilter.TF_NEAREST,mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True,srgb=True).items():texture.set_editor_property(k,v)
            A.set_metadata_tag(texture,'SourceAtlasSHA256',sha);mark(texture)
        need(A.get_metadata_tag(texture,'SourceAtlasSHA256')==sha,'Source changed '+name)
        FLIPS[name]=[]
        for di,dr in enumerate(clip['directions']):
            keys=[];direction=dr['direction']
            for f in range(clip['framesPerDirection']):
                assetname=f'S_Player_{name}_{direction}_{f:03}';path=ART+'/Sprites/'+name+'/'+assetname;sprite=ours(path)
                if not sprite:
                    sprite=unreal.AssetToolsHelpers.get_asset_tools().create_asset(assetname,ART+'/Sprites/'+name,unreal.PaperSprite,unreal.PaperSpriteFactory());need(sprite,'Sprite '+assetname)
                    for k,v in dict(source_texture=texture,source_uv=unreal.Vector2D(f*32,di*32),source_dimension=unreal.Vector2D(32,32),pixels_per_unreal_unit=.32,sprite_collision_domain=unreal.SpriteCollisionMode.NONE,default_material=material,pivot_mode=unreal.SpritePivotMode.CENTER_CENTER).items():sprite.set_editor_property(k,v)
                    mark(sprite)
                key=unreal.PaperFlipbookKeyFrame();key.set_editor_property('sprite',sprite);key.set_editor_property('frame_run',1);keys.append(key)
            assetname='FB_Player_'+name+'_'+direction;path=ART+'/Flipbooks/'+name+'/'+assetname;flip=ours(path)
            if not flip:
                flip=unreal.AssetToolsHelpers.get_asset_tools().create_asset(assetname,ART+'/Flipbooks/'+name,unreal.PaperFlipbook,unreal.PaperFlipbookFactory());need(flip,'Flipbook '+assetname)
                flip.set_editor_property('key_frames',keys);flip.set_editor_property('frames_per_second',float(clip['fps']));mark(flip)
            FLIPS[name].append(flip)
        unreal.log('PLAYER_PIXEL_ART '+name)
def interface():
    inter=ours(BPI_PATH)
    if not inter:
        inter=unreal.AssetToolsHelpers.get_asset_tools().create_asset('BPI_PlayerBodyAnimation',ROOT+'/Animation',unreal.Blueprint,unreal.BlueprintInterfaceFactory());need(inter,'Create animation interface')
        for g in list(B.list_graphs(inter)):B.remove_graph(inter,g)
        declare(inter,'RequestBodyAnimation',{'Motion':'name','Direction':'vector','Duration':'real','ActionHandle':'ARActionHandle','Loop':'bool'},{'Accepted':'bool'})
        declare(inter,'StopBodyAnimation',{'ActionHandle':'ARActionHandle'},{'Stopped':'bool'})
        compile_bp(inter);mark(inter)
    return inter
def declare_player(inter):
    bp=ours(BP_PATH)
    if bp:
        # Authoring graphs may only be rebuilt for our unfinished prototype.
        need(A.get_metadata_tag(bp,'PlayerPixelAuthoringComplete')!='true','Player already created; use check/test rather than regenerate')
    else:
        bp=B.create_blueprint_asset_with_parent(BP_PATH,unreal.ARPlayerCharacter);need(bp,'New player BP');A.set_metadata_tag(bp,'PlayerPixelRevision',REV)
    need(unreal.ARPlayerPixelAuthoringLibrary.implement_body_animation_interface(bp,inter),'Implement presentation BPI')
    specs={
      'BodyDirectionIndex':({'Direction':'vector'},{'Index':'int'}),
      'FindBodyFlipbook':({'Motion':'name','DirectionIndex':'int'},{'Flipbook':'flipbook'}),
      'DrawBodyFrame':({'Motion':'name','DirectionIndex':'int','Frame':'int'},{}),
      'PresentBodyMotion':({'Motion':'name','DirectionIndex':'int','Elapsed':'real','Duration':'real','Loop':'bool'},{}),
      'UpdateBodyPresentation':({},{}),
      'UpdateMovementFacing':({},{}),
      'ResolveBodyPresentation':({},{}),
      'BodyRollFrame':({'Elapsed':'real','Duration':'real'},{'Frame':'int'})}
    for name,(inputs,outputs)in specs.items():
        if not B.find_graph(bp,name):declare(bp,name,inputs,outputs)
    compile_bp(bp)
    fields={'BodyDead':('bool','false'),'DeathStarted':('real','0'),'RollVisualActive':('bool','false'),'RollStarted':('real','0'),'RollVisualDuration':('real','.2'),'RollVisualDistance':('real','0'),'RollDirection':('vector','(X=0,Y=1,Z=0)'),'RollVisualHandle':('ARActionHandle',''),
      'RequestActive':('bool','false'),'RequestedMotion':('name','None'),'RequestDirection':('vector','(X=0,Y=1,Z=0)'),'RequestStarted':('real','0'),'RequestDuration':('real','1'),'RequestLoop':('bool','false'),'RequestHandle':('ARActionHandle',''),'RequestFinishAfterEnd':('bool','false'),
      'HitStarted':('real','-1000'),'StaggerStarted':('real','0'),'WasControlReaction':('bool','false'),'LocomotionStarted':('real','0'),'LocomotionMotion':('name','Idle'),
      'VisualMotion':('name','Idle'),'VisualDirection':('int','4'),'VisualFrame':('int','0'),'BodyMoveThreshold':('real','1'),'MovementFacing':('vector','(X=-1,Y=0,Z=0)')}
    for name,frames in FLIPS.items():fields['Frames_'+name]=('array:flipbook','')
    ev=G.get_graph_editor(B.find_event_graph(bp));node=ev.add_call_function_node(LIB+'ARActionComponent.GetActionTimeGroup');time_type=pin(node,'ReturnValue',True).get_pin_type();ev.remove_nodes([node]);fields['RequestTimeGroup']=(time_type,'Player')
    existing=B.list_member_variable_names(bp,False)
    for name,(typ,default)in fields.items():
        if name not in existing:variable(bp,name,typ,default)
    compile_bp(bp);return bp
def build_functions(bp):
    g=Graph(bp,'UpdateMovementFacing')
    # Read the consumed movement INPUT, not velocity (which can be skill recoil).
    direction=V(g.engine('Pawn.GetLastMovementInputVector'))
    other=g.branch(g.gt(g.math('VSizeXY',A=direction),.001));g.set('MovementFacing',g.math('Vector_Normal2D',A=direction));g.result();g.at(other);g.result()
    # Re-enter the nonzero branch to preserve actual world direction but project
    # it using the current camera basis. World +X is NOT hard-coded screen east.
    g=Graph(bp,'BodyDirectionIndex');nonzero=g.branch(g.gt(g.math('VSizeXY',A=g.input('Direction')),.00001));take=g.cursor;g.at(nonzero);g.result(Index=4);g.at(take)
    rot=V(g.engine('SceneComponent.K2_GetComponentRotation',self=g.camera()));right=g.math('GetRightVector',InRot=rot);up=g.math('GetUpVector',InRot=rot)
    sx=g.math('Dot_VectorVector',A=g.input('Direction'),B=right);sy=g.mul(g.math('Dot_VectorVector',A=g.input('Direction'),B=up),-1)
    sector=g.math('Round',A=g.div(g.add(g.math('DegAtan2',Y=sy,X=sx),90),45));idx=g.math('Percent_IntInt',A=g.math('Add_IntInt',A=sector,B=8),B=8);g.result(Index=idx)
    g=Graph(bp,'FindBodyFlipbook')
    for name in FLIPS:
        other=g.branch(g.nameeq(g.input('Motion'),name));index=0 if name=='Death'else g.math('Clamp',Value=g.input('DirectionIndex'),Min=0,Max=7);g.result(Flipbook=g.arrayget(g.get('Frames_'+name),index));g.at(other)
    g.result(Flipbook=g.arrayget(g.get('Frames_Idle'),4))
    g=Graph(bp,'DrawBodyFrame');flip=V(g.own('FindBodyFlipbook',Motion=g.input('Motion'),DirectionIndex=g.input('DirectionIndex')),'Flipbook');other=g.branch(g.valid(flip));take=g.cursor;g.at(other);g.result();g.at(take)
    g.engine('PaperFlipbookComponent.SetFlipbook',self=g.sprite(),NewFlipbook=flip);g.engine('PaperFlipbookComponent.Stop',self=g.sprite());g.engine('PaperFlipbookComponent.SetLooping',self=g.sprite(),bNewLooping=False)
    count=V(g.engine('PaperFlipbook.GetNumFrames',self=flip));frame=g.math('Clamp',Value=g.input('Frame'),Min=0,Max=g.math('Subtract_IntInt',A=count,B=1));g.engine('PaperFlipbookComponent.SetPlaybackPositionInFrames',self=g.sprite(),NewFramePosition=frame,bFireEvents=False)
    rotation=V(g.engine('SceneComponent.K2_GetComponentRotation',self=g.camera()));rotation=g.math('MakeRotFromXZ',X=g.math('GetRightVector',InRot=rotation),Z=g.math('GetUpVector',InRot=rotation));g.engine('SceneComponent.K2_SetWorldRotation',self=g.sprite(),NewRotation=rotation,bSweep=False,bTeleport=True)
    g.set('VisualMotion',g.input('Motion'));g.set('VisualDirection',g.input('DirectionIndex'));g.set('VisualFrame',frame);g.result()
    g=Graph(bp,'PresentBodyMotion');flip=V(g.own('FindBodyFlipbook',Motion=g.input('Motion'),DirectionIndex=g.input('DirectionIndex')),'Flipbook');count=V(g.engine('PaperFlipbook.GetNumFrames',self=flip));duration=g.math('FMax',A=g.input('Duration'),B=.0001);raw=g.math('FFloor',A=g.mul(g.div(g.math('FMax',A=g.input('Elapsed'),B=0),duration),count));other=g.branch(g.input('Loop'));g.draw(g.input('Motion'),g.input('DirectionIndex'),g.math('Percent_IntInt',A=raw,B=count));g.result();g.at(other);g.draw(g.input('Motion'),g.input('DirectionIndex'),raw);g.result()
    g=Graph(bp,'BodyRollFrame');elapsed=g.math('FClamp',Value=g.input('Elapsed'),Min=0,Max=g.input('Duration'));edge=g.math('FMin',A=.25,B=g.mul(g.input('Duration'),.25));other=g.branch(g.lt(elapsed,edge));g.result(Frame=g.math('Clamp',Value=g.math('FFloor',A=g.mul(g.div(elapsed,g.math('FMax',A=edge,B=.0001)),3)),Min=0,Max=2));g.at(other)
    other=g.branch(g.ge(elapsed,g.sub(g.input('Duration'),edge)));g.result(Frame=g.math('Clamp',Value=g.math('Add_IntInt',A=9,B=g.math('FFloor',A=g.mul(g.div(g.sub(elapsed,g.sub(g.input('Duration'),edge)),g.math('FMax',A=edge,B=.0001)),3))),Min=9,Max=11));g.at(other)
    middle_duration=g.math('FMax',A=g.sub(g.input('Duration'),g.mul(edge,2)),B=.0001)
    middle_rate=g.math('FMax',A=12,B=g.div(6,middle_duration))
    middle=g.math('FFloor',A=g.mul(g.sub(elapsed,edge),middle_rate));g.result(Frame=g.math('Add_IntInt',A=3,B=g.math('Percent_IntInt',A=middle,B=6)))
    g=Graph(bp,'RequestBodyAnimation');other=g.branch(g.yes(g.yes(g.no(g.get('BodyDead')),g.no(g.get('RollVisualActive'))),g.active(g.input('ActionHandle'))));take=g.cursor;g.at(other);g.result(Accepted=False);g.at(take)
    # Comparisons reject NaN/infinite duration as well as negative input.
    allowed=g.nameeq(g.input('Motion'),REQUESTS[0])
    for motion in REQUESTS[1:]:allowed=g.either(allowed,g.nameeq(g.input('Motion'),motion))
    finite=g.yes(g.ge(g.input('Duration'),0),g.lt(g.input('Duration'),3600));length=g.math('VSizeXY',A=g.input('Direction'));finite=g.yes(finite,g.yes(g.ge(length,0),g.lt(length,1.e12)))
    other=g.branch(g.yes(allowed,finite));take=g.cursor;g.at(other);g.result(Accepted=False);g.at(take)
    other=g.branch(g.gt(length,.00001));g.set('RequestDirection',g.math('Vector_Normal2D',A=g.input('Direction')));join=g.cursor;g.at(other);g.set('RequestDirection',g.aim());join2=g.cursor
    # Converge without duplicate state updates.
    setter=g.ed.add_set_member_variable_node('RequestActive');g.at(join);g.node(setter,RequestActive=True);put(setter,'RequestActive',True);need(join2.handle().try_create_connection(pin(setter,'execute')),'Request direction merge');g.cursor=V(setter,'then')
    g.set('RequestedMotion',g.input('Motion'));g.set('RequestHandle',g.input('ActionHandle'));g.set('RequestLoop',g.input('Loop'));group=V(g.api('ARActionComponent.GetActionTimeGroup',self=g.actions(),Handle=g.input('ActionHandle')));g.set('RequestTimeGroup',group);g.set('RequestStarted',g.now(g.get('RequestTimeGroup')))
    other=g.branch(g.gt(g.input('Duration'),0));g.set('RequestDuration',g.input('Duration'));a=g.cursor;g.at(other);flip=V(g.own('FindBodyFlipbook',Motion=g.input('Motion'),DirectionIndex=4),'Flipbook');g.set('RequestDuration',V(g.engine('PaperFlipbook.GetTotalDuration',self=flip)));b=g.cursor
    call=g.ed.add_call_function_node(B.generated_class(bp).get_path_name()+'.UpdateBodyPresentation');g.at(a);g.node(call);need(b.handle().try_create_connection(pin(call,'execute')),'Request duration merge');g.cursor=V(call,'then');g.result(Accepted=True)
    g=Graph(bp,'StopBodyAnimation');other=g.branch(g.yes(g.get('RequestActive'),g.samehandle(g.input('ActionHandle'),g.get('RequestHandle'))));g.set('RequestActive',False);g.own('UpdateBodyPresentation');g.result(Stopped=True);g.at(other);g.result(Stopped=False)
def build_state(bp):
    g=Graph(bp,'UpdateBodyPresentation');g.own('UpdateMovementFacing');g.own('ResolveBodyPresentation');g.result()
    g=Graph(bp,'ResolveBodyPresentation');health=V(g.api('ARBaseCharacter.GetHealthComponent'));dead=V(g.api('ARHealthComponent.IsDead',self=health));other=g.branch(g.yes(dead,g.no(g.get('BodyDead'))));g.set('BodyDead',True);g.set('DeathStarted',g.now());merge=g.cursor;g.at(other)
    node=g.ed.add_branch_node();g.node(node,Condition=g.get('BodyDead'));need(merge.handle().try_create_connection(pin(node,'execute')),'Death state merge');g.cursor=V(node,'then');g.present('Death',0,g.sub(g.now(),g.get('DeathStarted')),3);g.result();g.at(V(node,'else'))
    # Only clear the matching visual state. Never end/cancel gameplay actions.
    other=g.branch(g.yes(g.get('RequestActive'),g.yes(g.no(g.active(g.get('RequestHandle'))),g.no(g.get('RequestFinishAfterEnd')))));g.set('RequestActive',False);done=g.cursor;g.at(other);n=g.ed.add_branch_node();g.node(n,Condition=g.yes(g.get('RollVisualActive'),g.no(g.active(g.get('RollVisualHandle')))));need(done.handle().try_create_connection(pin(n,'execute')),'Action state merge');g.cursor=V(n,'then');g.set('RollVisualActive',False);done=g.cursor;g.at(V(n,'else'))
    stagger=V(g.api('ARBaseCharacter.GetStaggerComponent'));status=V(g.api('ARBaseCharacter.GetStatusEffectComponent'));controlled=g.either(V(g.api('ARStaggerComponent.IsStaggered',self=stagger)),V(g.api('ARStatusEffectComponent.BlocksAllMovement',self=status)))
    n=g.ed.add_branch_node();g.node(n,Condition=controlled);need(done.handle().try_create_connection(pin(n,'execute')),'Roll state merge');g.cursor=V(n,'then')
    other=g.branch(g.no(g.get('WasControlReaction')));g.set('StaggerStarted',g.now());done=g.cursor;g.at(other);setter=g.ed.add_set_member_variable_node('WasControlReaction');g.node(setter,WasControlReaction=True);need(done.handle().try_create_connection(pin(setter,'execute')),'Control state merge');g.cursor=V(setter,'then');g.present('Stagger',g.direction(g.get('MovementFacing')),g.sub(g.now(),g.get('StaggerStarted')),8/12);g.result();g.at(V(n,'else'));g.set('WasControlReaction',False)
    other=g.branch(g.get('RollVisualActive'));frame=V(g.own('BodyRollFrame',Elapsed=g.sub(g.now(),g.get('RollStarted')),Duration=g.get('RollVisualDuration')),'Frame');g.draw('Roll',g.direction(g.get('RollDirection')),frame);g.result();g.at(other)
    other=g.branch(g.get('RequestActive'));request_branch=g.cursor;elapsed=g.sub(g.now(g.get('RequestTimeGroup')),g.get('RequestStarted'));expired=g.yes(g.no(g.get('RequestLoop')),g.ge(elapsed,g.get('RequestDuration')));expired_else=g.branch(expired);g.set('RequestActive',False);expired_done=g.cursor;g.at(expired_else);g.present(g.get('RequestedMotion'),g.direction(g.get('RequestDirection')),elapsed,g.get('RequestDuration'),g.get('RequestLoop'));g.result();g.at(other)
    reaction_elapsed=g.sub(g.now(),g.get('HitStarted'));n=g.ed.add_branch_node();g.node(n,Condition=g.lt(reaction_elapsed,8/12));need(expired_done.handle().try_create_connection(pin(n,'execute')),'Expired request merge');g.cursor=V(n,'then');g.present('HitCape',g.direction(g.get('MovementFacing')),reaction_elapsed,8/12);g.result();g.at(V(n,'else'))
    speed=g.math('VSizeXY',A=V(g.engine('Actor.GetVelocity')));other=g.branch(g.gt(speed,g.get('BodyMoveThreshold')))
    for motion,duration,branchpath in [('Run',8/12,g.cursor),('Idle',3,other)]:
        g.at(branchpath);same=g.branch(g.nameeq(g.get('LocomotionMotion'),motion));yes=g.cursor;g.at(same);g.set('LocomotionMotion',motion);g.set('LocomotionStarted',g.now());no=g.cursor
        call=g.ed.add_call_function_node(B.generated_class(bp).get_path_name()+'.PresentBodyMotion');g.at(yes);g.node(call,Motion=motion,DirectionIndex=g.direction(g.get('MovementFacing')),Elapsed=g.sub(g.now(),g.get('LocomotionStarted')),Duration=duration,Loop=True);need(no.handle().try_create_connection(pin(call,'execute')),'Locomotion merge');g.cursor=V(call,'then');g.result()
def build_events(bp):
    for event in ['ReceiveBeginPlay','ReceiveTick']:
        g=Graph(bp,event,True);g.own('UpdateBodyPresentation')
    g=Graph(bp,'ReceiveRollStarted',True);other=g.branch(g.no(g.get('BodyDead')));g.set('RequestActive',False);g.set('RollVisualActive',True);g.set('RollVisualHandle',g.input('ActionHandle'));g.set('RollDirection',g.input('Direction'));g.set('RollVisualDuration',g.math('FMax',A=g.input('Duration'),B=.001));g.set('RollVisualDistance',g.input('Distance'));g.set('RollStarted',g.now());g.own('UpdateBodyPresentation')
    for event in ['ReceiveRollEnded','ReceiveRollCancelled']:
        g=Graph(bp,event,True);other=g.branch(g.samehandle(g.input('ActionHandle'),g.get('RollVisualHandle')));g.set('RollVisualActive',False);g.own('UpdateBodyPresentation')
    g=Graph(bp,'ReceiveCharacterDeath',True);other=g.branch(g.no(g.get('BodyDead')));g.set('BodyDead',True);g.set('DeathStarted',g.now());g.set('RequestActive',False);g.set('RollVisualActive',False);g.own('UpdateBodyPresentation')
    g=Graph(bp,'ReceiveDamageApplied',True);other=g.branch(g.no(g.get('BodyDead')));g.set('HitStarted',g.now());g.own('UpdateBodyPresentation')
    g=Graph(bp,'ReceiveActionCancelled',True);g.own('StopBodyAnimation',ActionHandle=g.input('ActionHandle'))
    g=Graph(bp,'ReceiveEndPlay',True);g.set('RequestActive',False);g.set('RollVisualActive',False)
def defaults(bp):
    old=unreal.get_default_object(B.generated_class(A.load_asset('/Game/Game/Tests/Player/BP_test_Player')));cdo=unreal.get_default_object(B.generated_class(bp))
    for name in ['move_action','roll_action','mouse_roll_action','interact_action','skill_input_bindings','consumable_slot_actions','active_relic_slot_input_bindings','inventory_action','ui_back_action']:cdo.set_editor_property(name,old.get_editor_property(name))
    for name,frames in FLIPS.items():cdo.set_editor_property('Frames_'+name,frames)
    cdo.set_editor_property('auto_possess_player',unreal.AutoReceiveInput.DISABLED)
    # Native defaults snap to Z=0; use the existing test world's movement plane.
    # A player at floor height zero otherwise starts embedded in its floor.
    cdo.get_component_by_class(unreal.CharacterMovementComponent).set_plane_constraint_origin(old.get_component_by_class(unreal.CharacterMovementComponent).get_editor_property('plane_constraint_origin'))
    camera=cdo.get_top_down_camera();oldcam=old.get_top_down_camera()
    for prop in ['relative_location','relative_rotation','ortho_width','projection_mode']:camera.set_editor_property(prop,oldcam.get_editor_property(prop))
    sprite=cdo.get_editor_property('sprite');sprite.set_editor_property('source_flipbook',FLIPS['Idle'][4]);sprite.set_editor_property('relative_rotation',unreal.MathLibrary.make_rot_from_xz(unreal.Vector(0,1,0),unreal.Vector(1,0,0)));sprite.set_editor_property('relative_scale3d',unreal.Vector(1,1,1));sprite.set_editor_property('translucency_sort_priority',0);sprite.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
def main():
    need(MAN['pixelRevision']==REV,'ArtSource must be latest v04')
    import_art();inter=interface();bp=declare_player(inter);build_functions(bp);build_state(bp);build_events(bp);tidy(bp);compile_bp(bp);defaults(bp);A.set_metadata_tag(bp,'PlayerPixelAuthoringComplete','true');mark(bp)
    report={'success':True,'player':BP_PATH,'interface':BPI_PATH,'art':ART,'revision':REV,'frames':MAN['frameCount'],'flipbooks':sum(map(len,FLIPS.values())),'atlasTextures':len(FLIPS),'existingTestPlayerModified':False,'mapsOrDefaultPawnChanged':False,'weaponCallersPatched':False,'gameplayRuntimeCodeChanged':False,'validation':'saved and compiled; runtime testing is separate'}
    (OUT/'build.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');unreal.log('PLAYER_PIXEL_BUILD_OK '+json.dumps(report))
if __name__=='__main__':
    try:main()
    except Exception:
        (OUT/'build_failed.json').write_text(traceback.format_exc(),encoding='utf-8');raise
