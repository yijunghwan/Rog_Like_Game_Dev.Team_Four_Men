"""Existing UI-state mapping and full-2S rear extension. Run once outside PIE.

No player/common gameplay changes. Save existing Attack/Runtime BP and Excalibur DA.
"""
import unreal as u,sys,json,hashlib,traceback
from pathlib import Path
P=Path(u.Paths.project_dir()).resolve();O=P/'Saved/SkillReadyTorch_20261123'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=O

def ed(fn):return a.G.get_graph_editor_by_name(a.bp('Attack'),fn)
def node(fn,name):return next(n for n in ed(fn).list_all_nodes() if n.get_name()==name)
def raw(fn):
 g=object.__new__(a.Graph);g.asset=a.bp('Attack');g.name=fn;g.ed=ed(fn);g.cursor=None;g.used_result=False;return g
def wire(n,p,v):n.find_input_pin(p).break_pin_links();a.put(n,p,v)
def signature(bp):
 return {g.get_name():[(n.get_name(),str(n.get_node_title()),[(str(p.get_pin_name()),str(p.get_pin_value()),[(x.get_owning_node().get_name(),str(x.get_pin_name())) for x in p.list_connected_pins()])for p in n.list_all_pins()])for n in a.G.get_graph_editor(g).list_all_nodes()]for g in a.B.list_graphs(bp)}
def hide_gauge_during_inheritance():
 bp=a.bp('Runtime');before=signature(bp);name='계승자원표시';editor=a.G.get_graph_editor_by_name(bp,name)
 entry=next(n for n in editor.list_all_nodes()if n.get_class().get_name()=='K2Node_FunctionEntry');begin=entry.find_output_pin('then');old=list(begin.list_connected_pins());begin.break_pin_links()
 g=object.__new__(a.Graph);g.asset=bp;g.name=name;g.ed=editor;g.cursor=a.V(entry,'then');g.used_result=False
 invalid=g.branch(g.valid(g.get('Effects')));normal=g.branch(g.get('Inherited',g.get('Effects'),'OwnerEffects'))
 for tag in ['InheritanceGauge','InheritanceUse']:g.api('ARLoadoutItemInstance.RemoveItemUIState',StateId='(TagName="Item.State.Excalibur.'+tag+'")')
 g.result()
 for branch in [invalid,normal]:
  for p in old:a.need(branch.handle().try_create_connection(p),'Keep ordinary charge publishing')
 a.compile_bp(bp);after=signature(bp);assert all(after[n]==v for n,v in before.items()if n!=name)
 a.save(bp)
