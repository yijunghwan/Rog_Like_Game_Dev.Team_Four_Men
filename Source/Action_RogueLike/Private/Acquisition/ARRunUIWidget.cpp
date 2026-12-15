#include "Acquisition/ARRunUIWidget.h"
#include "Acquisition/ARRunDescription.h"
#include "ARRunStatSourceText.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunPlayerPreview.h"
#include "Acquisition/ARRunTooltip.h"
#include "Acquisition/ARRunRichText.h"
#include "Acquisition/ARRunDesignerView.h"
#include "Acquisition/ARRewardSessionComponent.h"
#include "Acquisition/ARAcquisitionLibrary.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARFacilityServiceComponent.h"
#include "ARRunUIPrimitives.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Blueprint/DragDropOperation.h"
#include "Components/Button.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/WrapBox.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Blueprint/WidgetTree.h"
#include "Components/TextBlock.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "InputCoreTypes.h"
#include "UObject/StrongObjectPtr.h"
#include "Misc/ScopeExit.h"
#include "Presentation/ARCombatPresentation.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Relics/ARRelicPresentation.h"

void UARRunUIActionBinding::Invoke() { if (Screen.IsValid()) Screen->Dispatch(Action,Id,Revision); }
void UARRunUIWidget::BuildDefaultLayout(UWidgetTree* T,UARRunUIStyle* Theme)
{
	if (!T || T->RootWidget) return; using namespace ARRunPixelUI;
	auto* C=Root(T,true);
	auto* Inventory=Canvas(T,TEXT("InventoryPage")); Place(C,Inventory,{0,0},{640,360});
	Frame(T,Theme,Inventory,{12,8},{616,344}); Frame(T,Theme,Inventory,{20,14},{600,29});
	Frame(T,Theme,Inventory,{22,50},{310,271}); Frame(T,Theme,Inventory,{344,50},{274,271});
	Place(Inventory,Canvas(T,TEXT("LeftColumn")),{32,58},{291,252});
	Place(Inventory,Canvas(T,TEXT("RightColumn")),{350,56},{260,262});
	auto* Rewards=Canvas(T,TEXT("RewardPage")); Place(C,Rewards,{0,0},{640,360});
	Frame(T,Theme,Rewards,{85,28},{470,37});
	Label(T,Theme,Rewards,{106,8},{450,16},FText::GetEmpty(),12,ETextJustify::Left,TEXT("RewardCapacity"));
	Label(T,Theme,Rewards,{95,49},{450,14},FText::FromString(TEXT("하나를 선택하거나 넘길 수 있습니다")),12,ETextJustify::Center);
	Place(Rewards,Canvas(T,TEXT("RewardCards")),{88,80},{464,196});
	Place(Rewards,Canvas(T,TEXT("RewardRerolls")),{88,283},{464,20});
	Place(Rewards,Canvas(T,TEXT("PageActions")),{432,315},{124,20});
	Label(T,Theme,C,{30,20},{360,22},FText::GetEmpty(),15,ETextJustify::Left,TEXT("PageTitle"),true);
	Label(T,Theme,C,{408,21},{199,16},FText::GetEmpty(),12,ETextJustify::Right,TEXT("MoneyValue"),true);
	Label(T,Theme,C,{29,331},{310,16},FText::GetEmpty(),10,ETextJustify::Left,TEXT("FooterMessage"));
	Place(C,T->ConstructWidget<UButton>(UButton::StaticClass(),TEXT("InventoryButton")),{88,315},{118,20});
	Place(C,T->ConstructWidget<UButton>(UButton::StaticClass(),TEXT("CloseButton")),{488,329},{124,20});
	auto* Confirm=Frame(T,Theme,C,{165,114},{310,142},TEXT("panel.dialog"),TEXT("ConfirmPanel"));
	Confirm->SetContent(Canvas(T,TEXT("ConfirmContent"))); Confirm->SetVisibility(ESlateVisibility::Collapsed);
	ApplyReadabilityLayout(T,Theme);
}
void UARRunUIWidget::ApplyReadabilityLayout(UWidgetTree* T,UARRunUIStyle* Theme)
{
	if (!T || !Theme) return;
	auto SetRect=[&](FName Name,FVector2D Pos,FVector2D Size)
	{ if (auto* W=T->FindWidget(Name)) if (auto* S=Cast<UCanvasPanelSlot>(W->Slot)) { S->SetPosition(Pos); S->SetSize(Size); } };
	SetRect(TEXT("LeftColumn"),{32,66},{291,247}); SetRect(TEXT("RightColumn"),{350,64},{260,249});
	SetRect(TEXT("RewardCards"),{88,84},{464,190}); SetRect(TEXT("RewardRerolls"),{88,282},{464,22});
	SetRect(TEXT("RewardCapacity"),{106,5},{450,17}); SetRect(TEXT("PageTitle"),{30,20},{360,24});
	SetRect(TEXT("MoneyValue"),{408,23},{199,18});
	if (auto* Page=Cast<UCanvasPanel>(T->FindWidget(TEXT("InventoryPage")))) for (auto* W:Page->GetAllChildren())
		if (Cast<UBorder>(W)) if (auto* S=Cast<UCanvasPanelSlot>(W->Slot))
		{
			const auto Pos=S->GetPosition();
			if (Pos.Equals({20,14})) S->SetSize({600,36});
			else if (Pos.Equals({22,50})) { S->SetPosition({22,58}); S->SetSize({310,263}); }
			else if (Pos.Equals({344,50})) { S->SetPosition({344,58}); S->SetSize({274,263}); }
		}
	if (auto* Page=Cast<UCanvasPanel>(T->FindWidget(TEXT("RewardPage")))) for (auto* W:Page->GetAllChildren())
		if (auto* S=Cast<UCanvasPanelSlot>(W->Slot))
		{
			if (Cast<UBorder>(W) && S->GetPosition().Equals({85,28})) { S->SetPosition({85,24}); S->SetSize({470,50}); }
			if (auto* L=Cast<UTextBlock>(W); L && L->GetText().ToString().Contains(TEXT("하나를 선택"))) { L->SetFont(Theme->TextFont(Theme->SmallSize)); S->SetPosition({95,54}); S->SetSize({450,14}); }
		}
	for (const auto* Name:{TEXT("PageTitle"),TEXT("MoneyValue"),TEXT("FooterMessage"),TEXT("RewardCapacity")})
		if (auto* L=Cast<UTextBlock>(T->FindWidget(Name))) L->SetFont(Theme->TextFont(Name==FString(TEXT("PageTitle"))?Theme->TitleSize:Theme->SmallSize));
}
TSharedRef<SWidget> UARRunUIWidget::RebuildWidget() { BuildDefaultLayout(WidgetTree,Style); return Super::RebuildWidget(); }
void UARRunUIWidget::Configure(UARRunUIComponent* Owner,UObject* Value)
{
	Connection=Owner; Context=Value; Reward=Cast<UARRewardSessionComponent>(Value); Facility=Cast<UARFacilityServiceComponent>(Value);
	bMap=Cast<UARMapRuntimeComponent>(Value)!=nullptr; bInventory=!Reward && !Facility && !bMap;
	if (Reward) Reward->OnSessionChanged.AddUniqueDynamic(this,&UARRunUIWidget::MarkDirty); bDirty=true;
	if (Facility) Facility->OnChanged.AddUniqueDynamic(this,&UARRunUIWidget::MarkDirty);
}
void UARRunUIWidget::NativeConstruct()
{
	Super::NativeConstruct(); SetIsFocusable(true);
 if (UsesDesigner()) { Refresh(); return; }
 ApplyReadabilityLayout(WidgetTree,Style);
	for (const auto* Name:{TEXT("CloseButton"),TEXT("InventoryButton")}) if (auto* B=Cast<UButton>(GetWidgetFromName(Name)))
	{
		auto* T=WidgetTree->ConstructWidget<UTextBlock>(); T->SetText(FText::FromString(Name==FString(TEXT("CloseButton"))?TEXT("ESC · 이전 단계"):TEXT("I · 인벤토리")));
		if (Style) { T->SetFont(Style->TextFont(Style->SmallSize)); T->SetColorAndOpacity(Style->AccentColor); } T->SetJustification(ETextJustify::Center); B->SetContent(T);
		Bind(B,Name==FString(TEXT("CloseButton"))?EARRunUIAction::Close:EARRunUIAction::Inventory);
	}
	Refresh();
}
void UARRunUIWidget::NativeDestruct()
{
	CloseSetEffects(false);
	ClearShopFeedback();
	CloseFacilityTooltip();
	if (IsValid(Reward)) Reward->OnSessionChanged.RemoveDynamic(this,&UARRunUIWidget::MarkDirty);
	if (IsValid(Facility)) { Facility->OnChanged.RemoveDynamic(this,&UARRunUIWidget::MarkDirty); Facility->Close(); }
	Super::NativeDestruct();
}
void UARRunUIWidget::NativeTick(const FGeometry& G,float Delta)
{
	Super::NativeTick(G,Delta); ARRunPixelUI::UpdateScale(this,G); if (bDirty) Refresh();
	TickFacilityReveal(Delta);
	TickShopFeedback();
	if (Connection && Connection->Player() && bInventory && !SelectedItem.IsValid() && !SelectedStat.IsSet())
	{
		const auto Snapshot=Connection->Player()->GetUIManagerComponent()->GetHUDSnapshot();
		for (const auto& Pair:VitalLabels)
		{
			const auto& V=Pair.Key==EARStatType::MaxHealth?Snapshot.Health:Pair.Key==EARStatType::MaxMana?Snapshot.Mana:Snapshot.Stamina;
			const FText Value=FText::FromString(FString::Printf(TEXT("%.0f / %.0f"),V.Current,V.Maximum));
			if (Pair.Value && !Pair.Value->GetText().EqualTo(Value)) Pair.Value->SetText(Value);
		}
	}
 if(UsesDesigner()&&bInventory&&SelectedStat.IsSet())
 {
  InventoryDetailElapsed+=Delta;
  if(InventoryDetailElapsed>=.2f){InventoryDetailElapsed=0;if(RefreshDesignerStatDetail())PrepareInventoryLayout();}
 }
}
UTextBlock* UARRunUIWidget::Text(UPanelWidget* Parent,const FText& Value,int32 FontSize)
{
	auto* T=WidgetTree->ConstructWidget<UTextBlock>(); T->SetText(Value); T->SetAutoWrapText(true);
	if (Style) { T->SetFont(Style->TextFont(FontSize)); T->SetColorAndOpacity(Style->TextColor); }
	if (Parent) Parent->AddChild(T); return T;
}
UARRunRichText* UARRunUIWidget::Rich(UPanelWidget* Parent,const FText& Value,int32 FontSize)
{
	auto* R=WidgetTree->ConstructWidget<UARRunRichText>(); R->Configure(Style,Value,FontSize,Connection?Connection->Player():nullptr);
	if (Parent) { Parent->AddChild(R); if (auto* Cell=Cast<UVerticalBoxSlot>(R->Slot)) Cell->SetPadding({0,0,0,7}); } return R;
}
FText UARRunUIWidget::StatInfo(EARStatType Type,bool bFull) const
{
	if (Style) if (const auto* D=Style->StatDescriptions.Find(Type)) return bFull && !D->Detail.IsEmpty()?D->Detail:D->Summary;
	return FText::FromString(TEXT("이 항목의 기능 설명은 공통 스타일의 스탯 기능 설명에서 편집할 수 있습니다."));
}
void UARRunUIWidget::Bind(UButton* B,EARRunUIAction Action,FGuid Id,int32 Revision)
{
	for(const auto& Existing:Bindings)if(Existing && Existing->Button==B)
	{Existing->Action=Action;Existing->Id=Id;Existing->Revision=Revision;return;}
	auto* Binding=NewObject<UARRunUIActionBinding>(this); Binding->Screen=this; Binding->Button=B; Binding->Action=Action; Binding->Id=Id; Binding->Revision=Revision;
	Bindings.Add(Binding); B->OnClicked.AddDynamic(Binding,&UARRunUIActionBinding::Invoke);
 if (UsesDesigner()) return;
	if (Style) { FButtonStyle S; S.SetNormal(Style->Brush(TEXT("button.normal"),true)); S.SetHovered(Style->Brush(TEXT("button.hover"),true)); S.SetPressed(Style->Brush(TEXT("button.pressed"),true)); S.SetDisabled(Style->Brush(TEXT("button.disabled"),true)); S.SetNormalPadding(FMargin(6,3)); S.SetPressedPadding(FMargin(6,4,6,2)); B->SetStyle(S); }
}
UButton* UARRunUIWidget::Button(UPanelWidget* Parent,const FText& Value,EARRunUIAction Action,FGuid Id,int32 Revision,bool bEnabled)
{
	auto* B=WidgetTree->ConstructWidget<UButton>(); auto* T=Text(nullptr,Value,Style?Style->SmallSize:9); T->SetAutoWrapText(false); T->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis); T->SetJustification(ETextJustify::Center); B->SetContent(T); B->SetIsEnabled(bEnabled);
	Bind(B,Action,Id,Revision); if (Parent) Parent->AddChild(B); return B;
}
UButton* UARRunUIWidget::ActionAt(UCanvasPanel* C,FVector2D Position,FVector2D Size,const FText& Value,EARRunUIAction Action,FGuid Id,int32 Revision,bool bEnabled,bool bChrome)
{
	auto* B=Button(nullptr,Value,Action,Id,Revision,bEnabled); ARRunPixelUI::Place(C,B,Position,Size);
	if (!bChrome) { FButtonStyle S; S.Normal.DrawAs=S.Hovered.DrawAs=S.Pressed.DrawAs=ESlateBrushDrawType::NoDrawType; S.SetNormalPadding(FMargin(0)); S.SetPressedPadding(FMargin(0)); B->SetStyle(S); } return B;
}
UButton* UARRunUIWidget::AddActiveSwapButton(UWidgetTree* Tree,UCanvasPanel* Host,FVector2D Position,FVector2D Size,UWidget* Background)
{
	// 1.0.1.1.5: 액티브 유물 칸과 같은 크기·테두리, 가운데 ⇄(Galmuri11·9에 있는 글자 — 제목 글꼴 Galmuri14에는 없다)
	if (!Tree || !Host || !Connection || !Connection->Player()) return nullptr;
	const auto* L=Connection->Player()->GetLoadoutComponent();
	if (Background) ARRunPixelUI::Place(Host,Background,Position,Size);
	auto* B=Tree->ConstructWidget<UButton>();
	Bind(B,EARRunUIAction::SwapActiveRelics);  // Bind가 일반 버튼 모양을 입히므로 모양은 그 뒤에 정한다
	FButtonStyle S;
	if (Background || !Style) S.Normal.DrawAs=ESlateBrushDrawType::NoDrawType; else S.SetNormal(Style->Brush(TEXT("slot.normal")));
	if (Style && Style->Images.Contains(TEXT("slot.selected"))) { S.SetHovered(Style->Brush(TEXT("slot.selected"),true)); S.SetPressed(Style->Brush(TEXT("slot.selected"),true)); }
	else { S.Hovered=S.Normal; S.Pressed=S.Normal; }
	S.Disabled=S.Normal; S.SetNormalPadding(FMargin(0)); S.SetPressedPadding(FMargin(0)); B->SetStyle(S);
	auto* T=Tree->ConstructWidget<UTextBlock>(); T->SetText(FText::FromString(TEXT("⇄"))); T->SetJustification(ETextJustify::Center);
	if (Style) { T->SetFont(Style->TextFont(FMath::Min(Style->NameSize,13))); T->SetColorAndOpacity(Style->TextColor); }
	T->SetVisibility(ESlateVisibility::HitTestInvisible); B->SetContent(T);
	B->SetIsEnabled(L && L->GetActiveRelics().Num()>0);
	ARRunPixelUI::Place(Host,B,Position,Size);
	UARRunTooltip::Attach(B,Style,FText::FromString(TEXT("E·R 자리 바꾸기")));
	return B;
}
UButton* UARRunUIWidget::RewardButton(int32 Index,bool bReroll) const
{ const auto& List=bReroll?RerollButtons:ChoiceButtons; return List.IsValidIndex(Index)?List[Index].Get():nullptr; }
void UARRunUIWidget::Refresh()
{
 ON_SCOPE_EXIT { RefreshSetEffectsControls(); };
 if (Facility && !bFacilityIntroFinished)
 {
    if (FacilityIntroPage || ShowFacilityIntro()) { bDirty=false; PrepareLayout(); return; }
    bFacilityIntroFinished=true;
 }
 if (UsesDesigner()) { RefreshDesigner(); return; }
	bDirty=false; if (!Connection || !Connection->Player()) return;
	// Results and selection changes use this same path for every NPC. Do not tear
	// down a page just to change text, prices, selection, or availability.
	if (Facility && !bInventory && RefreshFacilityValues()) { PrepareLayout(); return; }
	// A rebuild replaces tooltip owners. Dismiss their popup before releasing bindings/widgets.
	CloseFacilityTooltip();
	ResetFacilityView();
	if (Bindings.Num()>2) Bindings.SetNum(2); ChoiceButtons.Reset(); RerollButtons.Reset(); VitalLabels.Reset();
	for (const auto* Name:{TEXT("LeftColumn"),TEXT("RightColumn"),TEXT("RewardCards"),TEXT("RewardRerolls"),TEXT("PageActions"),TEXT("ConfirmContent")}) if (auto* P=Cast<UPanelWidget>(GetWidgetFromName(Name))) P->ClearChildren();
	GetWidgetFromName(TEXT("InventoryPage"))->SetVisibility(bInventory?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
	GetWidgetFromName(TEXT("RewardPage"))->SetVisibility(!bInventory && Reward?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
	if (auto* Page=GetWidgetFromName(TEXT("FacilityPage"))) Page->SetVisibility(ESlateVisibility::Collapsed);
	if (Facility && !bInventory)
	{
		for (const auto* Name:{TEXT("CloseButton"),TEXT("InventoryButton"),TEXT("PageTitle"),TEXT("MoneyValue"),TEXT("FooterMessage"),TEXT("ConfirmPanel")}) GetWidgetFromName(Name)->SetVisibility(ESlateVisibility::Collapsed);
		RefreshFacility(); RefreshFacilityValues(); PrepareLayout(); return;
	}
	GetWidgetFromName(TEXT("PageTitle"))->SetVisibility(ESlateVisibility::HitTestInvisible);
	GetWidgetFromName(TEXT("InventoryButton"))->SetVisibility(ESlateVisibility::Visible);
	GetWidgetFromName(TEXT("FooterMessage"))->SetVisibility(ESlateVisibility::HitTestInvisible);
	GetWidgetFromName(TEXT("CloseButton"))->SetVisibility(bInventory?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
	GetWidgetFromName(TEXT("MoneyValue"))->SetVisibility(bInventory?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
	if (auto* Title=Cast<UTextBlock>(GetWidgetFromName(TEXT("PageTitle"))))
	{
		Title->SetText(FText::FromString(bInventory?TEXT("모험가의 기록"):TEXT("여정의 보상"))); Title->SetJustification(bInventory?ETextJustify::Left:ETextJustify::Center);
		auto* S=CastChecked<UCanvasPanelSlot>(Title->Slot); S->SetPosition(bInventory?FVector2D(30,20):FVector2D(95,30)); S->SetSize(bInventory?FVector2D(360,24):FVector2D(450,22));
	}
	if (auto* Money=Cast<UTextBlock>(GetWidgetFromName(TEXT("MoneyValue")))) Money->SetText(FText::FromString(FString::Printf(TEXT("%d층 · 골드 %s"),Connection->GetFloorNumber(),*FText::AsNumber(FMath::RoundToInt64(Connection->Player()->GetAcquisitionComponent()->GetMoney())).ToString())));
	if (auto* B=Cast<UButton>(GetWidgetFromName(TEXT("InventoryButton"))))
	{
		auto* S=CastChecked<UCanvasPanelSlot>(B->Slot); S->SetPosition(bInventory?FVector2D(29,329):FVector2D(88,315)); S->SetSize({118,20});
		if (bInventory) { FButtonStyle BS; BS.Normal.DrawAs=BS.Hovered.DrawAs=BS.Pressed.DrawAs=ESlateBrushDrawType::NoDrawType; BS.SetNormalPadding(FMargin(0)); BS.SetPressedPadding(FMargin(0)); B->SetStyle(BS); }
		else if (Style) { FButtonStyle BS; BS.SetNormal(Style->Brush(TEXT("button.normal"),true)); BS.SetHovered(Style->Brush(TEXT("button.hover"),true)); BS.SetPressed(Style->Brush(TEXT("button.pressed"),true)); BS.SetNormalPadding(FMargin(0)); BS.SetPressedPadding(FMargin(0)); B->SetStyle(BS); }
	}
	if (auto* B=Cast<UButton>(GetWidgetFromName(TEXT("CloseButton")))) { FButtonStyle S; S.Normal.DrawAs=S.Hovered.DrawAs=S.Pressed.DrawAs=ESlateBrushDrawType::NoDrawType; B->SetStyle(S); }
	if (bInventory) RefreshInventory(); else RefreshReward();
	if (auto* Msg=Cast<UTextBlock>(GetWidgetFromName(TEXT("FooterMessage"))))
	{
		Msg->SetText(Message); Msg->SetToolTipText(Message); Msg->SetJustification(bInventory?ETextJustify::Left:ETextJustify::Center);
		auto* S=CastChecked<UCanvasPanelSlot>(Msg->Slot); S->SetPosition(bInventory?FVector2D(160,331):FVector2D(219,315)); S->SetSize(bInventory?FVector2D(300,16):FVector2D(201,18));
	}
	RefreshConfirmation(); PrepareLayout();
}
void UARRunUIWidget::RefreshInventory()
{
	using namespace ARRunPixelUI; auto* P=Connection->Player(); auto* L=P->GetLoadoutComponent();
	auto* Left=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("LeftColumn"))); auto* Right=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("RightColumn"))); if (!Left || !Right) return;
	Left->SetClipping(EWidgetClipping::ClipToBoundsAlways); Right->SetClipping(EWidgetClipping::ClipToBoundsAlways);
	const int32 NameSize=Style?Style->NameSize:11,Small=Style?Style->SmallSize:9;
	const float SlotSize=Style?Style->InventorySlotSize:32;
	FARLoadoutItemDisplayData Detail;
	if (SelectedStat.IsSet())
	{
		const auto Type=SelectedStat.GetValue(); const auto Views=P->GetStatsComponent()->GetAllFinalStatViews();
		if (const auto* V=Views.FindByPredicate([&](const auto& Item){return Item.StatType==Type;}))
		{
			const auto* N=Style?Style->StatNames.Find(Type):nullptr;
			Label(WidgetTree,Style,Left,{7,6},{277,24},N?*N:V->DisplayName,Style?Style->TitleSize:14,ETextJustify::Left,NAME_None,true);
			auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(Left,Scroll,{7,40},{277,172});
			auto* Content=WidgetTree->ConstructWidget<UVerticalBox>(); Scroll->AddChild(Content);
			Rich(Content,FText::FromString(StatInfo(Type,true).ToString()+ARRunStatSourceText(P,Type)));
			Rich(Content,FText::FromString(FString::Printf(TEXT("<강조>현재 수치 %.2f</>"),V->Breakdown.FinalValue)));
			ActionAt(Left,{7,220},{110,22},FText::FromString(TEXT("이전 상태 · Esc")),EARRunUIAction::Character);
		}
	}
	else if (SelectedItem.IsValid() && L->GetLoadoutItemDisplayData(SelectedItem,Detail))
	{
		Label(WidgetTree,Style,Left,{7,40},{277,24},Detail.DisplayName,NameSize,ETextJustify::Center,NAME_None,true);
		Picture(WidgetTree,Left,{133,7},{24,24},Detail.Icon.LoadSynchronous());
		Label(WidgetTree,Style,Left,{7,69},{277,16},FText::FromString(Detail.Kind==EARLoadoutItemKind::Weapon?TEXT("장착 무기"):Detail.Kind==EARLoadoutItemKind::ActiveRelic?TEXT("액티브 유물"):TEXT("패시브 유물")),Small,ETextJustify::Center);
		auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(Left,Scroll,{7,94},{277,Detail.Kind==EARLoadoutItemKind::ActiveRelic?122.f:149.f});
		auto* Content=WidgetTree->ConstructWidget<UVerticalBox>(); Scroll->AddChild(Content);
		{const FText Combined=UARItemDefinition::CombineDescriptions(Detail.DetailedDescription,Detail.PassiveDescription);Rich(Content,Combined.IsEmpty()?Detail.ShortDescription:Combined);}
		if (Detail.ProvidedStats.Num()) Rich(Content,FText::FromString(TEXT("<강조>제공 스탯</>")),NameSize);
		for (const auto& S:Detail.ProvidedStats)
		{
			FString Copy=S.DisplayText.ToString(); if (Style) if (const auto* Name=Style->StatNames.Find(S.StatType)) Copy=Copy.Replace(*S.StatName.ToString(),*Name->ToString());
			Rich(Content,FText::FromString(Copy));
		}
		for (const auto& S:Detail.Skills) { Rich(Content,FText::FromString(TEXT("<강조>")+S.SkillDisplayName.ToString()+TEXT("</>")),NameSize); Rich(Content,S.SkillDescription); }
		{const FString Glossary=ARRunDescription::TermGlossary(UARItemDefinition::CombineDescriptions(Detail.DetailedDescription,Detail.PassiveDescription).ToString(),Style); if (!Glossary.IsEmpty()) Rich(Content,FText::FromString(Glossary));}
		if (Detail.Kind==EARLoadoutItemKind::ActiveRelic) ActionAt(Left,{176,220},{108,22},FText::FromString(TEXT("버리기…")),EARRunUIAction::ConfirmDiscard,SelectedItem);
	}
	else
	{
		SelectedItem.Invalidate(); Frame(WidgetTree,Style,Left,{0,0},{290,100});
		Label(WidgetTree,Style,Left,{9,5},{270,16},FText::FromString(TEXT("현재 상태")),Small);
		auto* Preview=CreateWidget<UARRunPlayerPreview>(GetOwningPlayer()); Preview->Configure(Connection,Style); Place(Left,Preview,{7,23},{276,70});
		const float StatHeight=Style?Style->StatRowHeight:18;
		auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(Left,Scroll,{5,110},{281,FMath::FloorToFloat(130/StatHeight)*StatHeight});
		auto* List=WidgetTree->ConstructWidget<UVerticalBox>(); Scroll->AddChild(List);
		const auto Views=P->GetStatsComponent()->GetAllFinalStatViews(); const auto Snapshot=P->GetUIManagerComponent()->GetHUDSnapshot();
		TArray<EARStatType> Order={EARStatType::MaxHealth,EARStatType::MaxMana,EARStatType::MaxStamina,EARStatType::AttackPower,EARStatType::SpellPower,EARStatType::AttackSpeed,EARStatType::MoveSpeed,EARStatType::CriticalChance,EARStatType::CriticalDamage};
		for (const auto& V:Views) Order.AddUnique(V.StatType);
		int32 Index=0; for (auto Type:Order)
		{
			const auto* V=Views.FindByPredicate([&](const auto& S){return S.StatType==Type;}); if (!V) continue;
			const float RowHeight=Style?Style->StatRowHeight:18;
			auto* Size=WidgetTree->ConstructWidget<USizeBox>(); Size->SetHeightOverride(RowHeight); List->AddChildToVerticalBox(Size);
			auto* Row=Canvas(WidgetTree); Size->SetContent(Row);
			if (Index++%2==0) { auto* Stripe=WidgetTree->ConstructWidget<UImage>(); Stripe->SetVisibility(ESlateVisibility::HitTestInvisible); Stripe->SetColorAndOpacity(FLinearColor(FColor(27,41,50))); Place(Row,Stripe,{0,0},{267,RowHeight}); }
			auto* Hit=ActionAt(Row,{0,0},{267,RowHeight},FText::GetEmpty(),EARRunUIAction::SelectStat,FGuid(),static_cast<int32>(Type),true,false);
			const auto* N=Style?Style->StatNames.Find(Type):nullptr; FText Name=N?*N:V->DisplayName;
			FString Value=FMath::IsNearlyEqual(V->Breakdown.FinalValue,FMath::RoundToFloat(V->Breakdown.FinalValue))?FString::Printf(TEXT("%.0f"),V->Breakdown.FinalValue):FString::Printf(TEXT("%.1f"),V->Breakdown.FinalValue);
			if (Type==EARStatType::MaxHealth) { Name=FText::FromString(TEXT("체력")); Value=FString::Printf(TEXT("%.0f / %.0f"),Snapshot.Health.Current,Snapshot.Health.Maximum); }
			if (Type==EARStatType::MaxMana) { Name=FText::FromString(TEXT("마나")); Value=FString::Printf(TEXT("%.0f / %.0f"),Snapshot.Mana.Current,Snapshot.Mana.Maximum); }
			if (Type==EARStatType::MaxStamina) { Name=FText::FromString(TEXT("스태미나")); Value=FString::Printf(TEXT("%.0f / %.0f"),Snapshot.Stamina.Current,Snapshot.Stamina.Maximum); }
			if (Type==EARStatType::CriticalChance || Type==EARStatType::CriticalDamage || Type==EARStatType::Evasion || Type==EARStatType::CooldownReduction) Value+=TEXT("%");
			auto* NameLabel=Label(WidgetTree,Style,Row,{6,2},{147,RowHeight-4},Name,Style?Style->StatSize:10);
			auto* ValueLabel=Label(WidgetTree,Style,Row,{155,2},{106,RowHeight-4},FText::FromString(Value),Style?Style->StatSize:10,ETextJustify::Right);
			NameLabel->SetVisibility(ESlateVisibility::HitTestInvisible); ValueLabel->SetVisibility(ESlateVisibility::HitTestInvisible);
			if (Type==EARStatType::MaxHealth || Type==EARStatType::MaxMana || Type==EARStatType::MaxStamina) VitalLabels.Add(Type,ValueLabel);
			UARRunTooltip::Attach(Hit,Style,FText::FromString(Name.ToString()+TEXT("\n")+StatInfo(Type,false).ToString()));
		}
	}
	const auto Items=L->GetLoadoutInventory();
	Label(WidgetTree,Style,Right,{6,2},{245,18},FText::FromString(TEXT("장착 무기")),NameSize,ETextJustify::Left,NAME_None,true);
	auto* Weapon=Items.FindByPredicate([](const auto& I){return I.Kind==EARLoadoutItemKind::Weapon;});
	auto AddSlot=[&](UCanvasPanel* C,FVector2D Pos,FGuid Id,bool bPassive)
	{ auto* W=CreateWidget<UARRunItemSlot>(GetOwningPlayer()); W->Configure(this,Id,bPassive); Place(C,W,Pos,{SlotSize,SlotSize}); };
	AddSlot(Right,{6,28},Weapon?Weapon->InstanceId:FGuid(),false);
	Label(WidgetTree,Style,Right,{SlotSize+16,28},{238-SlotSize,18},Weapon && Weapon->Definition?Weapon->Definition->DisplayName:FText::FromString(TEXT("장착 무기 없음")),NameSize,ETextJustify::Left,NAME_None,true);
	Label(WidgetTree,Style,Right,{SlotSize+16,48},{238-SlotSize,16},FText::FromString(TEXT("좌클릭 · 상세 보기")),Small);
	Label(WidgetTree,Style,Right,{6,70},{245,18},FText::FromString(TEXT("액티브 유물")),NameSize,ETextJustify::Left,NAME_None,true);
	for (int32 I=0;I<2;++I) { const auto* Relic=L->GetActiveRelicInSlot(I+1); AddSlot(Right,{6.f+I*(SlotSize+14),94},Relic?Relic->GetInstanceId():FGuid(),false); Label(WidgetTree,Style,Right,{6.f+I*(SlotSize+14),94+SlotSize+3},{SlotSize,16},FText::FromString(I?TEXT("R"):TEXT("E")),Small,ETextJustify::Center); }
	AddActiveSwapButton(WidgetTree,Right,{6.f+2*(SlotSize+14),94},{SlotSize,SlotSize},nullptr);  // 1.0.1.1.5: R 칸 오른쪽, 같은 간격
	const float PassiveY=116+SlotSize;
	Label(WidgetTree,Style,Right,{6,PassiveY},{168,18},FText::FromString(TEXT("패시브 유물")),NameSize,ETextJustify::Left,NAME_None,true);
	const FString Capacity=P->GetMaxPassiveRelicCount()<0?TEXT("∞"):FString::FromInt(P->GetMaxPassiveRelicCount());
	Label(WidgetTree,Style,Right,{186,PassiveY},{67,18},FText::FromString(FString::Printf(TEXT("%d/%s"),L->GetPassiveRelicCount(),*Capacity)),NameSize,ETextJustify::Right,NAME_None,true);
	auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(Right,Scroll,{6,PassiveY+22},{248,220-PassiveY});
	auto* Wrap=WidgetTree->ConstructWidget<UWrapBox>(); Wrap->SetExplicitWrapSize(true); Wrap->SetWrapSize(228); Wrap->SetInnerSlotPadding({14,8}); Scroll->AddChild(Wrap);
	const auto Order=Connection->GetPassiveOrder(); const int32 Count=FMath::Max(Order.Num(),P->GetMaxPassiveRelicCount()<0?Order.Num()+1:P->GetMaxPassiveRelicCount());
	for (int32 I=0;I<Count;++I) { auto* W=CreateWidget<UARRunItemSlot>(GetOwningPlayer()); W->Configure(this,Order.IsValidIndex(I)?Order[I]:FGuid(),true); Wrap->AddChild(W); }
}
void UARRunUIWidget::RefreshReward()
{
	using namespace ARRunPixelUI; if (!Reward || !Connection) return;
	auto* Cards=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("RewardCards"))); auto* Rerolls=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("RewardRerolls"))); auto* Actions=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("PageActions"))); if (!Cards || !Rerolls || !Actions) return;
	const auto Session=Reward->GetSession();
	if (auto* T=Cast<UTextBlock>(GetWidgetFromName(TEXT("RewardCapacity")))) T->SetText(FText::FromString(FString::Printf(TEXT("패시브 유물 %d/%s"),Connection->Player()->GetLoadoutComponent()->GetPassiveRelicCount(),Connection->Player()->GetMaxPassiveRelicCount()<0?TEXT("∞"):*FString::FromInt(Connection->Player()->GetMaxPassiveRelicCount()))));
	for (int32 Index=0;Index<Session.Cards.Num();++Index)
	{
		const auto& Card=Session.Cards[Index]; auto* Border=Frame(WidgetTree,Style,Cards,{Index*160.f,0},{144,190});
		const float Pad=Style?Style->ContentPadding+1:7; Border->SetPadding(FMargin(Pad));
		auto* C=Canvas(WidgetTree); Border->SetContent(C); C->SetClipping(EWidgetClipping::ClipToBoundsAlways);
		const float Width=144-2*Pad; const int32 Small=Style?Style->SmallSize:9,NameSize=Style?Style->NameSize:11;
		FText Name=FText::FromString(TEXT("골드")),Description=FText::FromString(TEXT("이 골드를 획득합니다")),Kind=Name; UTexture2D* Icon=Style && Style->Images.Contains(TEXT("service.money"))?Style->Images[TEXT("service.money")].Get():nullptr;
		if (Card.Relic) { Name=Card.Relic->DisplayName; Description=FText::FromString(ARRunDescription::WithoutTermIcons(Card.Relic->ShortDescription.ToString(),Style)); Icon=Card.Relic->Icon.LoadSynchronous(); Kind=RewardRelicKind(Card.Relic.Get()); }
		else if (Card.Kind==EARRewardKind::Stat) { Name=UARAcquisitionLibrary::GetRewardStatName(Card); Description=UARAcquisitionLibrary::GetRewardStatDescription(Card); Icon=Card.Stat.Icon.LoadSynchronous(); Kind=FText::FromString(TEXT("스탯 강화")); }
		Label(WidgetTree,Style,C,{3,3},{Width-6,16},Kind,Small,ETextJustify::Center);
		Picture(WidgetTree,C,{(Width-24)*.5f,31},{24,24},Icon);
		auto* NameText=Label(WidgetTree,Style,C,{4,65},{Width-8,32},Name,NameSize,ETextJustify::Center,NAME_None,true); NameText->SetAutoWrapText(true); NameText->SetClipping(EWidgetClipping::ClipToBoundsAlways);
		auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Scroll->SetScrollBarVisibility(ESlateVisibility::Collapsed); Place(C,Scroll,{4,103},{Width-8,39});
		auto* D=Rich(Scroll,Description); D->SetWrapTextAt(Width-8); UARRunTooltip::Attach(Border,Style,Card.Relic?RewardRelicTooltip(Card.Relic.Get()):FText::FromString(Name.ToString()+TEXT("\n")+Description.ToString()));
		FText Reason; const bool bCanChoose=Reward->CanChoose(Card.CardId,Reason);
		ChoiceButtons.Add(ActionAt(C,{4,148},{Width-8,22},FText::FromString(bCanChoose?FString::Printf(TEXT("+%d 골드"),Card.Gold):Reason.ToString()),EARRunUIAction::ChooseReward,Card.CardId,Card.Revision,bCanChoose));
		RerollButtons.Add(ActionAt(Rerolls,{27.f+Index*160,0},{90,22},FText::FromString(TEXT("리롤")),EARRunUIAction::RerollReward,Card.CardId,Card.Revision,Session.RerollsRemaining>0 && !Session.bCompleted && !Session.bOutcomeUncertain));
	}
	ActionAt(Actions,{0,0},{124,24},FText::FromString(FString::Printf(TEXT("넘기기 +%d 골드"),Session.SkipGold)),EARRunUIAction::SkipReward,FGuid(),0,!Session.bCompleted&&!Session.bOutcomeUncertain);
	Message=FText::FromString(FString::Printf(TEXT("리롤%d회 / 행운%.0f"),Session.RerollsRemaining,Session.Luck));
}
void UARRunUIWidget::RefreshConfirmation()
{
	using namespace ARRunPixelUI; auto* Panel=GetWidgetFromName(TEXT("ConfirmPanel")); if (!Panel) return;
	Panel->SetVisibility(DiscardItem.IsValid()?ESlateVisibility::Visible:ESlateVisibility::Collapsed); if (!DiscardItem.IsValid()) return;
	FARLoadoutItemDisplayData D; if (!Connection->Player()->GetLoadoutComponent()->GetLoadoutItemDisplayData(DiscardItem,D) || D.Kind!=EARLoadoutItemKind::ActiveRelic) { DiscardItem.Invalidate(); Panel->SetVisibility(ESlateVisibility::Collapsed); return; }
	auto* Rows=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("ConfirmContent")));
	Label(WidgetTree,Style,Rows,{15,10},{280,25},FText::FromString(TEXT("액티브 유물을 버릴까요?")),15,ETextJustify::Center,NAME_None,true);
	Label(WidgetTree,Style,Rows,{15,42},{280,20},D.DisplayName,12,ETextJustify::Center);
	Label(WidgetTree,Style,Rows,{14,70},{282,18},FText::FromString(TEXT("버리면 파괴되며 되돌릴 수 없습니다")),12,ETextJustify::Center);
	ActionAt(Rows,{20,104},{125,26},FText::FromString(TEXT("취소")),EARRunUIAction::Cancel);
	ActionAt(Rows,{165,104},{125,26},FText::FromString(TEXT("버리기")),EARRunUIAction::ConfirmDiscard,DiscardItem,1);
}
void UARRunUIWidget::ShowDiscardConfirmation(FGuid Id) { DiscardItem=Id; bDirty=true; }
void UARRunUIWidget::ShowResult(const FARAcquisitionResult& R) { Message=R.Message; bDirty=true; }
void UARRunUIWidget::Dispatch(EARRunUIAction Action,FGuid Id,int32 Revision)
{
	TStrongObjectPtr<UARRunUIWidget> KeepAlive(this);
	if (!Connection || !Connection->Player()) return;
	UARCombatPresentationLibrary::PlayWeaponCue(Connection->Player(),TEXT("UI.Click"));
	if (FacilityIntroPage)
	{
		if (Action==EARRunUIAction::FacilityContinue)
		{
			ContinueFacilityIntro();
		}
		else if (Action==EARRunUIAction::Close) Back();
		return;
	}
	if (Action==EARRunUIAction::OpenSetEffects && !DiscardItem.IsValid())
	{
		if (SetEffectsPanel) CloseSetEffects();
		else
		{
			RefreshSetEffectsList();
			if (SetEffectsCloseButton) SetEffectsCloseButton->SetKeyboardFocus();
		}
		return;
	}
	if (SetEffectsPanel)
	{
		if (Action==EARRunUIAction::CloseSetEffects || Action==EARRunUIAction::Close) CloseSetEffects();
		else if (Action==EARRunUIAction::ExpandSetEffect)
		{
			if (const auto* Settings=UARRelicPresentationLibrary::GetSettings(); Settings && Settings->Sets.IsValidIndex(Revision))
			{
				const FName SetId=Settings->Sets[Revision].SetId;
				if (auto* Body=SetEffectsBodies.FindRef(SetId).Get())
				{
					const bool bExpand=!Body->IsVisible();
					Body->SetVisibility(bExpand?ESlateVisibility::SelfHitTestInvisible:ESlateVisibility::Collapsed);
					if (bExpand) ExpandedSets.Add(SetId); else ExpandedSets.Remove(SetId);
				}
			}
		}
		return;
	}
	if (Facility && !bInventory && DispatchFacility(Action,Id,Revision)) return;
	if (DiscardItem.IsValid() && Action!=EARRunUIAction::Cancel && Action!=EARRunUIAction::ConfirmDiscard && Action!=EARRunUIAction::Close) return;
	switch (Action)
	{
	case EARRunUIAction::Close: Back(); break;
	case EARRunUIAction::Inventory: ToggleInventory(); break;
	case EARRunUIAction::Character: if(SelectedItem.IsValid()||SelectedStat.IsSet()){SelectedItem.Invalidate();SelectedStat.Reset();bDirty=true;} break;
	case EARRunUIAction::SelectItem: if(SelectedItem!=Id||SelectedStat.IsSet()){if(SelectedItem!=Id)SelectedItemTab=0;SelectedItem=Id;SelectedStat.Reset();bDirty=true;} break;
	case EARRunUIAction::SelectItemTab: if((Revision==0||Revision==1)&&Revision!=SelectedItemTab&&SelectedItem.IsValid()){SelectedItemTab=Revision;bDirty=true;} break;
	case EARRunUIAction::SelectStat:
		if (Revision>=0 && Revision<static_cast<int32>(EARStatType::Count) && (!SelectedStat.IsSet()||static_cast<int32>(SelectedStat.GetValue())!=Revision)) { SelectedStat=static_cast<EARStatType>(Revision); SelectedItem.Invalidate(); bDirty=true; } break;
 case EARRunUIAction::SelectStatGroup:
  if(Revision>=-2 && Revision<9 && (Revision!=SelectedStatGroup||SelectedStat.IsSet()||SelectedItem.IsValid())){SelectedStatGroup=Revision;SelectedStat.Reset();SelectedItem.Invalidate();bDirty=true;}break;
	case EARRunUIAction::ChooseReward:
		if (Reward) { const auto R=Reward->Choose(Reward->GetSession().SessionId,Id,Revision); ShowResult(R); if (R.IsSuccess()) Connection->ForceClose(); } break;
	case EARRunUIAction::RerollReward:
		if (Reward) ShowResult(Reward->Reroll(Reward->GetSession().SessionId,Id,Revision)); break;
	case EARRunUIAction::SkipReward: CloseByUser(); break;
	case EARRunUIAction::ConfirmDiscard:
		if (Revision==0) ShowDiscardConfirmation(Id);
		else if (DiscardItem==Id) { ShowResult(Connection->Player()->GetAcquisitionComponent()->ExecuteRelicRemoval(Id,EARLoadoutItemKind::ActiveRelic,0,FGuid::NewGuid())); DiscardItem.Invalidate(); } break;
	case EARRunUIAction::Cancel: DiscardItem.Invalidate(); bDirty=true; break;
	case EARRunUIAction::SwapActiveRelics:  // 1.0.1.1.5: 자리만 바꾼다(빼고 다시 넣지 않음). 화면은 소지품 변경 알림으로 다시 그린다
		if (bInventory) if (auto* L=Connection->Player()->GetLoadoutComponent(); L && L->SwapActiveRelicSlots()) bDirty=true; break;
	}
}
void UARRunUIWidget::CloseByUser()
{
	TStrongObjectPtr<UARRunUIWidget> KeepAlive(this);
	if (Reward) { const auto R=Reward->Skip(Reward->GetSession().SessionId); ShowResult(R); if (!R.IsSuccess()) return; }
	if (Connection) Connection->ForceClose();
}
void UARRunUIWidget::Back()
{
	if (SetEffectsPanel) { CloseSetEffects(); return; }
	if (bMap) { CloseByUser(); return; }
	if (DiscardItem.IsValid()) { DiscardItem.Invalidate(); bDirty=true; return; }
	if (SelectedStat.IsSet()) { SelectedStat.Reset(); bDirty=true; return; }
	if (SelectedItem.IsValid()) { SelectedItem.Invalidate(); bDirty=true; return; }
 if(bInventory && SelectedStatGroup>=0){SelectedStatGroup=-2;bDirty=true;return;}
 if(bInventory && SelectedStatGroup==-2){SelectedStatGroup=-1;bDirty=true;return;}
	if (Facility && BackFacility()) return;
	if (bInventory && Reward) { bInventory=false; Message=FText::GetEmpty(); bDirty=true; return; }
	CloseByUser();
}
void UARRunUIWidget::ToggleInventory()
{
	if (SetEffectsPanel) return;
	ClearShopFeedback();
	if (DiscardItem.IsValid() || bMap || FacilityIntroPage) return;
	if (Reward || Facility) { bInventory=!bInventory; SelectedItem.Invalidate(); SelectedStat.Reset(); Message=FText::GetEmpty(); bDirty=true; }
	else if (Connection) Connection->ForceClose();
}
FReply UARRunUIWidget::NativeOnPreviewKeyDown(const FGeometry& G,const FKeyEvent& E)
{
	if (E.GetKey()==EKeys::Escape) { Back(); return FReply::Handled(); }
	if (FacilityIntroPage && (E.GetKey()==EKeys::F || E.GetKey()==EKeys::Enter || E.GetKey()==EKeys::SpaceBar))
	{
		if (!E.IsRepeat()) Dispatch(EARRunUIAction::FacilityContinue);
		return FReply::Handled();
	}
	if (E.GetKey()==EKeys::I) { ToggleInventory(); return FReply::Handled(); }
	if (bMap && E.GetKey()==EKeys::M) { CloseByUser(); return FReply::Handled(); }
	return Super::NativeOnPreviewKeyDown(G,E);
}
void UARRunItemSlot::Configure(UARRunUIWidget* W,FGuid InstanceId,bool bIsPassive) { Screen=W; Id=InstanceId; bPassive=bIsPassive; }
TSharedRef<SWidget> UARRunItemSlot::RebuildWidget()
{
	if (!WidgetTree->RootWidget)
	{
		const auto* Theme=Screen.IsValid()?Screen->Style.Get():nullptr; const float CellSize=Theme?Theme->InventorySlotSize:32;
		const float IconSize=FMath::Min(CellSize-10,Theme?Theme->InventoryIconSize:22.f);
		auto* Size=WidgetTree->ConstructWidget<USizeBox>(); Size->SetWidthOverride(CellSize); Size->SetHeightOverride(CellSize); WidgetTree->RootWidget=Size;
		auto* B=WidgetTree->ConstructWidget<UBorder>(); Size->SetContent(B); B->SetPadding(FMargin((CellSize-IconSize)*.5f));
		if (Screen.IsValid() && Screen->Style) B->SetBrush(Screen->Style->Brush(TEXT("slot.normal")));
		auto* Fit=WidgetTree->ConstructWidget<UScaleBox>(); Fit->SetStretch(EStretch::ScaleToFit); B->SetContent(Fit);
		auto* I=WidgetTree->ConstructWidget<UImage>(); Fit->SetContent(I);
		I->SetVisibility(ESlateVisibility::Collapsed);
		if (Screen.IsValid() && Screen->GetConnection())
		{
			FARLoadoutItemDisplayData D;
			if (Screen->GetConnection()->Player()->GetLoadoutComponent()->GetLoadoutItemDisplayData(Id,D))
			{
				if (auto* Icon=D.Icon.LoadSynchronous()) { I->SetBrushFromTexture(Icon); I->SetVisibility(ESlateVisibility::HitTestInvisible); } UARRunTooltip::Attach(this,Screen->Style,FText::FromString(D.DisplayName.ToString()+TEXT("\n")+D.ShortDescription.ToString()));
			}
		}
	}
 if (Screen.IsValid() && Screen->GetConnection()) if (auto* Image=Cast<UImage>(GetWidgetFromName(TEXT("Icon"))))
 { FARLoadoutItemDisplayData D; if(Screen->GetConnection()->Player()->GetLoadoutComponent()->GetLoadoutItemDisplayData(Id,D)) { Image->SetBrushFromTexture(D.Icon.LoadSynchronous(),true); Image->SetVisibility(ESlateVisibility::HitTestInvisible); UARRunTooltip::Attach(this,Screen->Style,FText::FromString(D.DisplayName.ToString()+TEXT("\n")+D.ShortDescription.ToString())); } else Image->SetVisibility(ESlateVisibility::Hidden); }
 return Super::RebuildWidget();
}
FReply UARRunItemSlot::NativeOnMouseButtonDown(const FGeometry& G,const FPointerEvent& E)
{
	if (!Screen.IsValid() || !Id.IsValid()) return FReply::Unhandled();
	if (E.GetEffectingButton()==EKeys::RightMouseButton) { Screen->ShowDiscardConfirmation(Id); return FReply::Handled(); }
	if (E.GetEffectingButton()==EKeys::LeftMouseButton)
		return bPassive ? UWidgetBlueprintLibrary::DetectDragIfPressed(E,this,EKeys::LeftMouseButton).NativeReply : FReply::Handled();
	return FReply::Unhandled();
}
FReply UARRunItemSlot::NativeOnMouseButtonUp(const FGeometry& G,const FPointerEvent& E)
{
	if (E.GetEffectingButton()==EKeys::RightMouseButton && Screen.IsValid()) return FReply::Handled();
	if (E.GetEffectingButton()==EKeys::LeftMouseButton && Screen.IsValid()) { Screen->Dispatch(EARRunUIAction::SelectItem,Id); return FReply::Handled(); }
	return FReply::Unhandled();
}
void UARRunItemSlot::NativeOnDragDetected(const FGeometry& G,const FPointerEvent& E,UDragDropOperation*& Operation)
{
	if (!bPassive) return; Operation=NewObject<UDragDropOperation>(); Operation->Payload=this;
}
bool UARRunItemSlot::NativeOnDrop(const FGeometry& G,const FDragDropEvent& E,UDragDropOperation* Operation)
{
	const auto* Other=Operation ? Cast<UARRunItemSlot>(Operation->Payload) : nullptr;
	return bPassive && Other && Other->bPassive && Screen.IsValid() && Other->Screen==Screen && Screen->GetConnection()->ReorderPassive(Other->Id,Id);
}
