#include "Acquisition/ARRunUIWidget.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRewardSessionComponent.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Blueprint/DragDropOperation.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/ScaleBox.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "InputCoreTypes.h"
#include "UObject/StrongObjectPtr.h"

namespace ARRunUILayout
{
	UCanvasPanelSlot* PlaceWidget(UCanvasPanel* Canvas,UWidget* Child,FVector2D Position,FVector2D Size)
	{ auto* S=Canvas->AddChildToCanvas(Child); S->SetPosition(Position); S->SetSize(Size); return S; }
	void Panel(UBorder* B,UARRunUIStyle* Style,FName Key)
	{ if (Style) B->SetBrush(Style->Brush(Key,true)); else B->SetBrushColor(FLinearColor(.04f,.055f,.065f,.98f)); B->SetPadding(FMargin(10)); }
}
void UARRunUIActionBinding::Invoke() { if (Screen.IsValid()) Screen->Dispatch(Action,Id,Revision); }
void UARRunUIWidget::BuildDefaultLayout(UWidgetTree* Tree,UARRunUIStyle* Theme)
{
	if (!Tree || Tree->RootWidget) return;
	using namespace ARRunUILayout;
	auto* Scale=Tree->ConstructWidget<UScaleBox>(); Scale->SetStretch(EStretch::ScaleToFit); Tree->RootWidget=Scale;
	auto* Size=Tree->ConstructWidget<USizeBox>(); Size->SetWidthOverride(640); Size->SetHeightOverride(360); Scale->SetContent(Size);
	auto* C=Tree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(),TEXT("ScreenCanvas")); Size->SetContent(C);
	auto* Main=Tree->ConstructWidget<UBorder>(); Panel(Main,Theme,TEXT("panel.main")); PlaceWidget(C,Main,{25,25},{590,310});
	auto* Title=Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),TEXT("PageTitle")); Title->SetText(FText::FromString(TEXT("상태와 소지품"))); PlaceWidget(C,Title,{40,35},{360,22});
	auto* Money=Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),TEXT("MoneyValue")); Money->SetJustification(ETextJustify::Right); PlaceWidget(C,Money,{390,38},{132,20});
	auto* Inventory=Tree->ConstructWidget<UButton>(UButton::StaticClass(),TEXT("InventoryButton")); PlaceWidget(C,Inventory,{529,34},{35,22});
	auto* Close=Tree->ConstructWidget<UButton>(UButton::StaticClass(),TEXT("CloseButton")); PlaceWidget(C,Close,{572,34},{27,22});
	for (int32 Column=0;Column<2;++Column)
	{
		auto* Border=Tree->ConstructWidget<UBorder>(); Panel(Border,Theme,TEXT("panel.tooltip")); PlaceWidget(C,Border,{38.f+270.f*Column,65},{260,235});
		auto* Scroll=Tree->ConstructWidget<UScrollBox>(); Border->SetContent(Scroll);
		auto* Rows=Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(),Column==0?TEXT("LeftColumn"):TEXT("RightColumn")); Scroll->AddChild(Rows);
	}
	auto* Rewards=Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),TEXT("RewardCards")); PlaceWidget(C,Rewards,{43,70},{552,230});
	auto* Actions=Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),TEXT("PageActions")); PlaceWidget(C,Actions,{308,305},{290,22});
	auto* Msg=Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),TEXT("FooterMessage")); PlaceWidget(C,Msg,{40,305},{260,22});
	auto* Confirm=Tree->ConstructWidget<UBorder>(UBorder::StaticClass(),TEXT("ConfirmPanel")); Panel(Confirm,Theme,TEXT("panel.main")); PlaceWidget(C,Confirm,{160,115},{320,130});
	auto* ConfirmRows=Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(),TEXT("ConfirmContent")); Confirm->SetContent(ConfirmRows); Confirm->SetVisibility(ESlateVisibility::Collapsed);
}
TSharedRef<SWidget> UARRunUIWidget::RebuildWidget() { BuildDefaultLayout(WidgetTree,Style); return Super::RebuildWidget(); }
void UARRunUIWidget::Configure(UARRunUIComponent* Owner,UObject* Value)
{
	Connection=Owner; Context=Value; Reward=Cast<UARRewardSessionComponent>(Value); bInventory=!Reward;
	if (Reward) Reward->OnSessionChanged.AddUniqueDynamic(this,&UARRunUIWidget::MarkDirty);
	bDirty=true;
}
void UARRunUIWidget::NativeConstruct()
{
	Super::NativeConstruct(); SetIsFocusable(true);
	if (auto* B=Cast<UButton>(GetWidgetFromName(TEXT("CloseButton"))))
	{
		auto* T=WidgetTree->ConstructWidget<UTextBlock>(); T->SetText(FText::FromString(TEXT("×"))); if (Style) T->SetFont(Style->TextFont()); B->SetContent(T); Bind(B,EARRunUIAction::Close);
	}
	if (auto* B=Cast<UButton>(GetWidgetFromName(TEXT("InventoryButton"))))
	{
		auto* T=WidgetTree->ConstructWidget<UTextBlock>(); T->SetText(FText::FromString(TEXT("I"))); if (Style) T->SetFont(Style->TextFont()); B->SetContent(T); Bind(B,EARRunUIAction::Inventory);
	}
	Refresh();
}
void UARRunUIWidget::NativeDestruct()
{
	if (IsValid(Reward)) Reward->OnSessionChanged.RemoveDynamic(this,&UARRunUIWidget::MarkDirty);
	Super::NativeDestruct();
}
void UARRunUIWidget::NativeTick(const FGeometry& G,float Delta) { Super::NativeTick(G,Delta); if (bDirty) Refresh(); }
UTextBlock* UARRunUIWidget::Text(UPanelWidget* Parent,const FText& Value,int32 FontSize)
{
	auto* T=WidgetTree->ConstructWidget<UTextBlock>(); T->SetText(Value); T->SetAutoWrapText(true);
	if (Style) { T->SetFont(Style->TextFont(FontSize)); T->SetColorAndOpacity(Style->TextColor); }
	else T->SetFontSize(FontSize>0?FontSize:12);
	if (Parent) { auto* S=Parent->AddChild(T); if (auto* V=Cast<UVerticalBoxSlot>(S)) V->SetPadding(FMargin(0,0,0,6)); }
	return T;
}
void UARRunUIWidget::Bind(UButton* B,EARRunUIAction Action,FGuid Id,int32 Revision)
{
	auto* Binding=NewObject<UARRunUIActionBinding>(this); Binding->Screen=this; Binding->Action=Action; Binding->Id=Id; Binding->Revision=Revision;
	Bindings.Add(Binding); B->OnClicked.AddDynamic(Binding,&UARRunUIActionBinding::Invoke);
	if (Style)
	{
		FButtonStyle S; S.SetNormal(Style->Brush(TEXT("button.normal"),true)); S.SetHovered(Style->Brush(TEXT("button.hover"),true)); S.SetPressed(Style->Brush(TEXT("button.pressed"),true)); S.SetDisabled(Style->Brush(TEXT("button.disabled"),true));
		S.SetNormalPadding(FMargin(7,3)); S.SetPressedPadding(FMargin(7,4,7,2)); B->SetStyle(S);
	}
}
UButton* UARRunUIWidget::Button(UPanelWidget* Parent,const FText& Value,EARRunUIAction Action,FGuid Id,int32 Revision,bool bEnabled)
{
	auto* B=WidgetTree->ConstructWidget<UButton>(); auto* T=Text(nullptr,Value); T->SetAutoWrapText(false); T->SetJustification(ETextJustify::Center); B->SetContent(T); B->SetIsEnabled(bEnabled);
	Bind(B,Action,Id,Revision); if (Parent) { auto* S=Parent->AddChild(B); if (auto* V=Cast<UVerticalBoxSlot>(S)) V->SetPadding(FMargin(0,2)); } return B;
}
void UARRunUIWidget::Refresh()
{
	bDirty=false; if (!Connection || !Connection->Player()) return;
	// Dynamic entries own their bindings; keep the two persistent navigation bindings.
	if (Bindings.Num()>2) Bindings.SetNum(2);
	for (const auto* Name:{TEXT("LeftColumn"),TEXT("RightColumn"),TEXT("RewardCards"),TEXT("PageActions"),TEXT("ConfirmContent")})
		if (auto* P=Cast<UPanelWidget>(GetWidgetFromName(Name))) P->ClearChildren();
	auto* Left=GetWidgetFromName(TEXT("LeftColumn")); auto* Right=GetWidgetFromName(TEXT("RightColumn")); auto* Cards=GetWidgetFromName(TEXT("RewardCards"));
	// Hide the scroll panels (parents of the named dynamic lists), not just their contents.
	for (auto* Column:{Left,Right}) if (Column && Column->GetParent() && Column->GetParent()->GetParent()) Column->GetParent()->GetParent()->SetVisibility(bInventory?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
	if (Cards) Cards->SetVisibility(bInventory?ESlateVisibility::Collapsed:ESlateVisibility::Visible);
	if (auto* T=Cast<UTextBlock>(GetWidgetFromName(TEXT("PageTitle")))) { T->SetText(FText::FromString(bInventory?TEXT("상태와 소지품"):TEXT("보상 선택"))); if (Style) { T->SetFont(Style->TextFont(Style->TitleSize)); T->SetColorAndOpacity(Style->AccentColor); } }
	if (auto* T=Cast<UTextBlock>(GetWidgetFromName(TEXT("MoneyValue")))) { T->SetText(FText::FromString(FString::Printf(TEXT("골드 %.0f"),Connection->Player()->GetAcquisitionComponent()->GetMoney()))); if (Style) T->SetFont(Style->TextFont()); }
	if (bInventory) RefreshInventory(); else RefreshReward();
	if (auto* T=Cast<UTextBlock>(GetWidgetFromName(TEXT("FooterMessage")))) { T->SetText(Message.IsEmpty()?FText::FromString(TEXT("I 소지품 · Esc 이전")):Message); if (Style) T->SetFont(Style->TextFont(10)); }
	RefreshConfirmation();
}
void UARRunUIWidget::RefreshInventory()
{
	auto* P=Connection->Player(); auto* L=P->GetLoadoutComponent();
	auto* Left=Cast<UPanelWidget>(GetWidgetFromName(TEXT("LeftColumn"))); auto* Right=Cast<UPanelWidget>(GetWidgetFromName(TEXT("RightColumn")));
	if (!Left || !Right) return;
	FARLoadoutItemDisplayData Detail;
	if (SelectedItem.IsValid() && L->GetLoadoutItemDisplayData(SelectedItem,Detail))
	{
		Text(Left,Detail.DisplayName,Style?Style->TitleSize:15);
		if (auto* Texture=Detail.Icon.LoadSynchronous()) { auto* I=WidgetTree->ConstructWidget<UImage>(); I->SetBrushFromTexture(Texture); I->SetDesiredSizeOverride({48,48}); Left->AddChild(I); }
		Text(Left,Detail.DetailedDescription.IsEmpty()?Detail.ShortDescription:Detail.DetailedDescription);
		for (const auto& S:Detail.ProvidedStats) Text(Left,S.DisplayText);
		for (const auto& S:Detail.Skills) { Text(Left,S.SkillDisplayName); Text(Left,S.SkillDescription,10); }
		Button(Left,FText::FromString(TEXT("캐릭터 상태로")),EARRunUIAction::Character);
		if (Detail.Kind==EARLoadoutItemKind::ActiveRelic) Button(Left,FText::FromString(TEXT("버리기…")),EARRunUIAction::ConfirmDiscard,SelectedItem,0);
	}
	else
	{
		SelectedItem.Invalidate(); Text(Left,FText::FromString(TEXT("캐릭터 상태")),Style?Style->TitleSize:15);
		for (const auto& S:P->GetStatsComponent()->GetAllFinalStatViews())
		{
			const FText* Name=Style?Style->StatNames.Find(S.StatType):nullptr;
			auto* T=Text(Left,FText::FromString(FString::Printf(TEXT("%s  %.1f"),*(Name?Name->ToString():S.DisplayName.ToString()),S.Breakdown.FinalValue)),10);
			T->SetToolTipText(FText::FromString(FString::Printf(TEXT("기본 %.2f\n고정 증가 %.2f\n합산 증가 %.2f%%\n최종 배율 %.3f\n최종 %.2f"),S.Breakdown.BaseValue,S.Breakdown.FlatTotal,S.Breakdown.AdditivePercentTotal,S.Breakdown.MultiplicativeProduct,S.Breakdown.FinalValue)));
		}
	}
	const auto Items=L->GetLoadoutInventory();
	auto AddSection=[&](const TCHAR* Label,EARLoadoutItemKind Kind)
	{
		Text(Right,FText::FromString(Label)); auto* Wrap=WidgetTree->ConstructWidget<UWrapBox>(); Wrap->SetInnerSlotPadding({4,4}); Right->AddChild(Wrap);
		TArray<FGuid> Order;
		if (Kind==EARLoadoutItemKind::PassiveRelic) Order=Connection->GetPassiveOrder();
		else for (const auto& I:Items) if (I.Kind==Kind) Order.Add(I.InstanceId);
		for (FGuid Id:Order) { auto* Slot=CreateWidget<UARRunItemSlot>(GetOwningPlayer()); Slot->Configure(this,Id,Kind==EARLoadoutItemKind::PassiveRelic); Wrap->AddChild(Slot); }
		if (Order.IsEmpty()) Text(Right,FText::FromString(TEXT("비어 있음")),10);
	};
	AddSection(TEXT("장착 무기"),EARLoadoutItemKind::Weapon); AddSection(TEXT("액티브 유물"),EARLoadoutItemKind::ActiveRelic);
	const FString Capacity=P->GetMaxPassiveRelicCount()<0 ? TEXT("무제한") : FString::FromInt(P->GetMaxPassiveRelicCount());
	const FString Label=FString::Printf(TEXT("패시브 유물 %d/%s"),L->GetPassiveRelicCount(),*Capacity);
	AddSection(*Label,EARLoadoutItemKind::PassiveRelic);
}
void UARRunUIWidget::RefreshReward()
{
	if (!Reward || !Connection) return; auto* Cards=Cast<UPanelWidget>(GetWidgetFromName(TEXT("RewardCards"))); if (!Cards) return;
	const auto Session=Reward->GetSession();
	for (const auto& Card:Session.Cards)
	{
		auto* B=WidgetTree->ConstructWidget<UBorder>(); ARRunUILayout::Panel(B,Style,TEXT("panel.main"));
		auto* Size=WidgetTree->ConstructWidget<USizeBox>(); Size->SetWidthOverride(152); Size->SetHeightOverride(200); B->SetContent(Size);
		auto* Rows=WidgetTree->ConstructWidget<UVerticalBox>(); Size->SetContent(Rows);
		FText Name=FText::FromString(TEXT("골드")),Description; UTexture2D* Icon=nullptr;
		if (Card.Relic) { Name=Card.Relic->DisplayName; Description=Card.Relic->ShortDescription; Icon=Card.Relic->Icon.LoadSynchronous(); }
		else if (Card.Kind==EARRewardKind::Stat) { Name=Card.Stat.Name; Description=Card.Stat.Description; Icon=Card.Stat.Icon.LoadSynchronous(); }
		Text(Rows,Name,Style?Style->TitleSize:15);
		if (Icon) { auto* I=WidgetTree->ConstructWidget<UImage>(); I->SetBrushFromTexture(Icon); I->SetDesiredSizeOverride({32,32}); Rows->AddChild(I); }
		Text(Rows,Description,10); Text(Rows,FText::FromString(FString::Printf(TEXT("골드 +%d"),Card.Gold)));
		FText Reason; const bool bCanChoose=Reward->CanChoose(Card.CardId,Reason);
		Button(Rows,FText::FromString(TEXT("선택")),EARRunUIAction::ChooseReward,Card.CardId,Card.Revision,bCanChoose);
		Button(Rows,FText::FromString(TEXT("이 칸 리롤")),EARRunUIAction::RerollReward,Card.CardId,Card.Revision,Session.RerollsRemaining>0&&!Session.bCompleted&&!Session.bOutcomeUncertain);
		if (!bCanChoose) Text(Rows,Reason,10);
		auto* S=Cards->AddChild(B); if (auto* H=Cast<UHorizontalBoxSlot>(S)) H->SetPadding(FMargin(0,0,6,0));
	}
	auto* Actions=Cast<UPanelWidget>(GetWidgetFromName(TEXT("PageActions")));
	Button(Actions,FText::FromString(FString::Printf(TEXT("넘기기 · 골드 +%d"),Session.SkipGold)),EARRunUIAction::SkipReward,FGuid(),0,!Session.bCompleted&&!Session.bOutcomeUncertain);
	Message=Message.IsEmpty()?FText::FromString(FString::Printf(TEXT("행운 %.0f · 리롤 %d회"),Session.Luck,Session.RerollsRemaining)):Message;
}
void UARRunUIWidget::RefreshConfirmation()
{
	auto* Panel=GetWidgetFromName(TEXT("ConfirmPanel")); if (!Panel) return;
	Panel->SetVisibility(DiscardItem.IsValid()?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
	if (!DiscardItem.IsValid()) return;
	auto* Rows=Cast<UPanelWidget>(GetWidgetFromName(TEXT("ConfirmContent")));
	FARLoadoutItemDisplayData D;
	if (!Connection->Player()->GetLoadoutComponent()->GetLoadoutItemDisplayData(DiscardItem,D) || D.Kind!=EARLoadoutItemKind::ActiveRelic)
	{ DiscardItem.Invalidate(); Panel->SetVisibility(ESlateVisibility::Collapsed); return; }
	Text(Rows,FText::FromString(D.DisplayName.ToString()+TEXT("을(를) 파괴할까요?")));
	Text(Rows,FText::FromString(TEXT("월드에 떨어지지 않으며 되돌릴 수 없습니다.")),10);
	Button(Rows,FText::FromString(TEXT("파괴 확정")),EARRunUIAction::ConfirmDiscard,DiscardItem,1);
	Button(Rows,FText::FromString(TEXT("취소")),EARRunUIAction::Cancel);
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
		if (Screen.IsValid() && Screen->GetConnection())
		{
			FARLoadoutItemDisplayData D;
			if (Screen->GetConnection()->Player()->GetLoadoutComponent()->GetLoadoutItemDisplayData(Id,D))
			{
				I->SetBrushFromTexture(D.Icon.LoadSynchronous()); SetToolTipText(FText::FromString(D.DisplayName.ToString()+TEXT("\n")+D.ShortDescription.ToString()));
			}
		}
	}
	return Super::RebuildWidget();
}
FReply UARRunItemSlot::NativeOnMouseButtonDown(const FGeometry& G,const FPointerEvent& E)
{
	if (!Screen.IsValid()) return FReply::Unhandled();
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
