#include "Acquisition/ARRunUIWidget.h"
#include "Relics/ARRelicRules.h"
#include "Acquisition/ARRunDescription.h"
#include "Acquisition/ARRunDesignerView.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARFacilityServiceComponent.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARRewardSessionComponent.h"
#include "Acquisition/ARAcquisitionLibrary.h"
#include "Acquisition/ARRunRichText.h"
#include "Acquisition/ARRunTooltip.h"
#include "Acquisition/ARRunPlayerPreview.h"
#include "ARRunStatGroups.h"
#include "ARRunStatSourceText.h"
#include "Components/PanelWidget.h"
#include "Components/WrapBox.h"
#include "Components/Button.h"
#include "Components/Image.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/ScrollBox.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Blueprint/WidgetTree.h"
#include "Components/TextBlock.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Relics/ARRelicPresentation.h"

namespace
{
FText Txt(const FString& S) {return FText::FromString(S);}
FName Key(const TCHAR* Prefix,FGuid Id){return FName(*(FString(Prefix)+Id.ToString()));}
FString StatDisplayValue(AARPlayerCharacter* P,EARStatType Type,float FinalValue)
{
 const auto HUD=P->GetUIManagerComponent()->GetHUDSnapshot();
 FString Value=FMath::IsNearlyEqual(FinalValue,FMath::RoundToFloat(FinalValue))?FString::Printf(TEXT("%.0f"),FinalValue):FString::Printf(TEXT("%.1f"),FinalValue);
   if(Type==EARStatType::MaxHealth||Type==EARStatType::MaxMana||Type==EARStatType::MaxStamina){const auto& R=Type==EARStatType::MaxHealth?HUD.Health:Type==EARStatType::MaxMana?HUD.Mana:HUD.Stamina;Value=FString::Printf(TEXT("%.0f / %.0f"),R.Current,R.Maximum);}
   if(ARRunStatGroups::IsPercentage(Type))Value+=TEXT("%");
   if(Type==EARStatType::MoveSpeed||Type==EARStatType::RollSpeed)Value+=TEXT(" cm/s");
   if(Type==EARStatType::RollDistance)Value+=TEXT(" cm");
   if(Type==EARStatType::RollCooldown)Value+=TEXT(" ms");
   if(Type==EARStatType::StaminaRecoveryDelay||Type==EARStatType::RollEvasionDuration||Type==EARStatType::GroggyRecoveryDelay)Value+=TEXT("s");
   if(Type==EARStatType::MaxPassiveRelicCount)Value=FString::FromInt(P->GetMaxPassiveRelicCount());
 return Value;
}
void Copy(UUserWidget* View,FName Name,UARRunUIStyle* Style,const FText& Value,AActor* Player)
{if(auto* R=Cast<UARRunRichText>(ARRunDesigner::Find(View,Name)))R->Configure(Style,Value,0,Player);else ARRunDesigner::Text(View,Name,Value);}
}
bool UARRunUIWidget::UsesDesigner()const{return Style && Style->bUseDesignerViews;}
UUserWidget* UARRunUIWidget::DesignerPart(FName K,UPanelWidget* Host)
{auto* V=ARRunDesigner::Create(this,Style,K);ARRunDesigner::Fill(Host,V);return V;}
void UARRunUIWidget::DesignerBind(UUserWidget* V,FName N,EARRunUIAction A,FGuid Id,int32 Revision,bool Enabled)
{if(auto* B=Cast<UButton>(ARRunDesigner::Find(V,N))){B->SetIsEnabled(Enabled);Bind(B,A,Id,Revision);}}
void UARRunUIWidget::RefreshDesigner()
{
 using namespace ARRunDesigner;
 bDirty=false;if(!Connection||!Connection->Player())return;
 if(bMap){RefreshDesignerMap();return;}
 if(Facility&&!bInventory&&RefreshFacilityValues()){PrepareLayout();return;}
 const FName Page=bInventory?FName(TEXT("inventory")):Facility?FName(TEXT("facility")):FName(TEXT("reward"));
 auto* Host=Cast<UPanelWidget>(GetWidgetFromName(TEXT("DesignerPageHost")));if(!Host)return;
 const bool ReuseInventory=bInventory&&DesignerPageKey==Page&&IsValid(DesignerPage)&&DesignerPage->GetParent()==Host;
 if(!ReuseInventory)
 {
  CloseFacilityTooltip();ResetFacilityView();Bindings.Reset();ChoiceButtons.Reset();RerollButtons.Reset();VitalLabels.Reset();
  InventoryParts.Reset();InventoryTexts.Reset();InventoryEquipmentKey.Reset();Host->ClearChildren();
 }
 DesignerPageKey=Page;
 if(Page==TEXT("facility")){RefreshDesignerFacility();RefreshFacilityValues();}
 else{if(!ReuseInventory)DesignerPage=DesignerPart(Page,Host);if(!DesignerPage)return;DesignerBind(DesignerPage,TEXT("CloseButton"),EARRunUIAction::Close);DesignerBind(DesignerPage,TEXT("InventoryButton"),EARRunUIAction::Inventory);
 ARRunDesigner::Text(DesignerPage,TEXT("MoneyValue"),FText::AsNumber(FMath::RoundToInt64(Connection->Player()->GetAcquisitionComponent()->GetMoney())));ARRunDesigner::Text(DesignerPage,TEXT("InventoryFloor"),Txt(FString::Printf(TEXT("%d층"),Connection->GetFloorNumber())));
 if(bInventory)RefreshDesignerInventory();else RefreshDesignerReward();
 ARRunDesigner::Text(DesignerPage,TEXT("FooterMessage"),Message);
 Show(DesignerPage,TEXT("ConfirmPanel"),DiscardItem.IsValid());
 if(DiscardItem.IsValid()){FARLoadoutItemDisplayData D;if(Connection->Player()->GetLoadoutComponent()->GetLoadoutItemDisplayData(DiscardItem,D)&&D.Kind==EARLoadoutItemKind::ActiveRelic){ARRunDesigner::Text(DesignerPage,TEXT("DiscardName"),D.DisplayName);DesignerBind(DesignerPage,TEXT("DiscardCancel"),EARRunUIAction::Cancel);DesignerBind(DesignerPage,TEXT("DiscardConfirm"),EARRunUIAction::ConfirmDiscard,DiscardItem,1);}else {DiscardItem.Invalidate();Show(DesignerPage,TEXT("ConfirmPanel"),false);}}}
 if(auto* V=Cast<UARRunDesignerView>(DesignerPage))V->PresentationUpdated();if(bInventory)PrepareInventoryLayout();else PrepareLayout();LeadingIcon(DesignerPage,TEXT("MoneyValue"),TEXT("InventoryGoldIcon"));
}
void UARRunUIWidget::RefreshDesignerFacility()
{
 using namespace ARRunDesigner;
 auto* P=Connection->Player();auto* L=P->GetLoadoutComponent();const auto Items=L->GetLoadoutInventory();const auto S=Facility->GetRecord();
 const bool Shop=Facility->GetKind()==EARFacilityType::Shop,Evolution=Facility->GetKind()==EARFacilityType::Evolution;
 const FName Part=Shop?TEXT("shop"):Evolution?TEXT("evolution"):TEXT("shrine");
 DesignerPage=DesignerPart(Part,Cast<UPanelWidget>(GetWidgetFromName(TEXT("DesignerPageHost"))));if(!DesignerPage)return;
 FacilityViewKey=FacilityStructureKey();FacilityCandidates.Reset();
 auto Keep=[&](FName K,UWidget* W){FacilityValues.Add(K,W);return W;};
 auto KeepNamed=[&](FName K,FName N){return Keep(K,Find(DesignerPage,N));};
 for(const TCHAR* N:{TEXT("Money"),TEXT("Dialogue"),TEXT("Capacity"),TEXT("OfferIcon"),TEXT("OfferTitle"),TEXT("OfferType"),TEXT("OfferScroll"),TEXT("OfferCopy"),TEXT("Buy"),TEXT("Reroll"),TEXT("Resource0"),TEXT("Resource1"),TEXT("Resource2"),TEXT("HealCopy"),TEXT("Heal"),TEXT("Remove"),TEXT("Gift"),TEXT("ShrineHint")})KeepNamed(N,N);
 if(!Facility->Title.IsEmpty())ARRunDesigner::Text(DesignerPage,TEXT("FacilityTitle"),Facility->Title);
 if(!Facility->Speaker.IsEmpty())ARRunDesigner::Text(DesignerPage,TEXT("FacilitySpeaker"),Facility->Speaker);
 UTexture2D* Portrait=Facility->Portrait.LoadSynchronous();if(!Portrait)if(auto* Fallback=Style->Images.Find(Shop?TEXT("npc.portrait.shop"):Evolution?TEXT("npc.portrait.evolution"):TEXT("npc.portrait.shrine")))Portrait=*Fallback;
 Image(DesignerPage,TEXT("FacilityPortrait"),Portrait);
 DesignerBind(DesignerPage,TEXT("FacilityClose"),EARRunUIAction::Close);DesignerBind(DesignerPage,TEXT("FacilityInventory"),EARRunUIAction::Inventory);
 if(bRemoving)
 {
  Show(DesignerPage,TEXT("ServiceContent"),false);
  auto* Removal=DesignerPart(TEXT("removal"),Cast<UPanelWidget>(Find(DesignerPage,TEXT("RemovalHost"))));
  for(const TCHAR* N:{TEXT("RemovalCopy"),TEXT("RemovalConfirm"),TEXT("RemovalHint")})Keep(N,Find(Removal,N));
  DesignerBind(Removal,TEXT("RemovalConfirm"),EARRunUIAction::FacilityConfirmPassive);
  auto* List=Cast<UPanelWidget>(Find(Removal,TEXT("PassiveList")));
  for(const auto& I:Items)if(I.Kind==EARLoadoutItemKind::PassiveRelic&&I.Definition&&UARRelicRuleSubsystem::IsRelicDiscardable(I.Definition))
  {auto* Cell=DesignerPart(TEXT("removal.item"),List);Image(Cell,TEXT("Icon"),I.Definition->Icon.LoadSynchronous());ARRunDesigner::Text(Cell,TEXT("Name"),I.Definition->DisplayName);DesignerBind(Cell,TEXT("Action"),EARRunUIAction::FacilitySelectPassive,I.InstanceId);Keep(Key(TEXT("PassiveButton_"),I.InstanceId),Find(Cell,TEXT("Action")));UARRunTooltip::Attach(Find(Cell,TEXT("Action")),Style,I.Definition->GetCombinedDescription());}
  return;
 }
 if(Shop)
 {
  auto* List=Cast<UPanelWidget>(Find(DesignerPage,TEXT("OfferList")));
  if(auto* Wrap=Cast<UWrapBox>(List))Wrap->SetInnerSlotPadding(FVector2D(ShopOfferGap,6));// 3 x 76 + 2 x 4 = 236
  for(const auto& O:S.Offers)
  {
   auto* Cell=DesignerPart(TEXT("shop.offer"),List);DesignerBind(Cell,TEXT("Action"),EARRunUIAction::FacilitySelect,O.Id,O.Revision);
   // 0.10.0.7: 3x3 grid. The part asset is 110x51; the cell width is set here so the WrapBox lays out 3 per row.
   if(Cell)if(auto* SB=Cast<USizeBox>(Cell->GetRootWidget())){SB->SetWidthOverride(ShopOfferWidth);SB->SetHeightOverride(ShopOfferHeight);}
   Keep(Key(TEXT("OfferButton_"),O.Id),Find(Cell,TEXT("Action")));Keep(Key(TEXT("OfferContent_"),O.Id),Find(Cell,TEXT("Content")));
   for(const TCHAR* N:{TEXT("Icon"),TEXT("Name"),TEXT("Price")})Keep(Key(*(FString(TEXT("Offer"))+N+TEXT("_")),O.Id),Find(Cell,N));
   ArrangeShopOffer(Cast<UCanvasPanel>(Find(Cell,TEXT("Content"))),Cast<UTextBlock>(Find(Cell,TEXT("Name"))),Cast<UTextBlock>(Find(Cell,TEXT("Price"))),O.Id);
  }
  DesignerBind(DesignerPage,TEXT("Buy"),EARRunUIAction::FacilityBuy);DesignerBind(DesignerPage,TEXT("Reroll"),EARRunUIAction::FacilityReroll);
  auto Owned=[&](const FARLoadoutItemSnapshot* I,UPanelWidget* Host){auto* V=DesignerPart(TEXT("owned.slot"),Host);if(!I||!I->Definition)return;Image(V,TEXT("Icon"),I->Definition->Icon.LoadSynchronous());Keep(Key(TEXT("OwnedIcon_"),I->InstanceId),Find(V,TEXT("Icon")));DesignerBind(V,TEXT("Action"),EARRunUIAction::FacilityOwnedItem,I->InstanceId);UARRunTooltip::Attach(Find(V,TEXT("Action")),Style,Txt(I->Definition->DisplayName.ToString()+TEXT("\n")+I->Definition->ShortDescription.ToString()));};
  const auto* W=Items.FindByPredicate([](const auto& I){return I.Kind==EARLoadoutItemKind::Weapon;});Owned(W,Cast<UPanelWidget>(Find(DesignerPage,TEXT("OwnedWeaponHost"))));ARRunDesigner::Text(DesignerPage,TEXT("OwnedWeaponName"),W&&W->Definition?W->Definition->DisplayName:Txt(TEXT("무기 없음")));
  for(int32 Active=0;Active<2;++Active){const auto* Relic=L->GetActiveRelicInSlot(Active+1);Owned(Relic?Items.FindByPredicate([&](const auto& I){return I.InstanceId==Relic->GetInstanceId();}):nullptr,Cast<UPanelWidget>(Find(DesignerPage,FName(*FString::Printf(TEXT("OwnedActive%d"),Active)))));}  // 1.0.1.1.5: E·R 칸 그대로
  auto* Passives=Cast<UPanelWidget>(Find(DesignerPage,TEXT("OwnedPassiveList")));
  for(auto Id:VisibleShopPassives())Owned(Items.FindByPredicate([&](const auto& I){return I.InstanceId==Id;}),Passives);
  if(auto* Scroll=Cast<UScrollBox>(Find(DesignerPage,TEXT("FacilityOwnedPassives"))))Scroll->SetScrollBarVisibility(ESlateVisibility::Collapsed);
  AddShopPageButtons(Cast<UCanvasPanel>(DesignerPage->GetRootWidget()),{349,251});
 }
 else if(Evolution)
 {
  const auto Preview=L->GetWeaponEvolutionPreview();const auto* W=Items.FindByPredicate([](const auto& I){return I.Kind==EARLoadoutItemKind::Weapon;});UARItemDefinition* Next=Preview.Candidates.IsEmpty()?nullptr:Preview.Candidates[0].LoadSynchronous();
  auto Card=[&](const TCHAR* Prefix,const UARItemDefinition* D){const FString K(Prefix);ARRunDesigner::Text(DesignerPage,FName(*(K+TEXT("Name"))),D?D->DisplayName:Txt(TEXT("없음")));Image(DesignerPage,FName(*(K+TEXT("Icon"))),D?D->Icon.LoadSynchronous():nullptr);Copy(DesignerPage,FName(*(K+TEXT("Copy"))),Style,D?(D->GetCombinedDescription().IsEmpty()?D->ShortDescription:D->GetCombinedDescription()):FText::GetEmpty(),P);};Card(TEXT("Current"),W?W->Definition.Get():nullptr);Card(TEXT("Next"),Next);
  Show(DesignerPage,TEXT("EvolutionChoicesScroll"),Preview.Candidates.Num()>1);
  if(Preview.Candidates.Num()>1){Show(DesignerPage,TEXT("Evolve"),false);auto* List=Cast<UPanelWidget>(Find(DesignerPage,TEXT("EvolutionChoices")));for(const auto& C:Preview.Candidates)if(auto* D=C.LoadSynchronous()){auto Id=FGuid::NewGuid();FacilityCandidates.Add(Id,D);auto* Cell=DesignerPart(TEXT("action.row"),List);ARRunDesigner::Text(Cell,TEXT("Label"),D->DisplayName);DesignerBind(Cell,TEXT("Action"),EARRunUIAction::FacilityEvolve,Id,0,!S.bUsed);Keep(Key(TEXT("Evolve_"),Id),Find(Cell,TEXT("Action")));}}
  else{auto Id=FGuid::NewGuid();if(Next)FacilityCandidates.Add(Id,Next);KeepNamed(TEXT("Evolve"),TEXT("Evolve"));DesignerBind(DesignerPage,TEXT("Evolve"),EARRunUIAction::FacilityEvolve,Id,0,!S.bUsed&&Next);if(!Next)ARRunDesigner::Text(DesignerPage,TEXT("EvolveLabel"),Txt(TEXT("진화할 무기가 없습니다")));}
 }
 else{DesignerBind(DesignerPage,TEXT("Heal"),EARRunUIAction::FacilityHeal);DesignerBind(DesignerPage,TEXT("Remove"),EARRunUIAction::FacilityRemove);DesignerBind(DesignerPage,TEXT("Gift"),EARRunUIAction::FacilityGift);}
}

