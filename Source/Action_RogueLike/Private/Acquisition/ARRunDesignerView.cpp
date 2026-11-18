#include "Acquisition/ARRunDesignerView.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Blueprint/WidgetTree.h"
#include "Components/PanelWidget.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/OverlaySlot.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
namespace ARRunDesigner
{
UWidget* Find(UUserWidget* View,FName Name)
{
 if (!View || !View->WidgetTree) return nullptr;
 if (auto* W=View->GetWidgetFromName(Name)) return W;
 UWidget* Result=nullptr;
 View->WidgetTree->ForEachWidget([&](UWidget* W){ if (!Result) if (auto* Child=Cast<UUserWidget>(W)) Result=Find(Child,Name); });
 return Result;
}
UUserWidget* Create(UUserWidget* Owner,UARRunUIStyle* Style,FName Key)
{
 if (!Owner || !Style) return nullptr;
 const auto* Class=Style->DesignerParts.Find(Key);
 if (!Class || Class->IsNull()) { UE_LOG(LogTemp,Error,TEXT("UI 디자인 부품 누락: %s"),*Key.ToString()); return nullptr; }
 return CreateWidget<UUserWidget>(Owner,Class->LoadSynchronous());
}
void Fill(UPanelWidget* Host,UWidget* Child)
{
 if (!Host || !Child) return;
 if (auto* C=Cast<UCanvasPanel>(Host)) { auto* S=C->AddChildToCanvas(Child); S->SetAnchors(FAnchors(0,0,1,1)); S->SetOffsets(FMargin(0)); }
 else { Host->AddChild(Child); if (auto* S=Cast<UOverlaySlot>(Child->Slot)) { S->SetHorizontalAlignment(HAlign_Fill); S->SetVerticalAlignment(VAlign_Fill); } }
}
void Text(UUserWidget* V,FName N,const FText& Value) { if (auto* T=Cast<UTextBlock>(Find(V,N)); T && !T->GetText().EqualTo(Value)) T->SetText(Value); }
void Image(UUserWidget* V,FName N,UTexture2D* Texture) { if (auto* I=Cast<UImage>(Find(V,N))) { if (I->GetBrush().GetResourceObject()!=Texture) I->SetBrushFromTexture(Texture,true); if(Texture && (I->GetBrush().ImageSize.X<=0 || I->GetBrush().ImageSize.Y<=0)){auto Brush=I->GetBrush();Brush.ImageSize=FVector2D(Texture->GetSizeX(),Texture->GetSizeY());I->SetBrush(Brush);} I->SetVisibility(Texture?ESlateVisibility::HitTestInvisible:ESlateVisibility::Hidden); } }
void Show(UUserWidget* V,FName N,bool bShow) { if (auto* W=Find(V,N)) W->SetVisibility(bShow?ESlateVisibility::Visible:ESlateVisibility::Collapsed); }
void LeadingIcon(UUserWidget* V,FName Label,FName Icon)
{
 auto* T=Cast<UTextBlock>(Find(V,Label));auto* I=Find(V,Icon);auto* TS=Cast<UCanvasPanelSlot>(T?T->Slot:nullptr);auto* IS=Cast<UCanvasPanelSlot>(I?I->Slot:nullptr);
 if(!TS||!IS)return;
 V->ForceLayoutPrepass();const auto P=TS->GetPosition();const auto Size=TS->GetSize();const float X=P.X+Size.X-T->GetDesiredSize().X;
 IS->SetAnchors(TS->GetAnchors());IS->SetPosition({X-IS->GetSize().X-3,P.Y+(Size.Y-IS->GetSize().Y)*.5});
}
}
