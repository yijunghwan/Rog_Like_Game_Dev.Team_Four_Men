#include "Acquisition/ARRunUIWidget.h"
#include "Acquisition/ARRunUIStyle.h"

#include "Acquisition/ARFacilityServiceComponent.h"
#include "Acquisition/ARRunRichText.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARRunTooltip.h"
#include "ARRunUIPrimitives.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/ScrollBoxSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"
#include "Foundation/Blueprint/ARItemCatalogBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Relics/ARRelicPresentation.h"

FText UARRunUIWidget::RewardRelicKind(const UARItemDefinition* Definition)
{
	switch (Definition->GetItemKind())
	{
	case EARLoadoutItemKind::ActiveRelic: return NSLOCTEXT("ARRunUI","RewardActiveRelic","액티브");
	case EARLoadoutItemKind::PassiveRelic: return NSLOCTEXT("ARRunUI","RewardPassiveRelic","패시브");
	default: return NSLOCTEXT("ARRunUI","RewardRelic","유물");
	}
}

FText UARRunUIWidget::RewardRelicTooltip(const UARItemDefinition* Definition,const UARRunUIStyle* InStyle)
{
	const FText Detail=Definition->GetCombinedDescription();
	FString Text=Definition->DisplayName.ToString()+TEXT("\n")+(Detail.IsEmpty()?Definition->ShortDescription:Detail).ToString();
	// 0.10.0.7 5부 후속(12-15 사용자): 액티브 유물은 비용·쿨타임, 그 아래 제공 스탯
	for (const FARSkillDefinition& S:Definition->SkillDefinitions) { const FString Cost=SkillCostText(S); if (!Cost.IsEmpty()) Text+=TEXT("\n")+Cost; }
	const FString Stats=ProvidedStatsText(Definition->DefaultStatModifiers,InStyle);
	if (!Stats.IsEmpty()) Text+=TEXT("\n\n")+Stats;
	return FText::FromString(Text);
}

static FString CostNumber(float V)
{
	return FMath::IsNearlyEqual(V,FMath::RoundToFloat(V),.01f)?FString::FromInt(FMath::RoundToInt(V)):FString::Printf(TEXT("%.1f"),V);
}

FString UARRunUIWidget::SkillCostText(const FARSkillDefinition& S)
{
	TArray<FString> Parts;
	if (S.ManaCostFractionOfCurrent>0.f) Parts.Add(FString::Printf(TEXT("현재 마나의 %s%%"),*CostNumber(S.ManaCostFractionOfCurrent*100.f)));
	else if (S.ResourceCost.Mana>0.f) Parts.Add(TEXT("마나 ")+CostNumber(S.ResourceCost.Mana));
	if (S.ResourceCost.Stamina>0.f) Parts.Add(TEXT("스태미나 ")+CostNumber(S.ResourceCost.Stamina));
	Parts.Add(S.BaseCooldown>0.f?FString::Printf(TEXT("쿨타임 %s초"),*CostNumber(S.BaseCooldown)):FString(TEXT("쿨타임 없음")));
	if (S.ChargeMode!=EARSkillChargeMode::None) Parts.Add(FString::Printf(TEXT("충전 %d회"),S.MaxCharges));
	if (S.MaxUses>0) Parts.Add(FString::Printf(TEXT("사용 %d회"),S.MaxUses));
	return TEXT("<약함>비용 ·</> ")+FString::Join(Parts,TEXT(" · "));
}

FString UARRunUIWidget::ProvidedStatsText(const TArray<FARStatModifierSpec>& Modifiers,const UARRunUIStyle* InStyle)
{
	if (Modifiers.IsEmpty()) return FString();
	FString Out=TEXT("<강조>제공 스탯</>");
	for (const FARStatModifierSpec& M:Modifiers)
	{
		const FARProvidedStatDisplayData S=UARLoadoutComponent::MakeProvidedStatDisplay(M);
		FString Line=S.DisplayText.ToString();
		if (InStyle) if (const auto* Name=InStyle->StatNames.Find(S.StatType)) Line=Line.Replace(*S.StatName.ToString(),*Name->ToString());
		Out+=TEXT("\n")+Line;
	}
	return Out;
}

