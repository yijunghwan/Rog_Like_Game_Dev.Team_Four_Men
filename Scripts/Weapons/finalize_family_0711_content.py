"""Update existing item descriptions and expose all combat coefficients in the balance DA."""
import unreal as u,sys,re,json
from pathlib import Path
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons'))
from patch_family_0711 import a,OUT,ROOT,ed,node,raw,cfg,replace_input,wirecfg,prefix

def section(text,title,body):
 pattern=r'<강조>'+re.escape(title)+r'[^<]*</>\s*.*?(?=\n\s*<강조>|\Z)'
 replacement='<강조>'+title+'</>\n'+body.strip()+'\n'
 return re.sub(pattern,lambda m:replacement,text,count=1,flags=re.S) if re.search(pattern,text,re.S) else text+'\n\n'+replacement
def run():
 # Preserve existing descriptions outside the changed sections and existing rich text markup.
 reports={}
 for w,cap in [('SealedCaliburn',10),('Caliburn',20),('Excalibur',30)]:
  da=u.load_asset(ROOT+'/'+w+'/DA/DA_'+w);s=str(da.get_editor_property('DetailedDescription'))
  thresholds=' / '.join(str(n) for n in range(10,cap+1,10));pens=' / '.join(str(10+n) for n in range(10,cap+1,10))
  s=section(s,'격렬한 벼락',f'최대 {cap}중첩. 평타 유효 적중마다 +1, 1스킬 검격마다 +2를 얻습니다. AAA1S는 꽂기만 적립합니다. 격발·화상·회전검은 적립하지 않습니다.\n마지막 유효 적중 5초 뒤부터 5초마다 5중첩, 실제 체력 피해를 받을 때마다 3중첩이 감소합니다.\n중첩당 공격·이동 속도 +1%, 전체 주는 피해 +1%p. 10중첩마다 각각 +10% / +10%p를 추가합니다.\n{thresholds}중첩에서 방어 관통 {pens}%를 얻습니다. 단계 방관은 합산하지 않습니다.')
  s=section(s,'기사왕의 검술','1S / A1S / AA1S / AAA1S는 마나 15 / 25 / 25 / 35를 소비하며 스태미나는 소비하지 않습니다. 별도 충전 없이 동작 길이만큼의 사용 간격을 가집니다.\n1S는 실제 돌진 구간에 확정 회피, A1S는 후퇴 베기와 1.5초 확정 회피, AA1S는 교차 베기입니다.')
  s=section(s,'대지 격발 · AAA1S','검을 꽂는 물리 타격의 경직 피해는 기본 경직의 2배입니다. 뒤이어 주문력 150%의 마법 격발과 기본 경직 2배를 가합니다.\n장판은 0.25초마다 비중첩 화상을 갱신하고 기존 피해 주기를 유지합니다. 화상 한 틱은 주문력 10%입니다.'+('\n회전 마법검의 유효 적중은 주문력 10%입니다.' if w!='SealedCaliburn' else '\n봉인 단계에서는 회전 마법검을 만들지 않습니다.'))
  s=section(s,'마나 순환','R은 현재 최종 초당 마나 재생입니다. 평타 A·AA는 2+2R, AAA는 4+2R의 마나를 회복합니다.\n공격 실행당 첫 유효 적중에서만 회복하며, 여러 적을 맞혀도 한 번입니다. 마법검 자체의 회복 효과와 별개입니다.')
  s=section(s,'횃불빛의 마나 비례','현재 마나의 50%를 최대 50까지 소비합니다. 실제 소비 마나 C에 따라 격발·추가 화염 피해와 방어력 강화가 증가합니다.\n시전 시 C×최대 체력×1% + 최대 체력의 15%만큼 보호막을 3초 얻습니다. 격발 뒤 10초 동안 이동속도가 20% 증가합니다.')
  if w=='Excalibur':
   s=section(s,'계승 · X','최초 획득 시 사용권 1회. 최대 1회만 보유하며, 보유 중에는 게이지를 쌓지 않습니다.\n본인 처치마다 +1, 실제 체력 피해가 최대 체력의 2% 누적될 때마다 +1. 게이지 100에서 사용권을 얻습니다. 교체·드롭 후 정수 게이지와 사용권은 유지하지만 미완성 피해 잔여는 사라집니다.\n시전 중 세상은 0.33배 속도가 됩니다. 시전 확정 시 잃은 체력 100%만큼 보호막을 10초 얻습니다. 체력을 회복하지 않습니다.\n10초 동안 계승하여 슈퍼아머·상태이상 면역과 기존 피해감소 효과를 얻습니다. 벼락 30중첩 고정, 공격·이동 속도 +70%, 전체 주는 피해 +70%p, 방어 관통 50%입니다. 마법검의 피해 속성은 마법입니다.\n계승 중 X를 다시 사용하면 사용권을 추가 소비하지 않고 원탁을 펼칩니다. 정상 종료 후 10초 반동 동안 받는 피해가 100% 증가합니다.')
  short={'SealedCaliburn':'봉인된 칼리번 — 마나 검술, 마나 순환, 격렬한 벼락 최대 10중첩.','Caliburn':'칼리번 — 마법검과 완충 해방, 격렬한 벼락 최대 20중첩.','Excalibur':'엑스칼리버 — 마법검·계승과 원탁, 격렬한 벼락 최대 30중첩.'}[w]
  da.set_editor_property('ShortDescription',u.Text(short));da.set_editor_property('DetailedDescription',u.Text(s.strip()))
  skills=list(da.get_editor_property('SkillDefinitions'))
  for sk in skills:
   ident=str(sk.get_editor_property('SkillId'))
   if ident=='KnightSwordsmanship':sk.set_editor_property('SkillDescription',u.Text('마나 15 / 25 / 25 / 35, 스태미나 0. 동작 종료 뒤 다시 사용할 수 있습니다. 1S 돌진 중 확정 회피. A1S 후퇴 베기, AA1S 교차 베기. AAA1S는 꽂기→150% 마법 격발→화상과 회전검입니다.'))
   elif ident=='TorchLight':sk.set_editor_property('SkillDescription',u.Text('현재 마나의 50%, 최대 50을 소비합니다. 소비 마나×최대 체력×1% + 최대 체력의 15% 보호막(3초). 완충 피해와 마나 비례 방식은 유지됩니다.'))
   elif ident=='Liberation':sk.set_editor_property('SkillDescription',u.Text('처치·체력 피해로 사용권을 충전합니다(최대 1회). 최초 1회 지급. 잃은 체력 100% 보호막 10초, 계승 10초, 재시전 원탁, 종료 후 반동 10초. 일반 쿨타임 0초.'))
  da.set_editor_property('SkillDefinitions',skills);a.save(da);reports[w]=dict(short=short,detailed=s,skills=str(skills))
 # A visible passive indicator uses the same stack-only display system; no stat changes.
 rt=a.bp('Runtime');a.declare(rt,'마나순환표시');a.compile_bp(rt)
 g=a.Graph(rt,'마나순환표시')
 g.api('ARStatsBlueprintLibrary.RemoveStatModifiersBySource',Target=g.owner(),Category='Weapon',SourceId='Excalibur.ManaReturn.Passive')
 icon=u.load_asset('/Game/Game/Art/Items/Weapons/Excalibur/Textures/T_lake_icon_v02_32x32')
 spec=g.make('ARStatModifierSpec',StatType='AttackPower',Operation='Flat',Value=0,Duration=-1,Source=g.source('Excalibur.ManaReturn.Passive','마나 순환'),bStackOnly=True,HUDDisplay='Buff',HUDName='마나 순환',HUDIcon=icon)
 g.api('ARLoadoutItemInstance.ApplyItemStatModifier',Spec=spec)
 prefix('Runtime','RegisterWeapon',lambda g:None) if False else None
 # Owner must be assigned before applying the item-owned display modifier.
 from patch_family_0711 import splice
 splice('Runtime','RegisterWeapon','K2Node_VariableSet_0','then',lambda g:g.method('Runtime','마나순환표시'))
 a.compile_bp(rt);a.save(rt)
 for w in ['Caliburn','SealedCaliburn']:
  bp=u.load_asset(ROOT+'/'+w+'/RunTime/BP_'+w+'_W');a.compile_bp(bp);a.save(bp)
 (OUT/'description-patch.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':run()
