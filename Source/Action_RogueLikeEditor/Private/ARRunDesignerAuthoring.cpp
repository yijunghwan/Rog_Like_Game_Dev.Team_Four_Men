#include "ARRunUIAuthoringLibrary.h"
#include "Acquisition/ARRunDesignerView.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunRichText.h"
#include "Blueprint/WidgetTree.h"
#include "WidgetBlueprint.h"
#include "Blueprint/WidgetBlueprintGeneratedClass.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Misc/PackageName.h"
#include "UObject/SavePackage.h"
#include "Serialization/JsonSerializer.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/WrapBox.h"
#include "Components/WrapBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/TextBlock.h"
#include "Components/Image.h"
#include "Components/ScaleBox.h"
#include "Components/ScrollBox.h"
#include "Components/ProgressBar.h"
#include "Components/WidgetSwitcher.h"
#include "Engine/Texture2D.h"
#include "TextureCompiler.h"
namespace ARDesignerAuthoring
{
using J=TSharedPtr<FJsonObject>;
FString S(J O,const TCHAR* K,const FString& D={}) { FString V; return O->TryGetStringField(K,V)?V:D; }
double N(J O,const TCHAR* K,double D=0) { double V; return O->TryGetNumberField(K,V)?V:D; }
bool B(J O,const TCHAR* K,bool D=false) { bool V; return O->TryGetBoolField(K,V)?V:D; }
TArray<double> A(J O,const TCHAR* K) { TArray<double> R; const TArray<TSharedPtr<FJsonValue>>* V; if(O->TryGetArrayField(K,V)) for(auto& X:*V) R.Add(X->AsNumber()); return R; }
FMargin M(TArray<double> V) { return V.Num()==4?FMargin(V[0],V[1],V[2],V[3]):FMargin(V.IsEmpty()?0:V[0]); }
FLinearColor Color(J O,const TCHAR* K,FLinearColor D) {auto RGB=A(O,*(FString(K)+TEXT("_srgb")));if(RGB.Num()>=3){auto Value=FLinearColor(FColor(RGB[0],RGB[1],RGB[2]));Value.A=RGB.Num()>3?RGB[3]:1;return Value;} auto V=A(O,K); return V.Num()>=3?FLinearColor(V[0],V[1],V[2],V.Num()>3?V[3]:1):D; }
UWidget* Node(UWidgetTree* T,J O,UARRunUIStyle* Theme)
{
 FString Kind=S(O,TEXT("type"),TEXT("CanvasPanel"));
 FString Path=Kind.StartsWith(TEXT("/"))?Kind:TEXT("/Script/UMG.")+Kind;
 auto* Class=LoadClass<UWidget>(nullptr,*Path); if(!Class) return nullptr;
 auto* W=T->ConstructWidget<UWidget>(Class,FName(*S(O,TEXT("name")))); if(!W)return nullptr;
 if(B(O,TEXT("clip"))) W->SetClipping(EWidgetClipping::ClipToBoundsAlways);
 const auto Visibility=S(O,TEXT("visibility"));
 if(Visibility==TEXT("Collapsed"))W->SetVisibility(ESlateVisibility::Collapsed);
 else if(Visibility==TEXT("Hidden"))W->SetVisibility(ESlateVisibility::Hidden);
 else if(Visibility==TEXT("Pass"))W->SetVisibility(ESlateVisibility::HitTestInvisible);
 else if(Visibility==TEXT("SelfPass"))W->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
 auto RenderPivot=A(O,TEXT("render_pivot"));if(RenderPivot.Num()==2)W->SetRenderTransformPivot({RenderPivot[0],RenderPivot[1]});
 W->SetRenderOpacity(N(O,TEXT("opacity"),1));
 const FName Brush(*S(O,TEXT("brush"))); const auto Padding=M(A(O,TEXT("padding")));
 if(auto* V=Cast<UBorder>(W)) { V->SetPadding(Padding); if(Theme && !Brush.IsNone())V->SetBrush(Theme->Brush(Brush,true)); V->SetBrushColor(Color(O,TEXT("color"),FLinearColor::White)); }
 if(auto* V=Cast<UButton>(W)) { FButtonStyle Style; if(Theme) {Style.SetNormal(Theme->Brush(Brush.IsNone()?TEXT("button.normal"):Brush,true));Style.SetHovered(Theme->Brush(TEXT("button.hover"),true));Style.SetPressed(Theme->Brush(TEXT("button.pressed"),true));Style.SetDisabled(Theme->Brush(TEXT("button.disabled"),true));} if(B(O,TEXT("plain")))Style.Normal.DrawAs=Style.Hovered.DrawAs=Style.Pressed.DrawAs=Style.Disabled.DrawAs=ESlateBrushDrawType::NoDrawType; Style.SetNormalPadding(Padding);Style.SetPressedPadding(Padding);V->SetStyle(Style); }
 if(auto* V=Cast<UTextBlock>(W)) {V->SetText(FText::FromString(S(O,TEXT("text"))));if(Theme){V->SetFont(Theme->TextFont(N(O,TEXT("font"),9)));V->SetColorAndOpacity(Color(O,TEXT("color"),B(O,TEXT("accent"))?Theme->AccentColor:Theme->TextColor));}V->SetJustification(S(O,TEXT("align"))==TEXT("center")?ETextJustify::Center:S(O,TEXT("align"))==TEXT("right")?ETextJustify::Right:ETextJustify::Left);V->SetAutoWrapText(B(O,TEXT("wrap")));V->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);V->SetVisibility(ESlateVisibility::HitTestInvisible);}
 if(auto* V=Cast<UARRunRichText>(W)) {FTextBlockStyle Default; if(Theme){Default.SetFont(Theme->TextFont(N(O,TEXT("font"),9)));Default.SetColorAndOpacity(Theme->TextColor);}V->SetDefaultTextStyle(Default);V->bPreserveDesignerStyle=true;V->SetAutoWrapText(true);V->SetText(FText::FromString(S(O,TEXT("text"))));V->SetWrapTextAt(N(O,TEXT("wrap_at")));V->SetVisibility(ESlateVisibility::HitTestInvisible);}
 if(auto* V=Cast<UImage>(W)) {if(Theme&&!Brush.IsNone())V->SetBrush(Theme->Brush(Brush));if(!S(O,TEXT("texture")).IsEmpty())V->SetBrushFromTexture(LoadObject<UTexture2D>(nullptr,*S(O,TEXT("texture"))),true);if(auto* Texture=Cast<UTexture2D>(V->GetBrush().GetResourceObject())){FTextureCompilingManager::Get().FinishCompilation({Texture});auto IconBrush=V->GetBrush();IconBrush.ImageSize=FVector2D(Texture->GetSizeX(),Texture->GetSizeY());V->SetBrush(IconBrush);}V->SetColorAndOpacity(Color(O,TEXT("color"),FLinearColor::White));V->SetVisibility(ESlateVisibility::HitTestInvisible);}
 if(auto* V=Cast<UProgressBar>(W)) {FProgressBarStyle Bar;Bar.BackgroundImage.DrawAs=ESlateBrushDrawType::NoDrawType;if(Theme&&!Brush.IsNone())Bar.FillImage=Theme->Brush(Brush);else{Bar.FillImage.DrawAs=ESlateBrushDrawType::Image;Bar.FillImage.TintColor=FSlateColor(FLinearColor::White);}V->SetWidgetStyle(Bar);V->SetFillColorAndOpacity(Color(O,TEXT("color"),FLinearColor::White));V->SetBorderPadding({0,0});V->SetBarFillStyle(EProgressBarFillStyle::Scale);V->SetPercent(N(O,TEXT("percent"),0));}
 if(auto* V=Cast<USizeBox>(W)) {if(O->HasField(TEXT("width")))V->SetWidthOverride(N(O,TEXT("width")));if(O->HasField(TEXT("height")))V->SetHeightOverride(N(O,TEXT("height")));if(O->HasField(TEXT("max_height")))V->SetMaxDesiredHeight(N(O,TEXT("max_height")));if(O->HasField(TEXT("max_width")))V->SetMaxDesiredWidth(N(O,TEXT("max_width")));}
 if(auto* V=Cast<UScaleBox>(W)) {V->SetStretch(S(O,TEXT("stretch"))==TEXT("user")?EStretch::UserSpecified:EStretch::ScaleToFit);V->SetUserSpecifiedScale(1);}
 if(auto* V=Cast<UWrapBox>(W)) {V->SetExplicitWrapSize(true);V->SetWrapSize(N(O,TEXT("wrap_size"),228));auto Gap=A(O,TEXT("gap"));V->SetInnerSlotPadding(Gap.Num()==2?FVector2D(Gap[0],Gap[1]):FVector2D::ZeroVector);}
 if(auto* V=Cast<UScrollBox>(W)) {V->SetScrollbarThickness({8,8});V->SetScrollbarPadding(FMargin(0));V->SetAnimateWheelScrolling(false);V->SetAllowOverscroll(false);if(B(O,TEXT("hide_bar")))V->SetScrollBarVisibility(ESlateVisibility::Collapsed);if(Theme){FScrollBarStyle Bar;Bar.VerticalBackgroundImage=Theme->Brush(TEXT("scroll.track"),true);Bar.VerticalTopSlotImage.DrawAs=Bar.VerticalBottomSlotImage.DrawAs=Bar.HorizontalTopSlotImage.DrawAs=Bar.HorizontalBottomSlotImage.DrawAs=ESlateBrushDrawType::NoDrawType;Bar.NormalThumbImage=Theme->Brush(TEXT("scroll.thumb.normal"),true);Bar.HoveredThumbImage=Theme->Brush(TEXT("scroll.thumb.hover"),true);Bar.DraggedThumbImage=Theme->Brush(TEXT("scroll.thumb.pressed"),true);V->SetWidgetBarStyle(Bar);}}
 const TArray<TSharedPtr<FJsonValue>>* Children;
 if(auto* Panel=Cast<UPanelWidget>(W);Panel&&O->TryGetArrayField(TEXT("children"),Children))for(auto& Entry:*Children)
 {
  J C=Entry->AsObject();auto* Child=Node(T,C,Theme);if(!Child)return nullptr;auto* Slot=Panel->AddChild(Child);
  if(auto* CS=Cast<UCanvasPanelSlot>(Slot)){auto R=A(C,TEXT("rect"));if(R.Num()==4){CS->SetPosition({R[0],R[1]});CS->SetSize({R[2],R[3]});}auto Anchor=A(C,TEXT("anchors"));if(Anchor.Num()==4)CS->SetAnchors(FAnchors(Anchor[0],Anchor[1],Anchor[2],Anchor[3]));auto Align=A(C,TEXT("pivot"));if(Align.Num()==2)CS->SetAlignment({Align[0],Align[1]});CS->SetAutoSize(B(C,TEXT("auto_size")));CS->SetZOrder(N(C,TEXT("z")));}
  if(auto* OS=Cast<UOverlaySlot>(Slot)){OS->SetHorizontalAlignment(HAlign_Fill);OS->SetVerticalAlignment(VAlign_Fill);OS->SetPadding(M(A(C,TEXT("slot_padding"))));}
  if(auto* VS=Cast<UVerticalBoxSlot>(Slot)){VS->SetPadding(M(A(C,TEXT("slot_padding"))));VS->SetHorizontalAlignment(S(C,TEXT("slot_align"))==TEXT("left")?HAlign_Left:HAlign_Fill);}
  if(auto* HS=Cast<UHorizontalBoxSlot>(Slot)){HS->SetPadding(M(A(C,TEXT("slot_padding"))));HS->SetVerticalAlignment(VAlign_Fill);if(B(C,TEXT("slot_fill")))HS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));}
 }
 return W;
}
}
bool UARRunUIAuthoringLibrary::BuildDesignerView(const FString& Path,const FString& ParentPath,const FString& Specification,bool bReplaceExisting)
{
 if(!Path.StartsWith(TEXT("/Game/Game/UI/")))return false;
 TSharedPtr<FJsonObject> Spec; if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Specification),Spec))return false;
 auto* BP=LoadObject<UWidgetBlueprint>(nullptr,*(Path+TEXT(".")+FPackageName::GetShortName(Path)));
 if(BP&&!bReplaceExisting)return true;
 auto* Parent=LoadClass<UUserWidget>(nullptr,*ParentPath);if(!Parent)return false;
 if(!BP)BP=Cast<UWidgetBlueprint>(FKismetEditorUtilities::CreateBlueprint(Parent,CreatePackage(*Path),FName(*FPackageName::GetShortName(Path)),BPTYPE_Normal,UWidgetBlueprint::StaticClass(),UWidgetBlueprintGeneratedClass::StaticClass()));
 if(!BP||BP->ParentClass!=Parent)return false;
 auto* Theme=LoadObject<UARRunUIStyle>(nullptr,TEXT("/Game/Game/UI/Styles/DA_RunUIStyle.DA_RunUIStyle"));
 // A fresh tree needs a fresh object namespace. Reusing WidgetTree would leave old
 // child names alive and crash when a Canvas is replaced by a WrapBox of that name.
 if(BP->WidgetTree)BP->WidgetTree->Rename(nullptr,GetTransientPackage(),REN_DontCreateRedirectors|REN_NonTransactional);
 BP->WidgetTree=NewObject<UWidgetTree>(BP,TEXT("WidgetTree"),RF_Transactional);BP->WidgetTree->RootWidget=ARDesignerAuthoring::Node(BP->WidgetTree,Spec,Theme);if(!BP->WidgetTree->RootWidget)return false;
 BP->WidgetVariableNameToGuidMap.Reset();
 BP->WidgetTree->ForEachWidget([BP](UWidget* W){W->SetFlags(RF_Transactional);BP->OnVariableAdded(W->GetFName());});
 FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
 if(BP->Status==BS_Error)return false;
 BP->MarkPackageDirty();FSavePackageArgs Args;Args.TopLevelFlags=RF_Public|RF_Standalone;
 return UPackage::SavePackage(BP->GetPackage(),BP,*FPackageName::LongPackageNameToFilename(Path,FPackageName::GetAssetPackageExtension()),Args);
}

