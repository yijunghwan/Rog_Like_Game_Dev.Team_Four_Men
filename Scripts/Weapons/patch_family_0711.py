"""0.7.1.1: content-only patch; existing Blueprint implementations and public APIs.

Run in a closed-editor session. Full pre-patch assets are in Saved/Patch0711_20261121.
No shared C++ or character/enemy/map assets are saved by this script.
"""
import json, sys, traceback
from pathlib import Path
import unreal as u

P=Path(u.Paths.project_dir()).resolve()
OUT=P/'Saved/Patch0711_20261121'; OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
ROOT='/Game/Game/Objects/Items/Weapons'
SETTINGS=ROOT+'/Excalibur/DA/BP_ExcaliburFamilySettings'
a.PATHS['Settings']=SETTINGS
changed=[]

# Korean names are the editable labels in the three settings data assets.
VALUES={
 '일반마나소모량':15., 'A연계마나소모량':25., 'AA연계마나소모량':25., '마지막연계마나소모량':35.,
 '검술스태미나소모량':0., '평타A마나회복량':2., '평타AA마나회복량':2., '평타AAA마나회복량':4.,
 '평타마나재생계수':2., '기본경직피해':10., 'AAA경직계수':2., 'AAA꽂기경직계수':2.,
 'AAA격발경직계수':2., 'AAA격발주문계수':1.5, 'AAA장판주문계수':.1, '회전검주문계수':.1,
 '횃불최대소비마나':50., '횃불현재마나소비비율':.5, '횃불보호막마나체력계수':.01,
 '횃불보호막체력비율':.15, '횃불보호막지속시간':3., '횃불강화이동속도증가율':.2,
 '벼락최대중첩':30, '벼락검술적립량':2, '벼락감소대기시간':5., '벼락시간감소량':5,
 '벼락피격감소량':3, '벼락단계간격':10, '벼락단계추가보너스':10., '벼락계승추가보너스':10.,
 '벼락1단계방관':20., '벼락2단계방관':30., '벼락3단계방관':40., '벼락계승방관':50.,
 '계승게이지상한':100, '계승처치적립량':1, '계승피해적립체력비율':.02,
 '계승보호막잃은체력비율':1., '계승보호막지속시간':10., '계승시전세상배율':.33,
}

def ed(role,fn): return a.G.get_graph_editor_by_name(a.bp(role),fn)
def node(role,fn,name): return next(n for n in ed(role,fn).list_all_nodes() if n.get_name()==name)
def raw(role,fn):
 g=object.__new__(a.Graph);g.asset=a.bp(role);g.name=fn;g.ed=ed(role,fn);g.cursor=None;g.used_result=False;return g
def replace_input(n,pin,value):
 n.find_input_pin(pin).break_pin_links();a.put(n,pin,value)
def cfg(g,name): return g.get(name,target=g.get('무기설정'),owner='Settings')
def wirecfg(role,fn,n,pin,name):
 g=raw(role,fn);replace_input(node(role,fn,n),pin,cfg(g,name));changed.append([role,fn,n,pin,name])
def splice(role,fn,n,pin,build):
 g=raw(role,fn);start=node(role,fn,n).find_output_pin(pin);old=list(start.list_connected_pins());start.break_pin_links()
 g.cursor=a.V(start.get_owning_node(),str(start.get_pin_name()));build(g)
 for p in old:a.need(g.cursor.handle().try_create_connection(p),'Continue '+role+'.'+fn)
