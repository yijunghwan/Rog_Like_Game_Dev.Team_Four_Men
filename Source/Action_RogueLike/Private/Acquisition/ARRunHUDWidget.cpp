#include "Acquisition/ARRunHUDWidget.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ProgressBar.h"
#include "Components/ScaleBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Map/ARMapRuntimeComponent.h"
#include "EngineUtils.h"

void UARRunHUDWidget::BuildDefaultLayout(UWidgetTree* Tree,UARRunUIStyle* Theme)
{
	if (!Tree || Tree->RootWidget) return;
	auto* Scale=Tree->ConstructWidget<UScaleBox>(); Scale->SetStretch(EStretch::ScaleToFit); Tree->RootWidget=Scale;
	auto* Size=Tree->ConstructWidget<USizeBox>(); Size->SetWidthOverride(640); Size->SetHeightOverride(360); Scale->SetContent(Size);
	auto* C=Tree->ConstructWidget<UCanvasPanel>(); Size->SetContent(C);
	auto Rect=[C](UWidget* W,FVector2D P,FVector2D S){ auto* Slot=C->AddChildToCanvas(W); Slot->SetPosition(P); Slot->SetSize(S); };
	const TArray<const TCHAR*> Bars={TEXT("HealthBar"),TEXT("ManaBar"),TEXT("StaminaBar")};
	const TArray<const TCHAR*> Labels={TEXT("HealthValue"),TEXT("ManaValue"),TEXT("StaminaValue")};
	const TArray<FLinearColor> Colors={{.75f,.12f,.17f,1},{.12f,.4f,.72f,1},{.18f,.6f,.3f,1}};
	for (int32 I=0;I<3;++I)
	{
		auto* Back=Tree->ConstructWidget<UBorder>(); Back->SetPadding(FMargin(3));
		if (Theme) Back->SetBrush(Theme->Brush(TEXT("panel.main"),true)); Rect(Back,{12,12.f+I*18},{124,16});
		auto* O=Tree->ConstructWidget<UOverlay>(); Back->SetContent(O);
		auto* Bar=Tree->ConstructWidget<UProgressBar>(UProgressBar::StaticClass(),FName(Bars[I])); Bar->SetFillColorAndOpacity(Colors[I]); O->AddChildToOverlay(Bar)->SetHorizontalAlignment(HAlign_Fill);
		auto* T=Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),FName(Labels[I])); T->SetJustification(ETextJustify::Center);
		if (Theme) T->SetFont(Theme->TextFont(10)); auto* S=O->AddChildToOverlay(T); S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Center);
	}
	auto* Effects=Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),TEXT("StatEffectIcons")); Rect(Effects,{12,81},{300,40});
	auto* Weapon=Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),TEXT("WeaponName")); if (Theme) Weapon->SetFont(Theme->TextFont(10)); Rect(Weapon,{12,66},{255,14});
	auto* Money=Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),TEXT("RunMoney")); if (Theme) Money->SetFont(Theme->TextFont()); Money->SetJustification(ETextJustify::Right); Rect(Money,{450,12},{175,18});
	auto* Skills=Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),TEXT("SkillStrip")); Rect(Skills,{220,297},{260,43});
	auto* ResourceSkills=Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),TEXT("ResourceSkillStrip")); Rect(ResourceSkills,{500,297},{50,43});
	auto* State=Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),TEXT("WeaponStateHost")); Rect(State,{200,278},{300,18});
}
TSharedRef<SWidget> UARRunHUDWidget::RebuildWidget() { BuildDefaultLayout(WidgetTree,Style); return Super::RebuildWidget(); }
void UARRunHUDWidget::NativeTick(const FGeometry& G,float Delta)
{ Super::NativeTick(G,Delta); RefreshDelay-=Delta; if (RefreshDelay<=0) { RefreshDelay=.1f; RefreshRuntimeData(); } }
void UARRunHUDWidget::RefreshRuntimeData()
{
	auto* P=Cast<AARPlayerCharacter>(GetOwningPlayerPawn()); if (!P || !P->GetUIManagerComponent()) return;
	const auto Data=P->GetUIManagerComponent()->GetHUDSnapshot();
	if (auto* T=Cast<UTextBlock>(GetWidgetFromName(TEXT("WeaponName")))) T->SetText(Data.bHasEquippedWeapon && Data.EquippedWeapon.Definition ? Data.EquippedWeapon.Definition->DisplayName:FText::GetEmpty());
	const auto* Connection=P->FindComponentByClass<UARRunUIComponent>();
	const int32 Floor=Connection?Connection->GetFloorNumber():0;
	if (auto* T=Cast<UTextBlock>(GetWidgetFromName(TEXT("RunMoney")))) T->SetText(FText::FromString(FString::Printf(TEXT("%d층 · 골드 %.0f"),Floor,P->GetAcquisitionComponent()->GetMoney())));
	for (const bool bResource:{false,true}) if (auto* Rows=Cast<UHorizontalBox>(GetWidgetFromName(bResource?TEXT("ResourceSkillStrip"):TEXT("SkillStrip"))))
	{
		TArray<FARRegisteredSkillUIData> Skills=Data.Skills;
		Skills.RemoveAll([bResource](const FARRegisteredSkillUIData& S)
		{
			const auto* D=S.SourceDefinition.Get();
			return S.InputTag==ARGameplayTags::Input_Skill_Primary || (D && D->RunHUDHiddenSkills.Contains(S.SkillId))
				|| bResource!=(D && D->RunHUDResourceSkills.Contains(S.SkillId));
		});
		Skills.StableSort([](const FARRegisteredSkillUIData& A,const FARRegisteredSkillUIData& B)
		{
			if ((A.ActiveRelicSlot>0)!=(B.ActiveRelicSlot>0)) return A.ActiveRelicSlot==0;
			if (A.ActiveRelicSlot!=B.ActiveRelicSlot) return A.ActiveRelicSlot<B.ActiveRelicSlot;
			return A.HUDSortOrder<B.HUDSortOrder;
		});
		auto& Cached=bResource?CachedResourceSkills:CachedSkills;
		auto& Labels=bResource?ResourceSkillLabels:SkillLabels;
		TArray<FGuid> Keys; for (const auto& Skill:Skills) Keys.Add(Skill.RegisteredHandle.Id);
		const bool bRebuild=Keys!=Cached;
		if (bRebuild) { Rows->ClearChildren(); Labels.Reset(); Cached=Keys; }
		for (int32 Index=0;Index<Skills.Num();++Index)
		{
			const auto& Skill=Skills[Index];
			UTextBlock* Label=Labels.IsValidIndex(Index)?Labels[Index].Get():nullptr;
			if (bRebuild)
			{
			auto* Size=WidgetTree->ConstructWidget<USizeBox>(); Size->SetWidthOverride(40); Size->SetHeightOverride(40);
			auto* Border=WidgetTree->ConstructWidget<UBorder>(); Border->SetPadding(FMargin(4)); if (Style) Border->SetBrush(Style->Brush(TEXT("slot.normal"))); Size->SetContent(Border);
			auto* Overlay=WidgetTree->ConstructWidget<UOverlay>(); Border->SetContent(Overlay);
			auto* Icon=WidgetTree->ConstructWidget<UImage>(); Icon->SetBrushFromTexture(Skill.Icon.LoadSynchronous()); Overlay->AddChildToOverlay(Icon);
			Label=WidgetTree->ConstructWidget<UTextBlock>(); if (Style) Label->SetFont(Style->TextFont(10));
			auto* L=Overlay->AddChildToOverlay(Label); L->SetHorizontalAlignment(HAlign_Center); L->SetVerticalAlignment(VAlign_Bottom);
			Size->SetToolTipText(FText::FromString(Skill.DisplayName.ToString()+TEXT("\n")+Skill.Description.ToString()+FString::Printf(TEXT("\nMP %.0f · ST %.0f"),Skill.ResourceCost.Mana,Skill.ResourceCost.Stamina)));
			Rows->AddChildToHorizontalBox(Size)->SetPadding(FMargin(2,0));
			Labels.Add(Label);
			}
			FString Input=Skill.InputTag.GetTagName().ToString(); int32 Dot=0; if (Input.FindLastChar('.',Dot)) Input=Input.Mid(Dot+1);
			if (Input==TEXT("MouseRight")) Input=TEXT("RMB");
			const FString Value=Skill.CooldownRemaining>0?FString::Printf(TEXT("%.1f"),Skill.CooldownRemaining):Skill.ActiveRelicSlot>0?FString::Printf(TEXT("R%d"),Skill.ActiveRelicSlot):Input;
			if (Label) Label->SetText(FText::FromString(Value));
		}
	}
	if (auto* Host=Cast<UHorizontalBox>(GetWidgetFromName(TEXT("WeaponStateHost"))))
	{
		TArray<FGameplayTag> Keys;
		if (Data.bHasEquippedWeapon && Data.EquippedWeapon.Definition) for (const auto& S:Data.EquippedWeapon.UIStates)
		{
			const auto* D=Data.EquippedWeapon.Definition->UIStateDisplayDefinitions.FindByPredicate([&](const FARUIStateDisplayDefinition& V){return V.StateId==S.StateId;});
			if (D && D->Placement!=EARItemUIStatePlacement::Details) Keys.Add(S.StateId);
		}
		const bool bRebuild=Keys!=CachedStates || CachedWeapon!=Data.EquippedWeapon.InstanceId;
		if (bRebuild) { Host->ClearChildren(); StateLabels.Reset(); CachedStates=Keys; CachedWeapon=Data.EquippedWeapon.InstanceId; }
		int32 Index=0;
		if (Data.bHasEquippedWeapon && Data.EquippedWeapon.Definition) for (const auto& State:Data.EquippedWeapon.UIStates)
		{
			const auto* D=Data.EquippedWeapon.Definition->UIStateDisplayDefinitions.FindByPredicate([&](const FARUIStateDisplayDefinition& V){return V.StateId==State.StateId;});
			if (!D || D->Placement==EARItemUIStatePlacement::Details) continue;
			UTextBlock* T=StateLabels.IsValidIndex(Index)?StateLabels[Index].Get():nullptr;
			if (bRebuild)
			{
				auto* Row=WidgetTree->ConstructWidget<UHorizontalBox>();
				auto* Size=WidgetTree->ConstructWidget<USizeBox>(); Size->SetWidthOverride(15); Size->SetHeightOverride(15);
				auto* Icon=WidgetTree->ConstructWidget<UImage>(); Icon->SetBrushFromTexture(D->Icon.LoadSynchronous()); Size->SetContent(Icon); Row->AddChildToHorizontalBox(Size);
				T=WidgetTree->ConstructWidget<UTextBlock>(); if (Style) { T->SetFont(Style->TextFont(9)); T->SetColorAndOpacity(Style->AccentColor); }
				Row->AddChildToHorizontalBox(T)->SetPadding(FMargin(2,0));
				Row->SetToolTipText(D->DisplayName); Host->AddChildToHorizontalBox(Row)->SetPadding(FMargin(3,0)); StateLabels.Add(T);
			}
			if (T)
			{
				const FString Value=D->DisplayType==EARItemUIStateDisplayType::SmallStack?FString::Printf(TEXT("%.0f/%.0f"),State.CurrentValue,State.MaximumValue)
					:State.EffectiveDisplayType==EARItemUIStateDisplayType::Number
					?FString::Printf(TEXT("%.1f"),State.CurrentValue)
					:State.EffectiveDisplayType==EARItemUIStateDisplayType::Gauge?FString::Printf(TEXT("%.1fs"),State.CurrentValue)
					:FString::Printf(TEXT("%.0f/%.0f"),State.CurrentValue,State.MaximumValue);
				T->SetText(FText::FromString(Value));
			}
			++Index;
		}
	}
}
