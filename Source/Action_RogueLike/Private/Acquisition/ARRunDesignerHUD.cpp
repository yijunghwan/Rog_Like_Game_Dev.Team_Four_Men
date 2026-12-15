#include "Acquisition/ARRunHUDWidget.h"
#include "Acquisition/ARRunDesignerView.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARRunTooltip.h"
#include "Components/PanelWidget.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/ProgressBar.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Blueprint/WidgetTree.h"
#include "EnhancedPlayerInput.h"
#include "EnhancedActionKeyMapping.h"
#include "GameFramework/PlayerController.h"
#include "UObject/UnrealType.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Status/ARStatusEffectDefinition.h"
#include "Map/ARMapDefinition.h"
namespace
{
FText DesignerHUDText(const FString& S){return FText::FromString(S);}
FString DesignerHUDSeconds(float V){return V>=1?FString::Printf(TEXT("%d"),FMath::CeilToInt(V)):FString::Printf(TEXT("%.1f"),FMath::Max(0.f,V));}
void DesignerHUDProgress(UUserWidget* V,FName N,float Value){if(auto* B=Cast<UProgressBar>(ARRunDesigner::Find(V,N)))B->SetPercent(FMath::Clamp(Value,0.f,1.f));}
void DesignerHUDPosition(UWidget* W,FVector2D At,FVector2D Size){if(auto* S=Cast<UCanvasPanelSlot>(W?W->Slot:nullptr)){S->SetAnchors(FAnchors(0,0));S->SetPosition(At);S->SetSize(Size);}}
}
UUserWidget* UARRunHUDWidget::DesignerCell(const FString& Id,FName Part,FName Host)
{
 DesignerLiveCells.Add(Id);if(auto* Existing=DesignerCells.FindRef(Id).Get())return Existing;
 auto* V=ARRunDesigner::Create(this,Style,Part);auto* Panel=Cast<UPanelWidget>(ARRunDesigner::Find(this,Host));if(!V||!Panel)return nullptr;
 ARRunDesigner::Fill(Panel,V);DesignerCells.Add(Id,V);return V;
}
void UARRunHUDWidget::RefreshDesignerHUD()
{
 using namespace ARRunDesigner;auto* P=Cast<AARPlayerCharacter>(GetOwningPlayerPawn());if(!P||!P->GetUIManagerComponent())return;
 SetRenderOpacity(P->GetUIManagerComponent()->IsScreenOpen()?0:1);const auto Data=P->GetUIManagerComponent()->GetHUDSnapshot();auto* UI=P->FindComponentByClass<UARRunUIComponent>();DesignerLiveCells.Reset();
 const bool Compact=Find(this,TEXT("CompactBackdrop"))!=nullptr;
 if(Compact)RefreshResourceLayout(Data);
 Text(this,TEXT("RunFloor"),DesignerHUDText(FString::Printf(TEXT("%d층"),UI?UI->GetFloorNumber():0)));Text(this,TEXT("RunMoney"),FText::AsNumber(FMath::RoundToInt64(P->GetAcquisitionComponent()->GetMoney())));
 const FARHUDResourceValue Values[]={Data.Health,Data.Mana,Data.Stamina};const TCHAR* Names[]={TEXT("HealthValue"),TEXT("ManaValue"),TEXT("StaminaValue")};for(int32 I=0;I<3;++I)Text(this,Names[I],DesignerHUDText(FString::Printf(TEXT("%.0f/%.0f"),Values[I].Current,Values[I].Maximum)));
 TArray<FARRegisteredSkillUIData> Main,Resource;for(const auto& S:Data.Skills){const auto* D=S.SourceDefinition.Get();if(S.InputTag==ARGameplayTags::Input_Skill_Primary||(D&&D->RunHUDHiddenSkills.Contains(S.SkillId)))continue;(!Compact&&D&&D->RunHUDResourceSkills.Contains(S.SkillId)?Resource:Main).Add(S);}
 Main.StableSort([](const auto& A,const auto& B){if((A.ActiveRelicSlot>0)!=(B.ActiveRelicSlot>0))return A.ActiveRelicSlot==0;return A.ActiveRelicSlot!=B.ActiveRelicSlot?A.ActiveRelicSlot<B.ActiveRelicSlot:A.HUDSortOrder<B.HUDSortOrder;});
 TMap<FName,UUserWidget*> SkillViews; TArray<FString> MainOrder,ActiveOrder,ResourceOrder,CounterOrder,PopupOrder,EffectOrder;
 int32 WeaponIndex=0,ActiveIndex=0;float WeaponX=0,ActiveX=0;TSet<FString> LiveNextSlots;
 // Weapon UI states may choose a skill slot icon or a next-turn icon (FARUIStateDisplayDefinition::HUDSkillIcons).
 TMap<FName,UTexture2D*> SkillIconOverride;TMap<FName,TPair<UTexture2D*,UTexture2D*>> SkillNextIcon;TSet<FName> SkillGlow;
 if(const auto* WeaponDefinition=Data.bHasEquippedWeapon?Data.EquippedWeapon.Definition.Get():nullptr)for(const auto& S:Data.EquippedWeapon.UIStates)
 {
  const auto* D=WeaponDefinition->UIStateDisplayDefinitions.FindByPredicate([&](const auto& X){return X.StateId==S.StateId;});if(!D||!D->IsHUDSkillDecoration()||D->Placement==EARItemUIStatePlacement::Details)continue;
  if(!D->UsesHUDSkillIcon()){if(S.CurrentValue>0)SkillGlow.Add(D->HUDSkillId);continue;}
  UTexture2D* Picked=D->HUDSkillIcons[D->HUDSkillIconIndex(S.CurrentValue)].LoadSynchronous();
  if(D->bHUDNextSkillSlot)SkillNextIcon.Add(D->HUDSkillId,{D->HUDNextSlotFrame.LoadSynchronous(),Picked});else if(Picked)SkillIconOverride.Add(D->HUDSkillId,Picked);
 }
 for(bool R:{false,true})for(const auto& S:R?Resource:Main)
 {
  const FString CellId=TEXT("skill:")+S.RegisteredHandle.Id.ToString();const bool Active=Compact&&S.ActiveRelicSlot>0; (R?ResourceOrder:Active?ActiveOrder:MainOrder).Add(CellId);
  auto* V=DesignerCell(CellId,Compact?TEXT("compact.skill"):R?TEXT("hud.resource.skill"):TEXT("hud.skill"),R?TEXT("ResourceSkillStrip"):Active?TEXT("ActiveSkillStrip"):TEXT("SkillStrip"));if(!V)continue;
  FString Input=S.ActiveRelicSlot?(S.ActiveRelicSlot==1?TEXT("E"):TEXT("R")):S.InputTag.GetTagName().ToString();int32 Dot;if(Input.FindLastChar('.',Dot))Input=Input.Mid(Dot+1);if(Input==TEXT("MouseRight"))Input=TEXT("RMB");
  UTexture2D* SlotIcon=SkillIconOverride.FindRef(S.SkillId);Image(V,TEXT("Icon"),SlotIcon?SlotIcon:S.Icon.LoadSynchronous());Text(V,TEXT("Input"),DesignerHUDText(Input));Text(V,TEXT("Cooldown"),DesignerHUDText(S.CooldownRemaining>0?DesignerHUDSeconds(S.CooldownRemaining):FString()));const float SlotGauge=S.CooldownRemaining>0?-1.f:RelicSlotGauge(S);Show(V,TEXT("CooldownMask"),S.CooldownRemaining>0||(SlotGauge>=0&&SlotGauge<1));Show(V,TEXT("Charges"),false);Show(V,TEXT("Recharge"),false);
  // 0.10.0.7 5부: 액티브 유물 칸 오른쪽 아래 남은 충전·사용 횟수(S04). 칸 그림(designer cell)에 글자가 없어 처음 한 번 만든다
  if(S.ActiveRelicSlot>0)
  {
   const FString ChargeText=RelicChargeText(S);auto* ChargeLabel=Cast<UTextBlock>(Find(V,TEXT("RelicCharge")));
   auto* CoolText=Cast<UTextBlock>(Find(V,TEXT("Cooldown")));
   if(!ChargeLabel&&!ChargeText.IsEmpty()&&V->WidgetTree)if(auto* Root=Cast<UCanvasPanel>(CoolText?CoolText->GetParent():V->GetRootWidget()))
   {
    ChargeLabel=V->WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),TEXT("RelicCharge"));
    if(auto* Cool=Cast<UTextBlock>(Find(V,TEXT("Cooldown")))){FSlateFontInfo Font=Cool->GetFont();Font.Size=FMath::Max(6,Font.Size-1);ChargeLabel->SetFont(Font);ChargeLabel->SetColorAndOpacity(Cool->GetColorAndOpacity());ChargeLabel->SetShadowOffset(Cool->GetShadowOffset());ChargeLabel->SetShadowColorAndOpacity(Cool->GetShadowColorAndOpacity());}
    ChargeLabel->SetJustification(ETextJustify::Right);ChargeLabel->SetVisibility(ESlateVisibility::HitTestInvisible);
    if(auto* ChargeSlot=Root->AddChildToCanvas(ChargeLabel)){ChargeSlot->SetAnchors(FAnchors(1,1));ChargeSlot->SetAlignment({1,1});ChargeSlot->SetPosition({-1,0});ChargeSlot->SetAutoSize(true);ChargeSlot->SetZOrder(20);}
   }
   if(ChargeLabel)ChargeLabel->SetText(DesignerHUDText(ChargeText));
   else if(!ChargeText.IsEmpty())UE_LOG(LogTemp,Warning,TEXT("유물 충전 수 글자를 붙일 캔버스 없음: %s"),CoolText&&CoolText->GetParent()?*CoolText->GetParent()->GetClass()->GetName():TEXT("Cooldown 없음"));
  }
 SkillViews.Add(S.SkillId,V);
  const bool Ready=IsSkillReadyForHUD(S);
  if(auto* Icon=Cast<UImage>(Find(V,TEXT("Icon"))))
  {Icon->SetIsEnabled(Ready);Icon->SetColorAndOpacity(Ready?FLinearColor::White:FLinearColor(.55f,.55f,.55f,1));}
  if(Compact)
  {
   FName InputArt;
   const FString InputName=S.InputTag.GetTagName().ToString();
   FKey PhysicalKey;
   // The shared Shift tag does not identify a side. Read the existing reflected
   // binding and actual active mappings without changing player/input systems.
   if(const auto* Property=FindFProperty<FArrayProperty>(P->GetClass(),TEXT("SkillInputBindings")))
   if(const auto* Bindings=Property->ContainerPtrToValuePtr<TArray<FARSkillInputBinding>>(P))
   if(const auto* Binding=Bindings->FindByPredicate([&](const auto& B){return B.InputTag==S.InputTag;}))
   if(auto* PC=GetOwningPlayer())if(auto* Enhanced=Cast<UEnhancedPlayerInput>(PC->PlayerInput))
    for(const auto& Mapping:Enhanced->GetEnhancedActionMappingsView())if(Mapping.Action==Binding->InputAction){PhysicalKey=Mapping.Key;break;}
   if(PhysicalKey==EKeys::LeftMouseButton||InputName.EndsWith(TEXT("MouseLeft")))InputArt=TEXT("input.mouse.left");
   else if(PhysicalKey==EKeys::RightMouseButton||InputName.EndsWith(TEXT("MouseRight")))InputArt=TEXT("input.mouse.right");
   else if(PhysicalKey==EKeys::LeftShift||InputName.EndsWith(TEXT("LeftShift")))InputArt=TEXT("input.shift.left");
   else if(PhysicalKey==EKeys::RightShift||InputName.EndsWith(TEXT("RightShift")))InputArt=TEXT("input.shift.right");
   auto* Glyph=Style->Images.FindRef(InputArt).Get();Image(V,TEXT("InputIcon"),Glyph);
   Show(V,TEXT("Input"),Glyph==nullptr);
   const bool Shift=InputArt==TEXT("input.shift.left")||InputArt==TEXT("input.shift.right");
   Text(V,TEXT("ShiftSide"),DesignerHUDText(InputArt==TEXT("input.shift.right")?TEXT("R"):TEXT("L")));
   Show(V,TEXT("ShiftSide"),Shift);
   if(auto* Side=Cast<UTextBlock>(Find(V,TEXT("ShiftSide"))))if(auto* KeyLabel=Cast<UTextBlock>(Find(V,TEXT("Input"))))
   {Side->SetFont(KeyLabel->GetFont());Side->SetColorAndOpacity(KeyLabel->GetColorAndOpacity());}
   if(!R)
   {
    float& X=Active?ActiveX:WeaponX;(Active?ActiveIndex:WeaponIndex)++;DesignerHUDPosition(V,{X,0},{20,29});
    const auto* Next=SkillNextIcon.Find(S.SkillId);
    const bool Glow=SkillGlow.Contains(S.SkillId);
    if(Next||Glow||SlotIcon)UpdateSkillCardFx(Cast<UCanvasPanel>(Find(this,Active?TEXT("ActiveSkillStrip"):TEXT("SkillStrip"))),CellId,V,{X,0},S.SkillId,SlotIcon?SlotIcon:S.Icon.LoadSynchronous(),Next,Glow,LiveNextSlots);
    X+=Next?35.f:24.f;
   }
   if(auto* Mask=Cast<UProgressBar>(Find(V,TEXT("CooldownMask")))){Mask->SetBarFillType(EProgressBarFillType::BottomToTop);Mask->SetPercent(S.CooldownRemaining>0?(S.CooldownTotal>0?S.CooldownRemaining/S.CooldownTotal:0):SlotGauge>=0?1.f-SlotGauge:0); /* 0.10.0.7 5부 후속: N206 스택 게이지(어둡게 덮인 부분이 남은 양) */}
  }
  FString Cost;if(S.ResourceCost.Mana>0)Cost=FString::Printf(TEXT("마나 %.0f"),S.ResourceCost.Mana);if(S.ResourceCost.Stamina>0)Cost+=(Cost.IsEmpty()?FString():TEXT(" · "))+FString::Printf(TEXT("스태미나 %.0f"),S.ResourceCost.Stamina);
  UARRunTooltip::Attach(V,Style,DesignerHUDText(S.DisplayName.ToString()+TEXT("\n")+Cost+TEXT("\n")+S.Description.ToString()));
 }
 const auto* Definition=Data.bHasEquippedWeapon?Data.EquippedWeapon.Definition.Get():nullptr;int32 Counters=0,Popups=0;FString CompactResources;
 if(Definition)for(const auto& S:Data.EquippedWeapon.UIStates)
 {
  const auto* D=Definition->UIStateDisplayDefinitions.FindByPredicate([&](const auto& X){return X.StateId==S.StateId;});if(!D||D->Placement==EARItemUIStatePlacement::Details||(D->bHUDHideWhenZero&&S.CurrentValue<=0))continue;
  if(D->IsHUDSkillDecoration())continue; // Drawn on the skill slot above.
  auto* Skill=SkillViews.FindRef(D->HUDSkillId);const float Ratio=S.MaximumValue>0?S.CurrentValue/S.MaximumValue:0;
  if(!D->bHUDTimeSeconds&&D->DisplayType==EARItemUIStateDisplayType::Gauge&&S.MaximumValue>6&&Skill)
  {
   // A content gauge is not a cooldown. Use the already-authored skill mask and label.
   Text(Skill,TEXT("Cooldown"),DesignerHUDText(FString::Printf(TEXT("%.0f%%"),100*FMath::Clamp(Ratio,0.f,1.f))));
   Show(Skill,TEXT("CooldownMask"),true);
   if(auto* Mask=Cast<UProgressBar>(Find(Skill,TEXT("CooldownMask"))))
   {Mask->SetBarFillType(EProgressBarFillType::TopToBottom);Mask->SetPercent(1-FMath::Clamp(Ratio,0.f,1.f));}
   else if(auto* GaugeImage=Cast<UImage>(Find(Skill,TEXT("CooldownMask"))))GaugeImage->SetRenderOpacity(1-FMath::Clamp(Ratio,0.f,1.f));
   UARRunTooltip::Attach(Skill,Style,DesignerHUDText(D->DisplayName.ToString()+FString::Printf(TEXT(" %.0f/%.0f"),S.CurrentValue,S.MaximumValue)));
   continue;
  }
  if(!D->bHUDTimeSeconds&&!D->HUDSkillId.IsNone()&&S.MaximumValue>0&&S.MaximumValue<=6&&Skill)
  {Show(Skill,TEXT("Charges"),true);for(int32 I=0;I<6;++I){auto N=FName(*FString::Printf(TEXT("Charge%d"),I));Show(Skill,N,I<FMath::RoundToInt(S.MaximumValue));if(auto* Dot=Cast<UImage>(Find(Skill,N)))Dot->SetColorAndOpacity(I<S.CurrentValue?FLinearColor(FColor(227,201,133)):FLinearColor(FColor(72,75,80)));}continue;}
  if(D->HUDLine==0&&D->bHUDTimeSeconds&&!D->HUDSkillId.IsNone()&&Skill){Show(Skill,TEXT("Recharge"),S.CurrentValue>0);DesignerHUDProgress(Skill,TEXT("Recharge"),Compact?Ratio:1-Ratio);if(Compact)if(auto* Timer=Cast<UProgressBar>(Find(Skill,TEXT("Recharge"))))Timer->SetBarFillType(EProgressBarFillType::BottomToTop);continue;}
  const bool Popup=D->HUDLine==2;if(Popup&&S.CurrentValue<=0)continue;if(!Popup&&D->HUDLine>1)continue;
  const FString CellId=TEXT("state:")+Data.EquippedWeapon.InstanceId.ToString()+S.StateId.ToString();(Popup?PopupOrder:CounterOrder).Add(CellId);
  auto* V=DesignerCell(CellId,Popup?TEXT("hud.popup"):TEXT("hud.counter"),Popup?TEXT("WeaponStateHost"):TEXT("StateCounters"));if(!V)continue;
  const FString Value=D->bHUDTimeSeconds?DesignerHUDSeconds(S.CurrentValue)+TEXT("s"):Popup&&S.MaximumValue>0?FString::Printf(TEXT("%.0f%%"),100*Ratio):S.MaximumValue>0?FString::Printf(TEXT("%.0f/%.0f"),S.CurrentValue,S.MaximumValue):FString::Printf(TEXT("%.0f"),S.CurrentValue);
  if(Compact&&!Popup)CompactResources+=TEXT("\n")+D->DisplayName.ToString()+TEXT(" ")+Value;
  Text(V,TEXT("Name"),D->HUDShortLabel.IsEmpty()?D->DisplayName:D->HUDShortLabel);Text(V,TEXT("Value"),DesignerHUDText(Value));Image(V,TEXT("Icon"),D->Icon.LoadSynchronous());DesignerHUDProgress(V,TEXT("Progress"),Ratio);UARRunTooltip::Attach(V,Style,D->DisplayName);Popup?++Popups:++Counters;
 }
 Show(this,TEXT("WeaponBackdrop"),!Main.IsEmpty()||!Resource.IsEmpty()||Counters>0);Show(this,TEXT("WeaponStateHost"),Popups>0);Show(this,TEXT("CountersRow"),Counters>0||!Resource.IsEmpty());Show(this,TEXT("SkillStrip"),!Main.IsEmpty());Show(this,TEXT("StateCounters"),Counters>0);Show(this,TEXT("ResourceSkillStrip"),!Resource.IsEmpty());
 if(Compact)
 {
  Show(this,TEXT("CountersRow"),false);
  if(!CompactResources.IsEmpty())for(const auto& S:Main)if(S.ActiveRelicSlot==0)if(auto* Cell=SkillViews.FindRef(S.SkillId))UARRunTooltip::Attach(Cell,Style,DesignerHUDText(S.DisplayName.ToString()+FString::Printf(TEXT("\n마나 %.0f · 스태미나 %.0f\n"),S.ResourceCost.Mana,S.ResourceCost.Stamina)+S.Description.ToString()+TEXT("\n전용 자원")+CompactResources));
  Show(this,TEXT("ActiveSkillStrip"),ActiveIndex>0);Show(this,TEXT("SkillStrip"),WeaponIndex>0);
  const bool HasSkills=WeaponIndex+ActiveIndex>0;Show(this,TEXT("CompactBackdrop"),HasSkills);Show(this,TEXT("CompactDivider"),HasSkills);
  FString Composition=Data.bHasEquippedWeapon?Data.EquippedWeapon.InstanceId.ToString():TEXT("none");for(const auto& S:Main)Composition+=S.RegisteredHandle.Id.ToString()+(SkillNextIcon.Contains(S.SkillId)?TEXT("+next"):TEXT(""));for(const auto& S:Resource)Composition+=S.RegisteredHandle.Id.ToString();
  if(Composition!=CompactComposition)
  {
   CompactComposition=Composition;
   auto At=[&](FName Name,FVector2D Fallback){auto* W=Find(this,Name);const auto* Slot=Cast<UCanvasPanelSlot>(W?W->Slot:nullptr);return Slot?Slot->GetPosition():Fallback;};
   const auto WeaponAt=At(TEXT("SkillStrip"),{12,68}),RelicAt=At(TEXT("ActiveSkillStrip"),{12,105});
   const auto First=WeaponIndex?WeaponAt:RelicAt;
   float Left=First.X,Top=First.Y,Bottom=Top+32,Right=Left+FMath::Max(24.f,WeaponIndex?WeaponX:ActiveX)-8;
   if(ActiveIndex){Left=FMath::Min(Left,RelicAt.X);Top=FMath::Min(Top,RelicAt.Y);Bottom=FMath::Max(Bottom,RelicAt.Y+32);Right=FMath::Max(Right,RelicAt.X+ActiveX-8);}
   const float Divider=Right+15;
   DesignerHUDPosition(Find(this,TEXT("CompactDivider")),{Divider,Top-1},{1,FMath::Max(32.f,Bottom-Top-1)});
   DesignerHUDPosition(Find(this,TEXT("RunEffectIcons")),HasSkills?FVector2D(Divider+9,Top):WeaponAt,{106,62});
   DesignerHUDPosition(Find(this,TEXT("CompactBackdrop")),{Left-8,Top-8},{Right-Left+16,Bottom-Top+16});
  }
 }
 struct FEffect{FString Id;FText Name;TSoftObjectPtr<UTexture2D> Icon;int32 Count;float Time;bool Permanent;bool Debuff=false;};TArray<FEffect> Effects;
 for(const auto& E:Data.StatEffects)Effects.Add({FString::Printf(TEXT("stat:%d:%d:"),static_cast<int32>(E.Category),static_cast<int32>(E.Display))+E.SourceId.ToString(),E.DisplayName,E.Icon,E.StackCount,E.LongestRemainingTime,E.bHasPermanent,E.Display==EARStatEffectDisplay::Debuff});for(const auto& E:Data.StatusEffects)if(E.Definition)Effects.Add({TEXT("status:")+E.Handle.Id.ToString(),E.Definition->DisplayName,E.Definition->Icon,1,E.RemainingTime,false,true});
 const int32 MaxEffects=Compact?6:10;const int32 Limit=Effects.Num()>MaxEffects?MaxEffects-1:MaxEffects;
 for(int32 I=0;I<FMath::Min(Limit,Effects.Num());++I)
 {
  const auto& E=Effects[I];EffectOrder.Add(E.Id);auto* V=DesignerCell(E.Id,Compact?TEXT("compact.effect"):TEXT("hud.effect"),TEXT("RunEffectIcons"));Image(V,TEXT("Icon"),E.Icon.LoadSynchronous());Text(V,TEXT("Fallback"),DesignerHUDText(E.Icon.IsNull()?E.Name.ToString().Left(1):FString()));Text(V,TEXT("Count"),DesignerHUDText(FString::FromInt(E.Count)));Text(V,TEXT("Time"),DesignerHUDText(E.Permanent?TEXT("∞"):DesignerHUDSeconds(E.Time)+TEXT("s")));UARRunTooltip::Attach(V,Style,E.Name);
  if(Compact)
  {
   DesignerHUDPosition(V,{36.f*(I%3),32.f*(I/3)},{34,30});float& Peak=EffectDurationPeaks.FindOrAdd(E.Id);Peak=FMath::Max(Peak,E.Time);
   if(auto* Timer=Cast<UProgressBar>(Find(V,TEXT("Remaining")))){Timer->SetBarFillType(EProgressBarFillType::BottomToTop);Timer->SetFillColorAndOpacity(E.Debuff?FLinearColor(.24f,.025f,.022f,.95f):FLinearColor(.025f,.18f,.055f,.95f));Timer->SetPercent(E.Permanent?1:Peak>0?E.Time/Peak:0);}
  }
 }
 if(Effects.Num()>Limit){EffectOrder.Add(TEXT("effect.overflow"));auto* V=DesignerCell(TEXT("effect.overflow"),Compact?TEXT("compact.effect"):TEXT("hud.effect"),TEXT("RunEffectIcons"));if(Compact)DesignerHUDPosition(V,{36.f*(Limit%3),32.f*(Limit/3)},{34,30});Text(V,TEXT("Fallback"),DesignerHUDText(FString::Printf(TEXT("+%d"),Effects.Num()-Limit)));Text(V,TEXT("Count"),FText::GetEmpty());Text(V,TEXT("Time"),FText::GetEmpty());FString All;for(int32 I=Limit;I<Effects.Num();++I)All+=Effects[I].Name.ToString()+TEXT("\n");UARRunTooltip::Attach(V,Style,DesignerHUDText(All));}
 for(auto It=EffectDurationPeaks.CreateIterator();It;++It)if(!Effects.ContainsByPredicate([&](const auto& E){return E.Id==It.Key();}))It.RemoveCurrent();
 // Geometry here represents discovered graph coordinates. The node/edge artwork remains in WBP.
 if(UI)if(auto* Map=Cast<UCanvasPanel>(Find(this,TEXT("MapNodes"))))
 {
  const auto View=UI->GetMiniMap();const auto X=UI->MiniMapScreenOffset({1,0}),Y=UI->MiniMapScreenOffset({0,1});FIntPoint Current=FIntPoint::ZeroValue;for(const auto& N:View.Nodes)if(N.bCurrent)Current=N.Coordinate;
  const FVector2D Step=MapGridSpacing,NodeSize=MapNodeSize;const auto* MapSlot=Cast<UCanvasPanelSlot>(Map->Slot);const FVector2D Center=MapSlot?MapSlot->GetSize()*.5:FVector2D(32,32);
  auto Pos=[&](FIntPoint C){const auto D=C-Current;return Center+(X*D.X+Y*D.Y)*Step-NodeSize*.5;};
  int32 Index=0;for(const auto& E:View.Edges){auto* V=DesignerCell(FString::Printf(TEXT("edge:%d"),Index++),TEXT("map.edge"),TEXT("MapNodes"));const auto A=Pos(E.A)+NodeSize*.5,B=Pos(E.B)+NodeSize*.5,D=B-A;DesignerHUDPosition(V,(A+B)*.5-FVector2D(D.Size()*.5,1),{D.Size(),2});V->SetRenderTransformPivot({.5f,.5f});V->SetRenderTransformAngle(FMath::RadiansToDegrees(FMath::Atan2(D.Y,D.X)));}
  for(const auto& N:View.Nodes){auto* V=DesignerCell(TEXT("node:")+N.Coordinate.ToString(),TEXT("map.node"),TEXT("MapNodes"));DesignerHUDPosition(V,Pos(N.Coordinate),NodeSize);if(auto* CellSlot=Cast<UCanvasPanelSlot>(V->Slot))CellSlot->SetZOrder(1);Show(V,TEXT("Current"),N.bCurrent);Show(V,TEXT("MiniMapCurrentMarker"),N.bCurrent);UTexture2D* Icon=N.bVisited&&N.Definition?N.Definition->MiniMapIcon.LoadSynchronous():nullptr;FName Key=TEXT("map.unknown");if(N.bVisited&&N.Definition){switch(N.Definition->RoomKind){case EARMapRoomKind::Start:Key=TEXT("map.start");break;case EARMapRoomKind::Boss:Key=TEXT("map.boss");break;case EARMapRoomKind::Shop:Key=TEXT("map.shop");break;case EARMapRoomKind::Evolution:Key=TEXT("map.evolution");break;case EARMapRoomKind::Shrine:Key=TEXT("map.shrine");break;case EARMapRoomKind::Treasure:Key=TEXT("map.treasure");break;case EARMapRoomKind::Trap:Key=TEXT("map.trap");break;case EARMapRoomKind::Object:Key=TEXT("map.object");break;default:Key=TEXT("map.normal");break;}}if(!Icon&&Style->Images.Contains(Key))Icon=Style->Images[Key];Image(V,TEXT("Icon"),Icon);}
 }
 for(auto It=DesignerCells.CreateIterator();It;++It)if(!DesignerLiveCells.Contains(It.Key())){if(It.Value())It.Value()->RemoveFromParent();It.RemoveCurrent();}
 HideUnusedSkillNextSlots(LiveNextSlots);
 // Source handles can change while active relic handles remain. Reorder retained
 // cells to the published snapshot order without replacing their Designer trees.
 auto Order=[&](FName Host,const TArray<FString>& Keys)
 {
  auto* Panel=Cast<UPanelWidget>(Find(this,Host));if(!Panel)return;TArray<UWidget*> Wanted;
  for(const auto& K:Keys)if(auto* Cell=DesignerCells.FindRef(K).Get())Wanted.Add(Cell);
  if(Panel->GetAllChildren()!=Wanted){Panel->ClearChildren();for(auto* Cell:Wanted)Fill(Panel,Cell);}
 };
 if(!Compact){Order(TEXT("SkillStrip"),MainOrder);Order(TEXT("RunEffectIcons"),EffectOrder);}Order(TEXT("ResourceSkillStrip"),ResourceOrder);Order(TEXT("StateCounters"),CounterOrder);Order(TEXT("WeaponStateHost"),PopupOrder);
 ForceLayoutPrepass();
 auto* Money=Cast<UTextBlock>(Find(this,TEXT("RunMoney")));
 auto* Gold=Find(this,TEXT("RunGoldIcon"));
 auto* Floor=Find(this,TEXT("RunFloor"));
 auto* MoneySlot=Cast<UCanvasPanelSlot>(Money?Money->Slot:nullptr);
 auto* GoldSlot=Cast<UCanvasPanelSlot>(Gold?Gold->Slot:nullptr);
 auto* FloorSlot=Cast<UCanvasPanelSlot>(Floor?Floor->Slot:nullptr);
 if(MoneySlot&&GoldSlot&&FloorSlot)
 {
  // Centre the complete icon + gap + current digits under the authored floor area.
  // Keep the author's vertical positions and icon size; only amount width varies.
  const float AmountWidth=FMath::CeilToFloat(Money->GetDesiredSize().X);
  const FVector2D IconSize=GoldSlot->GetSize(),AmountSize=MoneySlot->GetSize();
  const float Left=FloorSlot->GetPosition().X+(FloorSlot->GetSize().X-IconSize.X-3-AmountWidth)*.5f;
  Money->SetJustification(ETextJustify::Left);
  MoneySlot->SetAnchors(FloorSlot->GetAnchors());
  GoldSlot->SetAnchors(FloorSlot->GetAnchors());
  MoneySlot->SetPosition({Left+IconSize.X+3,MoneySlot->GetPosition().Y});
  MoneySlot->SetSize({AmountWidth,AmountSize.Y});
  GoldSlot->SetPosition({Left,MoneySlot->GetPosition().Y+(AmountSize.Y-IconSize.Y)*.5f});
 }
 else LeadingIcon(this,TEXT("RunMoney"),TEXT("RunGoldIcon"));
}