void UARRunUIWidget::SetTabSelected(UButton* Button,bool bSelected)
{
 // Selected tabs swap only the normal/hover brush to button.selected; the saved Designer style is restored otherwise.
 if(!Button||!Style)return;
 const FButtonStyle* Original=TabOriginalStyles.Find(Button);
 if(!Original)Original=&TabOriginalStyles.Add(Button,Button->GetStyle());
 FButtonStyle Look=*Original;
 if(bSelected){const FSlateBrush Selected=Style->Brush(TEXT("button.selected"),true);Look.SetNormal(Selected);Look.SetHovered(Selected);}
 Button->SetStyle(Look);
}
UUserWidget* UARRunUIWidget::InventoryPart(FName CacheKey,FName PartKey)
{
 if(auto* Existing=InventoryParts.FindRef(CacheKey).Get())return Existing;
 auto* V=ARRunDesigner::Create(this,Style,PartKey);InventoryParts.Add(CacheKey,V);return V;
}
void UARRunUIWidget::PrepareInventoryLayout()
{
 // Nested user-widget layouts must be ready before their first paint, too.
 for(const auto& Pair:InventoryParts)if(Pair.Value&&Pair.Value->GetParent())
 {Pair.Value->InvalidateLayoutAndVolatility();Pair.Value->ForceLayoutPrepass();}
 PrepareLayout();
}
bool UARRunUIWidget::RefreshDesignerStatDetail()
{
 using namespace ARRunDesigner;
 auto* V=InventoryParts.FindRef(TEXT("stat.detail")).Get();
 if(!SelectedStat.IsSet()||!V||!Connection||!Connection->Player())return false;
 auto* P=Connection->Player();const auto Type=SelectedStat.GetValue();const auto B=P->GetStatsComponent()->GetStatBreakdown(Type);
 if(const auto* N=Style->StatNames.Find(Type))ARRunDesigner::Text(V,TEXT("Title"),*N);
 Image(V,TEXT("StatIcon"),Style->StatIcons.FindRef(Type));
 const FText Value=Txt(TEXT("현재 수치 ")+StatDisplayValue(P,Type,B.FinalValue));
 const FText Body=Txt(StatInfo(Type,true).ToString()+ARRunStatSourceText(P,Type));
 bool Changed=false;
 if(const auto* Previous=InventoryTexts.Find(TEXT("stat.value"));!Previous||!Previous->EqualTo(Value))
 {ARRunDesigner::Text(V,TEXT("CurrentValue"),Value);InventoryTexts.Add(TEXT("stat.value"),Value);Changed=true;}
 if(const auto* Previous=InventoryTexts.Find(TEXT("stat.copy"));!Previous||!Previous->EqualTo(Body))
 {Copy(V,TEXT("Copy"),Style,Body,P);InventoryTexts.Add(TEXT("stat.copy"),Body);Changed=true;}
 return Changed;
}
void UARRunUIWidget::RefreshDesignerInventory()
{
 using namespace ARRunDesigner;auto* P=Connection->Player();auto* L=P->GetLoadoutComponent();
 auto* Left=Cast<UPanelWidget>(Find(DesignerPage,TEXT("LeftColumn")));auto* Right=Cast<UPanelWidget>(Find(DesignerPage,TEXT("RightColumn")));
 auto OrderChildren=[&](UPanelWidget* Host,const TArray<UWidget*>& Wanted)
 {if(Host&&Host->GetAllChildren()!=Wanted){CloseFacilityTooltip();Host->ClearChildren();for(auto* Child:Wanted)Fill(Host,Child);}};
 auto LeftPart=[&](FName CacheKey,FName PartKey){auto* V=InventoryPart(CacheKey,PartKey);OrderChildren(Left,{V});return V;};
 VitalLabels.Reset();
 FARLoadoutItemDisplayData Detail;
 if(SelectedStat.IsSet())
 {
  auto* V=LeftPart(TEXT("stat.detail"),TEXT("inventory.stat.detail"));
  const FText Selection=Txt(FString::FromInt(int32(SelectedStat.GetValue())));
  if(const auto* Previous=InventoryTexts.Find(TEXT("stat.selection"));!Previous||!Previous->EqualTo(Selection))
  {if(auto* Scroll=Cast<UScrollBox>(Find(V,TEXT("DetailScroll"))))Scroll->ScrollToStart();InventoryTexts.Add(TEXT("stat.selection"),Selection);}
  RefreshDesignerStatDetail();
  DesignerBind(V,TEXT("Back"),EARRunUIAction::Character);
 }
 else if(SelectedItem.IsValid()&&L->GetLoadoutItemDisplayData(SelectedItem,Detail))
 {
  auto* V=LeftPart(TEXT("item.detail"),TEXT("inventory.item.detail"));ARRunDesigner::Text(V,TEXT("Name"),Detail.DisplayName);Image(V,TEXT("Icon"),Detail.Icon.LoadSynchronous());ARRunDesigner::Text(V,TEXT("Kind"),Txt(Detail.Kind==EARLoadoutItemKind::Weapon?TEXT("장착 무기"):Detail.Kind==EARLoadoutItemKind::ActiveRelic?TEXT("액티브 유물"):TEXT("패시브 유물")));
  if(auto* Scroll=Cast<UScrollBox>(Find(V,TEXT("DetailScroll"))))
  {
   if(auto* ScrollSlot=Cast<UCanvasPanelSlot>(Scroll->Slot);ScrollSlot&&ScrollSlot->GetAnchors().Minimum==ScrollSlot->GetAnchors().Maximum)
   {
    const auto* Discard=Find(V,TEXT("Discard"));
    const auto* DiscardSlot=Discard?Cast<UCanvasPanelSlot>(Discard->Slot):nullptr;
    const double PanelHeight=Left&&Cast<UCanvasPanelSlot>(Left->Slot)
     ? CastChecked<UCanvasPanelSlot>(Left->Slot)->GetSize().Y : 247.0;
    const double Bottom=Detail.Kind==EARLoadoutItemKind::ActiveRelic&&DiscardSlot?DiscardSlot->GetPosition().Y-4.0:PanelHeight-4.0;
    ScrollSlot->SetSize({ScrollSlot->GetSize().X,FMath::Max(0.0,Bottom-ScrollSlot->GetPosition().Y)});
   }
  }
  // Provided stats go to the first <제공스탯/> tag (detailed, then passive); without a tag, at the end of the info tab.
  FString StatsBlock;
  if(Detail.ProvidedStats.Num())
  {
   StatsBlock=TEXT("<강조>제공 스탯</>");
   for(const auto& S:Detail.ProvidedStats){FString Line=S.DisplayText.ToString();if(const auto* Name=Style->StatNames.Find(S.StatType))Line=Line.Replace(*S.StatName.ToString(),*Name->ToString());StatsBlock+=TEXT("\n")+Line;}
  }
  // 1.0.3.1(사용자): 재활용 같은 무작위 능력치 유물은 이 유물로 지금까지 적립된 능력치와 발동 횟수를 제공 스탯 아래에 보인다
  if(const auto* Rules=GetWorld()?GetWorld()->GetSubsystem<UARRelicRuleSubsystem>():nullptr)
  {
   TArray<UARRelicRuleSubsystem::FEarnedLine> Earned;int32 Triggers=0;
   if(Rules->GetEarnedStats(SelectedItem,Earned,Triggers))
   {
    FString Block=FString::Printf(TEXT("<강조>현재 적립</> (발동 %d회)"),Triggers);
    if(Earned.IsEmpty()) Block+=TEXT("\n아직 없음");
    for(const auto& E:Earned)
    {
     const FText* Name=Style->StatNames.Find(E.StatType);
     const bool bWhole=FMath::IsNearlyEqual(E.Value,FMath::RoundToFloat(E.Value));
     const FString Num=bWhole?FString::Printf(TEXT("%+d"),FMath::RoundToInt(E.Value)):FString::Printf(TEXT("%+.1f"),E.Value);
     Block+=FString::Printf(TEXT("\n%s <수치>%s%s</>"),Name?*Name->ToString():*UEnum::GetDisplayValueAsText(E.StatType).ToString(),*Num,E.Operation==EARStatModifierOperation::Flat?TEXT(""):TEXT("%"));
    }
    StatsBlock+=(StatsBlock.IsEmpty()?TEXT(""):TEXT("\n\n"))+Block;
   }
  }
  const TCHAR* Tag=UARItemDefinition::ProvidedStatsTag();
  FString InfoText=(Detail.DetailedDescription.IsEmpty()?Detail.ShortDescription:Detail.DetailedDescription).ToString(),PassiveText=Detail.PassiveDescription.ToString();
  const bool bInfoTag=InfoText.Contains(Tag),bPassiveTag=!bInfoTag&&PassiveText.Contains(Tag);
  auto PlaceStats=[&](FString& Text,bool bHere)
  {
   if(bHere){const int32 At=Text.Find(Tag);Text=Text.Left(At)+StatsBlock+Text.Mid(At+FCString::Strlen(Tag));}
   Text=UARItemDefinition::RemoveProvidedStatsTag(Text);
  };
  PlaceStats(InfoText,bInfoTag);PlaceStats(PassiveText,bPassiveTag);
  if(!bInfoTag&&!bPassiveTag&&!StatsBlock.IsEmpty())InfoText+=(InfoText.IsEmpty()?TEXT(""):TEXT("\n\n"))+StatsBlock;
  InfoText=ARRunDescription::AppendTermGlossary(InfoText,Style);// 0.10.0.7: meanings of <용어> used in the long description
  FString EffectText;
  for(const auto& S:Detail.Skills)
  {
   if(!EffectText.IsEmpty())EffectText+=TEXT("\n\n");
   // 0.10.0.7 5부 후속(12-15 사용자): 무기는 스킬 그림을 이름 앞에, 유물은 이름 아래 비용·쿨타임
   FString Head;
   if(Detail.Kind==EARLoadoutItemKind::Weapon)if(UTexture2D* Tex=S.SkillIcon.LoadSynchronous()){const FString Id=ARRunDescription::SkillIconId(S.SkillId);ARRunDescription::SetRuntimeIcon(FName(*Id),Tex);Head=FString::Printf(TEXT("<img id=\"%s\"/> "),*Id);}
   EffectText+=Head+TEXT("<강조>")+S.SkillDisplayName.ToString()+TEXT("</>\n");
   if(Detail.Kind!=EARLoadoutItemKind::Weapon)EffectText+=SkillCostText(S)+TEXT("\n");
   EffectText+=S.SkillDescription.ToString();
  }
  if(!PassiveText.IsEmpty())EffectText+=(EffectText.IsEmpty()?TEXT(""):TEXT("\n\n"))+PassiveText;
  const bool bHasEffect=Detail.Skills.Num()>0||!Detail.PassiveDescription.IsEmpty();
  const bool bTabs=Find(V,TEXT("EffectTab"))!=nullptr;
  if(!bHasEffect)SelectedItemTab=0;
  DesignerBind(V,TEXT("InfoTab"),EARRunUIAction::SelectItemTab,{},0);DesignerBind(V,TEXT("EffectTab"),EARRunUIAction::SelectItemTab,{},1,bHasEffect);
  SetTabSelected(Cast<UButton>(Find(V,TEXT("InfoTab"))),SelectedItemTab==0);SetTabSelected(Cast<UButton>(Find(V,TEXT("EffectTab"))),bHasEffect&&SelectedItemTab==1);
  // Older saved item-detail views without the two tabs keep showing everything in one body.
  const FString Description=!bTabs?(EffectText.IsEmpty()?InfoText:InfoText+TEXT("\n\n")+EffectText):SelectedItemTab==1?EffectText:InfoText;
  const FText Body=Txt(Description);const FText Key=Txt(FString::FromInt(SelectedItemTab)+SelectedItem.ToString());
  const bool bNewView=!InventoryTexts.Contains(TEXT("item.view"))||!InventoryTexts[TEXT("item.view")].EqualTo(Key);
  if(const auto* Old=InventoryTexts.Find(TEXT("item.copy"));bNewView||!Old||!Old->EqualTo(Body)){Copy(V,TEXT("Copy"),Style,Body,P);InventoryTexts.Add(TEXT("item.copy"),Body);if(bNewView)if(auto* Scroll=Cast<UScrollBox>(Find(V,TEXT("DetailScroll"))))Scroll->ScrollToStart();}
  InventoryTexts.Add(TEXT("item.view"),Key);
  Show(V,TEXT("Discard"),Detail.Kind==EARLoadoutItemKind::ActiveRelic);DesignerBind(V,TEXT("Discard"),EARRunUIAction::ConfirmDiscard,SelectedItem);
 }
 else
 {
  SelectedItem.Invalidate();auto* V=LeftPart(TEXT("character"),TEXT("inventory.character"));if(auto* Preview=Cast<UARRunPlayerPreview>(Find(V,TEXT("PlayerPreview"))))Preview->Configure(Connection,Style);
  const bool Grouped=Find(V,TEXT("StatGroups"))!=nullptr;const bool Primary=SelectedStatGroup==-1;
  auto* List=Cast<UPanelWidget>(Find(V,Grouped?(Primary?TEXT("PrimaryStats"):TEXT("AdditionalStats")):TEXT("StatList")));const auto Views=P->GetStatsComponent()->GetAllFinalStatViews();const auto HUD=P->GetUIManagerComponent()->GetHUDSnapshot();
  TArray<EARStatType> Order=ARRunStatGroups::Primary();
  if(Grouped)
  {
   const auto& Groups=ARRunStatGroups::Details();
   DesignerBind(V,TEXT("PrimaryTab"),EARRunUIAction::SelectStatGroup,{},-1);DesignerBind(V,TEXT("AdditionalTab"),EARRunUIAction::SelectStatGroup,{},-2);SetTabSelected(Cast<UButton>(Find(V,TEXT("PrimaryTab"))),Primary);SetTabSelected(Cast<UButton>(Find(V,TEXT("AdditionalTab"))),!Primary);DesignerBind(V,TEXT("GroupBack"),EARRunUIAction::SelectStatGroup,{},-2);
   Show(V,TEXT("PrimaryScroll"),Primary);Show(V,TEXT("StatGroups"),SelectedStatGroup==-2);Show(V,TEXT("AdditionalScroll"),SelectedStatGroup>=0);Show(V,TEXT("GroupHeading"),SelectedStatGroup>=0);Show(V,TEXT("GroupBack"),SelectedStatGroup>=0);
   ARRunDesigner::Text(V,TEXT("Heading"),Txt(Primary?TEXT("주요 능력치 · 12"):TEXT("세부 능력치 · 항목 선택")));
   if(SelectedStatGroup==-2)
   {
    Order.Reset();auto* Host=Cast<UPanelWidget>(Find(V,TEXT("StatGroups")));
    TArray<UWidget*> Tiles;
    for(int32 I=0;I<Groups.Num();++I){auto* Tile=InventoryPart(FName(*FString::Printf(TEXT("group.%d"),I)),TEXT("inventory.stat.group"));Tiles.Add(Tile);ARRunDesigner::Text(Tile,TEXT("Name"),Txt(Groups[I].Name));ARRunDesigner::Text(Tile,TEXT("Count"),Txt(FString::Printf(TEXT("%d개"),Groups[I].Types.Num())));if(!Groups[I].Types.IsEmpty())Image(Tile,TEXT("Icon"),Style->StatIcons.FindRef(Groups[I].Types[0]));DesignerBind(Tile,TEXT("Action"),EARRunUIAction::SelectStatGroup,{},I);}
    OrderChildren(Host,Tiles);
   }
   else if(Groups.IsValidIndex(SelectedStatGroup)){Order=Groups[SelectedStatGroup].Types;ARRunDesigner::Text(V,TEXT("GroupHeading"),Txt(Groups[SelectedStatGroup].Name));}
  }
  else for(const auto& S:Views)Order.AddUnique(S.StatType);
  TArray<UWidget*> Rows;int32 Index=0;for(auto Type:Order)if(const auto* S=Views.FindByPredicate([&](const auto& X){return X.StatType==Type;}))
  {
   const FName RowKey(*FString::Printf(TEXT("row.%d.%d"),Primary?0:1,int32(Type)));
   auto* Row=InventoryPart(RowKey,TEXT("inventory.stat.row"));Rows.Add(Row);const auto* N=Style->StatNames.Find(Type);FText Name=N?*N:S->DisplayName;
   const FString Value=StatDisplayValue(P,Type,S->Breakdown.FinalValue);
   if(Type==EARStatType::MaxHealth||Type==EARStatType::MaxMana||Type==EARStatType::MaxStamina)VitalLabels.Add(Type,Cast<UTextBlock>(Find(Row,TEXT("Value"))));
   Image(Row,TEXT("Icon"),Style->StatIcons.FindRef(Type));
   ARRunDesigner::Text(Row,TEXT("Name"),Name);ARRunDesigner::Text(Row,TEXT("Value"),Txt(Value));Show(Row,TEXT("Stripe"),Index++%2==0);DesignerBind(Row,TEXT("Action"),EARRunUIAction::SelectStat,{},static_cast<int32>(Type));
   const FText Tip=Txt(Name.ToString()+TEXT("\n")+StatInfo(Type,false).ToString());
   if(const auto* Previous=InventoryTexts.Find(RowKey);!Previous||!Previous->EqualTo(Tip))
   {UARRunTooltip::Attach(Find(Row,TEXT("Action")),Style,Tip);InventoryTexts.Add(RowKey,Tip);}
  }
  if(SelectedStatGroup!=-2)OrderChildren(List,Rows);
 }
 const auto Items=L->GetLoadoutInventory();const auto Order=Connection->GetPassiveOrder();const int32 Capacity=P->GetMaxPassiveRelicCount();
 FString EquipmentKey=FString::FromInt(Capacity);
 for(const auto& I:Items)EquipmentKey+=TEXT("|")+I.InstanceId.ToString()+GetPathNameSafe(I.Definition);
 for(const auto& Id:Order)EquipmentKey+=TEXT("|")+Id.ToString();
 // 1.0.1.1.5: 유물이 하나뿐일 때 E↔R 이동은 소지품 순서가 같으므로 칸 배치도 열쇠에 넣는다
 for(int32 SlotNumber=1;SlotNumber<=2;++SlotNumber){const auto* Relic=L->GetActiveRelicInSlot(SlotNumber);EquipmentKey+=FString::Printf(TEXT("|S%d:"),SlotNumber)+(Relic?Relic->GetInstanceId().ToString():FString());}
 if(EquipmentKey==InventoryEquipmentKey&&InventoryParts.FindRef(TEXT("equipment")))return;
 InventoryEquipmentKey=EquipmentKey;InventoryParts.Remove(TEXT("equipment"));
 auto* Equipment=InventoryPart(TEXT("equipment"),TEXT("inventory.equipment"));OrderChildren(Right,{Equipment});
 auto AddSlot=[&](UPanelWidget* Host,FGuid Id,bool Passive){auto* W=Cast<UARRunItemSlot>(Create(this,Style,TEXT("inventory.slot")));if(W){W->Configure(this,Id,Passive);Fill(Host,W);}};
 const auto* Weapon=Items.FindByPredicate([](const auto& I){return I.Kind==EARLoadoutItemKind::Weapon;});AddSlot(Cast<UPanelWidget>(Find(Equipment,TEXT("WeaponHost"))),Weapon?Weapon->InstanceId:FGuid(),false);ARRunDesigner::Text(Equipment,TEXT("WeaponName"),Weapon&&Weapon->Definition?Weapon->Definition->DisplayName:Txt(TEXT("장착 무기 없음")));
 for(int32 Active=0;Active<2;++Active){const auto* Relic=L->GetActiveRelicInSlot(Active+1);AddSlot(Cast<UPanelWidget>(Find(Equipment,FName(*FString::Printf(TEXT("Active%d"),Active)))),Relic?Relic->GetInstanceId():FGuid(),false);}
 // 1.0.1.1.5: R 칸(Active1) 오른쪽에 같은 간격·같은 크기로 E·R 자리 바꾸기 버튼. 배경은 같은 인벤토리 칸 부품(빈 칸)이라 테두리가 같다
 if(auto* Root=Cast<UCanvasPanel>(Equipment->GetRootWidget()))if(auto* E=Find(Equipment,TEXT("Active0")))if(auto* R=Find(Equipment,TEXT("Active1")))
 if(auto* ESlot=Cast<UCanvasPanelSlot>(E->Slot))if(auto* RSlot=Cast<UCanvasPanelSlot>(R->Slot))
 {
  auto* SwapBack=Cast<UARRunItemSlot>(Create(this,Style,TEXT("inventory.slot")));if(SwapBack){SwapBack->Configure(this,FGuid(),false);SwapBack->SetVisibility(ESlateVisibility::HitTestInvisible);}
  AddActiveSwapButton(Equipment->WidgetTree,Root,RSlot->GetPosition()+(RSlot->GetPosition()-ESlot->GetPosition()),RSlot->GetSize(),SwapBack);
 }
 const int32 Count=FMath::Max(Order.Num(),Capacity<0?Order.Num()+1:Capacity);ARRunDesigner::Text(Equipment,TEXT("Capacity"),Txt(FString::Printf(TEXT("%d/%s"),L->GetPassiveRelicCount(),Capacity<0?TEXT("∞"):*FString::FromInt(Capacity))));
 auto* PassiveList=Cast<UPanelWidget>(Find(Equipment,TEXT("PassiveList")));for(int32 I=0;I<Count;++I)AddSlot(PassiveList,Order.IsValidIndex(I)?Order[I]:FGuid(),true);
}
void UARRunUIWidget::RefreshDesignerReward()
{
 using namespace ARRunDesigner;if(!Reward)return;const auto Session=Reward->GetSession();auto* P=Connection->Player();
 ARRunDesigner::Text(DesignerPage,TEXT("RewardCapacity"),Txt(FString::Printf(TEXT("패시브 유물 %d/%s"),P->GetLoadoutComponent()->GetPassiveRelicCount(),P->GetMaxPassiveRelicCount()<0?TEXT("∞"):*FString::FromInt(P->GetMaxPassiveRelicCount()))));
 auto* Cards=Cast<UPanelWidget>(Find(DesignerPage,TEXT("RewardCards")));auto* Rerolls=Cast<UPanelWidget>(Find(DesignerPage,TEXT("RewardRerolls")));
 TArray<TPair<UUserWidget*,const UARItemDefinition*>> RelicCards;
 for(const auto& Card:Session.Cards)
 {
  auto* V=DesignerPart(TEXT("reward.card"),Cards);FText Name=Txt(TEXT("골드")),Description=Txt(TEXT("이 골드를 획득합니다")),Kind=Name;UTexture2D* Icon=Style->Images.Contains(TEXT("service.money"))?Style->Images[TEXT("service.money")].Get():nullptr;
  if(Card.Relic){Name=Card.Relic->DisplayName;Description=Txt(ARRunDescription::WithoutTermIcons(Card.Relic->ShortDescription.ToString(),Style));Icon=Card.Relic->Icon.LoadSynchronous();Kind=RewardRelicKind(Card.Relic.Get());}else if(Card.Kind==EARRewardKind::Stat){Name=UARAcquisitionLibrary::GetRewardStatName(Card);Description=UARAcquisitionLibrary::GetRewardStatDescription(Card);Icon=Card.Stat.Icon.LoadSynchronous();Kind=Txt(TEXT("스탯 강화"));}
  ARRunDesigner::Text(V,TEXT("Name"),Name);ARRunDesigner::Text(V,TEXT("Kind"),Kind);Image(V,TEXT("Icon"),Icon);Copy(V,TEXT("Copy"),Style,Description,P);RelicCards.Emplace(V,Card.Relic.Get());UARRunTooltip::Attach(V,Style,Card.Relic?RewardRelicTooltip(Card.Relic.Get(),Style):Txt(Name.ToString()+TEXT("\n")+Description.ToString()));
  FText Reason;bool Can=Reward->CanChoose(Card.CardId,Reason);ARRunDesigner::Text(V,TEXT("ChooseLabel"),Can?Txt(FString::Printf(TEXT("+%d 골드"),Card.Gold)):Reason);DesignerBind(V,TEXT("Choose"),EARRunUIAction::ChooseReward,Card.CardId,Card.Revision,Can);ChoiceButtons.Add(Cast<UButton>(Find(V,TEXT("Choose"))));
  auto* R=DesignerPart(TEXT("reward.reroll"),Rerolls);DesignerBind(R,TEXT("Action"),EARRunUIAction::RerollReward,Card.CardId,Card.Revision,Session.RerollsRemaining>0&&!Session.bCompleted&&!Session.bOutcomeUncertain);RerollButtons.Add(Cast<UButton>(Find(R,TEXT("Action"))));
 }
 {// RelicRework: tier colour/chip/set line on every card; first showing of a session flips low tiers first, T3+ last.
  const bool bReveal=Session.SessionId.IsValid()&&Session.SessionId!=PresentedRewardSession&&!Session.bCompleted;PresentedRewardSession=Session.SessionId;
  TArray<int32> Order;for(int32 I=0;I<RelicCards.Num();++I)Order.Add(I);
  Order.StableSort([&RelicCards](int32 A,int32 B){return UARRelicPresentationLibrary::GetRelicTier(RelicCards[A].Value)<UARRelicPresentationLibrary::GetRelicTier(RelicCards[B].Value);});
  for(int32 K=0;K<Order.Num();++K){const auto& Item=RelicCards[Order[K]];const int32 Tier=UARRelicPresentationLibrary::GetRelicTier(Item.Value);UARRelicPresentationLibrary::DecorateRelicCard(Item.Key,Item.Value,P,bReveal?.25f+K*.17f+(Tier>=3?.22f:0.f):-1.f,Style);}
 }
 ARRunDesigner::Text(DesignerPage,TEXT("SkipLabel"),Txt(FString::Printf(TEXT("넘기기 +%d 골드"),Session.SkipGold)));DesignerBind(DesignerPage,TEXT("Skip"),EARRunUIAction::SkipReward,{},0,!Session.bCompleted&&!Session.bOutcomeUncertain);Message=Txt(FString::Printf(TEXT("리롤%d회 / 행운%.0f"),Session.RerollsRemaining,Session.Luck));
}
