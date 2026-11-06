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
 Text(this,TEXT("RunFloor"),DesignerHUDText(FString::Printf(TEXT("%d층 · 골드"),UI?UI->GetFloorNumber():0)));Text(this,TEXT("RunMoney"),FText::AsNumber(FMath::RoundToInt64(P->GetAcquisitionComponent()->GetMoney())));
 const FARHUDResourceValue Values[]={Data.Health,Data.Mana,Data.Stamina};const TCHAR* Names[]={TEXT("HealthValue"),TEXT("ManaValue"),TEXT("StaminaValue")};for(int32 I=0;I<3;++I)Text(this,Names[I],DesignerHUDText(FString::Printf(TEXT("%.0f/%.0f"),Values[I].Current,Values[I].Maximum)));Text(this,TEXT("ShieldValue"),DesignerHUDText(Data.Shield>0?FString::Printf(TEXT("+%.0f"),Data.Shield):FString()));
 TArray<FARRegisteredSkillUIData> Main,Resource;for(const auto& S:Data.Skills){const auto* D=S.SourceDefinition.Get();if(S.InputTag==ARGameplayTags::Input_Skill_Primary||(D&&D->RunHUDHiddenSkills.Contains(S.SkillId)))continue;(D&&D->RunHUDResourceSkills.Contains(S.SkillId)?Resource:Main).Add(S);}
 Main.StableSort([](const auto& A,const auto& B){if((A.ActiveRelicSlot>0)!=(B.ActiveRelicSlot>0))return A.ActiveRelicSlot==0;return A.ActiveRelicSlot!=B.ActiveRelicSlot?A.ActiveRelicSlot<B.ActiveRelicSlot:A.HUDSortOrder<B.HUDSortOrder;});
 TMap<FName,UUserWidget*> SkillViews; TArray<FString> MainOrder,ResourceOrder,CounterOrder,PopupOrder,EffectOrder;
 for(bool R:{false,true})for(const auto& S:R?Resource:Main)
 {
  const FString CellId=TEXT("skill:")+S.RegisteredHandle.Id.ToString();(R?ResourceOrder:MainOrder).Add(CellId);
  auto* V=DesignerCell(CellId,R?TEXT("hud.resource.skill"):TEXT("hud.skill"),R?TEXT("ResourceSkillStrip"):TEXT("SkillStrip"));if(!V)continue;
  FString Input=S.ActiveRelicSlot?(S.ActiveRelicSlot==1?TEXT("E"):TEXT("R")):S.InputTag.GetTagName().ToString();int32 Dot;if(Input.FindLastChar('.',Dot))Input=Input.Mid(Dot+1);if(Input==TEXT("MouseRight"))Input=TEXT("RMB");
  Image(V,TEXT("Icon"),S.Icon.LoadSynchronous());Text(V,TEXT("Input"),DesignerHUDText(Input));Text(V,TEXT("Cooldown"),DesignerHUDText(S.CooldownRemaining>0?DesignerHUDSeconds(S.CooldownRemaining):FString()));Show(V,TEXT("CooldownMask"),S.CooldownRemaining>0);Show(V,TEXT("Charges"),false);Show(V,TEXT("Recharge"),false);SkillViews.Add(S.SkillId,V);
  FString Cost;if(S.ResourceCost.Mana>0)Cost=FString::Printf(TEXT("마나 %.0f"),S.ResourceCost.Mana);if(S.ResourceCost.Stamina>0)Cost+=(Cost.IsEmpty()?FString():TEXT(" · "))+FString::Printf(TEXT("스태미나 %.0f"),S.ResourceCost.Stamina);
  UARRunTooltip::Attach(V,Style,DesignerHUDText(S.DisplayName.ToString()+TEXT("\n")+Cost+TEXT("\n")+S.Description.ToString()));
 }
 const auto* Definition=Data.bHasEquippedWeapon?Data.EquippedWeapon.Definition.Get():nullptr;int32 Counters=0,Popups=0;
 if(Definition)for(const auto& S:Data.EquippedWeapon.UIStates)
 {
  const auto* D=Definition->UIStateDisplayDefinitions.FindByPredicate([&](const auto& X){return X.StateId==S.StateId;});if(!D||D->Placement==EARItemUIStatePlacement::Details||(D->bHUDHideWhenZero&&S.CurrentValue<=0))continue;
  auto* Skill=SkillViews.FindRef(D->HUDSkillId);const float Ratio=S.MaximumValue>0?S.CurrentValue/S.MaximumValue:0;
  if(!D->bHUDTimeSeconds&&!D->HUDSkillId.IsNone()&&S.MaximumValue>0&&S.MaximumValue<=6&&Skill)
  {Show(Skill,TEXT("Charges"),true);for(int32 I=0;I<6;++I){auto N=FName(*FString::Printf(TEXT("Charge%d"),I));Show(Skill,N,I<FMath::RoundToInt(S.MaximumValue));if(auto* Dot=Cast<UImage>(Find(Skill,N)))Dot->SetColorAndOpacity(I<S.CurrentValue?FLinearColor(FColor(227,201,133)):FLinearColor(FColor(72,75,80)));}continue;}
  if(D->HUDLine==0&&D->bHUDTimeSeconds&&!D->HUDSkillId.IsNone()&&Skill){Show(Skill,TEXT("Recharge"),S.CurrentValue>0);DesignerHUDProgress(Skill,TEXT("Recharge"),1-Ratio);continue;}
  const bool Popup=D->HUDLine==2;if(Popup&&S.CurrentValue<=0)continue;if(!Popup&&D->HUDLine>1)continue;
  const FString CellId=TEXT("state:")+Data.EquippedWeapon.InstanceId.ToString()+S.StateId.ToString();(Popup?PopupOrder:CounterOrder).Add(CellId);
  auto* V=DesignerCell(CellId,Popup?TEXT("hud.popup"):TEXT("hud.counter"),Popup?TEXT("WeaponStateHost"):TEXT("StateCounters"));if(!V)continue;
  const FString Value=D->bHUDTimeSeconds?DesignerHUDSeconds(S.CurrentValue)+TEXT("s"):Popup&&S.MaximumValue>0?FString::Printf(TEXT("%.0f%%"),100*Ratio):S.MaximumValue>0?FString::Printf(TEXT("%.0f/%.0f"),S.CurrentValue,S.MaximumValue):FString::Printf(TEXT("%.0f"),S.CurrentValue);
  Text(V,TEXT("Name"),D->HUDShortLabel.IsEmpty()?D->DisplayName:D->HUDShortLabel);Text(V,TEXT("Value"),DesignerHUDText(Value));Image(V,TEXT("Icon"),D->Icon.LoadSynchronous());DesignerHUDProgress(V,TEXT("Progress"),Ratio);UARRunTooltip::Attach(V,Style,D->DisplayName);Popup?++Popups:++Counters;
 }
 Show(this,TEXT("WeaponBackdrop"),!Main.IsEmpty()||!Resource.IsEmpty()||Counters>0);Show(this,TEXT("WeaponStateHost"),Popups>0);Show(this,TEXT("CountersRow"),Counters>0||!Resource.IsEmpty());Show(this,TEXT("SkillStrip"),!Main.IsEmpty());Show(this,TEXT("StateCounters"),Counters>0);Show(this,TEXT("ResourceSkillStrip"),!Resource.IsEmpty());
 struct FEffect{FString Id;FText Name;TSoftObjectPtr<UTexture2D> Icon;int32 Count;float Time;bool Permanent;};TArray<FEffect> Effects;
 for(const auto& E:Data.StatEffects)Effects.Add({TEXT("stat:")+E.SourceId.ToString(),E.DisplayName,E.Icon,E.StackCount,E.LongestRemainingTime,E.bHasPermanent});for(const auto& E:Data.StatusEffects)if(E.Definition)Effects.Add({TEXT("status:")+E.Handle.Id.ToString(),E.Definition->DisplayName,E.Definition->Icon,1,E.RemainingTime,false});
 const int32 Limit=Effects.Num()>10?9:10;for(int32 I=0;I<FMath::Min(Limit,Effects.Num());++I){const auto& E=Effects[I];EffectOrder.Add(E.Id);auto* V=DesignerCell(E.Id,TEXT("hud.effect"),TEXT("RunEffectIcons"));Image(V,TEXT("Icon"),E.Icon.LoadSynchronous());Text(V,TEXT("Fallback"),DesignerHUDText(E.Icon.IsNull()?E.Name.ToString().Left(1):FString()));Text(V,TEXT("Count"),FText::AsNumber(E.Count));Text(V,TEXT("Time"),DesignerHUDText(E.Permanent?TEXT("∞"):DesignerHUDSeconds(E.Time)+TEXT("s")));UARRunTooltip::Attach(V,Style,E.Name);}
 if(Effects.Num()>Limit){EffectOrder.Add(TEXT("effect.overflow"));auto* V=DesignerCell(TEXT("effect.overflow"),TEXT("hud.effect"),TEXT("RunEffectIcons"));Text(V,TEXT("Fallback"),DesignerHUDText(FString::Printf(TEXT("+%d"),Effects.Num()-Limit)));FString All;for(int32 I=Limit;I<Effects.Num();++I)All+=Effects[I].Name.ToString()+TEXT("\n");UARRunTooltip::Attach(V,Style,DesignerHUDText(All));}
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
 // Source handles can change while active relic handles remain. Reorder retained
 // cells to the published snapshot order without replacing their Designer trees.
 auto Order=[&](FName Host,const TArray<FString>& Keys)
 {
  auto* Panel=Cast<UPanelWidget>(Find(this,Host));if(!Panel)return;TArray<UWidget*> Wanted;
  for(const auto& K:Keys)if(auto* Cell=DesignerCells.FindRef(K).Get())Wanted.Add(Cell);
  if(Panel->GetAllChildren()!=Wanted){Panel->ClearChildren();for(auto* Cell:Wanted)Fill(Panel,Cell);}
 };
 Order(TEXT("SkillStrip"),MainOrder);Order(TEXT("ResourceSkillStrip"),ResourceOrder);Order(TEXT("StateCounters"),CounterOrder);Order(TEXT("WeaponStateHost"),PopupOrder);Order(TEXT("RunEffectIcons"),EffectOrder);
 ForceLayoutPrepass();
}