UButton* UARRunUIWidget::SetEffectsAction(const FText& Label,EARRunUIAction Action,int32 Index)
{
	const FName Name=Action==EARRunUIAction::OpenSetEffects?FName(TEXT("SetEffectsButton")):NAME_None;
	auto* Result=WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(),Name);
	auto* Binding=NewObject<UARRunUIActionBinding>(this);
	Binding->Screen=this;
	Binding->Action=Action;
	Binding->Revision=Index;
	Binding->Button=Result;
	SetEffectsActions.Add(Binding);
	Result->OnClicked.AddDynamic(Binding,&UARRunUIActionBinding::Invoke);
	FButtonStyle Appearance;
	Appearance.SetNormal(Style->Brush(TEXT("button.normal"),true));
	Appearance.SetHovered(Style->Brush(TEXT("button.hover"),true));
	Appearance.SetPressed(Style->Brush(TEXT("button.pressed"),true));
	Appearance.SetNormalPadding(FMargin(4,2));
	Appearance.SetPressedPadding(FMargin(4,3,4,1));
	Result->SetStyle(Appearance);
	if (!Label.IsEmpty())
	{
		auto* Caption=Text(nullptr,Label,Style->SmallSize);
		Caption->SetJustification(ETextJustify::Center);
		Caption->SetColorAndOpacity(Style->AccentColor);
		Caption->SetAutoWrapText(false);
		Caption->SetVisibility(ESlateVisibility::HitTestInvisible);
		Result->SetContent(Caption);
	}
	return Result;
}

void UARRunUIWidget::RefreshSetEffectsControls()
{
	auto* Canvas=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("ScreenCanvas")));
	const bool bShop=Facility && Facility->GetKind()==EARFacilityType::Shop;
	const bool bShow=Canvas && Style && Connection && Connection->Player() && !bMap &&
		!DiscardItem.IsValid() && !FacilityIntroPage && (bInventory || Reward || (bShop && !bRemoving));
	if (!bShow)
	{
		CloseSetEffects(false);
		if (SetEffectsButton) SetEffectsButton->SetVisibility(ESlateVisibility::Collapsed);
		return;
	}

	if (!SetEffectsButton)
	{
		SetEffectsButton=SetEffectsAction(NSLOCTEXT("ARRunUI","SetEffects","세트 효과"),EARRunUIAction::OpenSetEffects);
		ARRunPixelUI::Place(Canvas,SetEffectsButton,{0,0},{66,19})->SetZOrder(22);
	}
	const FVector2D Position=bInventory?FVector2D(540,65):bShop?FVector2D(376,34):FVector2D(480,38);
	auto* ButtonSlot=CastChecked<UCanvasPanelSlot>(SetEffectsButton->Slot);
	if (!ButtonSlot->GetPosition().Equals(Position)) ButtonSlot->SetPosition(Position);
	SetEffectsButton->SetVisibility(ESlateVisibility::Visible);
	if (SetEffectsPanel) RefreshSetEffectsList();
}

void UARRunUIWidget::ClearSetEffectsRows()
{
	if (auto* Presentation=GetWorld()?GetWorld()->GetSubsystem<UARRelicPresentationSubsystem>():nullptr)
		for (const auto& Host:SetEffectsHosts) if (Host.IsValid()) Presentation->UnregisterSetHost(Host.Get());
	SetEffectsHosts.Reset();
	SetEffectsBodies.Reset();
	SetEffectsActions.RemoveAll([](const auto& Binding) { return Binding->Action==EARRunUIAction::ExpandSetEffect; });
	if (SetEffectsList) SetEffectsList->ClearChildren();
}

void UARRunUIWidget::CloseSetEffects(bool bRestoreFocus)
{
	if (!SetEffectsPanel) return;
	ClearSetEffectsRows();
	SetEffectsInventory.Reset();
	SetEffectsPanel->RemoveFromParent();
	if (SetEffectsDismiss) SetEffectsDismiss->RemoveFromParent();
	SetEffectsPanel=nullptr;
	SetEffectsDismiss=nullptr;
	SetEffectsCloseButton=nullptr;
	SetEffectsList=nullptr;
	SetEffectsActions.RemoveAll([](const auto& Binding) { return Binding->Action!=EARRunUIAction::OpenSetEffects; });
	if (bRestoreFocus && SetEffectsButton && SetEffectsButton->IsVisible()) SetEffectsButton->SetKeyboardFocus();
}

