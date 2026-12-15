#include "Relics/ARRelicPresentation.h"
#include "Acquisition/ARRunDescription.h"
#include "Acquisition/ARRunUIWidget.h"
#include "Acquisition/ARRunDesignerView.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARFacilityServiceComponent.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARRunRichText.h"
#include "Acquisition/ARRunTooltip.h"
#include "ARRunUIPrimitives.h"
#include "Components/Image.h"
#include "Components/ScaleBox.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Button.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"

namespace ARFacilityViewPrivate
{
FName OfferKey(const TCHAR* Prefix,FGuid Id) { return FName(*(FString(Prefix)+Id.ToString())); }
FText ShopStatus(const FARShopOffer& Offer,bool bBuyable,const FText& Reason)
{
	if (Offer.bSold) return NSLOCTEXT("ARRunUI","ShopSold","품절");
	if (Offer.bEmpty) return NSLOCTEXT("ARRunUI","ShopEmpty","후보 없음");
	if (bBuyable) return NSLOCTEXT("ARRunUI","ShopBuyable","구매 가능");
	if (Reason.ToString()==TEXT("골드가 부족합니다")) return NSLOCTEXT("ARRunUI","ShopLowGold","골드 부족");
	if (Reason.ToString().Contains(TEXT("슬롯이 가득"))) return NSLOCTEXT("ARRunUI","ShopFull","슬롯 부족");
	if (Reason.ToString()==TEXT("이미 보유한 유물")) return NSLOCTEXT("ARRunUI","ShopOwned","보유 중");
	return NSLOCTEXT("ARRunUI","ShopBlocked","구매 불가");
}
void Visible(UWidget* Widget,bool Show)
{
	const auto Next=Show?ESlateVisibility::Visible:ESlateVisibility::Collapsed;
	if (Widget && Widget->GetVisibility()!=Next) Widget->SetVisibility(Next);
}
}

void UARRunUIWidget::ResetFacilityView()
{
	FacilityViewKey.Reset(); FacilityValues.Reset(); FacilityTexts.Reset();
}

FString UARRunUIWidget::FacilityStructureKey() const
{
	if (!Facility || !Connection || !Connection->Player() || bInventory) return {};
	auto* Loadout=Connection->Player()->GetLoadoutComponent();
	FString Key=FString::Printf(TEXT("%s:%d:%d:%s"),*Facility->GetPathName(),int32(Facility->GetKind()),bRemoving,*GetPathNameSafe(Style));
	// Ownership and order affect the number/type of slots, not just their labels.
	for (const auto& Item:Loadout->GetLoadoutInventory()) Key+=TEXT("|")+Item.InstanceId.ToString()+TEXT(":")+GetPathNameSafe(Item.Definition);
	for (const auto& Id:Connection->GetPassiveOrder()) Key+=TEXT("|")+Id.ToString();
	if (Facility->GetKind()==EARFacilityType::Shop)
	{
		const int32 LastPage=FMath::Max(0,Connection->GetPassiveOrder().Num()-1)/ShopPassiveSlotsPerPage;
		Key+=FString::Printf(TEXT("|page:%d"),FMath::Clamp(ShopPassivePage,0,LastPage));
		for (const auto& Offer:Facility->GetRecord().Offers) Key+=TEXT("|")+Offer.Id.ToString()+TEXT(":")+Offer.GroupId.ToString();
	}
	if (Facility->GetKind()==EARFacilityType::Evolution)
		for (const auto& Candidate:Loadout->GetWeaponEvolutionPreview().Candidates) Key+=TEXT("|")+Candidate.ToSoftObjectPath().ToString();
	return Key;
}