def run():
 assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(),'Stop PIE'
 assert not (O/'applied.json').exists(),'Already applied'
 bp=a.bp('Attack');before=signature(bp)
 vals=[]
 for start,end,speed in [(122,123,125),(134,135,137)]:
  v=lambda idx,p:float(str(node('InitializeExecution','K2Node_VariableSet_'+str(idx)).find_input_pin(p).get_pin_value()))
  vals.append((v(end,'MoveEnd')-v(start,'MoveStart'))*v(speed,'MoveSpeed'))
 assert abs(vals[0]-vals[1])<.001 and abs(vals[0]-25)<.001,vals
 rear=vals[0]*2
 a.variable(bp,'완충후방판정거리','real',str(rear),'무기|완충2스킬',True)
 a.variable(bp,'완충연출길이배율','real','1','무기|완충2스킬',False)
 a.compile_bp(bp)
 # Capture the longer attack once at commitment, before the independent hit.
 g=raw('CommitTorchFullAttack');origin=a.V(node(g.name,'K2Node_CallFunction_20'))
 offset=g.get('완충후방판정거리');aim=g.get('Aim')
 wire(node(g.name,'K2Node_CallFunction_31'),'Value',g.vsub(origin,g.vscale(aim,offset)))
 radius=a.V(node(g.name,'K2Node_PromotableOperator_1'))
 wire(node(g.name,'K2Node_CallFunction_35'),'Value',g.add(radius,offset))
 visual=node(g.name,'K2Node_CallFunction_45')
 visual_scale=g.div(g.add(radius,offset),g.math('FMax',A=radius,B=1))
 # Resolve the original range first, then emit the independent visual with the
 # same length multiplier. Reuse the existing call instead of adding a cast.
 incoming=list(visual.find_input_pin('execute').list_connected_pins());outgoing=list(visual.find_output_pin('then').list_connected_pins())
 visual.find_input_pin('execute').break_pin_links();visual.find_output_pin('then').break_pin_links()
 for i in incoming:
  for o in outgoing:a.need(i.try_create_connection(o),'Preserve commitment flow')
 after_radius=node(g.name,'K2Node_CallFunction_35').find_output_pin('then');following=list(after_radius.list_connected_pins());after_radius.break_pin_links()
 g.cursor=a.V(after_radius.get_owning_node(),str(after_radius.get_pin_name()))
 g.set('완충연출길이배율',visual_scale)
 a.need(g.cursor.handle().try_create_connection(visual.find_input_pin('execute')),'Visual after range snapshot')
 for p in following:a.need(visual.find_output_pin('then').try_create_connection(p),'Continue full attack')
 # Keep obstruction rays rooted at the original player-side cast point. A wall
 # behind the player must not invalidate a forward hit, and walls still block.
 g=raw('ResolveTargets');extended=g.vadd(g.get('Origin'),g.vscale(g.get('Aim'),g.get('완충후방판정거리')))
 start=g.math('SelectVector',A=extended,B=g.get('Origin'),bPickA=g.eq(g.get('Kind'),22))
 wire(node(g.name,'K2Node_CallFunction_44'),'Start',start)
 # The independent full-sword visual shares the rear-shifted start. Reuse its
 # existing effect, not a second VFX actor or a new animation asset.
 g=raw('RepairTorchVisualCommit')
 effect=next(n for n in ed(g.name).list_all_nodes() if str(n.get_node_title()).replace(' ','')=='EmitEffect')
 oldscale=effect.find_input_pin('Scale').list_connected_pins();assert len(oldscale)==1
 oldscale=a.V(oldscale[0].get_owning_node(),str(oldscale[0].get_pin_name()))
 origin=g.vsub(g.get('Origin'),g.vscale(g.get('Aim'),g.get('완충후방판정거리')))
 wire(effect,'Location',origin)
 wire(effect,'Scale',g.mul(oldscale,g.get('완충연출길이배율')))
 a.compile_bp(bp)
 after=signature(bp);allowed={'CommitTorchFullAttack','ResolveTargets','RepairTorchVisualCommit'}
 assert all(after[n]==v for n,v in before.items()if n not in allowed),'Unexpected graph edit'
 a.save(bp)
 da=u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur')
 rows=list(da.get_editor_property('UIStateDisplayDefinitions'));updated=[]
 for d in rows:
  tag=str(u.GameplayTagLibrary.get_tag_name(d.get_editor_property('StateId')))
  if tag.endswith('InheritanceGauge') or tag.endswith('InheritanceUse'):
   d.set_editor_property('HUDSkillId','Liberation');d.set_editor_property('bHUDHideWhenZero',False)
   if tag.endswith('InheritanceGauge'):d.set_editor_property('DisplayType',u.ARItemUIStateDisplayType.GAUGE)
   updated.append(tag)
 assert len(updated)==2,updated
 da.set_editor_property('UIStateDisplayDefinitions',rows);a.save(da)
 hide_gauge_during_inheritance()
 (O/'applied.json').write_text(json.dumps(dict(success=True,basic_step_cm=vals,full_rear_cm=rear,old_front_cm=400,new_radius_cm=400+rear,normal_graph_unchanged=after['FireTorchNormal']==before['FireTorchNormal'],changed_graphs=sorted(allowed),ui_states=updated,new_content_classes=0),ensure_ascii=False,indent=2),encoding='utf-8')
 u.log('SKILL_READY_TORCH_APPLIED')
if __name__=='__main__':
 try:run()
 except Exception:
  (O/'patch-error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
