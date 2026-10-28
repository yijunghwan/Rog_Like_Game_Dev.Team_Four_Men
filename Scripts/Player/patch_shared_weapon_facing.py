"""Unify pixel-player and Excalibur presentation direction without changing gameplay."""
import json,sys,traceback,hashlib
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import B,G,A,Graph,V,pin,need,compile_bp,save
OUT=P/'Saved/PlayerWeaponFacing_20261028';OUT.mkdir(parents=True,exist_ok=True)
paths={'Player':'/Game/Game/Objects/Characters/Player/BP_Player_Pixel','Visual':'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual'}
def signature(graph):
 return sorted(json.dumps({'name':n.get_name(),'type':n.get_class().get_name(),'pins':sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())) for p in n.list_all_pins())},sort_keys=True) for n in G.get_graph_editor(graph).list_all_nodes())
def insert_before(ed,original,inserted):
 dest=pin(original,'execute');old=list(dest.list_connected_pins());need(len(old)>=1,'Existing execution path');dest.break_pin_links()
 for link in old:need(link.try_create_connection(pin(inserted,'execute')),'Enter shared-facing node')
 need(pin(inserted,'then',True).try_create_connection(dest),'Continue original node')
def prefix(ed,inserted):
 entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry');tail=pin(entry,'then',True);old=list(tail.list_connected_pins());need(len(old)==1,'Single entry continuation');tail.break_pin_links();need(tail.try_create_connection(pin(inserted,'execute')),'Prefix direction refresh');need(pin(inserted,'then',True).try_create_connection(old[0]),'Restore entry path')
result={'success':False}
try:
 player=A.load_asset(paths['Player']);visual=A.load_asset(paths['Visual']);inter=A.load_asset('/Game/Game/Objects/Characters/Player/Animation/BPI_PlayerBodyAnimation');need(player and visual and inter,'Saved BP assets')
 before={role:{g.get_name():signature(g) for g in B.list_graphs(bp)} for role,bp in [('Player',player),('Visual',visual)]}
 # Match the body state machine: death/control, roll, accepted weapon action,
 # brief hit reaction, real movement input while moving, then live mouse aim.
 g=Graph(player,'GetBodyFacingDirection')
 other=g.branch(g.get('BodyDead'));g.result(Direction=g.get('MovementFacing'));g.at(other)
 stagger=V(g.api('ARBaseCharacter.GetStaggerComponent'));status=V(g.api('ARBaseCharacter.GetStatusEffectComponent'))
 controlled=g.either(V(g.api('ARStaggerComponent.IsStaggered',self=stagger)),V(g.api('ARStatusEffectComponent.BlocksAllMovement',self=status)))
 other=g.branch(controlled);g.result(Direction=g.get('MovementFacing'));g.at(other)
 other=g.branch(g.get('RollVisualActive'));g.result(Direction=g.get('RollDirection'));g.at(other)
 other=g.branch(g.get('RequestActive'));g.result(Direction=g.get('RequestDirection'));g.at(other)
 other=g.branch(g.nameeq(g.get('VisualMotion'),'HitCape'));g.result(Direction=g.get('MovementFacing'));g.at(other)
 last=V(g.engine('Pawn.GetLastMovementInputVector'));velocity=V(g.engine('Actor.GetVelocity'))
 moving=g.yes(g.gt(g.math('VSizeXY',A=last),.001),g.gt(g.math('VSizeXY',A=velocity),g.get('BodyMoveThreshold')))
 other=g.branch(moving);g.result(Direction=g.math('Vector_Normal2D',A=last));g.at(other);g.result(Direction=g.aim())
 compile_bp(player)
 # Run and idle both use the same resolved direction, without changing which
 # animation plays or how its speed, frame and other state priorities work.
 ed=G.get_graph_editor_by_name(player,'ResolveBodyPresentation')
 for motion in ['Run','Idle']:
  presentation=next(n for n in ed.list_all_nodes() if 'PresentBodyMotion' in str(n.get_node_title()).replace(' ','') and pin(n,'Motion').get_pin_value()==motion)
  indexpin=pin(presentation,'DirectionIndex');links=list(indexpin.list_connected_pins());need(len(links)==1,'Direction index for '+motion);index=links[0].get_owning_node()
  need('BodyDirectionIndex' in str(index.get_node_title()).replace(' ',''),'Expected direction conversion '+motion)
  call=ed.add_call_function_node(B.generated_class(player).get_path_name()+'.GetBodyFacingDirection');need(call,'Shared facing '+motion)
  insert_before(ed,index,call);dest=pin(index,'Direction');dest.break_pin_links();need(pin(call,'Direction',True).try_create_connection(dest),'Direction value '+motion)
 compile_bp(player)
 # The weapon asks the owner's body interface; old test pawns keep mouse aim.
 g=Graph(visual,'RefreshBodyIdleFacing');missing=g.branch(g.valid(g.get('Player')));g.set('BodyIdleFacing',V(g.api('ARBaseCharacter.GetAimDirection',self=g.get('Player'))))
 supports=g.branch(V(g.engine('KismetSystemLibrary.DoesImplementInterface',TestObject=g.get('Player'),Interface=B.generated_class(inter))))
 msg=unreal.ARPlayerPixelAuthoringLibrary.add_body_animation_message(visual,'RefreshBodyIdleFacing',inter,'GetBodyFacingDirection');need(msg,'Body interface message');g.node(msg,self=g.get('Player'));g.set('BodyIdleFacing',V(msg,'Direction'));g.result();g.at(supports);g.result();g.at(missing);g.result()
 compile_bp(visual)
 # ResetIdle was independently reading the cursor location, bypassing the
 # direction cache. Refresh before use and feed its existing projection math.
 ed=G.get_graph_editor_by_name(visual,'ResetIdle');refresh=ed.add_call_function_node(B.generated_class(visual).get_path_name()+'.RefreshBodyIdleFacing');need(refresh,'Idle refresh');prefix(ed,refresh)
 aim=next(n for n in ed.list_all_nodes() if str(n.get_node_title()).replace(' ','')=='GetAimWorldLocation');links=list(pin(aim,'ReturnValue',True).list_connected_pins());need(len(links)==1,'Expected mouse projection input')
 subtract=links[0].get_owning_node();outputs=list(pin(subtract,'ReturnValue',True).list_connected_pins());need(len(outputs)==2,'Expected two projection dot products')
 getter=ed.add_get_member_variable_node('BodyIdleFacing');need(getter,'Shared direction variable')
 for dest in outputs:
  need('Dot' in str(dest.get_owning_node().get_node_title()),'Only direction dot products');dest.break_pin_links();need(pin(getter,'BodyIdleFacing',True).try_create_connection(dest),'Shared sword direction')
 compile_bp(visual)
 allowed={'Player':{'GetBodyFacingDirection','ResolveBodyPresentation'},'Visual':{'RefreshBodyIdleFacing','ResetIdle'}}
 for role,bp in [('Player',player),('Visual',visual)]:
  unexpected=[gr.get_name() for gr in B.list_graphs(bp) if gr.get_name() in before[role] and gr.get_name() not in allowed[role] and signature(gr)!=before[role][gr.get_name()]]
  need(not unexpected,'Unexpected graph changes in '+role+': '+str(unexpected))
 for bp in [player,visual]:save(bp)
 result.update(success=True,changed=allowed and {k:sorted(v)for k,v in allowed.items()},unchanged_graphs={r:len(before[r])-len(allowed[r]) for r in allowed},gameplay_changed=False)
except Exception:result['error']=traceback.format_exc()
(OUT/'patch.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