void UARRunUIWidget::ArrangeShopOffer(UCanvasPanel* Content,UTextBlock* Name,UTextBlock* Price,FGuid Id)
{
	if (!Content || !Name || !Price) return;
	// 0.10.0.7 3x3 cell (74x51): icon top-left, price and status to its right, name below over two lines.
	for (UWidget* Child:Content->GetAllChildren())
		if (Child && (Child->IsA<UImage>() || Child->IsA<UScaleBox>()))  // designer cells wrap the icon in a ScaleBox
			if (auto* IconSlot=Cast<UCanvasPanelSlot>(Child->Slot))
			{
				IconSlot->SetPosition({3,1});
				IconSlot->SetSize({ShopOfferIconSize,ShopOfferIconSize});
				break;
			}
	if (auto* NameSlot=Cast<UCanvasPanelSlot>(Name->Slot))
	{
		NameSlot->SetPosition({3,25});
		NameSlot->SetSize({ShopOfferWidth-6,25});
	}
	Name->SetJustification(ETextJustify::Left);
	Name->SetAutoWrapText(true);
	Name->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
	if (auto* PriceSlot=Cast<UCanvasPanelSlot>(Price->Slot))
	{
		PriceSlot->SetPosition({28,2});
		PriceSlot->SetSize({ShopOfferWidth-29,12});
	}
	Price->SetJustification(ETextJustify::Left);
	Price->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
	auto* Status=ARRunPixelUI::Label(WidgetTree,Style,Content,{28,13},{ShopOfferWidth-29,12},FText::GetEmpty(),
		Style?Style->SmallSize:9,ETextJustify::Left);
	Status->SetTextOverflowPolicy(ETextOverflowPolicy::Clip);  // "구매 가능" fits the 3x3 cell without an ellipsis
	Status->SetVisibility(ESlateVisibility::HitTestInvisible);
	FacilityValues.Add(ARFacilityViewPrivate::OfferKey(TEXT("OfferStatus_"),Id),Status);
}

TArray<FGuid> UARRunUIWidget::VisibleShopPassives()
{
	const auto Order=Connection->GetPassiveOrder();
	ShopPassivePageCount=FMath::Max(1,FMath::DivideAndRoundUp(Order.Num(),ShopPassiveSlotsPerPage));
	ShopPassivePage=FMath::Clamp(ShopPassivePage,0,ShopPassivePageCount-1);
	const int32 Start=ShopPassivePage*ShopPassiveSlotsPerPage;
	TArray<FGuid> Page;
	for (int32 Index=Start;Index<FMath::Min(Start+ShopPassiveSlotsPerPage,Order.Num());++Index) Page.Add(Order[Index]);
	return Page;
}

void UARRunUIWidget::AddShopPageButtons(UCanvasPanel* Canvas,FVector2D Position)
{
	if (!Canvas || ShopPassivePageCount<=1) return;
	auto MakeArrow=[&](const TCHAR* Label,FVector2D At,int32 Step,bool bEnabled)
	{
		auto* Arrow=ActionAt(Canvas,At,{18,16},FText::FromString(Label),EARRunUIAction::ShopPassivePage,{},Step,bEnabled);
		if (Style)
		{
			FButtonStyle Appearance;
			Appearance.SetNormal(Style->Brush(TEXT("button.normal"),true));
			Appearance.SetHovered(Style->Brush(TEXT("button.hover"),true));
			Appearance.SetPressed(Style->Brush(TEXT("button.pressed"),true));
			Appearance.SetDisabled(Style->Brush(TEXT("button.disabled"),true));
			Appearance.SetNormalPadding(FMargin(0));
			Appearance.SetPressedPadding(FMargin(0));
			Arrow->SetStyle(Appearance);
		}
	};
	MakeArrow(TEXT("‹"),Position,-1,ShopPassivePage>0);
	ARRunPixelUI::Label(WidgetTree,Style,Canvas,Position+FVector2D(20,2),{28,13},
		FText::AsCultureInvariant(FString::Printf(TEXT("%d/%d"),ShopPassivePage+1,ShopPassivePageCount)),
		Style?Style->SmallSize:9,ETextJustify::Center);
	MakeArrow(TEXT("›"),Position+FVector2D(50,0),1,ShopPassivePage+1<ShopPassivePageCount);
}

void UARRunUIWidget::PrepareLayout()
{
	// NativeTick can run during Slate Paint, after the window's prepass. New
	// children and changed text must be measured before this very first paint.
	InvalidateLayoutAndVolatility(); ForceLayoutPrepass();
}