void UARRunHUDWidget::ApplySnapshot(const FARPlayerHUDSnapshot& Snapshot)
{
 Super::ApplySnapshot(Snapshot);
 const FARHUDResourceValue Resources[]={Snapshot.Health,Snapshot.Mana,Snapshot.Stamina};
 const TCHAR* Names[]={TEXT("HealthValue"),TEXT("ManaValue"),TEXT("StaminaValue")};
 for(int32 I=0;I<3;++I)if(auto* Value=Cast<UTextBlock>(GetWidgetFromName(Names[I])))
  Value->SetText(FText::FromString(FString::Printf(TEXT("%.0f/%.0f"),Resources[I].Current,Resources[I].Maximum)));
 RefreshResourceLayout(Snapshot);
}
void UARRunHUDWidget::RefreshResourceLayout(const FARPlayerHUDSnapshot& Data)
{
 using namespace ARRunDesigner;
 if(!Style || !Find(this,TEXT("CompactBackdrop")))return;
 const float MinWidth=Style->ResourceMinimumWidth;
 const float MaxWidth=FMath::Max(MinWidth,Style->ResourceMaximumWidth);
 const float ReferenceWidth=FMath::Clamp(Style->ResourceReferenceWidth,MinWidth,MaxWidth);
 constexpr float MaximumAtFullWidth=500.f;
  const FARHUDResourceValue Resources[]={Data.Health,Data.Mana,Data.Stamina};
  const TCHAR* Prefix[]={TEXT("Health"),TEXT("Mana"),TEXT("Stamina")};
  for(int32 I=0;I<3;++I)
  {
   const float Maximum=FMath::Max(0.f,Resources[I].Maximum);
   // Preserve the starting size at 100, then show growth until a maximum stat of 500.
   const float Width=Maximum<=100.f?FMath::Clamp(Maximum*.01f*ReferenceWidth,MinWidth,MaxWidth):
    FMath::Lerp(ReferenceWidth,MaxWidth,FMath::Clamp((Maximum-100.f)/(MaximumAtFullWidth-100.f),0.f,1.f));
   // Only the width depends on stats. Keep the author's Designer position and height.
   auto Rect=[&](const TCHAR* S,FVector2D,FVector2D Size){if(auto* W=Find(this,FName(*(FString(Prefix[I])+S))))if(auto* Slot=Cast<UCanvasPanelSlot>(W->Slot))Slot->SetSize({Size.X,Slot->GetSize().Y});};
   const float Y=12+I*18;Rect(TEXT("Frame"),{32,Y},{Width+2,11});Rect(TEXT("Track"),{33,Y+1},{Width,9});Rect(TEXT("Layers"),{33,Y+1},{Width,9});Rect(TEXT("Value"),{33,Y-1},{Width,12});
  }

 if(auto* Shield=Find(this,TEXT("ShieldValue")))
  if(auto* Bar=Find(this,TEXT("HealthLayers")))if(auto* HealthLayerSlot=Cast<UCanvasPanelSlot>(Bar->Slot))
   if(auto* ValueSlot=Cast<UCanvasPanelSlot>(Shield->Slot)){ValueSlot->SetPosition(HealthLayerSlot->GetPosition()+FVector2D(HealthLayerSlot->GetSize().X+5,-1));ValueSlot->SetAutoSize(true);}
}
