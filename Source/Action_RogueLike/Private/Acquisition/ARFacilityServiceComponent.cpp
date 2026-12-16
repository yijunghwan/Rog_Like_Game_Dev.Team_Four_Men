#include "Acquisition/ARFacilityServiceComponent.h"
#include "Relics/ARRelicRules.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARAcquisitionLibrary.h"
#include "Acquisition/ARDialogueComponent.h"
#include "Acquisition/ARRewardAssetCache.h"
#include "Acquisition/ARWorldRewardChest.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapRoomHostComponent.h"
#include "Map/ARMapEncounterComponent.h"
#include "Engine/World.h"
#include "UObject/StrongObjectPtr.h"

void UARFacilityServiceComponent::BeginPlay() { Super::BeginPlay(); PrepareAssets(); }
void UARFacilityServiceComponent::PrepareAssets()
{
	if (!GetWorld()) return;
	auto* Cache=GetWorld()->GetSubsystem<UARRewardAssetCache>(); if (!Cache) return;
	Cache->RequestCatalog(); FARRewardChestSettings Icons;
	for (const auto& G:Settings.Groups)
	{
		FARRewardGroupDefinition I; I.Kind=EARRewardKind::Stat; I.Stat.Icon=G.Icon; Icons.Groups.Add(I);
		for (const auto& S:G.Stats) { I.Stat=S; Icons.Groups.Add(I); }
	}
	FARRewardGroupDefinition PortraitIcon; PortraitIcon.Kind=EARRewardKind::Stat; PortraitIcon.Stat.Icon=Portrait; Icons.Groups.Add(PortraitIcon);
	Cache->Prepare(Icons);
}
bool UARFacilityServiceComponent::IsReady() const
{ const auto* C=GetWorld()?GetWorld()->GetSubsystem<UARRewardAssetCache>():nullptr; return !C || C->IsReady(); }
FString UARFacilityServiceComponent::ReadinessDetails() const
{ const auto* C=GetWorld()?GetWorld()->GetSubsystem<UARRewardAssetCache>():nullptr; return C?C->DebugState():TEXT("No game world cache"); }
UARMapRuntimeComponent* UARFacilityServiceComponent::Map(UARMapActorContextComponent*& Context) const
{
	Context=GetOwner()?GetOwner()->FindComponentByClass<UARMapActorContextComponent>():nullptr;
	// Layout actors are registered before BeginPlay, but need not have an Actor Owner.
	// Their original room context is authoritative; never substitute a different room.
	if (Context) return Context->Encounter.IsValid()?Context->Encounter->GetRuntime():nullptr;
	for (AActor* A=GetOwner();IsValid(A);A=A->GetOwner()) if (auto* M=A->FindComponentByClass<UARMapRuntimeComponent>()) return M;
	return nullptr;
}
bool UARFacilityServiceComponent::TryEvolutionTalkHeal(AARPlayerCharacter* P)
{
	// 0.11.0.1 D(Q22): 진화 성공 회복 대신, 진화 정령과 대화를 시작할 때 체력·마나를 가득(정령마다 1회, 방 기록에 저장)
	if (Record.bTalkHealed || !IsValid(P) || !P->GetHealthComponent()) return false;
	Record.bTalkHealed=true;
	FARSourceInfo Source; Source.SourceId=TEXT("EvolutionSpiritTalk");
	P->GetHealthComponent()->RestoreHealthWithCause(0.0f,Source,EARHealthRestoreCause::FullRestore);
	if (auto* Mana=P->GetManaComponent()) Mana->Restore(Mana->GetMax(),Source);
	return true;
}
bool UARFacilityServiceComponent::Open(AARPlayerCharacter* P,EARFacilityType Value,FText& Error)
{
	PrepareAssets();
	if (!bActive || !IsReady() || !IsValid(P) || P->GetHealthComponent()->IsDead()) { Error=FText::FromString(TEXT("NPC를 아직 이용할 수 없습니다.")); return false; }
	Player=P; Kind=Value;
	if (!Record.SessionId.IsValid())
	{
		Record.SessionId=FGuid::NewGuid(); int32 Seed=FMath::Rand();
		UARMapActorContextComponent* C=nullptr; if (auto* M=Map(C); M && C) M->GetRoomRandomSeed(C->Context,FName(*(C->LogicalId.ToString()+TEXT("/Shop"))),Seed);
		Record.Random.Initialize(Seed); Record.DialogueRandom.Initialize(Seed ^ 0x57A21);
	}
	if (Kind==EARFacilityType::Shop && !Record.bInitialized && !InitializeStock(Error)) { Player.Reset(); return false; }
	if (Kind==EARFacilityType::Evolution) TryEvolutionTalkHeal(P);
	Say(TEXT("열기"));
	IntroLine=PickDialogue(TEXT("첫인사"));
	Persist(); return true;
}
void UARFacilityServiceComponent::Close() { Player.Reset(); }
void UARFacilityServiceComponent::SetServiceActive(bool V) { bActive=V; if (!V) { if (auto* P=Player.Get()) if (P->GetUIManagerComponent()->GetCurrentContext()==this) P->GetUIManagerComponent()->CloseCurrentScreen(); Close(); } }
bool UARFacilityServiceComponent::ValidateSession() const
{
	auto* P=Player.Get();
	if (!bActive || bProcessing || Record.bUncertain || !IsValid(P) || P->IsActorBeingDestroyed() || P->GetHealthComponent()->IsDead() || !IsValid(GetOwner()) || GetOwner()->IsActorBeingDestroyed()) return false;
	UARMapActorContextComponent* C=nullptr; const auto* M=Map(C);
	if (C && (!M || !M->CanUseMapContext(C->Context))) return false;
	return P->GetUIManagerComponent()->IsScreenOpen() && P->GetUIManagerComponent()->GetCurrentContext()==this;
}
const FARShopGroup* UARFacilityServiceComponent::Group(FName Id) const
{ return Settings.Groups.FindByPredicate([&](const auto& G){return G.Id==Id;}); }
FARAcquisitionResult UARFacilityServiceComponent::Reject(FName Reason,const TCHAR* Message) const
{ FARAcquisitionResult R; R.Status.Result=EARRequestResult::Rejected; R.Reason=Reason; R.Message=FText::FromString(Message); return R; }
FText UARFacilityServiceComponent::PickDialogue(FName Event)
{
	if (auto* D=GetOwner()->FindComponentByClass<UARDialogueComponent>())
	{
		auto* UI=Player.IsValid()?Player->FindComponentByClass<UARRunUIComponent>():nullptr;
		return D->Select(Event,Player.Get(),Record.bUsed,Last,UI?UI->GetFloorNumber():0,Record.DialogueRandom,Record.SpokenRules);
	}
	return FText::GetEmpty();
}
void UARFacilityServiceComponent::Say(FName Event)
{
	const FText Next=PickDialogue(Event);
	if (!Next.IsEmpty() || Event==FName(TEXT("열기"))) Line=Next;
}
void UARFacilityServiceComponent::Persist()
{
	UARMapActorContextComponent* C=nullptr; if (auto* M=Map(C); M && C && M->CanUseMapContext(C->Context))
	{ FARMapFailure F; if (!M->RecordActorStateChanged(C->Context,F)) UE_LOG(LogTemp,Warning,TEXT("NPC 상태 기록 보류: %s"),*F.Message.ToString()); }
}
FARAcquisitionResult UARFacilityServiceComponent::Finish(FARAcquisitionResult R,FName Event)
{
	Last=R; if (!R.bOutcomeKnown) Record.bUncertain=true;
	if (R.IsSuccess() && R.Message.IsEmpty()) R.Message=Last.Message=FText::FromString(TEXT("이용을 완료했습니다."));
	Say(R.IsSuccess()?Event:FName(TEXT("실패")));
	{ TGuardValue<bool> Publishing(bPublishing,true); Persist(); }
	OnChanged.Broadcast(); return R;
}
bool UARFacilityServiceComponent::AllocateOffers(const FARFacilitySettings& Settings,FRandomStream& Random,TArray<FARShopOffer>& Offers,FText& Error)
{
	auto Fail=[&](const TCHAR* S){Error=FText::FromString(S); return false;};
	TSet<FName> Ids; int64 Minimum=0; TArray<int32> Counts; Counts.Init(0,Settings.Groups.Num());
	TMap<FName,int32> SetMinimum; TSet<FName> SetUsed;
	TMap<FName,FARShopCountLimit> Limits; TMap<FName,int32> LimitCounts; int64 LimitMinimum=0;
	for (const auto& L:Settings.CountLimits)
	{
		if (L.Id.IsNone() || Limits.Contains(L.Id) || L.Minimum<0 || L.Maximum<L.Minimum) return Fail(TEXT("종류별 진열 수 제한의 식별자와 최소·최대 수를 확인하세요."));
		Limits.Add(L.Id,L); LimitCounts.Add(L.Id,0); LimitMinimum+=L.Minimum;
	}
	if (LimitMinimum>Settings.OfferCount) return Fail(TEXT("종류별 최소 진열 수 합계가 진열 수보다 큽니다."));
	for (const auto& G:Settings.Groups)
	{
		if (G.Id.IsNone() || Ids.Contains(G.Id) || !FMath::IsFinite(G.Weight) || G.Weight<0 || G.Minimum<0 || G.Maximum<G.Minimum || G.Maximum>64 || G.Price.Minimum<0 || G.Price.Maximum<G.Price.Minimum) return Fail(TEXT("그룹 ID/가중치/최소·최대 수/가격을 확인하세요."));
		FText Why; if (G.Kind==EARShopProduct::Relic && !UARAcquisitionLibrary::ValidateTagFilter(G.RelicFilter,Why)) { Error=Why; return false; }
		if (G.Kind==EARShopProduct::Relic && G.RelicFilter.TypeFilter!=ARGameplayTags::Item_Type_PassiveRelic && G.RelicFilter.TypeFilter!=ARGameplayTags::Item_Type_ActiveRelic) return Fail(TEXT("상점 유물은 패시브 또는 액티브 종류로 설정하세요."));
		if (!G.CountGroupId.IsNone() && !Limits.Contains(G.CountGroupId)) return Fail(TEXT("그룹의 진열 수 제한 묶음이 종류별 진열 수 제한 목록에 없습니다."));
		Ids.Add(G.Id);
		if (!G.ExclusiveGroupId.IsNone())
		{
			if (G.Minimum>1) return Fail(TEXT("한 칸 공유 묶음 그룹의 최소 상품 수는 0 또는 1이어야 합니다."));
			int32& SetMin=SetMinimum.FindOrAdd(G.ExclusiveGroupId); if (G.Minimum>SetMin) { Minimum+=G.Minimum-SetMin; SetMin=G.Minimum; }
		}
		else Minimum+=G.Minimum;
		if (Minimum>Settings.OfferCount) return Fail(TEXT("최소 상품 수 합계가 진열 수보다 큽니다."));
	}
	Offers.Reset();
	auto Add=[&](int32 Index)
	{
		const auto& G=Settings.Groups[Index];
		auto& O=Offers.AddDefaulted_GetRef(); O.Id=FGuid::NewGuid(); O.GroupId=G.Id; ++Counts[Index];
		if (!G.ExclusiveGroupId.IsNone()) SetUsed.Add(G.ExclusiveGroupId);
		if (!G.CountGroupId.IsNone()) ++LimitCounts[G.CountGroupId];
	};
	auto Available=[&](int32 Index)
	{
		const auto& G=Settings.Groups[Index];
		if (Counts[Index]>=G.Maximum || G.Weight<=0) return false;
		if (!G.ExclusiveGroupId.IsNone() && SetUsed.Contains(G.ExclusiveGroupId)) return false;
		return G.CountGroupId.IsNone() || LimitCounts[G.CountGroupId]<Limits[G.CountGroupId].Maximum;
	};
	auto PickFrom=[&](TFunctionRef<bool(int32)> Filter)
	{
		TArray<int32> Members; TArray<double> Weights;
		for (int32 I=0;I<Settings.Groups.Num();++I) if (Filter(I) && Available(I)) { Members.Add(I); Weights.Add(Settings.Groups[I].Weight); }
		const int32 Pick=UARAcquisitionLibrary::SelectWeighted(Weights,Random);
		if (!Members.IsValidIndex(Pick)) return false;
		Add(Members[Pick]); return true;
	};
	// 1) group minimums, 2) one guaranteed offer per shared slot, 3) count-limit minimums, 4) the rest by weight.
	for (int32 I=0;I<Settings.Groups.Num();++I) if (Settings.Groups[I].ExclusiveGroupId.IsNone()) for (int32 N=0;N<Settings.Groups[I].Minimum;++N) Add(I);
	for (const auto& Pair:SetMinimum)
		if (Pair.Value>0 && !SetUsed.Contains(Pair.Key) && !PickFrom([&](int32 I){return Settings.Groups[I].ExclusiveGroupId==Pair.Key;}))
			return Fail(TEXT("한 칸 공유 묶음에 가중치가 있는 그룹이 없습니다."));
	for (const auto& L:Settings.CountLimits)
		while (LimitCounts[L.Id]<L.Minimum && Offers.Num()<Settings.OfferCount)
			if (!PickFrom([&](int32 I){return Settings.Groups[I].CountGroupId==L.Id;})) return Fail(TEXT("종류별 최소 진열 수를 채울 그룹이 부족합니다."));
	while (Offers.Num()<Settings.OfferCount)
		if (!PickFrom([](int32){return true;})) return Fail(TEXT("남은 진열 칸에 배정할 가중치/최대 수가 부족합니다."));
	for (const auto& L:Settings.CountLimits)
		if (LimitCounts[L.Id]<L.Minimum || LimitCounts[L.Id]>L.Maximum) return Fail(TEXT("종류별 진열 수 제한을 지킬 수 없는 설정입니다."));
	return true;
}
bool UARFacilityServiceComponent::InitializeStock(FText& Error)
{
	auto Fail=[&](const TCHAR* S){Error=FText::FromString(S); return false;};
	if (Settings.OfferCount<0 || Settings.OfferCount>64 || Settings.RerollBase<0 || Settings.RerollStep<0) return Fail(TEXT("상품 수 또는 리롤 비용을 확인하세요."));
	if (Settings.Groups.IsEmpty()) { Record.Offers.Reset(); Record.bInitialized=true; return true; }
	TArray<FARShopOffer> Offers; FRandomStream Random=Record.Random;
	if (!AllocateOffers(Settings,Random,Offers,Error)) return false;
	for (auto& O:Offers) RollOffer(O,Offers,Random);
	// Group allocation is fixed; shuffle only the initial display order.
	for (int32 I=Offers.Num()-1;I>0;--I) Offers.Swap(I,Random.RandRange(0,I));
	Record.Offers=MoveTemp(Offers); Record.Random=Random; Record.bInitialized=true; return true;
}
void UARFacilityServiceComponent::RollOffer(FARShopOffer& O,const TArray<FARShopOffer>& Others,FRandomStream& Random) const
{
	const auto* G=Group(O.GroupId); O.bEmpty=true; O.Reward={}; if (!G) return;
	UARAcquisitionLibrary::RollMoney(G->Price,Random,O.Price);
	if (G->Kind==EARShopProduct::Relic)
	{
		TArray<UARItemDefinition*> Excluded; for (const auto& Other:Others) if (Other.Id!=O.Id && !Other.bEmpty && Other.Reward.Relic) Excluded.Add(Other.Reward.Relic);
		const auto Candidates=UARAcquisitionLibrary::FindEligibleRelics(Player.Get(),G->RelicFilter,Excluded);
		if (!Candidates.IsEmpty()) { O.Reward.Kind=EARRewardKind::Relic; O.Reward.Relic=Candidates[Random.RandRange(0,Candidates.Num()-1)]; O.bEmpty=false; }
	}
	else
	{
		const bool Duplicate=Others.ContainsByPredicate([&](const auto& Other){return Other.Id!=O.Id && !Other.bEmpty && Other.GroupId==O.GroupId;});
		if (!Duplicate) O.bEmpty=(G->Kind==EARShopProduct::RandomStat && G->Stats.IsEmpty()) || (G->Kind==EARShopProduct::Chest && G->ChestClass.IsNull());
	}
	O.Reward.CardId=O.Id; O.Reward.Revision=O.Revision; O.Reward.GroupId=O.GroupId;
}
int32 UARFacilityServiceComponent::RerollPrice() const
{ return int32(FMath::Clamp<int64>(int64(Settings.RerollBase)+int64(Record.Rerolls)*Settings.RerollStep,0,MAX_int32)); }
bool UARFacilityServiceComponent::CanBuy(FGuid Id,FText& Reason) const
{
	Reason=FText::GetEmpty(); auto Fail=[&](const TCHAR* S){Reason=FText::FromString(S); return false;};
	const auto* O=Record.Offers.FindByPredicate([&](const auto& E){return E.Id==Id;});
	if (!O || O->bEmpty) return Fail(TEXT("후보 없음"));
	if (O->bSold) return Fail(TEXT("품절"));
	if (!Player.IsValid() || Record.bUncertain || !bActive) return Fail(TEXT("이용 불가"));
	const auto* G=Group(O->GroupId); if (!G) return Fail(TEXT("설정 오류"));
	const auto* L=Player->GetLoadoutComponent();
	if (O->Reward.Relic)
	{
		const auto Owned=L->GetLoadoutInventory();
		if (Owned.ContainsByPredicate([&](const auto& I){return I.Definition==O->Reward.Relic;})) return Fail(TEXT("이미 보유한 유물"));
		if (O->Reward.Relic->GetItemKind()==EARLoadoutItemKind::PassiveRelic && Player->GetMaxPassiveRelicCount()>=0 && L->GetPassiveRelicCount()>=Player->GetMaxPassiveRelicCount()) return Fail(TEXT("패시브 슬롯이 가득 찼습니다"));
		if (O->Reward.Relic->GetItemKind()==EARLoadoutItemKind::ActiveRelic && Owned.FilterByPredicate([](const auto& I){return I.Kind==EARLoadoutItemKind::ActiveRelic;}).Num()>=L->MaxActiveRelics) return Fail(TEXT("액티브 슬롯이 가득 찼습니다"));
	}
	if (G->Kind==EARShopProduct::Removal && L->GetPassiveRelicCount()==0) return Fail(TEXT("제거할 패시브가 없습니다"));
	if (Player->GetAcquisitionComponent()->GetMoney()<O->Price) return Fail(TEXT("골드가 부족합니다"));
	return true;
}
FARAcquisitionResult UARFacilityServiceComponent::Buy(FGuid Id,int32 Revision,FGuid Target)
{
	if (!ValidateSession() || Kind!=EARFacilityType::Shop) return Reject(TEXT("InvalidSession"),TEXT("현재 상점 화면을 확인하세요."));
	auto* Offer=Record.Offers.FindByPredicate([&](const auto& O){return O.Id==Id;});
	LastPayout=-1;
	if (!Offer || Offer->Revision!=Revision) return Finish(Reject(TEXT("StaleOffer"),TEXT("변경된 상품입니다. 다시 선택하세요.")),NAME_None);
	FText Reason; if (!CanBuy(Id,Reason))
	{
		auto R=Reject(Player->GetAcquisitionComponent()->GetMoney()<Offer->Price?FName(TEXT("NotEnoughMoney")):FName(TEXT("Unavailable")),TEXT("구매할 수 없습니다."));
		R.Message=Reason; return Finish(R,NAME_None);
	}
	const FARShopOffer Copy=*Offer; const auto* G=Group(Copy.GroupId); if (!G) return Reject(TEXT("InvalidGroup"),TEXT("그룹이 없습니다."));
	TGuardValue<bool> Guard(bProcessing,true); TStrongObjectPtr<UARFacilityServiceComponent> Keep(this); TStrongObjectPtr<AARPlayerCharacter> P(Player.Get());
	auto* A=P->GetAcquisitionComponent(); FARAcquisitionResult R; FRandomStream Random=Record.Random; FARResolvedReward Reward=Copy.Reward;
	if (G->Kind==EARShopProduct::Removal) R=A->ExecuteRelicRemoval(Target,EARLoadoutItemKind::PassiveRelic,Copy.Price,FGuid::NewGuid());
	else if (G->Kind==EARShopProduct::Chest)
	{
		UClass* Class=G->ChestClass.LoadSynchronous(); UARMapActorContextComponent* C=nullptr; auto* M=Map(C);
		if (!Class || (!Class->IsChildOf(AARRewardChest::StaticClass()) && !Class->IsChildOf(AARChestSelector::StaticClass())) || !M || !C) return Finish(Reject(TEXT("InvalidChest"),TEXT("상자 BP와 원래 방 등록을 확인하세요.")),NAME_None);
		FVector At=P->GetActorLocation()+FVector(100,0,0); FHitResult Hit;
		FCollisionQueryParams Query; Query.AddIgnoredActor(P.Get()); Query.AddIgnoredActor(GetOwner());
		if (GetWorld()->LineTraceSingleByChannel(Hit,P->GetActorLocation(),At,ECC_Visibility,Query)) return Finish(Reject(TEXT("BlockedPlacement"),TEXT("상자를 놓을 주변 공간이 부족합니다.")),NAME_None);
		FActorSpawnParameters Params; Params.Owner=M->GetCurrentHost()?M->GetCurrentHost()->GetOwner():nullptr; Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* Chest=GetWorld()->SpawnActor<AActor>(Class,At,FRotator::ZeroRotator,Params);
		if (!IsValid(Chest)) return Finish(Reject(TEXT("SpawnFailed"),TEXT("상자를 생성하지 못했습니다.")),NAME_None);
		FARMapFailure Failure; const FName Key(*(C->LogicalId.ToString()+TEXT("/PurchasedChest/")+Id.ToString()));
		// Environment lifetime participates in generic dynamic restoration; it is still a reward chest.
		if (!M->RegisterRoomActor(C->Context,Chest,Key,EARMapActorRole::Environment,true,Failure)) { Chest->Destroy(); return Finish(Reject(TEXT("RegistrationFailed"),TEXT("상자 방 등록에 실패했습니다.")),NAME_None); }
		Reward.Kind=EARRewardKind::Gold; Reward.Gold=0; R=A->ExecuteReward(Reward,Copy.Price,FGuid::NewGuid());
		if (!R.IsSuccess()) { FARMapFailure Undo; if (!M->UnregisterRoomActor(C->Context,Chest,Key,nullptr,Undo)) R.bOutcomeKnown=false; Chest->Destroy(); }
	}
	else
	{
		if (G->Kind==EARShopProduct::RandomStat) { Reward.Kind=EARRewardKind::Stat; Reward.Stat=G->Stats[Random.RandRange(0,G->Stats.Num()-1)]; }
		if (G->Kind==EARShopProduct::RandomGold)
		{
			Reward.Kind=EARRewardKind::Gold;
			if (!UARAcquisitionLibrary::RollMoney(G->Gold,Random,Reward.Gold)) return Finish(Reject(TEXT("InvalidGold"),TEXT("골드 범위를 확인하세요.")),NAME_None);
		}
		R=A->ExecuteReward(Reward,Copy.Price,FGuid::NewGuid());
		// Gamble (0.10.0.7): the UI shows the paid-out amount as a rising number.
		if (G->Kind==EARShopProduct::RandomGold && R.IsSuccess())
		{
			LastPayout=Reward.Gold;
			R.Message=FText::FromString(FString::Printf(TEXT("도박 결과 %d 골드를 받았습니다. (가격 %d 골드)"),Reward.Gold,Copy.Price));
		}
	}
	if (R.IsSuccess()) { Record.Random=Random; if (auto* Current=Record.Offers.FindByPredicate([&](const auto& O){return O.Id==Id;})) { Current->bSold=true; ++Current->Revision; } }
	if (R.IsSuccess()) if (auto* Rules=GetWorld()?GetWorld()->GetSubsystem<UARRelicRuleSubsystem>():nullptr) Rules->NotifyMerchantSpend(Copy.Price,Copy.Reward.Relic);  // 0.10.0.7 S13 N228
	return Finish(R,TEXT("구매성공"));
}
FARAcquisitionResult UARFacilityServiceComponent::Reroll(int32 ExpectedRerolls)
{
	if (!ValidateSession() || Kind!=EARFacilityType::Shop) return Reject(TEXT("InvalidSession"),TEXT("현재 상점을 확인하세요."));
	if (ExpectedRerolls!=Record.Rerolls) return Finish(Reject(TEXT("StaleReroll"),TEXT("이미 처리된 리롤입니다. 새 비용을 확인하세요.")),NAME_None);
	if (Record.Rerolls==MAX_int32) return Finish(Reject(TEXT("RerollLimit"),TEXT("리롤 기록 한도입니다.")),NAME_None);
	TGuardValue<bool> Guard(bProcessing,true); TStrongObjectPtr<UARFacilityServiceComponent> Keep(this); TStrongObjectPtr<AARPlayerCharacter> P(Player.Get());
	auto Next=Record.Offers; auto Random=Record.Random;
	for (auto& O:Next) if (!O.bSold) { O.bEmpty=true; O.Reward={}; }
	for (auto& O:Next) if (!O.bSold)
	{
		if (O.Revision==MAX_int32) return Finish(Reject(TEXT("RevisionLimit"),TEXT("상품 기록 한도입니다.")),NAME_None);
		++O.Revision; RollOffer(O,Next,Random);
	}
	FARResolvedReward Empty; Empty.Kind=EARRewardKind::Gold;
	auto R=Player->GetAcquisitionComponent()->ExecuteReward(Empty,RerollPrice(),FGuid::NewGuid());
	const int32 PaidReroll=RerollPrice();
	if (R.IsSuccess()) { Record.Offers=MoveTemp(Next); Record.Random=Random; ++Record.Rerolls; }
	if (R.IsSuccess()) if (auto* Rules=GetWorld()?GetWorld()->GetSubsystem<UARRelicRuleSubsystem>():nullptr) Rules->NotifyMerchantSpend(PaidReroll,nullptr);  // 0.10.0.7 S13 N228
	return Finish(R,TEXT("리롤성공"));
}
FARAcquisitionResult UARFacilityServiceComponent::Evolve(UARItemDefinition* Candidate)
{
	if (!ValidateSession() || Kind!=EARFacilityType::Evolution || Record.bUsed) return Reject(TEXT("Unavailable"),TEXT("이 진화 NPC는 이미 이용했거나 현재 사용할 수 없습니다."));
	TGuardValue<bool> Guard(bProcessing,true); TStrongObjectPtr<UARFacilityServiceComponent> Keep(this); TStrongObjectPtr<AARPlayerCharacter> P(Player.Get());
	auto R=Player->GetAcquisitionComponent()->ExecuteEvolution(Candidate,FGuid::NewGuid());
	if (R.IsSuccess()) { Record.bUsed=true; Record.bEvolved=true; } return Finish(R,TEXT("진화성공"));
}
bool UARFacilityServiceComponent::CanGift() const
{
	if (!Player.IsValid() || Record.bUsed) return false;
	const auto H=Player->GetUIManagerComponent()->GetHUDSnapshot();
	return H.Health.Current>=H.Health.Maximum && Player->GetLoadoutComponent()->GetPassiveRelicCount()==0;
}

