"""Half-radius physical plant; full-radius burst; field applies refresh-only burn."""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SEarthRework_20261021';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def signature(gr):
 return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()))for p in n.list_all_pins())),sort_keys=True)for n in a.G.get_graph_editor(gr).list_all_nodes())
def extend(bp,name,tail):
 ed=a.G.get_graph_editor_by_name(bp,name);old=list(tail.list_connected_pins());tail.break_pin_links()
 g=object.__new__(a.Graph);g.asset=bp;g.name=name;g.ed=ed;g.cursor=a.V(tail.get_owning_node(),str(tail.get_pin_name()));g.used_result=False
 return g,old
def resume(g,old):
 for p in old:a.need(g.cursor.handle().try_create_connection(p),'Original execution '+g.name)
try:
 a.need(not(OUT/'gameplay.json').exists(),'Gameplay receipt already exists')
 assets={r:a.bp(r)for r in ['Attack','GroundField']}
 files={r:P/'Content'/Path(bp.get_path_name().split('.')[0].removeprefix('/Game/')).with_suffix('.uasset')for r,bp in assets.items()}
 before={r:{gr.get_name():signature(gr)for gr in a.B.list_graphs(bp)}for r,bp in assets.items()}
 protected={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()and f not in files.values()}
 for f in[P/'VERSION',P/'유물_작업검증.md']:protected[str(f.relative_to(P))]=sha(f)
 for f in files.values():
  dest=OUT/'Before'/f.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists():a.need(sha(dest)==sha(f),'Original backup mismatch')
  else:shutil.copy2(f,dest)
 attack=assets['Attack'];a.declare(attack,'ApplyAAAGroundBurn',{'Target':'Actor'});a.compile_bp(attack)
 g=a.Graph(attack,'ApplyAAAGroundBurn')
 burn=g.make('ARCombatDamageRequest',Attacker=g.owner(),Target=g.input('Target'),Delivery='DamageOverTime',Attribute='Fire',SpellPowerCoefficient=.25,bApplyEvasion=False,bCanCrit=False,bApplyOnHitEffects=False,bIgnoreDamageNameInterval=True,Source=g.source('Excalibur.Burn','화상'),DamageName='Excalibur.Burn')
 dot=g.make('ARDamageOverTimeSpec',DamageRequest=burn,Duration=2,TickInterval=.25,DotName='Excalibur.Burn',StackPolicy='RefreshSameName',bApplyStaggerAndGroggyEachTick=False)
 g.api('ARCombatBlueprintLibrary.ApplyDamageOverTime',Spec=dot)
 # Only the AAA initialization constant. Radius becomes full again immediately
 # before its existing detonation VFX/damage/field chain, not during plant.
 ed=a.G.get_graph_editor_by_name(attack,'InitializeExecution');n=next(n for n in ed.list_all_nodes()if n.get_name()=='K2Node_CallFunction_39')
 a.need(str(n.find_input_pin('Value').get_pin_value())=='250','AAA old radius');a.need(n.find_input_pin('Value').set_pin_value('125'),'Half plant radius')
 ed=a.G.get_graph_editor_by_name(attack,'StartSecondHit');branch=next(n for n in ed.list_all_nodes()if n.get_name()=='K2Node_IfThenElse_3')
 g,old=extend(attack,'StartSecondHit',branch.find_output_pin('then'));g.set('Radius',g.mul(g.get('Radius'),2));resume(g,old)
 # Ground Kind42 selects DOT-only before the old direct-damage body. No zero
 # ApplyCombatDamage request is sent, so no extra hit/on-hit/stagger is emitted.
 ed=a.G.get_graph_editor_by_name(attack,'PerformHit');g,old=extend(attack,'PerformHit',ed.find_graph_entry_pin());entry=next(n for n in ed.list_all_nodes()if n.get_class().get_name()=='K2Node_FunctionEntry');g.entry=entry
 normal=g.branch(g.eq(g.get('Kind'),42));g.method('Attack','ApplyAAAGroundBurn',Target=g.input('Target'));g.at(normal);resume(g,old)
 # Make the now-unused legacy field request explicitly non-damaging too.
 field=assets['GroundField'];ed=a.G.get_graph_editor_by_name(field,'PulseDamage');proto=next(n for n in ed.list_all_nodes()if n.get_name()=='K2Node_MakeStruct_3')
 a.need(proto.find_input_pin('SpellPowerCoefficient').set_pin_value('0'),'Remove field damage coefficient');a.need(proto.find_input_pin('bApplyOnHitEffects').set_pin_value('false'),'No field direct on-hit')
 allowed={'Attack':['InitializeExecution','StartSecondHit','PerformHit','ApplyAAAGroundBurn'],'GroundField':['PulseDamage']}
 for role in assets:
  bp=a.bp(role);a.compile_bp(bp)
  for gr in a.B.list_graphs(bp):
   if gr.get_name()in before[role]and gr.get_name()not in allowed[role]:a.need(signature(gr)==before[role][gr.get_name()],'Unrelated graph '+role+'.'+gr.get_name())
 for role in assets:a.save(a.bp(role))
 a.need(all(sha(P/k)==v for k,v in protected.items()),'Protected files changed')
 result=dict(success=True,allowedGraphs=allowed,hashes={str(f.relative_to(P)):sha(f)for f in files.values()},protectedFiles=len(protected),unchangedGraphs={r:sum(n not in allowed[r]for n in before[r])for r in assets},plantRadius=125,burstFieldRadius=250,fieldDirectDamage=False,fieldBurn='Same Excalibur.Burn, 2 seconds refresh/no stack, next tick in .25 seconds',protected=protected)
 (OUT/'gameplay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'gameplay_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