void UARRunUIWidget::SetFacilityText(FName Key,const FText& Value)
{
	auto* Widget=FacilityValues.FindRef(Key).Get(); if (!Widget) return;
	if (const auto* Previous=FacilityTexts.Find(Key); Previous && Previous->EqualTo(Value)) return;
	FacilityTexts.Add(Key,Value);
	if (auto* RichText=Cast<UARRunRichText>(Widget))
	{
		RichText->Configure(Style,Value,0,Connection->Player());
		if (Key==TEXT("Dialogue"))
		{
			if (Message.IsEmpty()) StartFacilityReveal(RichText);
			else if (FacilityRevealText.Get()==RichText) FacilityRevealText.Reset();
		}
	}
	else
	{
		auto* Label=Cast<UTextBlock>(Widget);
		if (auto* Button=Cast<UButton>(Widget)) Label=Cast<UTextBlock>(Button->GetContent());
		if (Label && !Label->GetText().EqualTo(Value)) Label->SetText(Value);
	}
}

void UARRunUIWidget::SetFacilityAction(FName Key,const FText& Label,bool Enabled,FGuid Id,int32 Revision)
{
	auto* Button=Cast<UButton>(FacilityValues.FindRef(Key).Get()); if (!Button) return;
	SetFacilityText(Key,Label);
	if (Button->GetIsEnabled()!=Enabled) Button->SetIsEnabled(Enabled);
	for (const auto& Binding:Bindings) if (Binding && Binding->Button==Button)
	{ Binding->Id=Id; Binding->Revision=Revision; break; }
}

void UARRunUIWidget::SetFacilityImage(FName Key,UTexture2D* Texture)
{
	auto* Image=Cast<UImage>(FacilityValues.FindRef(Key).Get());
	if (!Image || Image->GetBrush().GetResourceObject()==Texture) return;
	Image->SetBrushFromTexture(Texture,UsesDesigner());
 if (UsesDesigner()) return;
	if (auto* Cell=Cast<UCanvasPanelSlot>(Image->Slot))
	{
		const FVector2D Center=Cell->GetPosition()+Cell->GetSize()*.5;
		const double Edge=Key.ToString().StartsWith(TEXT("OfferIcon_"))?28.:32.;
		FVector2D Draw(Edge,Edge);
		if (Texture && Texture->GetSizeX()>0 && Texture->GetSizeY()>0)
		{
			const FVector2D Native(Texture->GetSizeX(),Texture->GetSizeY()); Draw=Native*FMath::Min(Edge/Native.X,Edge/Native.Y);
		}
		Cell->SetPosition(Center-Draw*.5); Cell->SetSize(Draw);
	}
}