TArray<UWidget*> UARRunUIAuthoringLibrary::VisualChildren(UWidget* Widget)
{if(auto* Panel=Cast<UPanelWidget>(Widget))return Panel->GetAllChildren();if(auto* View=Cast<UUserWidget>(Widget);View&&View->WidgetTree&&View->WidgetTree->RootWidget)return {View->WidgetTree->RootWidget};return {};}

bool UARRunUIAuthoringLibrary::PatchDesignerView(const FString& Path,const FString& Specification)
{
 using namespace ARDesignerAuthoring;
 if(!Path.StartsWith(TEXT("/Game/Game/UI/")))return false;
 J Spec;if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Specification),Spec))return false;
 auto* BP=LoadObject<UWidgetBlueprint>(nullptr,*(Path+TEXT(".")+FPackageName::GetShortName(Path)));
 if(!BP||!BP->WidgetTree)return false;
 auto* Theme=LoadObject<UARRunUIStyle>(nullptr,TEXT("/Game/Game/UI/Styles/DA_RunUIStyle.DA_RunUIStyle"));
 const TArray<TSharedPtr<FJsonValue>>* Updates;
 // Validate every required target before touching the saved Designer tree.
 if(Spec->TryGetArrayField(TEXT("update"),Updates))for(const auto& Entry:*Updates)
  if(!BP->WidgetTree->FindWidget(FName(*S(Entry->AsObject(),TEXT("name")))))return false;
 BP->Modify();BP->WidgetTree->Modify();
 if(Spec->TryGetArrayField(TEXT("update"),Updates))for(const auto& Entry:*Updates)
 {
  J O=Entry->AsObject();auto* W=BP->WidgetTree->FindWidget(FName(*S(O,TEXT("name"))));W->Modify();
  if(auto* Slot=Cast<UCanvasPanelSlot>(W->Slot)){auto R=A(O,TEXT("rect"));if(R.Num()==4){Slot->SetPosition({R[0],R[1]});Slot->SetSize({R[2],R[3]});}}
  if(O->HasField(TEXT("opacity")))W->SetRenderOpacity(N(O,TEXT("opacity")));
  if(auto* T=Cast<UTextBlock>(W))
  {
   if(O->HasField(TEXT("text")))T->SetText(FText::FromString(S(O,TEXT("text"))));
   if(O->HasField(TEXT("font"))&&Theme)T->SetFont(Theme->TextFont(N(O,TEXT("font"))));
   if(O->HasField(TEXT("align")))T->SetJustification(S(O,TEXT("align"))==TEXT("right")?ETextJustify::Right:S(O,TEXT("align"))==TEXT("center")?ETextJustify::Center:ETextJustify::Left);
   if(O->HasField(TEXT("color"))||O->HasField(TEXT("color_srgb")))T->SetColorAndOpacity(Color(O,TEXT("color"),FLinearColor::White));
  }
  if(auto* R=Cast<UARRunRichText>(W);R&&O->HasField(TEXT("font"))&&Theme){FTextBlockStyle D=R->GetCurrentDefaultTextStyle();D.SetFont(Theme->TextFont(N(O,TEXT("font"))));R->SetDefaultTextStyle(D);}
  if(auto* I=Cast<UImage>(W))
  {
   if(O->HasField(TEXT("brush"))&&Theme)I->SetBrush(Theme->Brush(FName(*S(O,TEXT("brush"))),B(O,TEXT("slice"))));
   if(O->HasField(TEXT("color"))||O->HasField(TEXT("color_srgb")))I->SetColorAndOpacity(Color(O,TEXT("color"),FLinearColor::White));
  }
 }
 const TArray<TSharedPtr<FJsonValue>>* Adds;
 if(Spec->TryGetArrayField(TEXT("add"),Adds))for(const auto& Entry:*Adds)
 {
  J O=Entry->AsObject();J Child=O->GetObjectField(TEXT("node"));
  if(BP->WidgetTree->FindWidget(FName(*S(Child,TEXT("name")))))continue;
  auto* Host=Cast<UPanelWidget>(BP->WidgetTree->FindWidget(FName(*S(O,TEXT("parent")))));if(!Host)return false;
  auto* W=Node(BP->WidgetTree,Child,Theme);if(!W)return false;auto* Slot=Host->AddChild(W);
  if(auto* C=Cast<UCanvasPanelSlot>(Slot)){auto R=A(Child,TEXT("rect"));if(R.Num()==4){C->SetPosition({R[0],R[1]});C->SetSize({R[2],R[3]});}auto Anchors=A(Child,TEXT("anchors"));if(Anchors.Num()==4)C->SetAnchors(FAnchors(Anchors[0],Anchors[1],Anchors[2],Anchors[3]));C->SetZOrder(N(Child,TEXT("z")));}
  // Nested children (e.g. a button label) also need Designer variable GUIDs before compile.
  BP->OnVariableAdded(W->GetFName());
  UWidgetTree::ForWidgetAndChildren(W,[BP](UWidget* Added){if(Added&&!BP->WidgetVariableNameToGuidMap.Contains(Added->GetFName()))BP->OnVariableAdded(Added->GetFName());});
 }
 FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);if(BP->Status==BS_Error)return false;
 BP->MarkPackageDirty();FSavePackageArgs Args;Args.TopLevelFlags=RF_Public|RF_Standalone;
 return UPackage::SavePackage(BP->GetPackage(),BP,*FPackageName::LongPackageNameToFilename(Path,FPackageName::GetAssetPackageExtension()),Args);
}