int32 UARFacilityServiceComponent::CalculateShrinePrice(const FARFacilitySettings& V,int32 Uses)
{
	if (Uses<=0) return 0;
	int64 Price=int64(FMath::Max(0,V.ShrineRepeatPrice))+int64(FMath::Max(0,V.ShrineRepeatPriceStep))*int64(Uses-1);
	if (V.ShrineRepeatPriceMax>0) Price=FMath::Min<int64>(Price,V.ShrineRepeatPriceMax);
	return int32(FMath::Clamp<int64>(Price,0,MAX_int32));
}
bool UARFacilityServiceComponent::CanAffordShrineService() const
{
	return Player.IsValid() && Player->GetAcquisitionComponent()->GetMoney() >= GetShrinePrice();
}
float UARFacilityServiceComponent::GetExpectedHealthRecovery() const
{
	return Player.IsValid() ? Player->GetAcquisitionComponent()->PreviewHealing(Settings.HealMode, Settings.HealAmount) : 0.0f;
}

bool UARFacilityServiceComponent::NeedsHealing() const
{
	if (!Player.IsValid()) return false;
	const auto H=Player->GetUIManagerComponent()->GetHUDSnapshot();
	return GetExpectedHealthRecovery() > 0.0f || H.Mana.Current<H.Mana.Maximum || H.Stamina.Current<H.Stamina.Maximum;
}
FARAcquisitionResult UARFacilityServiceComponent::Heal()
{
	if (!ValidateSession() || Kind!=EARFacilityType::Shrine) return Reject(TEXT("Unavailable"),TEXT("현재 성소를 이용할 수 없습니다."));
	if (!NeedsHealing()) return Reject(TEXT("NoHealingNeeded"),TEXT("회복할 자원이 없습니다."));
	TGuardValue<bool> Guard(bProcessing,true); TStrongObjectPtr<UARFacilityServiceComponent> Keep(this); TStrongObjectPtr<AARPlayerCharacter> P(Player.Get());
	return FinishShrineUse(P->GetAcquisitionComponent()->ExecuteHealing(Settings.HealMode,Settings.HealAmount,GetShrinePrice(),FGuid::NewGuid()),TEXT("회복성공"));
}
FARAcquisitionResult UARFacilityServiceComponent::RemovePassive(FGuid Target)
{
	if (!ValidateSession() || Kind!=EARFacilityType::Shrine) return Reject(TEXT("Unavailable"),TEXT("현재 성소를 이용할 수 없습니다."));
	TGuardValue<bool> Guard(bProcessing,true); TStrongObjectPtr<UARFacilityServiceComponent> Keep(this); TStrongObjectPtr<AARPlayerCharacter> P(Player.Get());
	return FinishShrineUse(P->GetAcquisitionComponent()->ExecuteRelicRemoval(Target,EARLoadoutItemKind::PassiveRelic,GetShrinePrice(),FGuid::NewGuid()),TEXT("제거성공"));
}
FARAcquisitionResult UARFacilityServiceComponent::Gift()
{
	if (!ValidateSession() || Kind!=EARFacilityType::Shrine) return Reject(TEXT("Unavailable"),TEXT("현재 성소를 이용할 수 없습니다."));
	if (Record.bUsed) return Reject(TEXT("Unavailable"),TEXT("이번 성소의 무료 이용을 이미 마쳤습니다."));
	if (!CanGift()) return Reject(TEXT("Unavailable"),TEXT("최대 체력이고 패시브가 없을 때만 선물을 받습니다."));
	TGuardValue<bool> Guard(bProcessing,true); TStrongObjectPtr<UARFacilityServiceComponent> Keep(this); TStrongObjectPtr<AARPlayerCharacter> P(Player.Get());
	FARResolvedReward Reward; Reward.Kind=EARRewardKind::Gold; Reward.Gold=GetShrineGiftGold();
	return FinishShrineUse(P->GetAcquisitionComponent()->ExecuteReward(Reward,0,FGuid::NewGuid()),TEXT("선물성공"));
}

