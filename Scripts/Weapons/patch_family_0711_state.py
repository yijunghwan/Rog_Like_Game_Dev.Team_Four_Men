"""Existing weapon BPs: differential lightning, X resources, hidden run memory."""
import sys, json, traceback
from pathlib import Path
import unreal as u
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons'))
from patch_family_0711 import a, OUT, ROOT, ed, node, raw, cfg, prefix, splice, replace_input, wirecfg

def guard(g,c):g.branch(c)
def select(g,yes,no,condition):return a.V(g.engine('KismetMathLibrary.SelectFloat',A=yes,B=no,bPickA=condition))
def inherited(g):return g.get('Inherited',target=g.get('Effects'),owner='OwnerEffects')
def remove_source(g,source):return g.api('ARStatsBlueprintLibrary.RemoveStatModifiersBySource',Target=g.owner(),Category='Weapon',SourceId=source)
def query(g,source):return g.split('ARStatModifierQueryResult',a.V(g.api('ARStatsBlueprintLibrary.GetStatModifiersBySource',Target=g.owner(),Category='Weapon',SourceId=source)))('StackCount')
def modifier(g,source,value=0,stat='AttackPower',operation='Flat',hud='Hidden',name='',stack=False,icon=None):
 args=dict(StatType=stat,Operation=operation,Value=value,Duration=-1,Source=g.source(source),bStackOnly=stack,HUDDisplay=hud,HUDName=name)
 if icon:args['HUDIcon']=icon
 return g.make('ARStatModifierSpec',**args)
def count_add(g,source,count,hud='Hidden',label=''):
 guard(g,g.gt(count,0));i,done=g.count_loop(count)
 g.api('ARStatsBlueprintLibrary.ApplyStatModifier',Target=g.owner(),Spec=modifier(g,source,stack=True,hud=hud,name=label))
 g.at(done)
def ui(g,tag,value,maximum=0):g.api('ARLoadoutItemInstance.SetItemUIState',StateId='(TagName="Item.State.Excalibur.'+tag+'")',CurrentValue=value,MaximumValue=maximum)
def remove_ui(g,tag):g.api('ARLoadoutItemInstance.RemoveItemUIState',StateId='(TagName="Item.State.Excalibur.'+tag+'")')
MEM=['Excalibur.Memory.Stored','Excalibur.Memory.Gauge','Excalibur.Memory.Use']

