#include "ARRunStatSourceText.h"
#include "ARRunStatGroups.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "UObject/UnrealType.h"

namespace
{
FString Number(float Value)
{
 FString S=FString::Printf(TEXT("%.3f"),Value);
 while(S.EndsWith(TEXT("0")))S.LeftChopInline(1);
 if(S.EndsWith(TEXT(".")))S.LeftChopInline(1);
 return S;
}
FString SafeName(FString S){return S.Replace(TEXT("&"),TEXT("&amp;")).Replace(TEXT("<"),TEXT("&lt;")).Replace(TEXT(">"),TEXT("&gt;"));}
FString Category(EARModifierSourceCategory C)
{
 switch(C){case EARModifierSourceCategory::Weapon:return TEXT("무기");case EARModifierSourceCategory::Relic:return TEXT("유물");case EARModifierSourceCategory::Buff:return TEXT("효과");default:return TEXT("기타 효과");}
}
FString Unit(EARStatType T)
{
 if(ARRunStatGroups::IsPercentage(T))return TEXT("%p");
 if(T==EARStatType::MoveSpeed||T==EARStatType::RollSpeed)return TEXT(" cm/s");
 if(T==EARStatType::RollDistance)return TEXT(" cm");
 if(T==EARStatType::RollCooldown)return TEXT(" ms");
 if(T==EARStatType::StaminaRecoveryDelay||T==EARStatType::RollEvasionDuration||T==EARStatType::GroggyRecoveryDelay)return TEXT("초");
 return {};
}
struct FRow
{
 FString Key,Name;EARModifierSourceCategory Category;EARStatModifierOperation Operation;float Value=0;bool Debuff=false,Invulnerable=false,Evasion=false;
};
}
FString ARRunStatSourceText(AARPlayerCharacter* Player,EARStatType Type)
{
 if(!Player)return {};
 auto* Stats=Player->GetStatsComponent();if(!Stats)return {};
 FString Result=TEXT("\n\n<강조>수치 변화의 출처</>\n기본·누적 영구 수치: ")+Number(Stats->GetBaseStat(Type));
 if(ARRunStatGroups::IsPercentage(Type))Result+=TEXT("%");else Result+=Unit(Type);
 Result+=TEXT("\n<보조>영구 반영된 증가는 이 수치에 포함됩니다.</>");
 // ActiveModifiers is already reflected by Foundation. Copy its published struct
 // read-only rather than adding a new gameplay API or tracking invented history.
 const auto* Property=FindFProperty<FArrayProperty>(Stats->GetClass(),TEXT("ActiveModifiers"));
 const auto* Inner=Property?CastField<FStructProperty>(Property->Inner):nullptr;
 if(!Inner||Inner->Struct!=FARActiveStatModifier::StaticStruct())return Result+TEXT("\n출처 정보를 읽을 수 없습니다.");
 const auto* Active=Property->ContainerPtrToValuePtr<TArray<FARActiveStatModifier>>(Stats);
 TArray<FRow> Rows;
 for(const auto& M:*Active)
 {
  const auto& S=M.Spec;if(S.bStackOnly||S.StatType!=Type)continue;
  bool Permanent=false;float Remaining=0;if(!Stats->GetModifierRemainingTime(M.Handle,Permanent,Remaining)||(!Permanent&&Remaining<=0))continue;
  FString Name=S.Source.DisplayName.IsEmpty()?S.HUDName.ToString():S.Source.DisplayName.ToString();
  if(Name.IsEmpty())Name=TEXT("이름 없는 효과");
  const FString Key=FString::Printf(TEXT("%d|%s|%s|%d|%d"),int32(S.Source.Category),*S.Source.SourceId.ToString(),*Name,int32(S.Operation),int32(S.HUDDisplay));
  auto* Row=Rows.FindByPredicate([&](const FRow& R){return R.Key==Key;});
  if(!Row){Row=&Rows.AddDefaulted_GetRef();Row->Key=Key;Row->Name=Name;Row->Category=S.Source.Category;Row->Operation=S.Operation;Row->Value=S.Operation==EARStatModifierOperation::Multiplicative||S.Operation==EARStatModifierOperation::IndependentDamageReduction?1:0;}
  if(S.Operation==EARStatModifierOperation::Multiplicative)Row->Value*=S.Value;
  else if(S.Operation==EARStatModifierOperation::IndependentDamageReduction)Row->Value*=FMath::Max(0.f,1-S.Value/100.f);
  else Row->Value+=S.Value;
  Row->Debuff|=S.HUDDisplay==EARStatEffectDisplay::Debuff;Row->Invulnerable|=S.bGuaranteeInvulnerability;Row->Evasion|=S.bGuaranteeEvasion;
 }
 Rows.StableSort([](const FRow& A,const FRow& B){return A.Category!=B.Category?A.Category<B.Category:A.Name!=B.Name?A.Name<B.Name:int32(A.Operation)<int32(B.Operation);});
 if(Rows.IsEmpty())Result+=TEXT("\n\n현재 적용 중인 별도 보정이 없습니다.");
 bool Stacked=false;
 for(const auto& R:Rows)
 {
  const FString Tag=R.Debuff?TEXT("주의"):TEXT("강조");
  Result+=TEXT("\n\n<")+Tag+TEXT(">")+Category(R.Category)+TEXT(" · ")+SafeName(R.Name)+TEXT("</>\n");
  const FString Sign=R.Value>=0?TEXT("+"):TEXT("");
  switch(R.Operation)
  {
   case EARStatModifierOperation::Flat:Result+=Sign+Number(R.Value)+Unit(Type)+TEXT(" (수치 보정)");break;
   case EARStatModifierOperation::AdditivePercent:Result+=Sign+Number(R.Value)+TEXT("% (비율 보정)");break;
   case EARStatModifierOperation::Multiplicative:Result+=TEXT("×")+Number(R.Value)+TEXT(" (곱 적용)");break;
   case EARStatModifierOperation::IndependentDamageReduction:Result+=TEXT("+")+Number((1-R.Value)*100)+TEXT("% (곱누적)");Stacked=true;break;
   default:break;
  }
  if(R.Invulnerable)Result+=TEXT("\n피해를 받지 않음");
  if(R.Evasion)Result+=TEXT("\n회피 보장");
 }
 if(!Rows.IsEmpty())Result+=TEXT("\n\n<보조>각 효과 자체의 보정량입니다. 적용 후 수치는 위에 표시됩니다.</>");
 // 0.10.0.7: Evasion, CooldownReduction and damage reductions stack multiplicatively (final value already shown above).
 if(Stacked)Result+=TEXT("\n<보조>곱누적: 출처마다 남은 비율에 곱해지므로 겹칠수록 조금씩 덜 오릅니다.</>");
 return Result;
}