FARAcquisitionResult UARFacilityServiceComponent::FinishShrineUse(FARAcquisitionResult Result,FName Event)
{
	if (Result.IsSuccess())
	{
		const int32 Uses=FMath::Max(Record.ShrineUses,Record.bUsed?1:0);
		Record.ShrineUses=Uses==MAX_int32?Uses:Uses+1; Record.bUsed=true;
		Record.ShrineRevision=Record.ShrineRevision==MAX_int32 ? 0 : Record.ShrineRevision+1;
	}
	return Finish(Result,Event);
}
bool UARFacilityServiceComponent::Capture(UObject* Outer,UARMapActorState*& State)
{
	if (!Outer || (bProcessing && !bPublishing)) return false;
	auto* Saved=NewObject<UARFacilityState>(Outer); Saved->Settings=Settings; Saved->Record=Record; Saved->Last=Last; Saved->Line=Line; Saved->Transform=GetOwner()->GetActorTransform(); State=Saved; return true;
}
bool UARFacilityServiceComponent::Restore(UARMapActorState* State)
{
	const auto* Saved=Cast<UARFacilityState>(State); if (!Saved || Saved->Version!=1 || bProcessing) return false;
	Close(); Settings=Saved->Settings; Record=Saved->Record; Last=Saved->Last; Line=Saved->Line; PrepareAssets(); return true;
}