def prefix(role,fn,build):
 entry=next(n for n in ed(role,fn).list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
 splice(role,fn,entry.get_name(),'then',build)
def bypass(role,fn,n):
 n=node(role,fn,n);i=n.find_input_pin('execute');o=n.find_output_pin('then');ins=list(i.list_connected_pins());outs=list(o.list_connected_pins());i.break_pin_links();o.break_pin_links()
 for x in ins:
  for y in outs:a.need(x.try_create_connection(y),'Bypass '+fn)
def init_config(role,g):
 rt=g.cast(g.get('Runtime'),'Runtime');g.set('무기설정',g.get('무기설정',rt,'Runtime'))

def create_settings():
 bp=u.load_asset(SETTINGS)
 if not bp:
  f=u.BlueprintFactory();f.set_editor_property('parent_class',u.PrimaryDataAsset)
  bp=a.TOOLS.create_asset(SETTINGS.rsplit('/',1)[1],SETTINGS.rsplit('/',1)[0],u.Blueprint,f)
 a.need(bp,'Settings Blueprint')
 for name,value in VALUES.items():
  category='검술' if '마나소모' in name or '스태미나' in name else ('벼락' if name.startswith('벼락') else ('계승' if name.startswith('계승') else ('횃불' if name.startswith('횃불') else '공격과마나회복')))
  a.variable(bp,name,'int' if isinstance(value,int) else 'real',str(value),'무기설정|'+category,True)
 a.compile_bp(bp)
 cdo=u.get_default_object(a.B.generated_class(bp))
 for name,value in VALUES.items():cdo.set_editor_property(name,value)
 a.save(bp)
 data={}
 for w,cap in [('Excalibur',30),('Caliburn',20),('SealedCaliburn',10)]:
  path=ROOT+'/'+w+'/DA/DA_'+w+'_Balance';da=u.load_asset(path)
  if not da:
   f=u.DataAssetFactory();f.set_editor_property('data_asset_class',a.B.generated_class(bp))
   da=a.TOOLS.create_asset(path.rsplit('/',1)[1],path.rsplit('/',1)[0],None,f)
  a.need(da,'Data asset '+w)
  for name,value in VALUES.items():da.set_editor_property(name,value)
  da.set_editor_property('벼락최대중첩',cap);a.save(da);data[w]=da
 return data

def patch_core():
 data=create_settings()
 for role in ['Runtime','Attack','OwnerEffects','MagicSword']:
  a.variable(a.bp(role),'무기설정',a.cls('Settings'),data['Excalibur'].get_path_name(),'무기|설정',role=='Runtime')
  a.compile_bp(a.bp(role))
 for w in data:
  path=ROOT+'/'+w+'/RunTime/BP_'+('Excalibur_W' if w=='Excalibur' else w+'_W')
  bp=u.load_asset(path);a.need(bp,'Runtime '+path)
  a.compile_bp(bp);c=u.get_default_object(a.B.generated_class(bp));c.set_editor_property('무기설정',data[w]);c.set_editor_property('MaximumLightning',data[w].get_editor_property('벼락최대중첩'))
  for name in VALUES:
   if name in a.B.list_member_variable_names(a.bp('Runtime'),False):c.set_editor_property(name,VALUES[name])
  a.save(bp)
 # Copy legacy fields only as runtime caches; the editable source of truth is DA.
 existing=set(a.B.list_member_variable_names(a.bp('Runtime'),False))
 def load(g):
  for name in VALUES:
   if name in existing:g.set(name,cfg(g,name))
  g.set('MaximumLightning',cfg(g,'벼락최대중첩'))
 prefix('Runtime','RegisterWeapon',load)
 prefix('Attack','CacheFamilyConfiguration',lambda g:init_config('Attack',g))
 prefix('MagicSword','CacheFamilyConfiguration',lambda g:init_config('MagicSword',g))
 prefix('OwnerEffects','InitializeEffects',lambda g:init_config('OwnerEffects',g))
 wirecfg('Attack','CacheFamilyConfiguration','K2Node_VariableSet_0','StageBaseStagger','기본경직피해')
 wirecfg('Attack','InitializeExecution','K2Node_VariableSet_142','StaggerCoefficient','AAA경직계수')
 wirecfg('Attack','InitializeExecution','K2Node_VariableSet_198','StaggerCoefficient','AAA꽂기경직계수')
 wirecfg('Attack','ApplyAAAGroundBurn','K2Node_MakeStruct_1','SpellPowerCoefficient','AAA장판주문계수')
 wirecfg('MagicSword','ProcessSwordHit','K2Node_CallFunction_6','BaseStaggerDamage','기본경직피해')
 wirecfg('MagicSword','HitSwordTarget','K2Node_CallFunction_8','Value','회전검주문계수')
 replace_input(node('MagicSword','HitSwordTarget','K2Node_MakeStruct_5'),'Attribute','Magic')
 # Full roundtable/King coefficients stay unchanged; common base stagger is ten.
 for fn in ['PlayRoundStage','FireKingsStrike']:
  for n in ed('Attack',fn).list_all_nodes():
   if n.find_input_pin('BaseStaggerDamage').is_valid():replace_input(n,'BaseStaggerDamage',cfg(raw('Attack',fn),'기본경직피해'))
 # Restore resources uses current final R at the qualifying hit, once per execution.
 g=raw('Attack','평타마나회복시도');r=g.math('FMax',A=g.stat(g.owner(),'ManaRecoveryPerSecond'),B=0)
 amount=g.add(g.get('평타마나회복량'),g.mul(r,cfg(g,'평타마나재생계수')))
 replace_input(node('Attack','평타마나회복시도','K2Node_CallFunction_2'),'Amount',amount)
 # Torch shield: consumed MP * MaxHP * .01 + MaxHP * .15.
 g=raw('Attack','ConfigureFirstHit');h=g.stat(g.owner(),'MaxHealth')
 amount=g.add(g.mul(g.mul(g.get('ConsumedMana'),h),cfg(g,'횃불보호막마나체력계수')),g.mul(h,cfg(g,'횃불보호막체력비율')))
 shield=node('Attack','ConfigureFirstHit','K2Node_MakeStruct_9');replace_input(shield,'Amount',amount);replace_input(shield,'Duration',cfg(g,'횃불보호막지속시간'))
 # A first-cast world rate override reuses the native helper's restoration path.
 splice('Attack','BeginDragonWingsCast','K2Node_CallFunction_0','then',lambda g:g.api('ARTimeBlueprintLibrary.SetTimeGroupRate',TimeGroup='World',Rate=cfg(g,'계승시전세상배율')))
 # No old separate 1.2 multipliers; lightning supplies inherited attack/move bonus.
 bypass('OwnerEffects','ActivateInheritance','K2Node_CallFunction_9')
 bypass('OwnerEffects','ActivateInheritance','K2Node_CallFunction_10')
 wirecfg('OwnerEffects','ActivateInheritance','K2Node_CallFunction_29','Count','벼락최대중첩')
 for w in data:
  da=u.load_asset(ROOT+'/'+w+'/DA/DA_'+w)
  displays=list(da.get_editor_property('UIStateDisplayDefinitions'))
  da.set_editor_property('UIStateDisplayDefinitions',[d for d in displays if not any(t in str(d.get_editor_property('StateId')) for t in ['Excalibur.Charges','Excalibur.Recharge'])])
  # Preserve user-authored basic stamina zero; Runtime skill1 consumption is now zero.
  skills=list(da.get_editor_property('SkillDefinitions'))
  for sk in skills:
   if 'Skill3' in str(sk.get_editor_property('InputTag')):
    sk.set_editor_property('BaseCooldown',0.);sk.set_editor_property('MinimumCooldown',0.)
  da.set_editor_property('SkillDefinitions',skills);a.save(da)
 # Remove publication too, preserving all other UI states and continuations.
 for n in list(ed('Runtime','PublishUIState').list_all_nodes()):
  p=n.find_input_pin('StateId')
  if p.is_valid() and any(t in str(p.get_pin_value()) for t in ['Excalibur.Charges','Excalibur.Recharge']):bypass('Runtime','PublishUIState',n.get_name())
 for role in ['Runtime','Attack','OwnerEffects','MagicSword']:
  a.compile_bp(a.bp(role));a.save(a.bp(role))
 (OUT/'core-patch.json').write_text(json.dumps(dict(success=True,changes=changed),ensure_ascii=False,indent=2),encoding='utf-8')

if __name__ == "__main__":
 try:
  a.need(not (OUT/"core-patch.json").exists(),"Core already applied; do not replay")
  patch_core()
  u.log("PATCH0711_CORE_OK")
 except Exception:
  (OUT/"patch-error.txt").write_text(traceback.format_exc(),encoding="utf-8");u.log_error(traceback.format_exc())
 finally:u.SystemLibrary.quit_editor()
