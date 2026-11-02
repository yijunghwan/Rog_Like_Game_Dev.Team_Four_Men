#include "Acquisition/ARRunHUDWidget.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARRunTooltip.h"
#include "ARRunUIPrimitives.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/ProgressBar.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Status/ARStatusEffectDefinition.h"
#include "Map/ARMapDefinition.h"

void UARRunHUDWidget::BuildDefaultLayout(UWidgetTree* T,UARRunUIStyle* Theme)
{
	if (!T || T->RootWidget) return; using namespace ARRunPixelUI;
	auto* C=Root(T); Frame(T,Theme,C,{12,12},{151,61},TEXT("panel.hud"));
	const TArray<const TCHAR*> Names={TEXT("HealthBar"),TEXT("ManaBar"),TEXT("StaminaBar")};
	const TArray<const TCHAR*> Values={TEXT("HealthValue"),TEXT("ManaValue"),TEXT("StaminaValue")};
	const TArray<const TCHAR*> Labels={TEXT("체력"),TEXT("마나"),TEXT("ST")};
	const TArray<FName> Fills={TEXT("bar.fill.health"),TEXT("bar.fill.mana"),TEXT("bar.fill.stamina")};
	for (int32 I=0;I<3;++I)
	{
		const float Y=18+I*17; Label(T,Theme,C,{19,Y},{28,12},FText::FromString(Labels[I]),10);
		auto* Back=Frame(T,Theme,C,{50,Y-1},{105,14},TEXT("bar.frame")); Back->SetPadding(FMargin(4));
		auto* O=T->ConstructWidget<UOverlay>(); Back->SetContent(O);
		auto MakeBar=[&](FName Name,FName Fill)
		{
			auto* B=T->ConstructWidget<UProgressBar>(UProgressBar::StaticClass(),Name); FProgressBarStyle S; S.BackgroundImage.DrawAs=ESlateBrushDrawType::NoDrawType;
			if (Theme) S.FillImage=Theme->Brush(Fill); B->SetWidgetStyle(S); B->SetFillColorAndOpacity(FLinearColor::White); B->SetBorderPadding({0,0}); B->SetBarFillStyle(EProgressBarFillStyle::Scale);
			auto* Slot=O->AddChildToOverlay(B); Slot->SetHorizontalAlignment(HAlign_Fill); Slot->SetVerticalAlignment(VAlign_Fill); return B;
		};
		if (I==0) MakeBar(TEXT("ShieldBar"),TEXT("bar.fill.shield")); MakeBar(Names[I],Fills[I]);
		Label(T,Theme,C,{60,Y},{90,12},FText::GetEmpty(),10,ETextJustify::Center,Values[I]);
	}
	Label(T,Theme,C,{135,18},{20,12},FText::GetEmpty(),10,ETextJustify::Right,TEXT("ShieldValue"));
	Place(C,Canvas(T,TEXT("RunEffectIcons")),{12,77},{300,56});
	Frame(T,Theme,C,{210,273},{208,25},TEXT("panel.hud"));
	Label(T,Theme,C,{217,276},{193,11},FText::GetEmpty(),10,ETextJustify::Left,TEXT("WeaponName"),true);
	auto* State=T->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),TEXT("WeaponStateHost")); Place(C,State,{217,287},{193,12});
	auto* Counters=T->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),TEXT("StateCounters")); if (Theme) Counters->SetFont(Theme->TextFont(10)); State->AddChildToHorizontalBox(Counters);
	auto* Resource=T->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),TEXT("ResourceSkillStrip")); State->AddChildToHorizontalBox(Resource)->SetPadding({4,0});
	Frame(T,Theme,C,{210,300},{208,55},TEXT("panel.hud"));
	auto* Skills=T->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),TEXT("SkillStrip")); Place(C,Skills,{215,305},{203,49});
	Place(C,Canvas(T,TEXT("SkillCharges")),{215,300},{203,4});
	auto* Gauge=Canvas(T,TEXT("WeaponGauge")); Place(C,Gauge,{252,250},{139,19}); Frame(T,Theme,Gauge,{0,0},{139,19},TEXT("panel.hud"));
	Label(T,Theme,Gauge,{6,3},{127,14},FText::GetEmpty(),10,ETextJustify::Center,TEXT("GaugeValue"),true); Gauge->SetVisibility(ESlateVisibility::Collapsed);
	auto* Map=Canvas(T,TEXT("MiniMap")); Place(C,Map,{541,12},{88,87}); Map->SetClipping(EWidgetClipping::ClipToBounds);
	Label(T,Theme,C,{541,102},{88,16},FText::GetEmpty(),10,ETextJustify::Center,TEXT("RunFloor"),true);
	Label(T,Theme,C,{541,118},{88,14},FText::GetEmpty(),10,ETextJustify::Center,TEXT("RunMoney"));
	ApplyViewportAnchors(T);
	ApplyReadabilityLayout(T,Theme);
}
void UARRunHUDWidget::ApplyReadabilityLayout(UWidgetTree* Tree,UARRunUIStyle* Theme)
{
	if (!Tree || !Theme) return;
	auto SetRect=[&](FName Name,FVector2D Pos,FVector2D Size)
	{ if (auto* W=Tree->FindWidget(Name)) if (auto* S=Cast<UCanvasPanelSlot>(W->Slot)) { S->SetPosition(Pos); S->SetSize(Size); } };
	for (int32 I=0;I<3;++I) SetRect(I==0?TEXT("HealthValue"):I==1?TEXT("ManaValue"):TEXT("StaminaValue"),{60.f,20.f+22*I},{90,14});
	SetRect(TEXT("ShieldValue"),{132,20},{20,14}); SetRect(TEXT("RunEffectIcons"),{12,96},{300,52});
	SetRect(TEXT("WeaponName"),{-97,-114},{194,14}); SetRect(TEXT("WeaponStateHost"),{-97,-100},{194,12});
	SetRect(TEXT("SkillStrip"),{-91,-72},{182,60}); SetRect(TEXT("SkillCharges"),{-91,-46},{182,2});
	if (auto* C=Cast<UCanvasPanel>(Tree->FindWidget(TEXT("ScreenCanvas")))) for (auto* W:C->GetAllChildren())
	{
		if (auto* Slot=Cast<UCanvasPanelSlot>(W->Slot))
		{
			const auto Pos=Slot->GetPosition(); const auto Size=Slot->GetSize();
			if (Cast<UBorder>(W))
			{
				if (Pos.Equals({12,12})) Slot->SetSize({151,79});
				else if (Pos.Equals({-110,-87})) { Slot->SetPosition({-104,-120}); Slot->SetSize({208,38}); }
				else if (Pos.Equals({-110,-60})) { Slot->SetPosition({-104,-78}); Slot->SetSize({208,72}); }
				else if (FMath::IsNearlyEqual(Pos.X,50.f) && FMath::IsNearlyEqual(Size.X,105.f))
				{ const int32 I=FMath::Clamp(FMath::RoundToInt((Pos.Y-17)/17),0,2); Slot->SetPosition({50.f,17.f+I*22}); Slot->SetSize({105,20}); }
			}
			if (auto* Text=Cast<UTextBlock>(W))
			{
				const auto Label=Text->GetText().ToString(); int32 I=Label==TEXT("체력")?0:Label==TEXT("마나")?1:Label==TEXT("ST")?2:-1;
				if (I>=0) { Slot->SetPosition({19.f,20.f+22*I}); Slot->SetSize({28,14}); }
				Text->SetFont(Theme->TextFont(Theme->SmallSize));
			}
		}
	}
	if (auto* State=Cast<UHorizontalBox>(Tree->FindWidget(TEXT("WeaponStateHost"))))
	{
		State->SetClipping(EWidgetClipping::ClipToBoundsAlways);
		if (auto* Counts=Cast<UTextBlock>(Tree->FindWidget(TEXT("StateCounters"))))
		{ Counts->SetFont(Theme->TextFont(8)); Counts->SetAutoWrapText(false); Counts->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis); if (auto* Slot=Cast<UHorizontalBoxSlot>(Counts->Slot)) Slot->SetSize(FSlateChildSize(ESlateSizeRule::Fill)); }
	}
}
void UARRunHUDWidget::ApplyViewportAnchors(UWidgetTree* Tree)
{
	auto* Canvas=Tree?Cast<UCanvasPanel>(Tree->FindWidget(TEXT("ScreenCanvas"))):nullptr; if (!Canvas) return;
	for (auto* Child:Canvas->GetAllChildren()) if (auto* Cell=Cast<UCanvasPanelSlot>(Child->Slot))
	{
		const auto Anchors=Cell->GetAnchors(); if (Anchors.Minimum!=FVector2D::ZeroVector || Anchors.Maximum!=FVector2D::ZeroVector) continue;
		const FName Name=Child->GetFName(); const auto Pos=Cell->GetPosition();
		if (Name==TEXT("MiniMap") || Name==TEXT("RunFloor") || Name==TEXT("RunMoney"))
		{ Cell->SetAnchors(FAnchors(1,0)); Cell->SetPosition(Pos-FVector2D(640,0)); }
		else if (Name==TEXT("WeaponName") || Name==TEXT("WeaponStateHost") || Name==TEXT("SkillStrip") || Name==TEXT("SkillCharges") || Name==TEXT("WeaponGauge") || (Cast<UBorder>(Child) && (Pos.Equals({210,273}) || Pos.Equals({210,300}))))
		{ Cell->SetAnchors(FAnchors(.5f,1)); Cell->SetPosition(Pos-FVector2D(320,360)); }
	}
}
TSharedRef<SWidget> UARRunHUDWidget::RebuildWidget() { BuildDefaultLayout(WidgetTree,Style); return Super::RebuildWidget(); }
void UARRunHUDWidget::NativeConstruct()
{
	Super::NativeConstruct();
	// Keep the base resource-bar observer, while this layout owns its separate compact labels.
	HealthValue=nullptr; ManaValue=nullptr; StaminaValue=nullptr;
	ApplyViewportAnchors(WidgetTree);
	ApplyReadabilityLayout(WidgetTree,Style);
}
void UARRunHUDWidget::NativeTick(const FGeometry& G,float Delta)
{
	Super::NativeTick(G,Delta); ARRunPixelUI::UpdateScale(this,G,true);
	RefreshDelay-=Delta; if (RefreshDelay<=0) { RefreshDelay=.1f; RefreshRuntimeData(); }
}
void UARRunHUDWidget::RefreshRuntimeData()
{
	using namespace ARRunPixelUI; auto* P=Cast<AARPlayerCharacter>(GetOwningPlayerPawn()); if (!P || !P->GetUIManagerComponent()) return;
	SetRenderOpacity(P->GetUIManagerComponent()->IsScreenOpen()?0:1);
	const auto Data=P->GetUIManagerComponent()->GetHUDSnapshot(); auto* Connection=P->FindComponentByClass<UARRunUIComponent>();
	auto SetText=[&](FName Name,const FString& Value){ if (auto* T=Cast<UTextBlock>(GetWidgetFromName(Name))) T->SetText(FText::FromString(Value)); };
	SetText(TEXT("RunFloor"),FString::Printf(TEXT("%d층 · 골드"),Connection?Connection->GetFloorNumber():0)); SetText(TEXT("RunMoney"),FText::AsNumber(FMath::RoundToInt64(P->GetAcquisitionComponent()->GetMoney())).ToString());
	SetText(TEXT("HealthValue"),FString::Printf(TEXT("%.0f/%.0f"),Data.Health.Current,Data.Health.Maximum)); SetText(TEXT("ManaValue"),FString::Printf(TEXT("%.0f/%.0f"),Data.Mana.Current,Data.Mana.Maximum)); SetText(TEXT("StaminaValue"),FString::Printf(TEXT("%.0f/%.0f"),Data.Stamina.Current,Data.Stamina.Maximum));
	SetText(TEXT("ShieldValue"),Data.Shield>0?FString::Printf(TEXT("+%.0f"),Data.Shield):FString());
	if (auto* Value=GetWidgetFromName(TEXT("HealthValue"))) if (auto* Cell=Cast<UCanvasPanelSlot>(Value->Slot)) Cell->SetSize({Data.Shield>0?69.f:90.f,14});
	const auto* Definition=Data.bHasEquippedWeapon?Data.EquippedWeapon.Definition.Get():nullptr;
	FString Top=Definition?Definition->DisplayName.ToString():TEXT("무기 없음"),Bottom; bool bGauge=false;
	if (Definition) for (const auto& State:Data.EquippedWeapon.UIStates)
	{
		const auto* D=Definition->UIStateDisplayDefinitions.FindByPredicate([&](const auto& V){return V.StateId==State.StateId;});
		if (!D || D->Placement==EARItemUIStatePlacement::Details || (D->bHUDHideWhenZero && State.CurrentValue<=0)) continue;
		const FString Name=D->HUDShortLabel.IsEmpty()?D->DisplayName.ToString():D->HUDShortLabel.ToString();
		const FString Value=D->bHUDTimeSeconds?FString::Printf(TEXT("%.1fs"),State.CurrentValue):State.MaximumValue>0?FString::Printf(TEXT("%.0f/%.0f"),State.CurrentValue,State.MaximumValue):FString::Printf(TEXT("%.0f"),State.CurrentValue);
		if (D->HUDLine==2 && State.CurrentValue>0) { bGauge=true; SetText(TEXT("GaugeValue"),Name+TEXT(" ")+Value); }
		else if (D->HUDLine==0) Top+=TEXT(" · ")+Name+Value;
		else if (D->HUDLine==1) { if (!Bottom.IsEmpty()) Bottom+=TEXT("   "); Bottom+=Name+Value; }
	}
	SetText(TEXT("WeaponName"),Top); SetText(TEXT("StateCounters"),Bottom);
	if (auto* W=GetWidgetFromName(TEXT("WeaponGauge"))) W->SetVisibility(bGauge?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
	auto InputLabel=[](const FARRegisteredSkillUIData& S)
	{ if (S.ActiveRelicSlot>0) return FString(S.ActiveRelicSlot==1?TEXT("E"):TEXT("R")); FString V=S.InputTag.GetTagName().ToString(); int32 Dot=0; if (V.FindLastChar('.',Dot)) V=V.Mid(Dot+1); return V==TEXT("MouseRight")?FString(TEXT("RMB")):V; };
	for (const bool bResource:{false,true}) if (auto* Rows=Cast<UHorizontalBox>(GetWidgetFromName(bResource?TEXT("ResourceSkillStrip"):TEXT("SkillStrip"))))
	{
		TArray<FARRegisteredSkillUIData> Skills=Data.Skills;
		Skills.RemoveAll([&](const auto& S){const auto* D=S.SourceDefinition.Get(); return S.InputTag==ARGameplayTags::Input_Skill_Primary || (D && D->RunHUDHiddenSkills.Contains(S.SkillId)) || bResource!=(D && D->RunHUDResourceSkills.Contains(S.SkillId));});
		if (!bResource) for (int32 RelicSlot=1;RelicSlot<=2;++RelicSlot) if (!Skills.ContainsByPredicate([&](const auto& S){return S.ActiveRelicSlot==RelicSlot;})) { auto& Empty=Skills.AddDefaulted_GetRef(); Empty.ActiveRelicSlot=RelicSlot; Empty.DisplayName=FText::FromString(TEXT("비어 있는 액티브 유물 칸")); }
		Skills.StableSort([](const auto& A,const auto& B){if ((A.ActiveRelicSlot>0)!=(B.ActiveRelicSlot>0)) return A.ActiveRelicSlot==0; if (A.ActiveRelicSlot!=B.ActiveRelicSlot) return A.ActiveRelicSlot<B.ActiveRelicSlot; return A.HUDSortOrder<B.HUDSortOrder;});
		const float Frame=Style?Style->SkillFrameSize:30,Step=Frame+4;
		if (!bResource)
		{
			const float Width=Skills.Num()*Step+(Skills.Num()>2?12:0);
			if (auto* Cell=Cast<UCanvasPanelSlot>(Rows->Slot)) { Cell->SetPosition({-Width*.5f,-72}); Cell->SetSize({Width,60}); }
			if (auto* Charges=GetWidgetFromName(TEXT("SkillCharges"))) if (auto* Cell=Cast<UCanvasPanelSlot>(Charges->Slot)) { Cell->SetPosition({-Width*.5f,-72+Frame-6}); Cell->SetSize({Width,2}); }
		}
		auto& Cached=bResource?CachedResourceSkills:CachedSkills; auto& Labels=bResource?ResourceSkillLabels:SkillLabels;
		TArray<FGuid> Keys; for (const auto& S:Skills) Keys.Add(S.RegisteredHandle.Id); const bool bRebuild=Keys!=Cached || CachedWeapon!=Data.EquippedWeapon.InstanceId;
		if (bRebuild) { Rows->ClearChildren(); Labels.Reset(); if (!bResource) SkillMasks.Reset(); Cached=Keys; }
		bool bLastWasActive=false; for (int32 Index=0;Index<Skills.Num();++Index)
		{
			const auto& Skill=Skills[Index]; UTextBlock* Cool=Labels.IsValidIndex(Index)?Labels[Index].Get():nullptr;
			if (bRebuild)
			{
				auto* Size=WidgetTree->ConstructWidget<USizeBox>(); Size->SetWidthOverride(bResource?50:Step); Size->SetHeightOverride(bResource?12:60); auto* Cell=Canvas(WidgetTree); Size->SetContent(Cell);
				if (bResource)
				{
					Picture(WidgetTree,Cell,{0,1},{10,10},Skill.Icon.LoadSynchronous()); Label(WidgetTree,Style,Cell,{12,0},{10,12},FText::FromString(InputLabel(Skill)),8);
					Cool=Label(WidgetTree,Style,Cell,{24,0},{26,12},FText::GetEmpty(),8,ETextJustify::Center);
				}
				else
				{
					ARRunPixelUI::Frame(WidgetTree,Style,Cell,{0,0},{Frame,Frame}); if (auto* Texture=Skill.Icon.LoadSynchronous()) Picture(WidgetTree,Cell,{6,4},{Frame-12,Frame-12},Texture);
					auto* Mask=Picture(WidgetTree,Cell,{6,4},{Frame-12,Frame-12},Style && Style->Images.Contains(TEXT("cooldown.mask"))?Style->Images[TEXT("cooldown.mask")].Get():nullptr); SkillMasks.Add(Mask);
					Cool=Label(WidgetTree,Style,Cell,{4,7},{Frame-8,15},FText::GetEmpty(),Style?Style->SmallSize:9,ETextJustify::Center);
					Label(WidgetTree,Style,Cell,{0,Frame+16},{Frame,13},FText::FromString(InputLabel(Skill)),8,ETextJustify::Center);
					FString Cost; if (Skill.ResourceCost.Mana>0) Cost=FString::Printf(TEXT("MP%.0f"),Skill.ResourceCost.Mana); if (Skill.ResourceCost.Stamina>0) Cost+=(Cost.IsEmpty()?FString():TEXT(" "))+FString::Printf(TEXT("ST%.0f"),Skill.ResourceCost.Stamina);
					if (!Cost.IsEmpty()) Label(WidgetTree,Style,Cell,{0,Frame+2},{Frame,13},FText::FromString(Cost),8,ETextJustify::Center);
				}
				UARRunTooltip::Attach(Size,Style,FText::FromString(Skill.DisplayName.ToString()+TEXT("\n")+Skill.Description.ToString()));
				auto* CellSlot=Rows->AddChildToHorizontalBox(Size); if (!bResource && Skill.ActiveRelicSlot>0 && !bLastWasActive) CellSlot->SetPadding({12,0,0,0}); Labels.Add(Cool);
			}
			if (Cool) Cool->SetText(FText::FromString(Skill.CooldownRemaining>0?FString::Printf(TEXT("%.1f"),Skill.CooldownRemaining):FString()));
			if (!bResource && SkillMasks.IsValidIndex(Index) && SkillMasks[Index].IsValid()) SkillMasks[Index]->SetVisibility(Skill.CooldownRemaining>0?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
			bLastWasActive=Skill.ActiveRelicSlot>0;
		}
	}
	CachedWeapon=Data.EquippedWeapon.InstanceId;
	if (auto* Charges=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("SkillCharges"))))
	{
		Charges->ClearChildren(); if (Definition) for (const auto& State:Data.EquippedWeapon.UIStates)
		{
			const auto* D=Definition->UIStateDisplayDefinitions.FindByPredicate([&](const auto& V){return V.StateId==State.StateId;}); if (!D || D->HUDSkillId.IsNone() || State.MaximumValue>6) continue;
			TArray<FARRegisteredSkillUIData> S=Data.Skills; S.Sort([](const auto& A,const auto& B){return A.HUDSortOrder<B.HUDSortOrder;}); int32 I=0;
			for (const auto& V:S) { if (V.SourceDefinition && V.SourceDefinition->RunHUDHiddenSkills.Contains(V.SkillId)) continue; if (V.SkillId==D->HUDSkillId) break; ++I; }
			const int32 Count=FMath::Max(1,FMath::RoundToInt(State.MaximumValue)); const float Frame=Style?Style->SkillFrameSize:30,DotWidth=(Frame-12-2*(Count-1))/Count;
			for (int32 N=0;N<Count;++N) { auto* Dot=WidgetTree->ConstructWidget<UImage>(); Dot->SetColorAndOpacity(FLinearColor(N<State.CurrentValue?FColor(205,177,106):FColor(72,75,80))); Dot->SetVisibility(ESlateVisibility::HitTestInvisible); Place(Charges,Dot,{I*(Frame+4)+6+N*(DotWidth+2),0},{DotWidth,2}); }
		}
	}
	if (auto* Effects=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("RunEffectIcons"))))
	{
		struct FShown { FText Name; TSoftObjectPtr<UTexture2D> Icon; int32 Count; float Time; bool bPermanent; FString Key; }; TArray<FShown> Shown;
		for (const auto& E:Data.StatEffects) Shown.Add({E.DisplayName,E.Icon,E.StackCount,E.LongestRemainingTime,E.bHasPermanent,FString::Printf(TEXT("%s:%d:%s"),*E.SourceId.ToString(),E.StackCount,*E.Icon.ToSoftObjectPath().ToString())});
		for (const auto& E:Data.StatusEffects) if (E.Definition) Shown.Add({E.Definition->DisplayName,E.Definition->Icon,1,E.RemainingTime,false,E.Handle.Id.ToString()});
		TArray<FString> Keys; for (const auto& E:Shown) Keys.Add(E.Key); const bool bRebuild=Keys!=CachedEffects;
		if (bRebuild) { Effects->ClearChildren(); EffectTimes.Reset(); CachedEffects=Keys; }
		for (int32 I=0;I<Shown.Num();++I)
		{
			const auto& E=Shown[I]; if (bRebuild)
			{
				auto* C=Canvas(WidgetTree); Place(Effects,C,{I*36.f,0},{36,50}); Frame(WidgetTree,Style,C,{0,4},{30,30});
				if (auto* Texture=E.Icon.LoadSynchronous()) Picture(WidgetTree,C,{5,9},{20,20},Texture); else Label(WidgetTree,Style,C,{4,12},{22,16},FText::FromString(E.Name.ToString().Left(2)),8,ETextJustify::Center);
				Frame(WidgetTree,Style,C,{17,0},{18,16}); Label(WidgetTree,Style,C,{20,3},{12,10},FText::FromString(FString::Printf(TEXT("×%d"),E.Count)),7,ETextJustify::Center,NAME_None,true);
				EffectTimes.Add(Label(WidgetTree,Style,C,{0,36},{30,13},FText::GetEmpty(),8,ETextJustify::Center)); UARRunTooltip::Attach(C,Style,E.Name);
			}
			if (EffectTimes.IsValidIndex(I) && EffectTimes[I].IsValid()) EffectTimes[I]->SetText(FText::FromString(E.bPermanent?TEXT("∞"):FString::Printf(TEXT("%.1fs"),E.Time)));
		}
	}
	if (auto* Map=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("MiniMap"))); Map && Connection)
	{
		const auto View=Connection->GetMiniMap(); FString Key;
		for (const auto& N:View.Nodes) Key+=FString::Printf(TEXT("%d,%d:%d:%d:%s;"),N.Coordinate.X,N.Coordinate.Y,N.bVisited,N.bCurrent,N.Definition?*N.Definition->MiniMapIcon.ToSoftObjectPath().ToString():TEXT(""));
		if (Key!=CachedMap)
		{
			CachedMap=Key; Map->ClearChildren(); if (View.Nodes.Num())
			{
				auto* Back=WidgetTree->ConstructWidget<UImage>(); Back->SetColorAndOpacity(FLinearColor(.02f,.035f,.055f,.18f)); Place(Map,Back,{0,0},{88,87});
				FIntPoint Min=View.Nodes[0].Coordinate,Max=Min; for (const auto& N:View.Nodes) { Min.X=FMath::Min(Min.X,N.Coordinate.X); Min.Y=FMath::Min(Min.Y,N.Coordinate.Y); Max.X=FMath::Max(Max.X,N.Coordinate.X); Max.Y=FMath::Max(Max.Y,N.Coordinate.Y); }
				const float Scale=FMath::Min(1.f,FMath::Min(84.f/(FMath::Max(1,Max.X-Min.X)*28+16),83.f/(FMath::Max(1,Max.Y-Min.Y)*28+16)));
				const float Step=FMath::Max(8.f,FMath::FloorToFloat(28*Scale)),Size=FMath::Max(6.f,FMath::FloorToFloat(16*Scale));
				const FVector2D Origin((88-(Max.X-Min.X)*Step-Size)*.5f,(87-(Max.Y-Min.Y)*Step-Size)*.5f);
				auto Pos=[&](FIntPoint C){return FVector2D(FMath::RoundToFloat(Origin.X+(C.X-Min.X)*Step),FMath::RoundToFloat(Origin.Y+(Max.Y-C.Y)*Step));};
				for (const auto& Edge:View.Edges) { auto A=Pos(Edge.A)+FVector2D(Size*.5f),B=Pos(Edge.B)+FVector2D(Size*.5f); auto* Line=WidgetTree->ConstructWidget<UImage>(); Line->SetColorAndOpacity(FLinearColor(FColor(177,177,153))); Place(Map,Line,{FMath::Min(A.X,B.X),FMath::Min(A.Y,B.Y)},{FMath::Max(2.,FMath::Abs(A.X-B.X)),FMath::Max(2.,FMath::Abs(A.Y-B.Y))}); }
				for (const auto& N:View.Nodes)
				{
					FName Icon=TEXT("map.unknown"); if (N.bVisited && N.Definition) switch(N.Definition->RoomKind)
					{ case EARMapRoomKind::Start:Icon=TEXT("map.start");break; case EARMapRoomKind::Boss:Icon=TEXT("map.boss");break; case EARMapRoomKind::Shop:Icon=TEXT("map.shop");break; case EARMapRoomKind::Evolution:Icon=TEXT("map.evolution");break; case EARMapRoomKind::Shrine:Icon=TEXT("map.shrine");break; case EARMapRoomKind::Treasure:Icon=TEXT("map.treasure");break; case EARMapRoomKind::Trap:Icon=TEXT("map.trap");break; case EARMapRoomKind::Object:Icon=TEXT("map.object");break; default:Icon=TEXT("map.normal");break; }
					auto* T=N.bVisited && N.Definition?N.Definition->MiniMapIcon.LoadSynchronous():nullptr;
					if (!T && Style && Style->Images.Contains(Icon)) T=Style->Images[Icon].Get(); auto* B=Frame(WidgetTree,Style,Map,Pos(N.Coordinate)-FVector2D(1,1),{Size+2,Size+2}); B->SetBrushColor(N.bCurrent?FLinearColor::White:FLinearColor(.7f,.75f,.8f,1)); if (T) Picture(WidgetTree,Map,Pos(N.Coordinate),{Size,Size},T);
					if (N.bCurrent)
					{
						const auto At=Pos(N.Coordinate)+FVector2D(Size*.5f,Size*.5f); const float Dot=FMath::Max(3.f,Size*.25f);
						auto* Shadow=WidgetTree->ConstructWidget<UImage>(); Shadow->SetColorAndOpacity(FLinearColor(.025f,.035f,.05f,1)); Place(Map,Shadow,At-FVector2D(Dot*.5f+1,Dot*.5f+1),{Dot+2,Dot+2});
						auto* Marker=WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(),MakeUniqueObjectName(WidgetTree,UImage::StaticClass(),TEXT("MiniMapCurrentMarker"))); Marker->SetColorAndOpacity(FLinearColor(FColor(255,239,153))); Place(Map,Marker,At-FVector2D(Dot*.5f,Dot*.5f),{Dot,Dot});
					}
				}
			}
		}
	}
}