void UARRunUIWidget::RefreshSetEffectsList()
{
	using namespace ARRunPixelUI;
	auto* Player=Connection?Connection->Player():nullptr;
	auto* Root=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("ScreenCanvas")));
	if (!Root || !Player || !Style || !SetEffectsButton || !SetEffectsButton->IsVisible()) return;

	if (!SetEffectsPanel)
	{
		SetEffectsDismiss=SetEffectsAction(FText::GetEmpty(),EARRunUIAction::CloseSetEffects);
		FButtonStyle Invisible;
		Invisible.Normal.DrawAs=Invisible.Hovered.DrawAs=Invisible.Pressed.DrawAs=ESlateBrushDrawType::NoDrawType;
		SetEffectsDismiss->SetStyle(Invisible);
		Place(Root,SetEffectsDismiss,{0,0},{640,360})->SetZOrder(21);

		const FVector2D Position=bInventory?FVector2D(360,88):Facility?FVector2D(350,64):FVector2D(304,80);
		SetEffectsPanel=Frame(WidgetTree,Style,Root,Position,{249,211},TEXT("panel.main"),TEXT("SetEffectsPanel"));
		CastChecked<UCanvasPanelSlot>(SetEffectsPanel->Slot)->SetZOrder(23);
		auto* Content=Canvas(WidgetTree);
		SetEffectsPanel->SetContent(Content);
		Label(WidgetTree,Style,Content,{10,7},{174,18},NSLOCTEXT("ARRunUI","CurrentSets","현재 세트 효과"),Style->NameSize,ETextJustify::Left,NAME_None,true);
		SetEffectsCloseButton=SetEffectsAction(NSLOCTEXT("ARRunUI","CloseSets","닫기 · Esc"),EARRunUIAction::CloseSetEffects);
		Place(Content,SetEffectsCloseButton,{184,6},{56,18});
		SetEffectsList=WidgetTree->ConstructWidget<UScrollBox>();
		ScrollStyle(SetEffectsList,Style);
		Place(Content,SetEffectsList,{9,30},{231,172});
	}

	const auto Inventory=Player->GetLoadoutComponent()->GetLoadoutInventory();
	TArray<FGuid> ItemIds;
	for (const auto& Item:Inventory) if (Item.Kind!=EARLoadoutItemKind::Weapon) ItemIds.Add(Item.InstanceId);
	if (SetEffectsInventory==ItemIds && SetEffectsList->HasAnyChildren()) return;
	SetEffectsInventory=MoveTemp(ItemIds);
	const float ScrollOffset=SetEffectsList->GetScrollOffset();
	ClearSetEffectsRows();
	const auto* Settings=UARRelicPresentationLibrary::GetSettings();
	auto* Presentation=GetWorld()?GetWorld()->GetSubsystem<UARRelicPresentationSubsystem>():nullptr;
	if (Settings)
	{
		for (int32 Index=0;Index<Settings->Sets.Num();++Index)
		{
			const auto& Set=Settings->Sets[Index];
			const int32 Count=UARRelicPresentationLibrary::CountOwnedSetMembers(Player,Set.SetId);
			if (Count==0) continue;
			const int32 Reached=UARRelicPresentationLibrary::ReachedStage(Set,Count);
			auto* Row=WidgetTree->ConstructWidget<UVerticalBox>();
			if (auto* RowSlot=Cast<UScrollBoxSlot>(SetEffectsList->AddChild(Row))) RowSlot->SetPadding(FMargin(0,0,0,4));
			auto* Header=SetEffectsAction(FText::GetEmpty(),EARRunUIAction::ExpandSetEffect,Index);
			Row->AddChild(Header);
			auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
			Header->SetContent(Line);
			if (auto* HeaderSlot=Cast<UButtonSlot>(Line->Slot)) HeaderSlot->SetHorizontalAlignment(HAlign_Fill);
			const auto* First=Inventory.FindByPredicate([&Set](const auto& Item)
				{ return UARRelicPresentationLibrary::IsRelicInSet(Item.Definition,Set.SetId); });
			auto* Icon=WidgetTree->ConstructWidget<UImage>();
			Icon->SetBrushFromTexture(First&&First->Definition?First->Definition->Icon.LoadSynchronous():Set.Icon.Get(),false);
			Icon->SetDesiredSizeOverride({23,23});
			Icon->SetVisibility(ESlateVisibility::HitTestInvisible);
			Line->AddChildToHorizontalBox(Icon)->SetPadding(FMargin(0,0,5,0));
			auto* Caption=WidgetTree->ConstructWidget<UVerticalBox>();
			Line->AddChildToHorizontalBox(Caption)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			auto* SetName=Text(Caption,Set.DisplayName,Style->NameSize);
			SetName->SetColorAndOpacity(Style->AccentColor);
			const FText Status=Reached>0?FText::Format(NSLOCTEXT("ARRunUI","SetStageReached","{0}개 효과 달성"),Reached)
				:NSLOCTEXT("ARRunUI","SetInProgress","수집 중");
			Text(Caption,Status,Style->SmallSize);
			auto* Progress=Text(nullptr,FText::Format(NSLOCTEXT("ARRunUI","SetCount","{0}/{1}  ›"),Count,Set.MemberCount),Style->SmallSize);
			Progress->SetAutoWrapText(false);
			Progress->SetColorAndOpacity(Style->AccentColor);
			auto* ProgressSlot=Line->AddChildToHorizontalBox(Progress);
			ProgressSlot->SetVerticalAlignment(VAlign_Center);
			ProgressSlot->SetPadding(FMargin(5,0,2,0));

			auto* BodyFrame=WidgetTree->ConstructWidget<UBorder>();
			BodyFrame->SetBrush(Style->Brush(TEXT("panel.main"),true));
			BodyFrame->SetPadding(FMargin(7,4,7,6));
			Row->AddChild(BodyFrame);
			BodyFrame->SetVisibility(ExpandedSets.Contains(Set.SetId)?ESlateVisibility::SelfHitTestInvisible:ESlateVisibility::Collapsed);
			SetEffectsBodies.Add(Set.SetId,BodyFrame);
			auto* Body=WidgetTree->ConstructWidget<UVerticalBox>();
			BodyFrame->SetContent(Body);
			const FString Tag=TEXT("Set.")+Set.SetId.ToString();
			FString Stages;
			for (const auto& Stage:Set.Stages)
				Stages+=(Stages.IsEmpty()?TEXT(""):TEXT("\n"))+FString::Printf(
					TEXT("<세트 태그=\"%s\" 필요=\"%d\">%d개: %s</>"),*Tag,Stage.Count,Stage.Count,*Stage.Summary.ToString());
			if (!Stages.IsEmpty()) Rich(Body,FText::FromString(Stages),Style->SmallSize)->SetWrapTextAt(201.f);

			TArray<UARItemDefinition*> Members=UARItemCatalogBlueprintLibrary::FindItemsByAdditionalTag(Tag,FGameplayTag());
			Members.Sort([](const UARItemDefinition& A,const UARItemDefinition& B) { return A.ItemId<B.ItemId; });
			auto* MemberList=WidgetTree->ConstructWidget<UWrapBox>();
			MemberList->SetInnerSlotPadding({4,3});
			Body->AddChild(MemberList);
			for (const auto* Member:Members)
			{
				const bool bOwned=Inventory.ContainsByPredicate([Member](const auto& Item) { return Item.Definition==Member; });
				auto* Tile=WidgetTree->ConstructWidget<UBorder>();
				Tile->SetBrush(Style->Brush(TEXT("slot.normal"),true));
				Tile->SetPadding(FMargin(2));
				auto* MemberIcon=WidgetTree->ConstructWidget<UImage>();
				MemberIcon->SetBrushFromTexture(Member->Icon.LoadSynchronous(),false);
				MemberIcon->SetDesiredSizeOverride({21,21});
				MemberIcon->SetRenderOpacity(bOwned?1.f:.45f);
				Tile->SetContent(MemberIcon);
				MemberList->AddChild(Tile);
				UARRunTooltip::Attach(Tile,Style,FText::Format(NSLOCTEXT("ARRunUI","OwnedSetMember","{0}\n{1}"),
					Member->DisplayName,bOwned?NSLOCTEXT("ARRunUI","RelicOwned","보유"):NSLOCTEXT("ARRunUI","RelicMissing","미보유")));
			}

			SetEffectsHosts.Add(Header);
			if (Presentation) Presentation->RegisterSetHost(Header,Set.SetId,nullptr,Style,false);
		}
	}

	if (!SetEffectsList->HasAnyChildren())
		Text(SetEffectsList,NSLOCTEXT("ARRunUI","EmptySets","보유한 세트 유물이 없습니다."),Style->SmallSize);
	SetEffectsList->SetScrollOffset(ScrollOffset);
	PrepareLayout();
}
