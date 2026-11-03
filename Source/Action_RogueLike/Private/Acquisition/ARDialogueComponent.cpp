#include "Acquisition/ARDialogueComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"

bool UARDialogueComponent::EvaluateExtraCondition_Implementation(FName Condition,AARPlayerCharacter* P) const
{
	return GetOwner() && GetOwner()->Implements<UARDialogueConditionProvider>()
		&& IARDialogueConditionProvider::Execute_CheckDialogueCondition(GetOwner(),Condition,P);
}
bool UARDialogueComponent::Matches(const FARDialogueCondition& C,AARPlayerCharacter* P,bool Used,const FARAcquisitionResult& R,int32 Floor) const
{
	if (!IsValid(P)) return false;
	const auto Items=P->GetLoadoutComponent()->GetLoadoutInventory();
	const auto HUD=P->GetUIManagerComponent()->GetHUDSnapshot();
	auto Percent=[](const auto& V){return V.Maximum>0?100.0*V.Current/V.Maximum:0.0;};
	double V=0;
	switch(C.Value)
	{
	case EARDialogueValue::Weapon: V=Items.ContainsByPredicate([&](const auto& I){return I.Kind==EARLoadoutItemKind::Weapon && I.Definition && C.Item.ToSoftObjectPath()==FSoftObjectPath(I.Definition);}); break;
	case EARDialogueValue::OwnedItem: V=Items.ContainsByPredicate([&](const auto& I){return I.Definition && C.Item.ToSoftObjectPath()==FSoftObjectPath(I.Definition);}); break;
	case EARDialogueValue::OwnedTag: V=Items.ContainsByPredicate([&](const auto& I){return I.Definition && I.Definition->HasAdditionalTag(C.Key.ToString());}); break;
	case EARDialogueValue::Stat: V=P->GetStatsComponent()->GetFinalStat(C.Stat); break;
	case EARDialogueValue::HealthPercent: V=Percent(HUD.Health); break;
	case EARDialogueValue::ManaPercent: V=Percent(HUD.Mana); break;
	case EARDialogueValue::StaminaPercent: V=Percent(HUD.Stamina); break;
	case EARDialogueValue::PassiveCount: V=P->GetLoadoutComponent()->GetPassiveRelicCount(); break;
	case EARDialogueValue::FreeSlots: V=P->GetMaxPassiveRelicCount()<0?MAX_int32:FMath::Max(0,P->GetMaxPassiveRelicCount()-P->GetLoadoutComponent()->GetPassiveRelicCount()); break;
	case EARDialogueValue::Used: V=Used; break;
	case EARDialogueValue::Floor: V=Floor; break;
	case EARDialogueValue::ResultReason: V=R.Reason==C.Key; break;
	case EARDialogueValue::Success: V=R.IsSuccess(); break;
	case EARDialogueValue::Custom: V=EvaluateExtraCondition(C.Key,P); break;
	}
	switch(C.Compare)
	{
	case EARDialogueCompare::Equal: return FMath::IsNearlyEqual(V,C.Number);
	case EARDialogueCompare::NotEqual: return !FMath::IsNearlyEqual(V,C.Number);
	case EARDialogueCompare::Greater: return V>C.Number;
	case EARDialogueCompare::AtLeast: return V>=C.Number;
	case EARDialogueCompare::Less: return V<C.Number;
	case EARDialogueCompare::AtMost: return V<=C.Number;
	}
	return false;
}
FText UARDialogueComponent::Select(FName Event,AARPlayerCharacter* P,bool Used,const FARAcquisitionResult& Result,int32 Floor,FRandomStream& Random,TArray<FName>& Spoken) const
{
	TArray<const FARDialogueRule*> Eligible;
	auto Consider=[&](const FARDialogueRule& R)
	{
		if (R.Id.IsNone() || R.Event!=Event || R.Lines.IsEmpty() || (R.bOnce && Spoken.Contains(R.Id))) return;
		bool Valid=R.bAllGroups;
		if (R.Groups.IsEmpty()) Valid=true;
		for (const auto& G:R.Groups)
		{
			bool Group=G.bAll;
			for (const auto& C:G.Conditions)
			{
				const bool Match=Matches(C,P,Used,Result,Floor);
				Group=G.bAll?(Group && Match):(Group || Match);
			}
			Valid=R.bAllGroups?(Valid && Group):(Valid || Group);
		}
		if (!Valid) return;
		if (Eligible.IsEmpty() || R.Priority>Eligible[0]->Priority) Eligible.Reset();
		if (Eligible.IsEmpty() || R.Priority==Eligible[0]->Priority) Eligible.Add(&R);
	};
	if (Definition) for (const auto& R:Definition->Rules) Consider(R);
	for (const auto& R:Rules) Consider(R);
	if (Eligible.IsEmpty()) return Event==FName(TEXT("열기"))?DefaultLine:FText::GetEmpty();
	const auto& R=*Eligible[Random.RandRange(0,Eligible.Num()-1)];
	if (R.bOnce) Spoken.AddUnique(R.Id);
	return R.Lines[Random.RandRange(0,R.Lines.Num()-1)];
}