def patch():
 rt=a.bp('Runtime');fx=a.bp('OwnerEffects')
 for name,kind,default in [
 ('벼락이전중첩','int','0'),('벼락새중첩','int','0'),('벼락적용보너스','real','-1'),('벼락적용방관','real','-1'),('벼락표시단계','int','-1'),
 ('벼락공속핸들','ARStatModifierHandle',''),('벼락이속핸들','ARStatModifierHandle',''),('벼락피해핸들','ARStatModifierHandle',''),('벼락방관핸들','ARStatModifierHandle',''),
 ('계승게이지','int','0'),('계승피해잔여비율','real','0'),('계승임시적립','int','0'),('계승임시피해비율','real','0')]:a.variable(rt,name,kind,default,'무기|현재상태')
 declarations={'벼락시간감소':{},'벼락단계표시':{},'계승게이지적립':{'수량':'int'},'계승피해적립':{'피해':'real'},'계승기억저장':{},'계승기억복원':{},'계승기억삭제':{},'계승자원표시':{},'계승소비완료':{}}
 for fn,inputs in declarations.items():a.declare(rt,fn,inputs)
 a.declare(fx,'계승보호막부여');a.declare(fx,'계승기억정리')
 a.compile_bp(rt);a.compile_bp(fx)
 # Count stacks change only by the difference. No full removal/reapplication.
 g=a.Graph(rt,'SetLightningStacks');g.set('벼락이전중첩',g.get('Lightning'))
 g.set('벼락새중첩',g.math('Clamp',Value=g.input('Count'),Min=0,Max=cfg(g,'벼락최대중첩')))
 g.set('Lightning',g.get('벼락새중첩'));paths=g.sequence(2)
 false=g.branch(g.gt(g.get('벼락새중첩'),g.get('벼락이전중첩')))
 delta=g.math('Subtract_IntInt',A=g.get('벼락새중첩'),B=g.get('벼락이전중첩'))
 idx,done=g.count_loop(delta)
 g.api('ARLoadoutItemInstance.ApplyItemStatModifier',Spec=modifier(g,'Excalibur.Lightning.Count',stack=True,hud='Buff',name='격렬한 벼락'))
 g.at(false);guard(g,g.lt(g.get('벼락새중첩'),g.get('벼락이전중첩')))
 g.api('ARStatsBlueprintLibrary.RemoveStatModifierStacks',Target=g.owner(),Category='Weapon',SourceId='Excalibur.Lightning.Count',Count=g.math('Subtract_IntInt',A=g.get('벼락이전중첩'),B=g.get('벼락새중첩')),bRequireFullCount=False)
 g.at(paths[1]);g.method('Runtime','RefreshLightning')
 # Three stat handles update only when their shared bonus changes; penetration separately.
 g=a.Graph(rt,'RefreshLightning');paths=g.sequence(3)
 tier=g.math('Divide_IntInt',A=g.get('Lightning'),B=cfg(g,'벼락단계간격'))
 bonus=g.add(g.add(g.get('Lightning'),g.mul(tier,cfg(g,'벼락단계추가보너스'))),select(g,cfg(g,'벼락계승추가보너스'),0,inherited(g)))
 guard(g,g.math('NotEqual_DoubleDouble',A=bonus,B=g.get('벼락적용보너스')))
 g.set('벼락적용보너스',bonus)
 for stat,handle,op,value in [('AttackSpeed','벼락공속핸들','Multiplicative',g.add(1,g.div(g.get('벼락적용보너스'),100))),('MoveSpeed','벼락이속핸들','Multiplicative',g.add(1,g.div(g.get('벼락적용보너스'),100))),('OverallDamageAmplification','벼락피해핸들','Flat',g.get('벼락적용보너스'))]:
  g.api('ARLoadoutItemInstance.RemoveOwnItemModifier',Handle=g.get(handle))
  g.set(handle,a.V(g.api('ARLoadoutItemInstance.ApplyItemStatModifier',Spec=modifier(g,'Excalibur.Lightning.Bonus',value,stat,op))))
 g.at(paths[1]);pen=select(g,cfg(g,'벼락1단계방관'),0,g.ge(g.get('Lightning'),10))
 pen=select(g,cfg(g,'벼락2단계방관'),pen,g.ge(g.get('Lightning'),20));pen=select(g,cfg(g,'벼락3단계방관'),pen,g.ge(g.get('Lightning'),30));pen=select(g,cfg(g,'벼락계승방관'),pen,inherited(g))
 guard(g,g.math('NotEqual_DoubleDouble',A=pen,B=g.get('벼락적용방관')));g.set('벼락적용방관',pen)
 g.api('ARLoadoutItemInstance.RemoveOwnItemModifier',Handle=g.get('벼락방관핸들'))
 g.set('벼락방관핸들',a.V(g.api('ARLoadoutItemInstance.ApplyItemStatModifier',Spec=modifier(g,'Excalibur.Lightning.Penetration',g.get('벼락적용방관'),'DefensePenetration'))))
 g.at(paths[2]);g.method('Runtime','벼락단계표시')
 g=a.Graph(rt,'벼락단계표시');stage=a.V(g.engine('KismetMathLibrary.SelectInt',A=4,B=g.math('Divide_IntInt',A=g.get('Lightning'),B=10),bPickA=inherited(g)))
 guard(g,g.math('NotEqual_IntInt',A=stage,B=g.get('벼락표시단계')));g.set('벼락표시단계',stage)
 for tag in ['LightningTier1','LightningTier2','LightningTier3','LightningInherited']:remove_ui(g,tag)
 paths=g.sequence(4)
 for i,tag in enumerate(['LightningTier1','LightningTier2','LightningTier3','LightningInherited']):
  g.at(paths[i]);guard(g,g.eq(g.get('벼락표시단계'),i+1));ui(g,tag,g.get('벼락적용방관'),100)
 # New time-decay helper preserves existing tick cadence, input, timers and other paths.
 g=a.Graph(rt,'벼락시간감소');guard(g,g.no(inherited(g)));guard(g,g.gt(g.get('Lightning'),0));guard(g,g.ge(g.now(),g.get('LightningDeadline')))
 g.method('Runtime','SetLightningStacks',Count=g.math('Subtract_IntInt',A=g.get('Lightning'),B=cfg(g,'벼락시간감소량')));g.set('LightningDeadline',g.add(g.now(),cfg(g,'벼락감소대기시간')))
 seq=node('Runtime','TickWeapon','K2Node_ExecutionSequence_0');seq.find_output_pin('then_1').break_pin_links();g=raw('Runtime','TickWeapon');g.cursor=a.V(seq,'then_1');g.method('Runtime','벼락시간감소')
 wirecfg('Runtime','GainLightningFromWeaponHit','K2Node_CallFunction_14','A','벼락검술적립량')
 # Existing qualifying hit filter is retained; only fixed literals are changed.
 for n in ed('Runtime','GainLightningFromWeaponHit').list_all_nodes():
  p=n.find_input_pin('Value')
  if p.is_valid() and not p.list_connected_pins():
   v=str(p.get_pin_value())
   if v=='10':replace_input(n,'Value',cfg(raw('Runtime','GainLightningFromWeaponHit'),'벼락감소대기시간'))
   elif v=='3':replace_input(n,'Value',cfg(raw('Runtime','GainLightningFromWeaponHit'),'벼락검술적립량'))
  # The old literal cap 45 is replaced by the configured family cap.
  p=n.find_input_pin('B')
  if p.is_valid() and not p.list_connected_pins() and str(p.get_pin_value())=='45':replace_input(n,'B',cfg(raw('Runtime','GainLightningFromWeaponHit'),'벼락최대중첩'))
 wirecfg('Runtime','HandleCombatReceived','K2Node_CallFunction_9','Value','벼락피격감소량')
 # One charge maximum. A ready charge suppresses all gauge and damage carry.
 g=a.Graph(rt,'GrantInheritanceUses');guard(g,g.get('HasInheritance'));g.set('InheritanceUses',g.math('Clamp',Value=g.math('Add_IntInt',A=g.get('InheritanceUses'),B=g.input('Amount')),Min=0,Max=1));g.set('계승게이지',0);g.set('계승피해잔여비율',0)
 g=a.Graph(rt,'계승게이지적립');guard(g,g.get('HasInheritance'));guard(g,g.lt(g.get('InheritanceUses'),1));guard(g,g.gt(g.input('수량'),0))
 g.set('계승임시적립',g.math('Add_IntInt',A=g.get('계승게이지'),B=g.input('수량')));no=g.branch(g.ge(g.get('계승임시적립'),cfg(g,'계승게이지상한')))
 g.method('Runtime','GrantInheritanceUses',Amount=1);g.at(no);g.set('계승게이지',g.get('계승임시적립'))
 g=a.Graph(rt,'계승피해적립');guard(g,g.get('HasInheritance'));guard(g,g.lt(g.get('InheritanceUses'),1));guard(g,g.gt(g.input('피해'),0))
 h=g.math('FMax',A=1,B=g.stat(g.owner(),'MaxHealth'))
 g.set('계승임시피해비율',g.add(g.get('계승피해잔여비율'),g.div(g.input('피해'),h)))
 # Small epsilon protects exact 2% boundaries; incomplete carry is equipment-local.
 step=g.math('FMax',A=.000001,B=cfg(g,'계승피해적립체력비율'))
 g.set('계승임시적립',g.math('FFloor',A=g.add(g.div(g.get('계승임시피해비율'),step),.000001)))
 g.set('계승피해잔여비율',g.math('FMax',A=0,B=g.sub(g.get('계승임시피해비율'),g.mul(g.get('계승임시적립'),step))))
 g.method('Runtime','계승게이지적립',수량=g.get('계승임시적립'))
 splice('Runtime','HandleCombatReceived','K2Node_IfThenElse_8','then',lambda g:g.method('Runtime','계승피해적립',피해=a.V(node('Runtime','HandleCombatReceived','K2Node_BreakStruct_3'),'HealthDamageSnapshot')))
 prefix('Runtime','RecordAvalonKill',lambda g:g.method('Runtime','계승게이지적립',수량=cfg(g,'계승처치적립량')))
 g=a.Graph(rt,'계승소비완료');g.set('계승게이지',0);g.set('계승피해잔여비율',0)
 prefix('Runtime','StartInheritance',lambda g:g.method('Runtime','계승소비완료'))
 # Generic, hidden StackOnly memory survives item unregistration; no stat base changes.
 g=a.Graph(rt,'계승기억삭제')
 for source in MEM:remove_source(g,source)
 g=a.Graph(rt,'계승기억저장');guard(g,g.get('HasInheritance'));guard(g,g.valid(g.owner()));g.method('Runtime','계승기억삭제');g.set('계승피해잔여비율',0)
 paths=g.sequence(3)
 for cursor,source,count in zip(paths,MEM,[1,g.get('계승게이지'),g.get('InheritanceUses')]):g.at(cursor);count_add(g,source,count)
 g=a.Graph(rt,'계승기억복원');guard(g,g.get('HasInheritance'));guard(g,g.gt(query(g,MEM[0]),0))
 g.set('계승게이지',g.math('Clamp',Value=query(g,MEM[1]),Min=0,Max=99));g.set('InheritanceUses',g.math('Clamp',Value=query(g,MEM[2]),Min=0,Max=1));g.set('계승피해잔여비율',0);g.method('Runtime','계승기억삭제')
 # Restore after owner assignment, save before runtime detachment/cleanup.
 splice('Runtime','RegisterWeapon','K2Node_VariableSet_0','then',lambda g:g.method('Runtime','계승기억복원'))
 prefix('Runtime','UnregisterWeapon',lambda g:g.method('Runtime','계승기억저장'))
 g=a.Graph(fx,'계승기억정리')
 for source in MEM:remove_source(g,source)
 prefix('OwnerEffects','HandleOwnerDeath',lambda g:g.method('OwnerEffects','계승기억정리'))
 # Old effects actor remains on the player after unequip, already listening for death.
 # A real owner death also clears a currently equipped gauge/use.
 def death(g):
  paths=g.sequence(2);g.branch(g.valid(g.get('Runtime')));rtref=g.cast(g.get('Runtime'),'Runtime')
  g.set('InheritanceUses',0,rtref,'Runtime');g.set('계승게이지',0,rtref,'Runtime');g.set('계승피해잔여비율',0,rtref,'Runtime')
  g.at(paths[1])
 splice('OwnerEffects','HandleOwnerDeath','K2Node_VariableSet_0','then',death)
 # Shield preserves other sources and survives unequip/end for its normal duration.
 g=a.Graph(fx,'계승보호막부여');h=g.stat(g.owner(),'MaxHealth');health=g.component(g.owner(),'ARHealthComponent')
 missing=g.math('FMax',A=0,B=g.sub(h,a.V(g.api('ARHealthComponent.GetCurrentHealth',self=health))))
 amount=g.mul(missing,cfg(g,'계승보호막잃은체력비율'));guard(g,g.gt(amount,0))
 g.api('ARResourceBlueprintLibrary.RemoveShieldsBySource',Target=g.owner(),Category='Weapon',SourceId='Excalibur.Inheritance.Shield',LifetimeFilter='All')
 g.api('ARResourceBlueprintLibrary.ApplyShield',Target=g.owner(),Spec=g.make('ARShieldSpec',Amount=amount,Duration=cfg(g,'계승보호막지속시간'),Source=g.source('Excalibur.Inheritance.Shield','계승 보호막')))
 # Replace only the full-heal node in the old committed activation flow.
 n=node('OwnerEffects','ActivateInheritance','K2Node_CallFunction_7');ins=list(n.find_input_pin('execute').list_connected_pins());outs=list(n.find_output_pin('then').list_connected_pins());n.find_input_pin('execute').break_pin_links();n.find_output_pin('then').break_pin_links()
 g=raw('OwnerEffects','ActivateInheritance');g.cursor=None;call=g.method('OwnerEffects','계승보호막부여')
 for p in ins:a.need(p.try_create_connection(call.find_input_pin('execute')),'Shield commit input')
 for p in outs:a.need(call.find_output_pin('then').try_create_connection(p),'Shield commit output')
 # UI resources use existing customizable item-state display definitions.
 g=a.Graph(rt,'계승자원표시');guard(g,g.get('HasInheritance'));no=g.branch(g.gt(g.get('InheritanceUses'),0))
 remove_ui(g,'InheritanceGauge');ui(g,'InheritanceUse',g.get('InheritanceUses'),1)
 g.at(no);remove_ui(g,'InheritanceUse');ui(g,'InheritanceGauge',g.get('계승게이지'),100)
 prefix('Runtime','PublishRunHUDState',lambda g:g.method('Runtime','계승자원표시'))
 for role in ['Runtime','OwnerEffects']:
  a.compile_bp(a.bp(role));a.save(a.bp(role))
 for w in ['Caliburn','SealedCaliburn']:
  bp=u.load_asset(ROOT+'/'+w+'/RunTime/BP_'+w+'_W');a.compile_bp(bp);a.save(bp)
 (OUT/'state-patch.json').write_text(json.dumps(dict(success=True,implementation='Existing BP/public nodes; no C++'),ensure_ascii=False,indent=2),encoding='utf-8')

try:
 a.need(not (OUT/'state-patch.json').exists(),'Already applied');patch();u.log('PATCH0711_STATE_OK')
except Exception:
 (OUT/'state-error.txt').write_text(traceback.format_exc(),encoding='utf-8');u.log_error(traceback.format_exc())
finally:u.SystemLibrary.quit_editor()
