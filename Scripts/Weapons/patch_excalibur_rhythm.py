"""Latest bounded item-only rules. Apply after legacy Excalibur builders."""
import sys,json,shutil,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir());sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
from bp_authoring import *
dest=P/'Saved/ExcaliburRhythm_20261014';backup=dest/'Backup';backup.mkdir(parents=True,exist_ok=True)
rt=bp('Runtime');da=unreal.load_asset(ROOT+'/DA/DA_Excalibur')
for asset in [rt,da]:
 file=P/'Content'/Path(asset.get_path_name().split('.')[0].removeprefix('/Game/')).with_suffix('.uasset')
 copy=backup/file.relative_to(P/'Content');copy.parent.mkdir(parents=True,exist_ok=True)
 if not copy.exists():shutil.copy2(file,copy)
variable(rt,'AutoThrowDelay','real','7',category='Excalibur|MagicSword',editable=True)
if not any(gr.get_name()=='SetKnightActionCooldown' for gr in B.list_graphs(rt)):G.create_and_edit_function_graph(rt,'SetKnightActionCooldown')
compile_bp(rt)
g=Graph(rt,'UpdateAutoThrowPause');resume=g.branch(V(g.method('Runtime','ShouldPauseAutoThrow')))
g.branch(g.no(g.get('AutoThrowPaused')))
g.set('AutoThrowRemaining',g.get('AutoThrowDelay'));g.set('AutoThrowDeadline',g.add(g.now(),g.get('AutoThrowDelay')));g.set('AutoThrowPaused',True);g.result()
g.at(resume).branch(g.get('AutoThrowPaused'))
g.set('AutoThrowRemaining',g.get('AutoThrowDelay'));g.set('AutoThrowDeadline',g.add(g.now(),g.get('AutoThrowDelay')));g.set('AutoThrowPaused',False)
g=Graph(rt,'ResetAutoThrowTimer');g.method('Runtime','UpdateAutoThrowPause')
g.set('AutoThrowRemaining',g.get('AutoThrowDelay'));g.set('AutoThrowDeadline',g.add(g.now(),g.get('AutoThrowDelay')))
# Remove only the AAA rotation-start grant; preserve orbit refresh and all hits.
ed=G.get_graph_editor_by_name(rt,'BeginSwordOrbit');removed=0
for node in list(ed.list_all_nodes()):
 if str(node.get_node_title()).replace(' ','').lower()!='grantheldsword':continue
 incoming=list(node.find_input_pin('execute').list_connected_pins());outgoing=list(node.find_output_pin('then').list_connected_pins())
 for pin in incoming:
  pin.break_pin_links()
  for target in outgoing:need(pin.try_create_connection(target),'Orbit grant bypass')
 ed.remove_nodes([node]);removed+=1
need(removed<=1,'Unexpected orbit grant count')
# StartExecution already snapshots AS and initializes the selected form.
g=Graph(rt,'SetKnightActionCooldown');execution=g.get('Execution');g.branch(g.valid(execution))
duration=g.div(g.get('EndTime',execution,'Attack'),g.math('FMax',A=g.get('TimeScale',execution,'Attack'),B=.001))
g.api('ARLoadoutItemInstance.SetItemSkillCooldown',SkillId='KnightSwordsmanship',CooldownSeconds=g.math('FMax',A=duration,B=.001))
for name in ['StartSkill1_1S','StartSkill1_A1S','StartSkill1_AA1S','StartSkill1_AAA1S']:
 ed=G.get_graph_editor_by_name(rt,name)
 if any(str(n.get_node_title()).replace(' ','').lower()=='setknightactioncooldown' for n in ed.list_all_nodes()):continue
 node=next(n for n in ed.list_all_nodes() if str(n.get_node_title()).replace(' ','').lower()=='startexecution')
 pin=node.find_output_pin('then');old=list(pin.list_connected_pins());pin.break_pin_links()
 call=ed.add_call_function_node(function_path('Runtime','SetKnightActionCooldown'));need(pin.try_create_connection(call.find_input_pin('execute')),'Skill cooldown after initialization')
 for target in old:need(call.find_output_pin('then').try_create_connection(target),'Preserve execution continuation')
compile_bp(rt);cdo=unreal.get_default_object(cls('Runtime'));cdo.set_editor_property('AutoThrowDelay',7);cdo.set_editor_property('AutoThrowRemaining',7);save(rt)
skills=list(da.get_editor_property('skill_definitions'))
for skill in skills:
 if str(skill.get_editor_property('skill_id'))=='KnightSwordsmanship':
  skill.set_editor_property('base_cooldown',0);skill.set_editor_property('minimum_cooldown',.001)
  skill.set_editor_property('bScaleWithAttackSpeed',False);skill.set_editor_property('bApplyCooldownReduction',False)
da.set_editor_property('skill_definitions',skills)
old=str(da.get_editor_property('short_description'))
old=old.replace('호수가의 여인의 축복','호숫가의 여인의 축복').replace('호수의 여인의 축복','호숫가의 여인의 축복')
if '호숫가의 여인의 축복' not in old:old+='\n패시브: 호숫가의 여인의 축복 — 보유 마법검과 추가 적중 효과.'
da.set_editor_property('short_description',unreal.Text(old));save(da)
(dest/'patch.json').write_text(json.dumps({'success':True,'changed':[rt.get_path_name(),da.get_path_name()],'auto_delay':7,'resume':'fresh 7 Player seconds','aaa_grants_removed':removed,'cooldown':'Execution.EndTime / Execution.TimeScale','charge_recharge_unchanged':True,'common_cpp_unchanged':True},ensure_ascii=False,indent=2),encoding='utf-8')
unreal.log('EXCALIBUR_RHYTHM_PATCH_OK')