bool UARRunUIWidget::RefreshFacilityValues()
{
	using namespace ARFacilityViewPrivate;
	if (FacilityViewKey.IsEmpty() || FacilityViewKey!=FacilityStructureKey() || !FacilityValues.FindRef(TEXT("Money")).IsValid()) return false;
	CloseFacilityTooltip();
	auto* Player=Connection->Player(); const auto Record=Facility->GetRecord(); const auto& Settings=Facility->Settings;
	const auto Items=Player->GetLoadoutComponent()->GetLoadoutInventory();
	SetFacilityText(TEXT("Money"),FText::FromString(FString::Printf(TEXT("보유 %s"),*FText::AsNumber(FMath::FloorToInt64(Player->GetAcquisitionComponent()->GetMoney())).ToString())));
 if(UsesDesigner())ARRunDesigner::LeadingIcon(DesignerPage,TEXT("Money"),TEXT("FacilityGoldIcon"));
	const auto Result=Facility->GetLastResult();
	const bool Failure=!Message.IsEmpty() && (!Result.IsSuccess() || !Result.Message.EqualTo(Message));
	SetFacilityText(TEXT("Dialogue"),Failure?Message:Facility->GetLine().IsEmpty()?Message:Facility->GetLine());
	if (bRemoving)
	{
		const auto* Target=Items.FindByPredicate([&](const auto& Item){return Item.InstanceId==RemovalTarget && Item.Kind==EARLoadoutItemKind::PassiveRelic;});
		if (!Target) RemovalTarget.Invalidate();
		for (const auto& Item:Items) if (auto* Button=Cast<UButton>(FacilityValues.FindRef(OfferKey(TEXT("PassiveButton_"),Item.InstanceId)).Get()); Button && Style)
		{
			if(UsesDesigner())ARRunDesigner::Show(Button->GetTypedOuter<UUserWidget>(),TEXT("Selection"),RemovalTarget==Item.InstanceId);else{auto Appearance=Button->GetStyle(); Appearance.SetNormal(Style->Brush(RemovalTarget==Item.InstanceId?TEXT("panel.tooltip"):TEXT("panel.main"),true)); Button->SetStyle(Appearance);}
		}
		Visible(FacilityValues.FindRef(TEXT("RemovalCopy")).Get(),Target!=nullptr);
		Visible(FacilityValues.FindRef(TEXT("RemovalConfirm")).Get(),Target!=nullptr);
		Visible(FacilityValues.FindRef(TEXT("RemovalHint")).Get(),Target==nullptr);
		if (Target)
		{
			SetFacilityText(TEXT("RemovalCopy"),FText::FromString(Target->Definition->DisplayName.ToString()+TEXT(" · 파괴 후 되돌릴 수 없습니다")));
			if (Facility->GetKind()==EARFacilityType::Shrine)
			{
				const int32 Price=Facility->GetShrinePrice();
				const FText Label=FText::FromString(Price==0 ? FString(TEXT("이 유물 제거 · 무료")) : FString::Printf(TEXT("이 유물 제거 · %d 골드"),Price));
				SetFacilityAction(TEXT("RemovalConfirm"),Label,Facility->CanAffordShrineService(),Target->InstanceId,Record.ShrineRevision);
			}
			else
			{
				SetFacilityAction(TEXT("RemovalConfirm"),FText::FromString(TEXT("이 유물 제거 · 결제 확정")),!Record.bUsed,Target->InstanceId);
			}
		}
		return true;
	}
	if (Facility->GetKind()==EARFacilityType::Shop)
	{
		if (!Record.Offers.ContainsByPredicate([&](const auto& Offer){return Offer.Id==SelectedOffer;})) SelectedOffer=Record.Offers.IsEmpty()?FGuid():Record.Offers[0].Id;
		for (const auto& Offer:Record.Offers)
		{
			const auto* Group=Settings.Groups.FindByPredicate([&](const auto& G){return G.Id==Offer.GroupId;}); if (!Group) continue;
			const FText Name=Offer.Reward.Relic?Offer.Reward.Relic->DisplayName:Group->Name;
			SetFacilityText(OfferKey(TEXT("OfferName_"),Offer.Id),Offer.bEmpty?FText::FromString(TEXT("빈 칸")):Name);
			FText Reason;
			const bool bBuyable=Facility->CanBuy(Offer.Id,Reason);
			SetFacilityText(OfferKey(TEXT("OfferPrice_"),Offer.Id),Offer.bEmpty?FText::GetEmpty():FText::Format(NSLOCTEXT("ARRunUI","ShopPrice","{0}G"),FText::AsNumber(Offer.Price)));
			const FName StatusKey=OfferKey(TEXT("OfferStatus_"),Offer.Id);
			SetFacilityText(StatusKey,ShopStatus(Offer,bBuyable,Reason));
			if (auto* Label=Cast<UTextBlock>(FacilityValues.FindRef(StatusKey).Get()); Label && Style)
				Label->SetColorAndOpacity(bBuyable?Style->AccentColor:Style->TextColor);
			SetFacilityImage(OfferKey(TEXT("OfferIcon_"),Offer.Id),Offer.Reward.Relic?Offer.Reward.Relic->Icon.LoadSynchronous():Group->Icon.LoadSynchronous());
			const float Opacity=Offer.bSold?.48f:1.f;
			for (const TCHAR* Key:{TEXT("OfferIcon_"),TEXT("OfferName_")})
				if (auto* Widget=FacilityValues.FindRef(OfferKey(Key,Offer.Id)).Get()) Widget->SetRenderOpacity(Opacity);
			if (auto* Button=Cast<UButton>(FacilityValues.FindRef(OfferKey(TEXT("OfferButton_"),Offer.Id)).Get()))
			{
				if(UsesDesigner())ARRunDesigner::Show(Button->GetTypedOuter<UUserWidget>(),TEXT("Selection"),Offer.Id==SelectedOffer);else if (Style) { auto Appearance=Button->GetStyle(); Appearance.SetNormal(Style->Brush(Offer.Id==SelectedOffer?TEXT("panel.tooltip"):TEXT("panel.main"),true)); Button->SetStyle(Appearance); }
				for (const auto& Binding:Bindings) if (Binding && Binding->Button==Button) { Binding->Revision=Offer.Revision; break; }
				const FName TooltipKey=OfferKey(TEXT("OfferTip_"),Offer.Id);
				const FText Hover=FText::Format(NSLOCTEXT("ARRunUI","ShopOfferTooltip","{0}\n{1}\n{2}"),
					Name,Offer.Reward.Relic?FText::FromString(ARRunDescription::WithoutTermIcons(Offer.Reward.Relic->ShortDescription.ToString(),Style)):Group->Description,
					bBuyable?FText::Format(NSLOCTEXT("ARRunUI","ShopFullPrice","{0} 골드"),FText::AsNumber(Offer.Price)):Reason);
                const auto* Old=FacilityTexts.Find(TooltipKey);
                if (!Old || !Old->EqualTo(Hover)) { UARRunTooltip::Attach(Button,Style,Hover); FacilityTexts.Add(TooltipKey,Hover); }
				// RelicRework: tier colour on the offer cell (edges + name); tier itself is never written as text.
				if (UsesDesigner()) UARRelicPresentationLibrary::DecorateShopOffer(Button->GetTypedOuter<UUserWidget>(),Offer.bEmpty?nullptr:Offer.Reward.Relic.Get(),Style);
			}
		}
		const auto* Offer=Record.Offers.FindByPredicate([&](const auto& O){return O.Id==SelectedOffer;});
		const auto* Group=Offer?Settings.Groups.FindByPredicate([&](const auto& G){return G.Id==Offer->GroupId;}):nullptr;
		for (const auto* Key:{TEXT("OfferIcon"),TEXT("OfferTitle"),TEXT("OfferType"),TEXT("OfferScroll"),TEXT("Buy")}) Visible(FacilityValues.FindRef(Key).Get(),Offer && Group);
		if (Offer && Group)
		{
			const FText Copy=Offer->Reward.Relic?Offer->Reward.Relic->GetCombinedDescription():Group->Description;
			const auto* OldCopy=FacilityTexts.Find(TEXT("OfferCopy"));
			if (!OldCopy || !OldCopy->EqualTo(Copy)) if (auto* Scroll=Cast<UScrollBox>(FacilityValues.FindRef(TEXT("OfferScroll")).Get())) Scroll->ScrollToStart();
			SetFacilityImage(TEXT("OfferIcon"),Offer->Reward.Relic?Offer->Reward.Relic->Icon.LoadSynchronous():Group->Icon.LoadSynchronous());
			SetFacilityText(TEXT("OfferTitle"),Offer->Reward.Relic?Offer->Reward.Relic->DisplayName:Group->Name);
			// RelicRework: no shop group id (it repeated the tier as text); set relics show their set pill in this row instead.
			SetFacilityText(TEXT("OfferType"),Offer->Reward.Relic?FText::FromString(TEXT("유물")):FText::GetEmpty());
			Visible(FacilityValues.FindRef(TEXT("OfferType")).Get(),Offer->Reward.Relic!=nullptr);
			if (UsesDesigner()) UARRelicPresentationLibrary::DecorateShopDetail(DesignerPage,Offer->Reward.Relic,Connection?Connection->Player():nullptr,Style);
			SetFacilityText(TEXT("OfferCopy"),Copy);
			FText Reason; const bool Can=Facility->CanBuy(Offer->Id,Reason);
			SetFacilityAction(TEXT("Buy"),Can?FText::FromString(FString::Printf(TEXT("구매 %d 골드"),Offer->Price)):Reason,Can,Offer->Id,Offer->Revision);
			SelectedOfferRevision=Offer->Revision;
		}
		SetFacilityAction(TEXT("Reroll"),FText::FromString(FString::Printf(TEXT("상품 리롤 %d 골드"),Facility->RerollPrice())),!Record.Offers.IsEmpty(),{},Record.Rerolls);
		const FString Capacity=Player->GetMaxPassiveRelicCount()<0?TEXT("∞"):FString::FromInt(Player->GetMaxPassiveRelicCount());
		SetFacilityText(TEXT("Capacity"),FText::FromString(FString::Printf(TEXT("패시브 %d/%s"),Player->GetLoadoutComponent()->GetPassiveRelicCount(),*Capacity)));
	}
	else if (Facility->GetKind()==EARFacilityType::Evolution)
	{
		for (const auto& Candidate:FacilityCandidates)
		{
			const FName Key=FacilityValues.Contains(TEXT("Evolve"))?FName(TEXT("Evolve")):OfferKey(TEXT("Evolve_"),Candidate.Key);
			SetFacilityAction(Key,Record.bUsed?FText::FromString(TEXT("진화 이용 완료")):Key==FName(TEXT("Evolve"))?FText::FromString(TEXT("무료로 진화")):Candidate.Value->DisplayName,!Record.bUsed,Candidate.Key);
		}
	}
	else
	{
		const auto HUD=Player->GetUIManagerComponent()->GetHUDSnapshot();
		const FText Values[]={FText::FromString(FString::Printf(TEXT("체력 %.0f/%.0f"),HUD.Health.Current,HUD.Health.Maximum)),FText::FromString(FString::Printf(TEXT("마나 %.0f/%.0f"),HUD.Mana.Current,HUD.Mana.Maximum)),FText::FromString(FString::Printf(TEXT("ST %.0f/%.0f"),HUD.Stamina.Current,HUD.Stamina.Maximum))};
		for (int32 I=0;I<3;++I) SetFacilityText(FName(*FString::Printf(TEXT("Resource%d"),I)),Values[I]);
		const float Healed=Facility->GetExpectedHealthRecovery();
		const FString Formula=Settings.HealMode==EARHealthRestoreMode::Fixed?TEXT("고정 체력 회복"):Settings.HealMode==EARHealthRestoreMode::MaximumPercent?FString::Printf(TEXT("최대 체력의 %.0f%%"),Settings.HealAmount):FString::Printf(TEXT("잃은 체력의 %.0f%%"),Settings.HealAmount);
		SetFacilityText(TEXT("HealCopy"),FText::FromString(FString::Printf(TEXT("체력 %.0f 회복\n%s\n마나·스태미나 완충"),Healed,*Formula)));
		const int32 Price=Facility->GetShrinePrice();
		const FString Cost=Price==0 ? FString(TEXT("무료")) : FString::Printf(TEXT("%d 골드"),Price);
		const bool bAffordable=Facility->CanAffordShrineService();
		const bool bNeedsHealing=Facility->NeedsHealing();
		const bool bHasPassive=Player->GetLoadoutComponent()->GetPassiveRelicCount()>0;
		const bool bCanGift=Facility->CanGift();
		const FString HealLabel=bNeedsHealing ? FString::Printf(TEXT("회복 · %s"),*Cost) : FString(TEXT("회복이 필요하지 않습니다"));
		const FString RemoveLabel=bHasPassive ? FString::Printf(TEXT("대상 선택 · %s"),*Cost) : FString(TEXT("제거할 유물이 없습니다"));
		SetFacilityAction(TEXT("Heal"),FText::FromString(HealLabel),bNeedsHealing && bAffordable,{},Record.ShrineRevision);
		SetFacilityAction(TEXT("Remove"),FText::FromString(RemoveLabel),bHasPassive && bAffordable);
		Visible(FacilityValues.FindRef(TEXT("Gift")).Get(),bCanGift);
		Visible(FacilityValues.FindRef(TEXT("ShrineHint")).Get(),!bCanGift);
		SetFacilityAction(TEXT("Gift"),FText::FromString(FString::Printf(TEXT("축복의 선물 · %d 골드 받기"),Facility->GetShrineGiftGold())),bCanGift,{},Record.ShrineRevision);
		const TCHAR* Hint=Price==0 ? TEXT("이 성소의 첫 이용은 무료입니다") :
			bAffordable ? TEXT("회복 또는 유물 제거를 다시 이용할 수 있습니다") : TEXT("다시 이용하기에 골드가 부족합니다");
		SetFacilityText(TEXT("ShrineHint"),FText::FromString(Hint));
	}
	return true;
}
