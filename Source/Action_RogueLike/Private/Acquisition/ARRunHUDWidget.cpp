#include "Acquisition/ARRunHUDWidget.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARRunTooltip.h"
#include "ARRunUIPrimitives.h"
#include "Components/ProgressBar.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Status/ARStatusEffectDefinition.h"
#include "Map/ARMapDefinition.h"

namespace ARLeftHUD
{
using namespace ARRunPixelUI;
FString Seconds(float Time)
{ return Time>=1?FString::Printf(TEXT("%d"),FMath::CeilToInt(Time)):FString::Printf(TEXT("%.1f"),FMath::Max(0.f,Time)); }
UImage* Solid(UWidgetTree* Tree,UCanvasPanel* Parent,FVector2D At,FVector2D Size,FLinearColor Color,FName Name=NAME_None)
{
	auto* Image=Tree->ConstructWidget<UImage>(UImage::StaticClass(),Name.IsNone()?NAME_None:MakeUniqueObjectName(Tree,UImage::StaticClass(),Name)); Image->SetColorAndOpacity(Color);
	Image->SetVisibility(ESlateVisibility::HitTestInvisible); Place(Parent,Image,At,Size); return Image;
}
FVector2D SkillPosition(int32 WeaponIndex,int32 RelicIndex,int32 WeaponCount,bool bNarrow)
{ return RelicIndex>=0?FVector2D(bNarrow?RelicIndex*23:WeaponCount*23+4+RelicIndex*23,bNarrow?38:0):FVector2D(WeaponIndex*23,0); }
void EnsureBackdrops(UWidgetTree* Tree)
{
	auto* Screen=Tree?Cast<UCanvasPanel>(Tree->FindWidget(TEXT("ScreenCanvas"))):nullptr; if (!Screen) return;
	for (const FName Name:{FName(TEXT("ResourceBackdrop")),FName(TEXT("WeaponBackdrop"))})
	{
		if (Tree->FindWidget(Name)) continue;
		auto* Panel=Canvas(Tree,Name); Panel->SetVisibility(ESlateVisibility::HitTestInvisible);
		auto* Cell=Place(Screen,Panel,{8,8},{124,58}); Cell->SetZOrder(-20);
		if (Name==TEXT("WeaponBackdrop")) Cell->SetAnchors(FAnchors(0,1));
		Solid(Tree,Panel,{0,0},{124,58},FLinearColor(.26f,.29f,.28f,.32f));
		Solid(Tree,Panel,{1,1},{122,56},FLinearColor(.018f,.027f,.035f,.72f));
	}
}
void BackdropRect(UWidgetTree* Tree,FName Name,FVector2D At,FVector2D Size,bool bVisible=true)
{
	auto* Panel=Tree?Cast<UCanvasPanel>(Tree->FindWidget(Name)):nullptr; if (!Panel) return;
	Panel->SetVisibility(bVisible?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
	auto* Cell=CastChecked<UCanvasPanelSlot>(Panel->Slot); Cell->SetPosition(At); Cell->SetSize(Size);
	for (int32 I=0;I<Panel->GetChildrenCount();++I) CastChecked<UCanvasPanelSlot>(Panel->GetChildAt(I)->Slot)->SetSize(Size-FVector2D(I*2,I*2));
}
}

void UARRunHUDWidget::BuildDefaultLayout(UWidgetTree* Tree,UARRunUIStyle* Theme)
{
	if (!Tree || Tree->RootWidget) return; using namespace ARRunPixelUI; using namespace ARLeftHUD;
	auto* Screen=Root(Tree); auto* Resources=Canvas(Tree,TEXT("ResourceGroup")); Place(Screen,Resources,{12,12},{116,50});
	const TCHAR* Bars[]={TEXT("HealthBar"),TEXT("ManaBar"),TEXT("StaminaBar")};
	const TCHAR* Values[]={TEXT("HealthValue"),TEXT("ManaValue"),TEXT("StaminaValue")};
	const TCHAR* Labels[]={TEXT("체력"),TEXT("마나"),TEXT("ST")};
	const FName Fills[]={TEXT("bar.fill.health"),TEXT("bar.fill.mana"),TEXT("bar.fill.stamina")};
	for (int32 I=0;I<3;++I)
	{
		const float Y=I*18.f; Label(Tree,Theme,Resources,{0,Y+1},{24,13},FText::FromString(Labels[I]),9);
		// Flat one-pixel frame replaces the old texture's decorative interior squares.
		Solid(Tree,Resources,{26,Y},{90,14},FLinearColor(FColor(123,119,94)));
		auto* Track=Canvas(Tree,FName(*FString::Printf(TEXT("ResourceTrack%d"),I))); Place(Resources,Track,{27,Y+1},{88,12});
		Solid(Tree,Track,{0,0},{88,12},FLinearColor(.015f,.023f,.032f,.94f));
		auto* Overlay=Tree->ConstructWidget<UOverlay>(); Place(Track,Overlay,{0,0},{88,12});
		auto Bar=[&](FName Name,FName Fill)
		{
			auto* B=Tree->ConstructWidget<UProgressBar>(UProgressBar::StaticClass(),Name); FProgressBarStyle S;
			S.BackgroundImage.DrawAs=ESlateBrushDrawType::NoDrawType; if (Theme) S.FillImage=Theme->Brush(Fill);
			B->SetWidgetStyle(S); B->SetFillColorAndOpacity(FLinearColor::White); B->SetBorderPadding({0,0}); B->SetBarFillStyle(EProgressBarFillStyle::Scale);
			auto* Slot=Overlay->AddChildToOverlay(B); Slot->SetHorizontalAlignment(HAlign_Fill); Slot->SetVerticalAlignment(VAlign_Fill);
		};
		if (I==0) Bar(TEXT("ShieldBar"),TEXT("bar.fill.shield")); Bar(Bars[I],Fills[I]);
		Label(Tree,Theme,Resources,{28,Y+1},{86,12},FText::GetEmpty(),9,ETextJustify::Center,Values[I]);
	}
	Label(Tree,Theme,Resources,{91,1},{23,12},FText::GetEmpty(),9,ETextJustify::Right,TEXT("ShieldValue"));
	Place(Screen,Canvas(Tree,TEXT("RunEffectIcons")),{12,70},{116,72});
	Place(Screen,Canvas(Tree,TEXT("WeaponStateHost")),{12,-116},{116,32});
	auto* Counters=Canvas(Tree,TEXT("WeaponCounters")); Place(Screen,Counters,{12,-76},{116,14});
	Place(Counters,Canvas(Tree,TEXT("StateCounters")),{0,0},{82,14}); Place(Counters,Canvas(Tree,TEXT("ResourceSkillStrip")),{82,0},{34,14});
	Place(Screen,Canvas(Tree,TEXT("SkillStrip")),{12,-50},{116,38}); auto* Charges=Canvas(Tree,TEXT("SkillCharges")); Place(Screen,Charges,{12,-50},{116,38}); Charges->SetVisibility(ESlateVisibility::HitTestInvisible);
	auto* Map=Canvas(Tree,TEXT("MiniMap")); Place(Screen,Map,{-76,12},{64,64}); Map->SetClipping(EWidgetClipping::ClipToBoundsAlways);
	Label(Tree,Theme,Screen,{-76,80},{64,12},FText::GetEmpty(),9,ETextJustify::Center,TEXT("RunFloor"),true);
	Label(Tree,Theme,Screen,{-76,92},{64,12},FText::GetEmpty(),9,ETextJustify::Center,TEXT("RunMoney")); ApplyViewportAnchors(Tree);
}
void UARRunHUDWidget::ApplyViewportAnchors(UWidgetTree* Tree)
{
	auto* Screen=Tree?Cast<UCanvasPanel>(Tree->FindWidget(TEXT("ScreenCanvas"))):nullptr; if (!Screen) return;
	for (auto* Child:Screen->GetAllChildren()) if (auto* Slot=Cast<UCanvasPanelSlot>(Child->Slot))
	{
		const FName Name=Child->GetFName();
		if (Name==TEXT("MiniMap") || Name==TEXT("RunFloor") || Name==TEXT("RunMoney")) Slot->SetAnchors(FAnchors(1,0));
		if (Name==TEXT("SkillStrip") || Name==TEXT("SkillCharges") || Name==TEXT("WeaponCounters") || Name==TEXT("WeaponStateHost")) Slot->SetAnchors(FAnchors(0,1));
	}
}
void UARRunHUDWidget::ApplyReadabilityLayout(UWidgetTree* Tree,UARRunUIStyle* Theme) { ApplyViewportAnchors(Tree); }
void UARRunHUDWidget::ApplyResponsiveLayout()
{
	auto Rect=[&](FName Name,FVector2D At,FVector2D Size) { if (auto* W=GetWidgetFromName(Name)) if (auto* Slot=Cast<UCanvasPanelSlot>(W->Slot)) { Slot->SetPosition(At); Slot->SetSize(Size); } };
	const float Width=bNarrow?100:116,SkillY=bNarrow?-84:-50; Rect(TEXT("ResourceGroup"),{12,12},{Width,50});
	if (auto* Group=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("ResourceGroup"))))
	{
		for (auto* W:Group->GetAllChildren()) if (auto* CellSlot=Cast<UCanvasPanelSlot>(W->Slot)) if (CellSlot->GetPosition().X==26) CellSlot->SetSize({Width-26,14});
		for (int32 I=0;I<3;++I) if (auto* Track=Cast<UCanvasPanel>(GetWidgetFromName(FName(*FString::Printf(TEXT("ResourceTrack%d"),I)))))
		{ CastChecked<UCanvasPanelSlot>(Track->Slot)->SetSize({Width-28,12}); for (auto* W:Track->GetAllChildren()) CastChecked<UCanvasPanelSlot>(W->Slot)->SetSize({Width-28,12}); }
	}
	Rect(TEXT("ShieldValue"),{Width-25,1},{23,12});
	Rect(TEXT("SkillStrip"),{12,SkillY},{bNarrow?66.f:116.f,bNarrow?72.f:38.f}); Rect(TEXT("SkillCharges"),{12,SkillY},{bNarrow?66.f:116.f,bNarrow?72.f:38.f});
	Rect(TEXT("WeaponCounters"),{12,bNarrow?-124.f:-76.f},{Width,bNarrow?28.f:14.f}); Rect(TEXT("ResourceSkillStrip"),{bNarrow?0.f:82.f,bNarrow?14.f:0.f},{34,14});
	Rect(TEXT("RunEffectIcons"),{12,70},{Width,72}); bLayoutDirty=true; CachedEffects.Reset(); CachedSkills.Reset(); CachedResourceSkills.Reset();
}
TSharedRef<SWidget> UARRunHUDWidget::RebuildWidget() { BuildDefaultLayout(WidgetTree,Style); ARLeftHUD::EnsureBackdrops(WidgetTree); return Super::RebuildWidget(); }
void UARRunHUDWidget::NativeConstruct()
{ Super::NativeConstruct(); HealthValue=nullptr; ManaValue=nullptr; StaminaValue=nullptr; ApplyViewportAnchors(WidgetTree); ApplyResponsiveLayout(); }
void UARRunHUDWidget::NativeTick(const FGeometry& G,float Delta)
{
	Super::NativeTick(G,Delta); ARRunPixelUI::UpdateScale(this,G,true,true);
	const auto View=ARRunUILayout::CameraRect(this,G).GetSize(); const bool Narrow=View.X/FMath::Max(1.,View.Y)<1.6;
	if (bNarrow!=Narrow) { bNarrow=Narrow; ApplyResponsiveLayout(); RefreshDelay=0; }
	RefreshDelay-=Delta; if (RefreshDelay<=0) { RefreshDelay=.1f; RefreshRuntimeData(); }
}
void UARRunHUDWidget::RefreshRuntimeData()
{
	using namespace ARRunPixelUI; using namespace ARLeftHUD;
	auto* Player=Cast<AARPlayerCharacter>(GetOwningPlayerPawn()); if (!Player || !Player->GetUIManagerComponent()) return;
	SetRenderOpacity(Player->GetUIManagerComponent()->IsScreenOpen()?0:1);
	const auto Data=Player->GetUIManagerComponent()->GetHUDSnapshot(); auto* Connection=Player->FindComponentByClass<UARRunUIComponent>();
	auto Text=[&](FName Name,const FString& Value) { if (auto* W=Cast<UTextBlock>(GetWidgetFromName(Name))) W->SetText(FText::FromString(Value)); };
	Text(TEXT("RunFloor"),FString::Printf(TEXT("%d층 · 골드"),Connection?Connection->GetFloorNumber():0)); Text(TEXT("RunMoney"),FText::AsNumber(FMath::RoundToInt64(Player->GetAcquisitionComponent()->GetMoney())).ToString());
	const FARHUDResourceValue Vitals[]={Data.Health,Data.Mana,Data.Stamina}; const TCHAR* Names[]={TEXT("HealthValue"),TEXT("ManaValue"),TEXT("StaminaValue")}; const float Width=bNarrow?100:116;
	for (int32 I=0;I<3;++I)
	{
		Text(Names[I],FString::Printf(TEXT("%.0f/%.0f"),Vitals[I].Current,Vitals[I].Maximum));
		if (auto* W=GetWidgetFromName(Names[I])) if (auto* CellSlot=Cast<UCanvasPanelSlot>(W->Slot)) CellSlot->SetSize({Width-30-(I==0 && Data.Shield>0?24:0),12});
	}
	Text(TEXT("ShieldValue"),Data.Shield>0?FString::Printf(TEXT("+%.0f"),Data.Shield):FString());
	const auto* Definition=Data.bHasEquippedWeapon?Data.EquippedWeapon.Definition.Get():nullptr; TArray<FARRegisteredSkillUIData> Main,Resource;
	for (const auto& S:Data.Skills)
	{
		const auto* D=S.SourceDefinition.Get(); if (S.InputTag==ARGameplayTags::Input_Skill_Primary || (D && D->RunHUDHiddenSkills.Contains(S.SkillId))) continue;
		(D && D->RunHUDResourceSkills.Contains(S.SkillId)?Resource:Main).Add(S);
	}
	Main.StableSort([](const auto& A,const auto& B) { if ((A.ActiveRelicSlot>0)!=(B.ActiveRelicSlot>0)) return A.ActiveRelicSlot==0; return A.ActiveRelicSlot!=B.ActiveRelicSlot?A.ActiveRelicSlot<B.ActiveRelicSlot:A.HUDSortOrder<B.HUDSortOrder; });
	const int32 WeaponCount=Main.FilterByPredicate([](const auto& S){return S.ActiveRelicSlot==0;}).Num();
	const bool Wrap=bNarrow && WeaponCount>0 && Main.Num()>WeaponCount;
	const float SkillY=Wrap?-84.f:-50.f,SkillHeight=Wrap?76.f:38.f,CounterHeight=bNarrow && !Resource.IsEmpty()?28.f:14.f;
	const float CounterY=SkillY-12-CounterHeight;
	for (const FName Name:{FName(TEXT("SkillStrip")),FName(TEXT("SkillCharges"))}) if (auto* W=GetWidgetFromName(Name)) if (auto* Cell=Cast<UCanvasPanelSlot>(W->Slot))
	{ Cell->SetPosition({12,SkillY}); Cell->SetSize({bNarrow?66.f:116.f,SkillHeight}); }
	if (auto* W=GetWidgetFromName(TEXT("WeaponCounters"))) if (auto* Cell=Cast<UCanvasPanelSlot>(W->Slot)) { Cell->SetPosition({12,CounterY}); Cell->SetSize({Width,CounterHeight}); }
	auto Input=[](const auto& S) { if (S.ActiveRelicSlot) return FString(S.ActiveRelicSlot==1?TEXT("E"):TEXT("R")); FString Name=S.InputTag.GetTagName().ToString(); int32 Dot; if (Name.FindLastChar('.',Dot)) Name=Name.Mid(Dot+1); return Name==TEXT("MouseRight")?FString(TEXT("RMB")):Name; };
	for (bool bResource:{false,true}) if (auto* Host=Cast<UCanvasPanel>(GetWidgetFromName(bResource?TEXT("ResourceSkillStrip"):TEXT("SkillStrip"))))
	{
		const auto& Skills=bResource?Resource:Main; auto& Cached=bResource?CachedResourceSkills:CachedSkills; auto& Labels=bResource?ResourceSkillLabels:SkillLabels;
		TArray<FGuid> Keys; for (const auto& S:Skills) Keys.Add(S.RegisteredHandle.Id); const bool Rebuild=bLayoutDirty || Keys!=Cached || CachedWeapon!=Data.EquippedWeapon.InstanceId;
		if (Rebuild) { Host->ClearChildren(); Labels.Reset(); Cached=Keys; if (!bResource) SkillMasks.Reset(); }
		int32 ActiveIndex=0;
		for (int32 I=0;I<Skills.Num();++I)
		{
			const auto& Skill=Skills[I]; UTextBlock* Cool=Labels.IsValidIndex(I)?Labels[I].Get():nullptr;
			const int32 RelicIndex=Skill.ActiveRelicSlot?ActiveIndex++:-1;
			if (Rebuild)
			{
				auto* Cell=Canvas(WidgetTree); const auto At=SkillPosition(I,RelicIndex,WeaponCount,Wrap); Place(Host,Cell,bResource?FVector2D(I*34.f,0):At,bResource?FVector2D(34,14):FVector2D(20,38));
				if (bResource) { Picture(WidgetTree,Cell,{0,1},{10,10},Skill.Icon.LoadSynchronous()); Label(WidgetTree,Style,Cell,{11,1},{9,12},FText::FromString(Input(Skill)),9); Cool=Label(WidgetTree,Style,Cell,{21,1},{13,12},FText::GetEmpty(),9,ETextJustify::Right); }
				else
				{
					Frame(WidgetTree,Style,Cell,{0,0},{20,20}); Picture(WidgetTree,Cell,{2,2},{16,16},Skill.Icon.LoadSynchronous());
					auto* Mask=Solid(WidgetTree,Cell,{2,2},{16,16},FLinearColor(0,0,0,.72f)); SkillMasks.Add(Mask);
					Cool=Label(WidgetTree,Style,Cell,{1,4},{18,12},FText::GetEmpty(),9,ETextJustify::Center); Label(WidgetTree,Style,Cell,{-3,24},{26,12},FText::FromString(Input(Skill)),9,ETextJustify::Center);
				}
				FString Cost; if (Skill.ResourceCost.Mana>0) Cost=FString::Printf(TEXT("마나 %.0f"),Skill.ResourceCost.Mana);
				if (Skill.ResourceCost.Stamina>0) Cost+=(Cost.IsEmpty()?FString():TEXT(" · "))+FString::Printf(TEXT("스태미나 %.0f"),Skill.ResourceCost.Stamina);
				UARRunTooltip::Attach(Cell,Style,FText::FromString(Skill.DisplayName.ToString()+TEXT("\n")+Cost+TEXT("\n")+Skill.Description.ToString())); Labels.Add(Cool);
			}
			if (Cool) Cool->SetText(FText::FromString(Skill.CooldownRemaining>0?Seconds(Skill.CooldownRemaining):FString()));
			if (!bResource && SkillMasks.IsValidIndex(I) && SkillMasks[I].IsValid()) SkillMasks[I]->SetVisibility(Skill.CooldownRemaining>0?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
		}
	}
	CachedWeapon=Data.EquippedWeapon.InstanceId; bLayoutDirty=false;
	auto* States=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("WeaponStateHost"))); auto* Counters=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("StateCounters"))); auto* Charges=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("SkillCharges")));
	FString StateKey=CachedWeapon.ToString()+FString::SanitizeFloat(Width),CounterKey=StateKey;
	if (Definition) for (const auto& State:Data.EquippedWeapon.UIStates)
	{
		const auto* D=Definition->UIStateDisplayDefinitions.FindByPredicate([&](const auto& V){return V.StateId==State.StateId;});
		if (!D || D->Placement==EARItemUIStatePlacement::Details || (D->bHUDHideWhenZero && State.CurrentValue<=0)) continue;
		if (D->HUDLine==2 && State.CurrentValue>0) StateKey+=State.StateId.ToString();
		const bool SkillCharge=!D->bHUDTimeSeconds && !D->HUDSkillId.IsNone() && State.MaximumValue>0 && State.MaximumValue<=6;
		const bool SkillRecharge=D->bHUDTimeSeconds && !D->HUDSkillId.IsNone();
		if (D->HUDLine==1 || (D->HUDLine==0 && !SkillCharge && !SkillRecharge)) CounterKey+=State.StateId.ToString();
	}
	const bool RebuildStates=StateKey!=CachedStateRows,RebuildCounters=CounterKey!=CachedCounters;
	if (States && RebuildStates) States->ClearChildren(); if (Counters && RebuildCounters) Counters->ClearChildren();
	CachedStateRows=StateKey; CachedCounters=CounterKey; if (Charges) Charges->ClearChildren(); int32 StateCount=0,CounterCount=0;
	if (Definition) for (const auto& State:Data.EquippedWeapon.UIStates)
	{
		const auto* D=Definition->UIStateDisplayDefinitions.FindByPredicate([&](const auto& V){return V.StateId==State.StateId;}); if (!D || D->Placement==EARItemUIStatePlacement::Details || (D->bHUDHideWhenZero && State.CurrentValue<=0)) continue;
		const FString Name=D->HUDShortLabel.IsEmpty()?D->DisplayName.ToString():D->HUDShortLabel.ToString(); const FString Value=D->bHUDTimeSeconds?Seconds(State.CurrentValue)+TEXT("s"):D->HUDLine==2 && State.MaximumValue>0?FString::Printf(TEXT("%.0f%%"),100*State.CurrentValue/State.MaximumValue):State.MaximumValue>0?FString::Printf(TEXT("%.0f/%.0f"),State.CurrentValue,State.MaximumValue):FString::Printf(TEXT("%.0f"),State.CurrentValue);
		if (!D->bHUDTimeSeconds && !D->HUDSkillId.IsNone() && Charges && State.MaximumValue>0 && State.MaximumValue<=6)
		{
			const int32 Index=Main.IndexOfByPredicate([&](const auto& S){return S.SkillId==D->HUDSkillId;}); if (Index==INDEX_NONE) continue;
			const auto At=SkillPosition(Index,-1,WeaponCount,bNarrow); const int32 Count=FMath::RoundToInt(State.MaximumValue); const float DotWidth=(16.f-2*(Count-1))/Count;
			for (int32 N=0;N<Count;++N) Solid(WidgetTree,Charges,At+FVector2D(2+N*(DotWidth+2),18),{DotWidth,2},FLinearColor(N<State.CurrentValue?FColor(227,201,133):FColor(72,75,80)));
		}
		else if (D->HUDLine==0 && D->bHUDTimeSeconds && !D->HUDSkillId.IsNone() && Charges)
		{
			const int32 Index=Main.IndexOfByPredicate([&](const auto& S){return S.SkillId==D->HUDSkillId;});
			if (Index!=INDEX_NONE && State.CurrentValue>0 && State.MaximumValue>0) Solid(WidgetTree,Charges,SkillPosition(Index,-1,WeaponCount,bNarrow)+FVector2D(2,21),{16*FMath::Clamp(1-State.CurrentValue/State.MaximumValue,0.f,1.f),1},FLinearColor(FColor(145,187,179)));
		}
		else if (D->HUDLine==2 && States && State.CurrentValue>0)
		{
			auto* Row=RebuildStates?Canvas(WidgetTree):CastChecked<UCanvasPanel>(States->GetChildAt(StateCount));
			if (RebuildStates)
			{
				Place(States,Row,{0,StateCount*16.f},{Width,14}); Solid(WidgetTree,Row,{0,0},{Width,14},FLinearColor(.025f,.035f,.047f,.9f)); Solid(WidgetTree,Row,{0,0},{2,14},FLinearColor(FColor(207,176,105)));
				Label(WidgetTree,Style,Row,{5,1},{Width-36,12},FText::FromString(Name),9); Label(WidgetTree,Style,Row,{Width-30,1},{26,12},FText::GetEmpty(),9,ETextJustify::Right);
				Solid(WidgetTree,Row,{2,13},{0,1},FLinearColor(FColor(161,142,99))); UARRunTooltip::Attach(Row,Style,D->DisplayName);
			}
			CastChecked<UTextBlock>(Row->GetChildAt(3))->SetText(FText::FromString(Value));
			CastChecked<UCanvasPanelSlot>(Row->GetChildAt(4)->Slot)->SetSize({State.MaximumValue>0?(Width-2)*FMath::Clamp(State.CurrentValue/State.MaximumValue,0.f,1.f):0,1}); ++StateCount;
		}
		else if ((D->HUDLine==1 || D->HUDLine==0) && Counters)
		{
			auto* Cell=RebuildCounters?Canvas(WidgetTree):CastChecked<UCanvasPanel>(Counters->GetChildAt(CounterCount));
			if (RebuildCounters) { Place(Counters,Cell,{CounterCount*41.f,0},{41,14}); Picture(WidgetTree,Cell,{0,1},{10,10},D->Icon.LoadSynchronous()); Label(WidgetTree,Style,Cell,{12,1},{29,12},FText::GetEmpty(),9); UARRunTooltip::Attach(Cell,Style,D->DisplayName); }
			CastChecked<UTextBlock>(Cell->GetChildAt(1))->SetText(FText::FromString(Value)); ++CounterCount;
		}
	}
	const float StateY=CounterY-8-StateCount*16;
	if (States) if (auto* CellSlot=Cast<UCanvasPanelSlot>(States->Slot)) { CellSlot->SetPosition({12,StateY}); CellSlot->SetSize({Width,FMath::Max(0,StateCount*16-2)*1.f}); }
	const float PanelTop=(StateCount?StateY:CounterCount>0 || !Resource.IsEmpty()?CounterY:SkillY)-4;
	BackdropRect(WidgetTree,TEXT("WeaponBackdrop"),{8,PanelTop},{Width+8,SkillY+SkillHeight+4-PanelTop},!Main.IsEmpty() || StateCount>0 || CounterCount>0 || !Resource.IsEmpty());
	if (auto* Effects=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("RunEffectIcons"))))
	{
		struct FShown { FText Name; TSoftObjectPtr<UTexture2D> Icon; int32 Count; float Time; bool Permanent; FString Key; }; TArray<FShown> Shown;
		for (const auto& E:Data.StatEffects) Shown.Add({E.DisplayName,E.Icon,E.StackCount,E.LongestRemainingTime,E.bHasPermanent,FString::Printf(TEXT("%s:%d:%s"),*E.SourceId.ToString(),E.StackCount,*E.Icon.ToSoftObjectPath().ToString())});
		for (const auto& E:Data.StatusEffects) if (E.Definition) Shown.Add({E.Definition->DisplayName,E.Definition->Icon,1,E.RemainingTime,false,E.Handle.Id.ToString()});
		const int32 Columns=bNarrow?4:5,Capacity=Columns*2,Visible=FMath::Min(Shown.Num(),Shown.Num()>Capacity?Capacity-1:Capacity); TArray<FString> Keys; for (const auto& E:Shown) Keys.Add(E.Key); const bool Rebuild=Keys!=CachedEffects;
		const int32 DisplayCount=FMath::Min(Shown.Num(),Capacity),EffectRows=FMath::DivideAndRoundUp(DisplayCount,Columns);
		BackdropRect(WidgetTree,TEXT("ResourceBackdrop"),{8,8},{Width+8,EffectRows?70.f+EffectRows*36-6:58.f});
		if (Rebuild) { Effects->ClearChildren(); EffectTimes.Reset(); CachedEffects=Keys; }
		for (int32 I=0;I<Visible;++I)
		{
			const auto& E=Shown[I]; if (Rebuild)
			{
				auto* Cell=Canvas(WidgetTree); Place(Effects,Cell,{I%Columns*23.f,I/Columns*36.f},{22,34}); Frame(WidgetTree,Style,Cell,{0,2},{20,20});
				if (auto* Texture=E.Icon.LoadSynchronous()) Picture(WidgetTree,Cell,{2,4},{16,16},Texture); else Label(WidgetTree,Style,Cell,{2,5},{16,12},FText::FromString(E.Name.ToString().Left(1)),9,ETextJustify::Center);
				Solid(WidgetTree,Cell,{10,0},{12,10},FLinearColor(.02f,.03f,.04f,.98f)); Label(WidgetTree,Style,Cell,{10,0},{12,10},FText::AsNumber(E.Count),8,ETextJustify::Right); EffectTimes.Add(Label(WidgetTree,Style,Cell,{0,23},{22,11},FText::GetEmpty(),9,ETextJustify::Center)); UARRunTooltip::Attach(Cell,Style,E.Name);
			}
			if (EffectTimes.IsValidIndex(I) && EffectTimes[I].IsValid()) EffectTimes[I]->SetText(FText::FromString(E.Permanent?TEXT("∞"):Seconds(E.Time)+TEXT("s")));
		}
		if (Shown.Num()>Visible)
		{
			UWidget* Overflow=Effects->GetChildrenCount()>Visible?Effects->GetChildAt(Visible):nullptr;
			if (!Overflow) { auto* Cell=Canvas(WidgetTree); Place(Effects,Cell,{Visible%Columns*23.f,Visible/Columns*36.f},{22,34}); Frame(WidgetTree,Style,Cell,{0,2},{20,20}); Label(WidgetTree,Style,Cell,{0,5},{20,14},FText::FromString(FString::Printf(TEXT("+%d"),Shown.Num()-Visible)),9,ETextJustify::Center); Overflow=Cell; }
			FString All; for (int32 I=Visible;I<Shown.Num();++I) All+=Shown[I].Name.ToString()+FString::Printf(TEXT(" ×%d · "),Shown[I].Count)+(Shown[I].Permanent?TEXT("∞"):Seconds(Shown[I].Time)+TEXT("s"))+TEXT("\n"); UARRunTooltip::Attach(Overflow,Style,FText::FromString(All));
		}
	}
	if (auto* Map=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("MiniMap"))); Map && Connection)
	{
		const auto View=Connection->GetMiniMap(); const auto AxisX=Connection->MiniMapScreenOffset({1,0}),AxisY=Connection->MiniMapScreenOffset({0,1}); FString Key=AxisX.ToString()+AxisY.ToString(); FIntPoint Current=FIntPoint::ZeroValue;
		for (const auto& N:View.Nodes) { if (N.bCurrent) Current=N.Coordinate; Key+=FString::Printf(TEXT("%d,%d:%d:%d:%s;"),N.Coordinate.X,N.Coordinate.Y,N.bVisited,N.bCurrent,N.Definition?*N.Definition->MiniMapIcon.ToSoftObjectPath().ToString():TEXT("")); }
		if (Key!=CachedMap)
		{
			CachedMap=Key; Map->ClearChildren(); Solid(WidgetTree,Map,{0,0},{64,64},FLinearColor(.02f,.035f,.045f,.22f));
			auto Pos=[&](FIntPoint Coord) { const auto D=Coord-Current; const auto Offset=(AxisX*D.X+AxisY*D.Y)*16; return FVector2D(FMath::RoundToFloat(27+Offset.X),FMath::RoundToFloat(27+Offset.Y)); };
			for (const auto& Edge:View.Edges)
			{
				const auto A=Pos(Edge.A)+FVector2D(5,5),B=Pos(Edge.B)+FVector2D(5,5); const auto D=B-A; auto* Line=Solid(WidgetTree,Map,(A+B)*.5-FVector2D(D.Size()*.5,1),{D.Size(),2},FLinearColor(FColor(143,149,132))); Line->SetRenderTransformPivot({.5f,.5f}); Line->SetRenderTransformAngle(FMath::RadiansToDegrees(FMath::Atan2(D.Y,D.X)));
			}
			for (const auto& N:View.Nodes)
			{
				FName Icon=TEXT("map.unknown"); if (N.bVisited && N.Definition) switch(N.Definition->RoomKind)
				{ case EARMapRoomKind::Start:Icon=TEXT("map.start");break; case EARMapRoomKind::Boss:Icon=TEXT("map.boss");break; case EARMapRoomKind::Shop:Icon=TEXT("map.shop");break; case EARMapRoomKind::Evolution:Icon=TEXT("map.evolution");break; case EARMapRoomKind::Shrine:Icon=TEXT("map.shrine");break; case EARMapRoomKind::Treasure:Icon=TEXT("map.treasure");break; case EARMapRoomKind::Trap:Icon=TEXT("map.trap");break; case EARMapRoomKind::Object:Icon=TEXT("map.object");break; default:Icon=TEXT("map.normal");break; }
				const auto At=Pos(N.Coordinate); Solid(WidgetTree,Map,At-FVector2D(1,1),{12,12},FLinearColor(FColor(126,131,119))); Solid(WidgetTree,Map,At,{10,10},N.bCurrent?FLinearColor(FColor(31,103,106)):FLinearColor(.027f,.04f,.052f,.94f));
				auto* Texture=N.bVisited && N.Definition?N.Definition->MiniMapIcon.LoadSynchronous():nullptr; if (!Texture && Style && Style->Images.Contains(Icon)) Texture=Style->Images[Icon].Get(); if (Texture) Picture(WidgetTree,Map,At+FVector2D(1,1),{8,8},Texture);
				if (N.bCurrent)
				{
					const FLinearColor Bright(FColor(178,239,224)); for (const auto& Corner:TArray<FVector2D>{{-2,-2},{9,-2},{-2,9},{9,9}}) Solid(WidgetTree,Map,At+Corner,{3,3},Bright);
					Solid(WidgetTree,Map,At+FVector2D(3,3),{4,4},FLinearColor(.02f,.05f,.06f,1)); Solid(WidgetTree,Map,At+FVector2D(4,4),{2,2},Bright,TEXT("MiniMapCurrentMarker"));
				}
			}
		}
	}
}
