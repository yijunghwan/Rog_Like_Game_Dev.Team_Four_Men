#include "Acquisition/ARRunUIWidget.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunPlayerPreview.h"
#include "Acquisition/ARRunTooltip.h"
#include "Acquisition/ARRewardSessionComponent.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "ARRunUIPrimitives.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Blueprint/DragDropOperation.h"
#include "Components/Button.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "InputCoreTypes.h"
#include "UObject/StrongObjectPtr.h"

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
}
TSharedRef<SWidget> UARRunUIWidget::RebuildWidget() { BuildDefaultLayout(WidgetTree,Style); return Super::RebuildWidget(); }
void UARRunUIWidget::Configure(UARRunUIComponent* Owner,UObject* Value)
{
	Connection=Owner; Context=Value; Reward=Cast<UARRewardSessionComponent>(Value); bInventory=!Reward;
	if (Reward) Reward->OnSessionChanged.AddUniqueDynamic(this,&UARRunUIWidget::MarkDirty); bDirty=true;
}
void UARRunUIWidget::NativeConstruct()
{
	Super::NativeConstruct(); SetIsFocusable(true);
	for (const auto* Name:{TEXT("CloseButton"),TEXT("InventoryButton")}) if (auto* B=Cast<UButton>(GetWidgetFromName(Name)))
	{
		auto* T=WidgetTree->ConstructWidget<UTextBlock>(); T->SetText(FText::FromString(Name==FString(TEXT("CloseButton"))?TEXT("ESC · 이전 단계"):TEXT("I · 인벤토리")));
		if (Style) { T->SetFont(Style->TextFont(10)); T->SetColorAndOpacity(Style->AccentColor); } T->SetJustification(ETextJustify::Center); B->SetContent(T);
		Bind(B,Name==FString(TEXT("CloseButton"))?EARRunUIAction::Close:EARRunUIAction::Inventory);
	}
	Refresh();
}
void UARRunUIWidget::NativeDestruct()
{ if (IsValid(Reward)) Reward->OnSessionChanged.RemoveDynamic(this,&UARRunUIWidget::MarkDirty); Super::NativeDestruct(); }
void UARRunUIWidget::NativeTick(const FGeometry& G,float Delta)
{
	Super::NativeTick(G,Delta); ARRunPixelUI::UpdateScale(GetWidgetFromName(TEXT("PixelScale")),G); if (bDirty) Refresh();
	if (Connection && Connection->Player() && bInventory && !SelectedItem.IsValid())
	{
		const auto Snapshot=Connection->Player()->GetUIManagerComponent()->GetHUDSnapshot();
		for (const auto& Pair:VitalLabels)
		{
			const auto& V=Pair.Key==EARStatType::MaxHealth?Snapshot.Health:Pair.Key==EARStatType::MaxMana?Snapshot.Mana:Snapshot.Stamina;
			if (Pair.Value) Pair.Value->SetText(FText::FromString(FString::Printf(TEXT("%.0f / %.0f"),V.Current,V.Maximum)));
		}
	}
}
UTextBlock* UARRunUIWidget::Text(UPanelWidget* Parent,const FText& Value,int32 FontSize)
{
	auto* T=WidgetTree->ConstructWidget<UTextBlock>(); T->SetText(Value); T->SetAutoWrapText(true);
	if (Style) { T->SetFont(Style->TextFont(FontSize)); T->SetColorAndOpacity(Style->TextColor); }
	if (Parent) Parent->AddChild(T); return T;
}
void UARRunUIWidget::Bind(UButton* B,EARRunUIAction Action,FGuid Id,int32 Revision)
{
	auto* Binding=NewObject<UARRunUIActionBinding>(this); Binding->Screen=this; Binding->Action=Action; Binding->Id=Id; Binding->Revision=Revision;
	Bindings.Add(Binding); B->OnClicked.AddDynamic(Binding,&UARRunUIActionBinding::Invoke);
	if (Style) { FButtonStyle S; S.SetNormal(Style->Brush(TEXT("button.normal"),true)); S.SetHovered(Style->Brush(TEXT("button.hover"),true)); S.SetPressed(Style->Brush(TEXT("button.pressed"),true)); S.SetDisabled(Style->Brush(TEXT("button.disabled"),true)); S.SetNormalPadding(FMargin(0)); S.SetPressedPadding(FMargin(0,1,0,-1)); B->SetStyle(S); }
}
UButton* UARRunUIWidget::Button(UPanelWidget* Parent,const FText& Value,EARRunUIAction Action,FGuid Id,int32 Revision,bool bEnabled)
{
	auto* B=WidgetTree->ConstructWidget<UButton>(); auto* T=Text(nullptr,Value,10); T->SetAutoWrapText(false); T->SetJustification(ETextJustify::Center); B->SetContent(T); B->SetIsEnabled(bEnabled);
	Bind(B,Action,Id,Revision); if (Parent) Parent->AddChild(B); return B;
}
UButton* UARRunUIWidget::ActionAt(UCanvasPanel* C,FVector2D Position,FVector2D Size,const FText& Value,EARRunUIAction Action,FGuid Id,int32 Revision,bool bEnabled,bool bChrome)
{
	auto* B=Button(nullptr,Value,Action,Id,Revision,bEnabled); ARRunPixelUI::Place(C,B,Position,Size);
	if (!bChrome) { FButtonStyle S; S.Normal.DrawAs=S.Hovered.DrawAs=S.Pressed.DrawAs=ESlateBrushDrawType::NoDrawType; S.SetNormalPadding(FMargin(0)); S.SetPressedPadding(FMargin(0)); B->SetStyle(S); } return B;
}
UButton* UARRunUIWidget::RewardButton(int32 Index,bool bReroll) const
{ const auto& List=bReroll?RerollButtons:ChoiceButtons; return List.IsValidIndex(Index)?List[Index].Get():nullptr; }
void UARRunUIWidget::Refresh()
{
	bDirty=false; if (!Connection || !Connection->Player()) return;
	if (Bindings.Num()>2) Bindings.SetNum(2); ChoiceButtons.Reset(); RerollButtons.Reset(); VitalLabels.Reset();
	for (const auto* Name:{TEXT("LeftColumn"),TEXT("RightColumn"),TEXT("RewardCards"),TEXT("RewardRerolls"),TEXT("PageActions"),TEXT("ConfirmContent")}) if (auto* P=Cast<UPanelWidget>(GetWidgetFromName(Name))) P->ClearChildren();
	GetWidgetFromName(TEXT("InventoryPage"))->SetVisibility(bInventory?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
	GetWidgetFromName(TEXT("RewardPage"))->SetVisibility(bInventory?ESlateVisibility::Collapsed:ESlateVisibility::Visible);
	GetWidgetFromName(TEXT("CloseButton"))->SetVisibility(bInventory?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
	GetWidgetFromName(TEXT("MoneyValue"))->SetVisibility(bInventory?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
	if (auto* Title=Cast<UTextBlock>(GetWidgetFromName(TEXT("PageTitle"))))
	{
		Title->SetText(FText::FromString(bInventory?TEXT("모험가의 기록"):TEXT("여정의 보상"))); Title->SetJustification(bInventory?ETextJustify::Left:ETextJustify::Center);
		auto* S=CastChecked<UCanvasPanelSlot>(Title->Slot); S->SetPosition(bInventory?FVector2D(30,20):FVector2D(95,31)); S->SetSize(bInventory?FVector2D(360,22):FVector2D(450,18));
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
	RefreshConfirmation();
}
void UARRunUIWidget::RefreshInventory()
{
	using namespace ARRunPixelUI; auto* P=Connection->Player(); auto* L=P->GetLoadoutComponent();
	auto* Left=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("LeftColumn"))); auto* Right=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("RightColumn"))); if (!Left || !Right) return;
	FARLoadoutItemDisplayData Detail;
	if (SelectedItem.IsValid() && L->GetLoadoutItemDisplayData(SelectedItem,Detail))
	{
		Label(WidgetTree,Style,Left,{2,45},{286,22},Detail.DisplayName,15,ETextJustify::Center,NAME_None,true);
		Picture(WidgetTree,Left,{124,5},{32,32},Detail.Icon.LoadSynchronous());
		Label(WidgetTree,Style,Left,{2,72},{286,18},FText::FromString(Detail.Kind==EARLoadoutItemKind::Weapon?TEXT("장착 무기"):Detail.Kind==EARLoadoutItemKind::ActiveRelic?TEXT("액티브 유물"):TEXT("패시브 유물")),12,ETextJustify::Center);
		auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(Left,Scroll,{3,100},{288,146});
		auto* Content=WidgetTree->ConstructWidget<UVerticalBox>(); Scroll->AddChild(Content);
		Text(Content,Detail.DetailedDescription.IsEmpty()?Detail.ShortDescription:Detail.DetailedDescription);
		for (const auto& S:Detail.ProvidedStats) Text(Content,S.DisplayText);
		for (const auto& S:Detail.Skills) { Text(Content,S.SkillDisplayName); Text(Content,S.SkillDescription,10); }
		if (Detail.Kind==EARLoadoutItemKind::ActiveRelic) ActionAt(Left,{176,228},{112,20},FText::FromString(TEXT("버리기…")),EARRunUIAction::ConfirmDiscard,SelectedItem);
	}
	else
	{
		SelectedItem.Invalidate(); Frame(WidgetTree,Style,Left,{0,0},{290,112});
		Label(WidgetTree,Style,Left,{9,4},{270,15},FText::FromString(TEXT("현재 상태")),10);
		auto* Preview=CreateWidget<UARRunPlayerPreview>(GetOwningPlayer()); Preview->Configure(Connection,Style); Place(Left,Preview,{1,3},{288,110});
			auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(Left,Scroll,{1,121},{291,132});
		auto* List=WidgetTree->ConstructWidget<UVerticalBox>(); Scroll->AddChild(List);
		const auto Views=P->GetStatsComponent()->GetAllFinalStatViews(); const auto Snapshot=P->GetUIManagerComponent()->GetHUDSnapshot();
		TArray<EARStatType> Order={EARStatType::MaxHealth,EARStatType::MaxMana,EARStatType::MaxStamina,EARStatType::AttackPower,EARStatType::SpellPower,EARStatType::AttackSpeed,EARStatType::MoveSpeed,EARStatType::CriticalChance,EARStatType::CriticalDamage};
		for (const auto& V:Views) Order.AddUnique(V.StatType);
		int32 Index=0; for (auto Type:Order)
		{
			const auto* V=Views.FindByPredicate([&](const auto& S){return S.StatType==Type;}); if (!V) continue;
			auto* Size=WidgetTree->ConstructWidget<USizeBox>(); Size->SetHeightOverride(14); List->AddChildToVerticalBox(Size);
			auto* Row=Canvas(WidgetTree); Size->SetContent(Row);
			if (Index++%2==0) { auto* Stripe=WidgetTree->ConstructWidget<UImage>(); Stripe->SetColorAndOpacity(FLinearColor(FColor(27,41,50))); Place(Row,Stripe,{0,0},{278,13}); }
			const auto* N=Style?Style->StatNames.Find(Type):nullptr; FText Name=N?*N:V->DisplayName;
			FString Value=FMath::IsNearlyEqual(V->Breakdown.FinalValue,FMath::RoundToFloat(V->Breakdown.FinalValue))?FString::Printf(TEXT("%.0f"),V->Breakdown.FinalValue):FString::Printf(TEXT("%.1f"),V->Breakdown.FinalValue);
			if (Type==EARStatType::MaxHealth) { Name=FText::FromString(TEXT("체력")); Value=FString::Printf(TEXT("%.0f / %.0f"),Snapshot.Health.Current,Snapshot.Health.Maximum); }
			if (Type==EARStatType::MaxMana) { Name=FText::FromString(TEXT("마나")); Value=FString::Printf(TEXT("%.0f / %.0f"),Snapshot.Mana.Current,Snapshot.Mana.Maximum); }
			if (Type==EARStatType::MaxStamina) { Name=FText::FromString(TEXT("스태미나")); Value=FString::Printf(TEXT("%.0f / %.0f"),Snapshot.Stamina.Current,Snapshot.Stamina.Maximum); }
			if (Type==EARStatType::CriticalChance || Type==EARStatType::CriticalDamage || Type==EARStatType::Evasion || Type==EARStatType::CooldownReduction) Value+=TEXT("%");
			Label(WidgetTree,Style,Row,{7,0},{156,13},Name,12); auto* ValueLabel=Label(WidgetTree,Style,Row,{164,0},{112,13},FText::FromString(Value),12,ETextJustify::Right);
			if (Type==EARStatType::MaxHealth || Type==EARStatType::MaxMana || Type==EARStatType::MaxStamina) VitalLabels.Add(Type,ValueLabel);
			UARRunTooltip::Attach(Row,Style,FText::FromString(Name.ToString()+FString::Printf(TEXT("\n기본 %.2f · 고정 증가 %.2f\n합산 증가 %.2f%% · 최종 배율 %.3f\n최종 %.2f"),V->Breakdown.BaseValue,V->Breakdown.FlatTotal,V->Breakdown.AdditivePercentTotal,V->Breakdown.MultiplicativeProduct,V->Breakdown.FinalValue)));
		}
	}
	const auto Items=L->GetLoadoutInventory();
	Label(WidgetTree,Style,Right,{6,1},{245,18},FText::FromString(TEXT("장착 무기")),12,ETextJustify::Left,NAME_None,true);
	auto* Weapon=Items.FindByPredicate([](const auto& I){return I.Kind==EARLoadoutItemKind::Weapon;});
	auto AddSlot=[&](UCanvasPanel* C,FVector2D Pos,FGuid Id,bool bPassive)
	{ auto* W=CreateWidget<UARRunItemSlot>(GetOwningPlayer()); W->Configure(this,Id,bPassive); Place(C,W,Pos,{40,40}); };
	AddSlot(Right,{6,24},Weapon?Weapon->InstanceId:FGuid(),false);
	Label(WidgetTree,Style,Right,{55,26},{200,18},Weapon && Weapon->Definition?Weapon->Definition->DisplayName:FText::FromString(TEXT("장착 무기 없음")),12,ETextJustify::Left,NAME_None,true);
	Label(WidgetTree,Style,Right,{55,46},{200,15},FText::FromString(TEXT("좌클릭 · 상세 보기")),10);
	Label(WidgetTree,Style,Right,{6,76},{245,18},FText::FromString(TEXT("액티브 유물")),12,ETextJustify::Left,NAME_None,true);
	TArray<FGuid> Active; for (const auto& I:Items) if (I.Kind==EARLoadoutItemKind::ActiveRelic) Active.Add(I.InstanceId);
	for (int32 I=0;I<2;++I) { AddSlot(Right,{6.f+I*58,98},Active.IsValidIndex(I)?Active[I]:FGuid(),false); Label(WidgetTree,Style,Right,{6.f+I*58,137},{40,12},FText::FromString(I?TEXT("R"):TEXT("E")),10,ETextJustify::Center); }
	Label(WidgetTree,Style,Right,{6,149},{168,18},FText::FromString(TEXT("패시브 유물")),12,ETextJustify::Left,NAME_None,true);
	const FString Capacity=P->GetMaxPassiveRelicCount()<0?TEXT("∞"):FString::FromInt(P->GetMaxPassiveRelicCount());
	Label(WidgetTree,Style,Right,{186,149},{67,18},FText::FromString(FString::Printf(TEXT("%d/%s"),L->GetPassiveRelicCount(),*Capacity)),12,ETextJustify::Right,NAME_None,true);
	auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(Right,Scroll,{6,169},{254,96});
	auto* Wrap=WidgetTree->ConstructWidget<UWrapBox>(); Wrap->SetExplicitWrapSize(true); Wrap->SetWrapSize(232); Wrap->SetInnerSlotPadding({18,7}); Scroll->AddChild(Wrap);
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
		const auto& Card=Session.Cards[Index]; auto* Border=Frame(WidgetTree,Style,Cards,{Index*160.f,0},{144,196}); auto* C=Canvas(WidgetTree); Border->SetContent(C);
		FText Name=FText::FromString(TEXT("골드")),Description=FText::FromString(TEXT("이 골드를 획득합니다")),Kind=Name; UTexture2D* Icon=Style && Style->Images.Contains(TEXT("service.money"))?Style->Images[TEXT("service.money")].Get():nullptr;
		if (Card.Relic) { Name=Card.Relic->DisplayName; Description=Card.Relic->ShortDescription; Icon=Card.Relic->Icon.LoadSynchronous(); Kind=FText::FromString(TEXT("유물")); }
		else if (Card.Kind==EARRewardKind::Stat) { Name=Card.Stat.Name; Description=Card.Stat.Description; Icon=Card.Stat.Icon.LoadSynchronous(); Kind=FText::FromString(TEXT("스탯 강화")); }
		Label(WidgetTree,Style,C,{8,9},{128,16},Kind,12,ETextJustify::Center);
		Picture(WidgetTree,C,{56,43},{32,32},Icon); Label(WidgetTree,Style,C,{8,82},{128,18},Name,12,ETextJustify::Center,NAME_None,true);
		auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Scroll->SetScrollBarVisibility(ESlateVisibility::Collapsed); Place(C,Scroll,{10,108},{124,56});
		auto* D=Text(Scroll,Description,12); D->SetWrapTextAt(124); UARRunTooltip::Attach(Border,Style,Description);
		FText Reason; const bool bCanChoose=Reward->CanChoose(Card.CardId,Reason);
		ChoiceButtons.Add(ActionAt(C,{10,170},{124,17},FText::FromString(bCanChoose?FString::Printf(TEXT("+%d 골드"),Card.Gold):Reason.ToString()),EARRunUIAction::ChooseReward,Card.CardId,Card.Revision,bCanChoose));
		RerollButtons.Add(ActionAt(Rerolls,{31.f+Index*160,0},{82,20},FText::FromString(TEXT("리롤")),EARRunUIAction::RerollReward,Card.CardId,Card.Revision,Session.RerollsRemaining>0 && !Session.bCompleted && !Session.bOutcomeUncertain));
	}
	ActionAt(Actions,{0,0},{124,20},FText::FromString(FString::Printf(TEXT("넘기기 +%d 골드"),Session.SkipGold)),EARRunUIAction::SkipReward,FGuid(),0,!Session.bCompleted&&!Session.bOutcomeUncertain);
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
	if (DiscardItem.IsValid() && Action!=EARRunUIAction::Cancel && Action!=EARRunUIAction::ConfirmDiscard && Action!=EARRunUIAction::Close) return;
	switch (Action)
	{
	case EARRunUIAction::Close: Back(); break;
	case EARRunUIAction::Inventory: ToggleInventory(); break;
	case EARRunUIAction::Character: SelectedItem.Invalidate(); bDirty=true; break;
	case EARRunUIAction::SelectItem: SelectedItem=Id; bDirty=true; break;
	case EARRunUIAction::ChooseReward:
		if (Reward) { const auto R=Reward->Choose(Reward->GetSession().SessionId,Id,Revision); ShowResult(R); if (R.IsSuccess()) Connection->ForceClose(); } break;
	case EARRunUIAction::RerollReward:
		if (Reward) ShowResult(Reward->Reroll(Reward->GetSession().SessionId,Id,Revision)); break;
	case EARRunUIAction::SkipReward: CloseByUser(); break;
	case EARRunUIAction::ConfirmDiscard:
		if (Revision==0) ShowDiscardConfirmation(Id);
		else if (DiscardItem==Id) { ShowResult(Connection->Player()->GetAcquisitionComponent()->ExecuteRelicRemoval(Id,EARLoadoutItemKind::ActiveRelic,0,FGuid::NewGuid())); DiscardItem.Invalidate(); } break;
	case EARRunUIAction::Cancel: DiscardItem.Invalidate(); bDirty=true; break;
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
	if (DiscardItem.IsValid()) { DiscardItem.Invalidate(); bDirty=true; return; }
	if (SelectedItem.IsValid()) { SelectedItem.Invalidate(); bDirty=true; return; }
	if (bInventory && Reward) { bInventory=false; Message=FText::GetEmpty(); bDirty=true; return; }
	CloseByUser();
}
void UARRunUIWidget::ToggleInventory()
{
	if (DiscardItem.IsValid()) return;
	if (Reward) { bInventory=!bInventory; SelectedItem.Invalidate(); Message=FText::GetEmpty(); bDirty=true; }
	else if (Connection) Connection->ForceClose();
}
FReply UARRunUIWidget::NativeOnPreviewKeyDown(const FGeometry& G,const FKeyEvent& E)
{
	if (E.GetKey()==EKeys::Escape) { Back(); return FReply::Handled(); }
	if (E.GetKey()==EKeys::I) { ToggleInventory(); return FReply::Handled(); }
	return Super::NativeOnPreviewKeyDown(G,E);
}
void UARRunItemSlot::Configure(UARRunUIWidget* W,FGuid InstanceId,bool bIsPassive) { Screen=W; Id=InstanceId; bPassive=bIsPassive; }
TSharedRef<SWidget> UARRunItemSlot::RebuildWidget()
{
	if (!WidgetTree->RootWidget)
	{
		auto* Size=WidgetTree->ConstructWidget<USizeBox>(); Size->SetWidthOverride(40); Size->SetHeightOverride(40); WidgetTree->RootWidget=Size;
		auto* B=WidgetTree->ConstructWidget<UBorder>(); Size->SetContent(B); B->SetPadding(FMargin(4));
		if (Screen.IsValid() && Screen->Style) B->SetBrush(Screen->Style->Brush(TEXT("slot.normal")));
		auto* I=WidgetTree->ConstructWidget<UImage>(); B->SetContent(I);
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
