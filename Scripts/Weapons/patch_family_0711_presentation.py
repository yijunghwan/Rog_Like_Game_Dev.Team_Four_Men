"""Finish data-driven gameplay and presentation using existing assets/functions."""
import sys,json,traceback,shutil
from pathlib import Path
import unreal as u
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons'))
from patch_family_0711 import a,OUT,ROOT,ed,node,raw,cfg,prefix,splice,replace_input,wirecfg

def text(s):return u.Text(s)
def patch():
 # Fix only the skill gain literal; the old basic-kind upper bound must remain 3.
 replace_input(node('Runtime','GainLightningFromWeaponHit','K2Node_CallFunction_5'),'Value',3) if False else None
 for n in ed('Runtime','GainLightningFromWeaponHit').list_all_nodes():
  p=n.find_input_pin('Value')
  if p.is_valid() and 'Literal' in n.get_node_title():
   for linked in n.find_output_pin('ReturnValue').list_connected_pins():
    owner=linked.get_owning_node()
    # The upper bound of the basic range is identified from the baseline graph.
    if owner.get_name()=='K2Node_PromotableOperator_5':replace_input(n,'Value',3)
 wirecfg('Runtime','GainLightningFromWeaponHit','K2Node_CallFunction_14','A','벼락검술적립량')
 wirecfg('Attack','StartSecondHit','K2Node_MakeStruct_3','SpellPowerCoefficient','AAA격발주문계수')
 wirecfg('Attack','StartSecondHit','K2Node_VariableSet_12','StaggerCoefficient','AAA격발경직계수')
 # Inherited held-sword on-hit effect is magic as well as the flying/orbiting sword.
 replace_input(node('Runtime','HandleCombatHit','K2Node_MakeStruct_5'),'Attribute','Magic')
 # The existing ground field has no runtime reference; pass its config from the parent attack.
 data=u.load_asset(ROOT+'/Excalibur/DA/DA_Excalibur_Balance');ground=a.bp('GroundField')
 a.variable(ground,'무기설정',a.cls('Settings'),data.get_path_name(),'무기|설정');a.compile_bp(ground)
 for graph in a.B.list_graphs(ground):
  fn=graph.get_name()
  for n in a.G.get_graph_editor(graph).list_all_nodes():
   p=n.find_input_pin('SpellPowerCoefficient')
   if p.is_valid() and not p.list_connected_pins() and str(p.get_pin_value())=='0.25':replace_input(n,'SpellPowerCoefficient',cfg(raw('GroundField',fn),'AAA장판주문계수'))
 splice('Attack','StartSecondHit','K2Node_SpawnActorFromClass_1','then',lambda g:g.set('무기설정',g.get('무기설정'),a.V(node('Attack','StartSecondHit','K2Node_SpawnActorFromClass_1')),'GroundField'))
 # An action-scoped guarantee, granted once when the real 1S movement starts.
 attack=a.bp('Attack')
 a.variable(attack,'돌진회피활성','bool','false','무기|현재상태');a.variable(attack,'돌진회피핸들','ARStatModifierHandle','','무기|현재상태')
 for fn in ['돌진회피시작','돌진회피종료']:a.declare(attack,fn)
 a.compile_bp(attack)
 g=a.Graph(attack,'돌진회피시작');g.branch(g.eq(g.get('Kind'),11));g.branch(g.no(g.get('돌진회피활성')))
 spec=g.make('ARStatModifierSpec',StatType='Evasion',Operation='Flat',Value=0,Duration=-1,Source=g.source('Excalibur.1S.DashEvasion'),HUDDisplay='Hidden',bGuaranteeEvasion=True)
 call=g.api('ARActionComponent.ApplyActionStatModifier',self=g.action_component(),Handle=g.get('ActionHandle'),Spec=spec)
 g.set('돌진회피핸들',a.V(call));g.set('돌진회피활성',a.V(call,'bSuccess'))
 g=a.Graph(attack,'돌진회피종료');g.branch(g.get('돌진회피활성'));g.api('ARStatsBlueprintLibrary.RemoveStatModifier',Target=g.owner(),Handle=g.get('돌진회피핸들'));g.set('돌진회피활성',False)
 splice('Attack','MovePlayer','K2Node_VariableSet_1','then',lambda g:g.method('Attack','돌진회피시작'))
 for fn in ['FinishMovement','FinishExecution','CancelExecution']:prefix('Attack',fn,lambda g:g.method('Attack','돌진회피종료'))
 # Sample the approved 172-frame tails on the same 30-fps child clock as the sword motion.
 tail=ed('Attack','UpdatePixelKnight');fps=maxframe=0
 for n in tail.list_all_nodes():
  p=n.find_input_pin('Value')
  if n.get_name() in ['K2Node_CallFunction_'+str(249+20*i) for i in range(12)]:replace_input(n,'Value',30);fps+=1
  p=n.find_input_pin('Max')
  if p.is_valid() and not p.list_connected_pins() and str(p.get_pin_value())=='46':replace_input(n,'Max',171);maxframe+=1
 a.need(fps==12 and maxframe==12,'Tail baseline '+str((fps,maxframe)))
 # The original art already contains blank waiting frames and authored trail angles.
 # More visible rune lighting, without replacing art or changing count-to-rune mapping.
 replace_input(node('Visual','UpdateRunePresentation','K2Node_CallFunction_10'),'Value',1.05)
 replace_input(node('Visual','UpdateRunePresentation','K2Node_CallFunction_9'),'Value',.35)
 profile=u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation')
 src=P/'Content/Game/Foundation/Data/DA_CombatPresentation.uasset';dst=OUT/'Backup/Content/Game/Foundation/Data/DA_CombatPresentation.uasset';dst.parent.mkdir(parents=True,exist_ok=True)
 if not dst.exists():shutil.copy2(src,dst)
 # These axes are the existing public presentation settings, not new C++ logic.
 angles=dict(profile.get_editor_property('PatternCutAngles'));angles.update({1:90.,2:90.,3:0.,11:0.,12:90.,13:90.,42:90.,60:90.})
 profile.set_editor_property('PatternCutAngles',angles);profile.set_editor_property('CutAngleRandomRange',30.)
 colors={k:[str(c) for c in profile.get_editor_property(k)] for k in ['ManaMoteColors','GoldMoteColors']}
 mana=list(profile.get_editor_property('ManaMoteColors'));gold=list(profile.get_editor_property('GoldMoteColors'))
 # Explicit close-hued palettes: normal blue, inheritance warm gold.
 profile.set_editor_property('ManaMoteColors',[u.LinearColor(.12,.5,1.,1),u.LinearColor(.32,.72,1.,1),u.LinearColor(.6,.85,1.,1)])
 profile.set_editor_property('GoldMoteColors',[u.LinearColor(1.,.6,.08,1),u.LinearColor(1.,.78,.22,1),u.LinearColor(1.,.94,.6,1)])
 a.save(profile)
 # Existing icons are reused for passive buffs and detail help.
 icons={n:u.load_asset('/Game/Game/Art/Items/Weapons/Excalibur/Textures/T_'+n+'_icon_v02_32x32') for n in ['lightning','avalon','lake']}
 for fn in ['SetLightningStacks']:
  for n in ed('Runtime',fn).list_all_nodes():
   if n.find_input_pin('HUDIcon').is_valid():replace_input(n,'HUDIcon',icons['lightning'])
 for fn in ['RecordAvalonKill']:
  for n in ed('Runtime',fn).list_all_nodes():
   p=n.find_input_pin('HUDName')
   if p.is_valid() and '아발론' in str(p.get_pin_value()):replace_input(n,'HUDIcon',icons['avalon'])
 for w in ['SealedCaliburn','Caliburn','Excalibur']:
  da=u.load_asset(ROOT+'/'+w+'/DA/DA_'+w);displays=list(da.get_editor_property('UIStateDisplayDefinitions'))
  displays=[d for d in displays if 'Excalibur.SkillStamina' not in str(d.get_editor_property('StateId'))]
  definitions=[('LightningTier1','벼락10 · 방관',2,True),('LightningTier2','벼락20 · 방관',2,True),('LightningTier3','벼락30 · 방관',2,True),('LightningInherited','계승 · 방관',2,True)]
  if w=='Excalibur':definitions += [('InheritanceGauge','계승 충전',1,False),('InheritanceUse','계승 사용권',1,True)]
  for tag,label,line,hide in definitions:
   d=u.ARUIStateDisplayDefinition();t=u.GameplayTag();t.import_text('(TagName="Item.State.Excalibur.'+tag+'")');d.set_editor_property('StateId',t)
   for k,v in dict(DisplayName=text(label),HUDShortLabel=text(label),HUDLine=line,bHUDHideWhenZero=hide,Placement=u.ARItemUIStatePlacement.HUD,DisplayType=u.ARItemUIStateDisplayType.GAUGE if tag=='InheritanceGauge' else u.ARItemUIStateDisplayType.NUMBER).items():d.set_editor_property(k,v)
   displays.append(d)
  da.set_editor_property('UIStateDisplayDefinitions',displays)
  skills=list(da.get_editor_property('SkillDefinitions'))
  for sk in skills:
   ident=str(sk.get_editor_property('SkillId'))
   if ident=='Liberation':sk.set_editor_property('BaseCooldown',0.);sk.set_editor_property('MinimumCooldown',0.)
  da.set_editor_property('SkillDefinitions',skills);a.save(da)
 # Remove zero stamina-cost publication; keep mana-cost hint and the skill icon.
 n=next(n for n in ed('Runtime','PublishUIState').list_all_nodes() if n.find_input_pin('StateId').is_valid() and 'Excalibur.SkillStamina' in str(n.find_input_pin('StateId').get_pin_value()))
 from patch_family_0711 import bypass
 bypass('Runtime','PublishUIState',n.get_name())
 for role in ['GroundField','Runtime','Attack','OwnerEffects','MagicSword','Visual']:a.compile_bp(a.bp(role));a.save(a.bp(role))
 for w in ['Caliburn','SealedCaliburn']:
  bp=u.load_asset(ROOT+'/'+w+'/RunTime/BP_'+w+'_W');a.compile_bp(bp);a.save(bp)
 (OUT/'presentation-patch.json').write_text(json.dumps(dict(success=True,tail_fps_nodes=fps,tail_max_nodes=maxframe,old_mote_colors=colors),ensure_ascii=False,indent=2),encoding='utf-8')

try:
 a.need(not (OUT/'presentation-patch.json').exists(),'Already applied');patch();u.log('PATCH0711_PRESENTATION_OK')
except Exception:
 (OUT/'presentation-error.txt').write_text(traceback.format_exc(),encoding='utf-8');u.log_error(traceback.format_exc())
finally:u.SystemLibrary.quit_editor()
