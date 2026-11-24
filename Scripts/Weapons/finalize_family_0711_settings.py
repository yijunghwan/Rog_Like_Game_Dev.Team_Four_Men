"""Move remaining direct attack/stagger constants into the existing family balance DA.

Values are preserved; this is authoring consolidation, not another balance change.
Run once outside PIE. No native code or new content classes are introduced.
"""
import sys,json,traceback
from pathlib import Path
import unreal as u
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons'))
from patch_family_0711 import a,OUT,ROOT,ed,node,raw,cfg,replace_input,wirecfg

LINKS=[]
def link(fn,n,p,name,value,role='Attack'):
 LINKS.append((role,fn,n,p,name,float(value)))

for idx,name,v in [(15,'평타A공격계수',1),(17,'평타AA공격계수',1),(19,'평타AAA공격계수',1.3),(21,'돌진공격계수',2),(23,'교차공격계수',1.5),(25,'후퇴공격계수',.8),(27,'꽂기공격계수',1)]:
 link('InitializeExecution',f'K2Node_MakeStruct_{idx}','AttackPowerCoefficient',name,v)
for idx,name,v in [(118,'평타A경직계수',1),(130,'평타AA경직계수',1),(157,'돌진경직계수',2),(172,'교차경직계수',1.5),(184,'후퇴경직계수',.8)]:
 link('InitializeExecution',f'K2Node_VariableSet_{idx}','StaggerCoefficient',name,v)
for fn,n,p,name,v in [
 ('FireTorchNormal','K2Node_CallFunction_6','Value','횃불일반공격계수',0),
 ('FireTorchNormal','K2Node_CallFunction_7','Value','횃불일반주문계수',.5),
 ('FireTorchNormal','K2Node_VariableSet_10','StaggerCoefficient','횃불일반경직계수',3),
 ('FireTorchFullAttack','K2Node_CallFunction_5','Value','횃불완충주문계수',4),
 ('FireTorchFullAttack','K2Node_VariableSet_7','StaggerCoefficient','횃불완충경직계수',5),
 ('PerformHit','K2Node_CallFunction_64','Value','횃불완충추가공격계수',4),
 ('PlayRoundStage','K2Node_CallFunction_55','Value','원탁기사피해계수',.25),
 ('PlayRoundStage','K2Node_CallFunction_57','Value','원탁기사경직계수',.5),
 ('FireKingsStrike','K2Node_MakeStruct_3','AttackPowerCoefficient','왕의일격공격계수',6),
 ('FireKingsStrike','K2Node_MakeStruct_3','SpellPowerCoefficient','왕의일격주문계수',6),
 ('FireKingsStrike','K2Node_VariableSet_13','StaggerCoefficient','왕의일격경직계수',10),
]:link(fn,n,p,name,v)
link('ProcessSwordHit','K2Node_CallFunction_5','A','투척검경직계수',1,'MagicSword')
link('ProcessSwordHit','K2Node_CallFunction_5','B','회전검경직계수',.25,'MagicSword')

def run():
 a.need(not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(),'Stop PIE first')
 a.need(not (OUT/'settings-final.json').exists(),'Already applied')
 bp=a.bp('Settings')
 for role,fn,n,p,name,v in LINKS:
  pin=node(role,fn,n).find_input_pin(p)
  a.need(pin.is_valid() and not pin.list_connected_pins(),'Expected literal '+fn+'.'+n+'.'+p)
  a.need(abs(float(str(pin.get_pin_value()))-v)<.0001,'Preserve baseline '+name)
  cat='평타' if name.startswith('평타') else '횃불' if name.startswith('횃불') else '원탁' if name.startswith(('원탁','왕의')) else '검술과마법검'
  a.variable(bp,name,'real',str(v),'무기설정|'+cat,True)
 a.compile_bp(bp)
 for role,fn,n,p,name,v in LINKS:
  u.get_default_object(a.B.generated_class(bp)).set_editor_property(name,v)
 a.save(bp)
 for w in ['Excalibur','Caliburn','SealedCaliburn']:
  da=u.load_asset(ROOT+'/'+w+'/DA/DA_'+w+'_Balance')
  for role,fn,n,p,name,v in LINKS:da.set_editor_property(name,v)
  a.save(da)
 for role,fn,n,p,name,v in LINKS:wirecfg(role,fn,n,p,name)
 for role in ['Attack','MagicSword']:a.compile_bp(a.bp(role));a.save(a.bp(role))
 for w in ['Excalibur','Caliburn','SealedCaliburn']:
  da=u.load_asset(ROOT+'/'+w+'/DA/DA_'+w);skills=list(da.get_editor_property('SkillDefinitions'))
  for sk in skills:
   ident=str(sk.get_editor_property('SkillId'))
   if ident=='BasicAttack':sk.set_editor_property('SkillDescription',u.Text('A·AA는 공격력 100%, AAA는 130%의 물리 피해를 줍니다. 첫 유효 적중 시 A·AA는 2+초당 마나 재생×2, AAA는 4+초당 마나 재생×2의 마나를 회복합니다. 공격 실행당 한 번만 적용됩니다.'))
   if ident=='KnightSwordsmanship' and w=='SealedCaliburn':sk.set_editor_property('SkillDescription',u.Text('마나 15 / 25 / 25 / 35, 스태미나 0. 1S 돌진 중 확정 회피, A1S 후퇴 베기, AA1S 교차 베기. AAA1S는 꽂기→150% 마법 격발→화상입니다. 봉인 단계에서는 회전 마법검을 만들지 않습니다.'))
  da.set_editor_property('SkillDefinitions',skills);a.save(da)
 (OUT/'settings-final.json').write_text(json.dumps(dict(success=True,links=LINKS),ensure_ascii=False,indent=2),encoding='utf-8')
 u.log('PATCH0711_SETTINGS_FINAL_OK')
if __name__=='__main__':
 try:run()
 except Exception:
  (OUT/'settings-final-error.txt').write_text(traceback.format_exc(),encoding='utf-8');u.log_error(traceback.format_exc())
