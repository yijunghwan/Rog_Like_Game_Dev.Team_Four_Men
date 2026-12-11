#include "Acquisition/ARRunUIWidget.h"

#include "Acquisition/ARFacilityServiceComponent.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Components/Button.h"
#include "Engine/Texture2D.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Relics/ARRelicPresentation.h"

namespace
{
FName ShopIconKey(const TCHAR* Prefix,FGuid Id)
{
	return FName(*(FString(Prefix)+Id.ToString()));
}

bool ReadIconRect(const UWidget* Icon,FVector2D& Position,FVector2D& Size)
{
	if (!Icon || !Icon->IsVisible()) return false;
	const FGeometry& Geometry=Icon->GetCachedGeometry();
	if (Geometry.GetAbsoluteSize().GetMin()<=1.) return false;
	Position=Geometry.GetAbsolutePosition();
	Size=Geometry.GetAbsoluteSize();
	return true;
}
}

void UARRunUIWidget::BuyShopOffer(FGuid Id,int32 Revision,FGuid Target)
{
	const auto Record=Facility->GetRecord();
	const auto* Offer=Record.Offers.FindByPredicate([Id](const auto& Item) { return Item.Id==Id; });
	const auto* Group=Offer?Facility->Settings.Groups.FindByPredicate([Offer](const auto& Item) { return Item.Id==Offer->GroupId; }):nullptr;
	const auto* Relic=Offer?Offer->Reward.Relic.Get():nullptr;
	const bool bPassive=Relic&&Relic->GetItemKind()==EARLoadoutItemKind::PassiveRelic;
	const bool bPaid=Offer&&Offer->Price>0;
	FShopFeedback Feedback;
	Feedback.OfferId=Id;
	Feedback.Icon=Relic?Relic->Icon.LoadSynchronous():Group?Group->Icon.LoadSynchronous():nullptr;
	const FName TileKey=ShopIconKey(TEXT("OfferIcon_"),Id);
	if (!bRemoving)
	{
		const auto* Start=bPassive?FacilityValues.FindRef(TEXT("OfferIcon")).Get():nullptr;
		if (!ReadIconRect(Start,Feedback.From,Feedback.Size))
			ReadIconRect(FacilityValues.FindRef(TileKey).Get(),Feedback.From,Feedback.Size);
	}

	const FARAcquisitionResult Result=Facility->Buy(Id,Revision,Target);
	ShowResult(Result);
	if (!Result.IsSuccess() || !Result.bOutcomeKnown) return;
	if (auto* Buy=Cast<UButton>(FacilityValues.FindRef(TEXT("Buy")).Get())) Buy->SetIsEnabled(false);
	if (bRemoving)
	{
		bRemoving=false;
		RemovalTarget.Invalidate();
	}
	if (!bPaid || !Feedback.Icon.IsValid() || !GetWorld() || !IsInViewport()) return;
	if (bPassive)
	{
		if (const auto* Player=Connection?Connection->Player():nullptr)
		{
			const auto Inventory=Player->GetLoadoutComponent()->GetLoadoutInventory();
			if (const auto* Added=Inventory.FindByPredicate([Relic](const auto& Item) { return Item.Definition==Relic; }))
			{
				Feedback.OwnedId=Added->InstanceId;
				const int32 Found=Connection->GetPassiveOrder().IndexOfByKey(Feedback.OwnedId);
				if (Found!=INDEX_NONE) ShopPassivePage=Found/ShopPassiveSlotsPerPage;
			}
		}
	}
	Feedback.QueuedAt=GetWorld()->GetRealTimeSeconds();
	PendingShopFeedback.Add(Feedback);
}

void UARRunUIWidget::TickShopFeedback()
{
	ActiveShopFeedback.RemoveAll([](const auto& Icon) { return !Icon.IsValid() || !Icon->IsInViewport(); });
	if (PendingShopFeedback.IsEmpty()) return;
	auto* World=GetWorld();
	auto* Presentation=World?World->GetSubsystem<UARRelicPresentationSubsystem>():nullptr;
	if (!Presentation || !Facility || bInventory || !IsInViewport())
	{
		ClearShopFeedback();
		return;
	}

	const double Now=World->GetRealTimeSeconds();
	for (int32 Index=0;Index<PendingShopFeedback.Num();)
	{
		auto& Feedback=PendingShopFeedback[Index];
		FVector2D TilePosition=FVector2D::ZeroVector,TileSize=FVector2D::ZeroVector;
		const auto* OfferWidget=FacilityValues.FindRef(ShopIconKey(TEXT("OfferIcon_"),Feedback.OfferId)).Get();
		const bool bTileReady=ReadIconRect(OfferWidget,TilePosition,TileSize);
		FVector2D Destination=FVector2D::ZeroVector,DestinationSize=FVector2D::ZeroVector;
		const auto* OwnedWidget=FacilityValues.FindRef(ShopIconKey(TEXT("OwnedIcon_"),Feedback.OwnedId)).Get();
		const bool bHasDestination=Feedback.OwnedId.IsValid() && ReadIconRect(OwnedWidget,Destination,DestinationSize);
		const bool bHasSource=Feedback.Size.GetMin()>1. || bTileReady;
		const bool bWaitForLayout=!bTileReady || (Feedback.OwnedId.IsValid() && !bHasDestination);
		if (bWaitForLayout && Now-Feedback.QueuedAt<.20)
		{
			++Index;
			continue;
		}
		if (bHasSource)
		{
			const FVector2D From=bHasDestination&&Feedback.Size.GetMin()>1.?Feedback.From:bTileReady?TilePosition:Feedback.From;
			const FVector2D FromSize=bHasDestination&&Feedback.Size.GetMin()>1.?Feedback.Size:bTileReady?TileSize:Feedback.Size;
			if (auto* Animation=Presentation->FlyIcon(Feedback.Icon.Get(),From,FromSize,
				bHasDestination?Destination:From,bHasDestination?DestinationSize:FromSize,!bHasDestination))
				ActiveShopFeedback.Add(Animation);
		}
		PendingShopFeedback.RemoveAt(Index);
	}
}

void UARRunUIWidget::ClearShopFeedback()
{
	PendingShopFeedback.Reset();
	for (const auto& Icon:ActiveShopFeedback) if (Icon.IsValid()) Icon->RemoveFromParent();
	ActiveShopFeedback.Reset();
}