// Scoped shield migration: construct through WidgetTree and register GUIDs before one compile.
bool UARRunUIAuthoringLibrary::PatchShieldHUD()
{
 auto* BP=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Game/UI/Widgets/WBP_RunHUD.WBP_RunHUD"));
 if(!BP||!BP->WidgetTree)return false;
 auto* Tree=BP->WidgetTree.Get();auto* Shield=Cast<UProgressBar>(Tree->FindWidget(TEXT("ShieldBar")));
 auto* Layers=Cast<UOverlay>(Tree->FindWidget(TEXT("HealthLayers")));if(!Shield||!Layers)return false;
 Shield->RemoveFromParent();
 if(auto* Thin=FindObject<USizeBox>(Tree,TEXT("ShieldThinLayer")))
 {
  Thin->RemoveFromParent();BP->WidgetVariableNameToGuidMap.Remove(Thin->GetFName());
  Thin->Rename(nullptr,GetTransientPackage(),REN_DontCreateRedirectors|REN_NonTransactional);
 }
 auto* ShieldLayer=Layers->AddChildToOverlay(Shield);ShieldLayer->SetHorizontalAlignment(HAlign_Fill);ShieldLayer->SetVerticalAlignment(VAlign_Fill);
 ShieldLayer->SetPadding(FMargin(0));
 // Fully cover the underlying HP pixels only within the filled shield portion.
 FProgressBarStyle ShieldStyle;ShieldStyle.BackgroundImage.DrawAs=ESlateBrushDrawType::NoDrawType;
 ShieldStyle.FillImage.DrawAs=ESlateBrushDrawType::Image;ShieldStyle.FillImage.TintColor=FSlateColor(FLinearColor::White);
 Shield->SetWidgetStyle(ShieldStyle);Shield->SetFillColorAndOpacity(FLinearColor::FromSRGBColor(FColor(104,125,141)));Shield->SetBorderPadding(FVector2D::ZeroVector);
 Layers->SetClipping(EWidgetClipping::ClipToBounds);
 Tree->ForEachWidget([BP](UWidget* W){W->SetFlags(RF_Transactional);if(!BP->WidgetVariableNameToGuidMap.Contains(W->GetFName()))BP->OnVariableAdded(W->GetFName());});
 FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
 if(BP->Status==BS_Error)return false;
 BP->MarkPackageDirty();FSavePackageArgs Args;Args.TopLevelFlags=RF_Public|RF_Standalone;
 return UPackage::SavePackage(BP->GetPackage(),BP,*FPackageName::LongPackageNameToFilename(TEXT("/Game/Game/UI/Widgets/WBP_RunHUD"),FPackageName::GetAssetPackageExtension()),Args);
}
