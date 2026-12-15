#include "ARRunUIAuthoringLibrary.h"
#include "Acquisition/ARRunDesignerView.h"
#include "Acquisition/ARRunUIWidget.h"
#include "Acquisition/ARRunHUDWidget.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Blueprint/WidgetTree.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Misc/PackageName.h"
#include "UObject/SavePackage.h"
#include "WidgetBlueprint.h"
#include "Framework/Application/SlateApplication.h"
#include "Framework/Application/SlateUser.h"
#include "Input/Events.h"
#include "InputCoreTypes.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/Button.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Acquisition/ARRunViewportLayout.h"
#include "Editor.h"
#include "Settings/LevelEditorPlaySettings.h"
#include "PlayInEditorDataTypes.h"
#include "Engine/LocalPlayer.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/PlayerController.h"
#include "Widgets/SWindow.h"
#include "Widgets/SViewport.h"
#include "Layout/WidgetPath.h"
#include "Framework/Notifications/NotificationManager.h"
#include "UnrealClient.h"
#include "Map/ARMapRoomHostComponent.h"
#include "PaperSpriteComponent.h"
#include "PaperFlipbookComponent.h"
#include "PaperSprite.h"
#include "PaperFlipbook.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/UnrealType.h"

FString UARRunUIAuthoringLibrary::DefinitionGameplaySnapshot(UARItemDefinition* Definition)
{
	if (!Definition) return FString(); FString Result;
	TArray<FARSkillDefinition> Skills=Definition->SkillDefinitions; for (auto& Skill:Skills) Skill.SkillDescription=FText::GetEmpty();
	for (TFieldIterator<FProperty> It(Definition->GetClass());It;++It)
	{
		const auto* Property=*It; const FName Name=Property->GetFName();
		if (Property->HasAnyPropertyFlags(CPF_Transient) || Name==TEXT("DetailedDescription") || Name==TEXT("PassiveDescription") || Name==TEXT("InventoryPreviewPose")) continue;
		const void* Value=Name==TEXT("SkillDefinitions")?static_cast<const void*>(&Skills):Property->ContainerPtrToValuePtr<void>(Definition);
		FString Text; Property->ExportText_Direct(Text,Value,nullptr,Definition,PPF_None); Result+=Name.ToString()+TEXT("=")+Text+TEXT("\n");
	}
	return Result;
}

FARRunWeaponPreviewPose UARRunUIAuthoringLibrary::SampleWeaponPreviewPose(AARPlayerCharacter* Player,UPaperSpriteComponent* Blade,UPaperFlipbookComponent* Body,bool bInFront)
{
	FARRunWeaponPreviewPose Out;
	auto* PC=IsValid(Player)?Cast<APlayerController>(Player->GetController()):nullptr;
	const auto* Sprite=IsValid(Blade)?Blade->GetSprite():nullptr;
	const auto* Flip=IsValid(Body)?Body->GetFlipbook():nullptr;
	const auto* BodySprite=Flip?Flip->GetSpriteAtTime(Body->GetPlaybackPosition(),true):nullptr;
	if (!PC || !Sprite || !BodySprite) return Out;
	auto Project=[&](FVector World,FVector2D& Result){return UGameplayStatics::ProjectWorldToScreen(PC,World,Result,true);};
	FVector2D BodyAt,BodyRight,Grip,Right,Down;
	const auto BodyTransform=Body->GetComponentTransform(),BladeTransform=Blade->GetComponentTransform();
	const float BodyUnit=BodySprite->GetUnrealUnitsPerPixel(),Unit=Sprite->GetUnrealUnitsPerPixel();
	if (!Project(BodyTransform.GetLocation(),BodyAt) || !Project(BodyTransform.TransformPosition({BodyUnit,0,0}),BodyRight)
		|| !Project(BladeTransform.GetLocation(),Grip) || !Project(BladeTransform.TransformPosition({Unit,0,0}),Right) || !Project(BladeTransform.TransformPosition({0,0,-Unit}),Down)) return Out;
	const double Pixels=FVector2D::Distance(BodyAt,BodyRight); if (Pixels<.001) return Out;
	const FVector2D Native=Sprite->GetSourceSize(); if (Native.X<=0 || Native.Y<=0) return Out;
	Out.GripOffset=(Grip-BodyAt)/Pixels;
	Out.Size={Native.X*FVector2D::Distance(Grip,Right)/Pixels,Native.Y*FVector2D::Distance(Grip,Down)/Pixels};
	Out.Pivot=(Sprite->GetPivotPosition()-Sprite->GetSourceUV())/Native;
	Out.AngleDegrees=FMath::RadiansToDegrees(FMath::Atan2((Down-Grip).Y,(Down-Grip).X))-90.f;
	Out.bInFront=bInFront; Out.bValid=!Out.GripOffset.ContainsNaN() && Out.Size.X>0 && Out.Size.Y>0; return Out;
}
bool UARRunUIAuthoringLibrary::ApplyReadabilityLayouts()
{
	auto* Theme=LoadObject<UARRunUIStyle>(nullptr,TEXT("/Game/Game/UI/Styles/DA_RunUIStyle.DA_RunUIStyle")); if (!Theme) return false;
	for (const bool bHUD:{false,true})
	{
		const FString Name=bHUD?TEXT("WBP_RunHUD"):TEXT("WBP_RunUIRoot"),Path=TEXT("/Game/Game/UI/Widgets/")+Name;
		auto* BP=LoadObject<UWidgetBlueprint>(nullptr,*(Path+TEXT(".")+Name)); if (!BP || !BP->WidgetTree) return false;
		if (bHUD) { UARRunHUDWidget::ApplyViewportAnchors(BP->WidgetTree); UARRunHUDWidget::ApplyReadabilityLayout(BP->WidgetTree,Theme); }
		else UARRunUIWidget::ApplyReadabilityLayout(BP->WidgetTree,Theme);
		FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP); if (BP->Status==BS_Error) return false;
		BP->MarkPackageDirty(); FSavePackageArgs Args; Args.TopLevelFlags=RF_Public|RF_Standalone;
		if (!UPackage::SavePackage(BP->GetPackage(),BP,*FPackageName::LongPackageNameToFilename(Path,FPackageName::GetAssetPackageExtension()),Args)) return false;
	}
	return true;
}

bool UARRunUIAuthoringLibrary::ApplyLeftHUDLayout()
{
	auto* Theme=LoadObject<UARRunUIStyle>(nullptr,TEXT("/Game/Game/UI/Styles/DA_RunUIStyle.DA_RunUIStyle"));
	const FString Path=TEXT("/Game/Game/UI/Widgets/WBP_RunHUD");
	auto* BP=LoadObject<UWidgetBlueprint>(nullptr,*(Path+TEXT(".WBP_RunHUD"))); if (!BP || !Theme) return false;
	if (BP->WidgetTree) BP->WidgetTree->Rename(nullptr,GetTransientPackage(),REN_DontCreateRedirectors|REN_NonTransactional);
	BP->WidgetTree=NewObject<UWidgetTree>(BP,TEXT("WidgetTree"),RF_Transactional); BP->WidgetVariableNameToGuidMap.Reset();
	UARRunHUDWidget::BuildDefaultLayout(BP->WidgetTree,Theme);
	BP->WidgetTree->ForEachWidget([BP](UWidget* W){BP->OnVariableAdded(W->GetFName());});
	FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP); if (BP->Status==BS_Error) return false;
	CastChecked<UARRunHUDWidget>(BP->GeneratedClass->GetDefaultObject())->Style=Theme;
	BP->MarkPackageDirty(); FSavePackageArgs Args; Args.TopLevelFlags=RF_Public|RF_Standalone;
	return UPackage::SavePackage(BP->GetPackage(),BP,*FPackageName::LongPackageNameToFilename(Path,FPackageName::GetAssetPackageExtension()),Args);
}
FVector UARRunUIAuthoringLibrary::GetRoomEntrance(UARMapRoomHostComponent* Host,int32 Direction)
{ FVector Result=FVector::ZeroVector; if (Host && Direction>=0 && Direction<4) Host->EntryLocation(uint8(Direction),Result); return Result; }

bool UARRunUIAuthoringLibrary::RequestPlayWindow(int32 Width,int32 Height)
{
	if (!GEditor || GEditor->PlayWorld || Width<320 || Height<180) return false;
	// Only this isolated editor test process: startup toasts must not cover game buttons.
	auto& Notifications=FSlateNotificationManager::Get(); Notifications.SetAllowNotifications(false);
	TArray<TSharedRef<SWindow>> Toasts; Notifications.GetWindows(Toasts);
	for (const auto& Toast:Toasts) FSlateApplication::Get().RequestDestroyWindow(Toast);
	auto* Owner=GetMutableDefault<UARRunUIAuthoringLibrary>();
	Owner->TestPlaySettings=DuplicateObject<ULevelEditorPlaySettings>(GetDefault<ULevelEditorPlaySettings>(),Owner);
	auto* Settings=Owner->TestPlaySettings.Get(); Settings->NewWindowWidth=Width; Settings->NewWindowHeight=Height;
	Settings->NewWindowPosition=FIntPoint(40,40); Settings->CenterNewWindow=false;
	FRequestPlaySessionParams Params; Params.EditorPlaySettings=Settings; Params.bAllowOnlineSubsystem=false;
	GEditor->RequestPlaySession(Params); return true;
}
FVector4 UARRunUIAuthoringLibrary::GetCameraRect(UUserWidget* W)
{
	if (!IsValid(W)) return FVector4(); const auto& G=W->GetCachedGeometry(); const auto R=ARRunUILayout::CameraRect(W,G);
	const FVector2D A=G.LocalToAbsolute(R.Min),B=G.LocalToAbsolute(R.Max); return FVector4(A.X,A.Y,B.X-A.X,B.Y-A.Y);
}
FVector2D UARRunUIAuthoringLibrary::GetCaptureOrigin(UUserWidget* W)
{
	const auto* PC=IsValid(W)?W->GetOwningPlayer():nullptr; const auto* P=PC?PC->GetLocalPlayer():nullptr;
	const auto Window=P && P->ViewportClient?P->ViewportClient->GetWindow():nullptr;
	return Window.IsValid()?FVector2D(Window->GetPositionInScreen()):FVector2D::ZeroVector;
}
bool UARRunUIAuthoringLibrary::ResizePlayView(UUserWidget* W,int32 Width,int32 Height)
{
	if (!IsValid(W) || !W->GetWorld() || W->GetWorld()->WorldType!=EWorldType::PIE || Width<320 || Height<180) return false;
	const auto* PC=W->GetOwningPlayer(); const auto* P=PC?PC->GetLocalPlayer():nullptr;
	auto* Client=P?P->ViewportClient.Get():nullptr; const auto Window=Client?Client->GetWindow():nullptr;
	if (!Window.IsValid() || !Client->Viewport) return false;
	Window->BringToFront(true);
	if (auto View=Client->GetGameViewportWidget()) FSlateApplication::Get().SetAllUserFocus(View.ToSharedRef(),EFocusCause::SetDirectly);
	Window->Resize(FVector2D(Width,Height)); return true;
}
bool UARRunUIAuthoringLibrary::ApplyCameraAnchors()
{
	const FString Path=TEXT("/Game/Game/UI/Widgets/WBP_RunHUD");
	auto* B=LoadObject<UWidgetBlueprint>(nullptr,*(Path+TEXT(".WBP_RunHUD"))); if (!B || !B->WidgetTree) return false;
	UARRunHUDWidget::ApplyViewportAnchors(B->WidgetTree); FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(B); FKismetEditorUtilities::CompileBlueprint(B);
	if (B->Status==BS_Error) return false;
	B->MarkPackageDirty(); FSavePackageArgs Args; Args.TopLevelFlags=RF_Public|RF_Standalone;
	return UPackage::SavePackage(B->GetPackage(),B,*FPackageName::LongPackageNameToFilename(Path,FPackageName::GetAssetPackageExtension()),Args);
}

FVector4 UARRunUIAuthoringLibrary::GetWidgetRect(UWidget* W)
{
	if (!IsValid(W)) return FVector4(); const auto& G=W->GetCachedGeometry(); const auto P=G.LocalToAbsolute(FVector2D::ZeroVector),Q=G.LocalToAbsolute(G.GetLocalSize()); return FVector4(P.X,P.Y,Q.X-P.X,Q.Y-P.Y);
}
bool UARRunUIAuthoringLibrary::IsWidgetPresented(UWidget* W)
{
	if (!IsValid(W) || !FSlateApplication::IsInitialized()) return false;
	const auto Slate=W->GetCachedWidget(); if (!Slate || !Slate->GetVisibility().IsVisible()) return false;
	const auto Window=FSlateApplication::Get().FindWidgetWindow(Slate.ToSharedRef());
	return Window && Window->IsVisible();
}
UWidget* UARRunUIAuthoringLibrary::FindRewardButton(UUserWidget* W,int32 I,bool bReroll) { auto* Screen=Cast<UARRunUIWidget>(W); return Screen?Screen->RewardButton(I,bReroll):nullptr; }
bool UARRunUIAuthoringLibrary::MovePointer(UWidget* W,FVector2D LocalPosition)
{
	if (!IsValid(W) || !FSlateApplication::IsInitialized()) return false;
	const auto P=W->GetCachedGeometry().LocalToAbsolute(LocalPosition); auto& Slate=FSlateApplication::Get(); Slate.SetCursorPos(P);
	return Slate.ProcessMouseMoveEvent(FPointerEvent(0,P,P,TSet<FKey>(),EKeys::Invalid,0,FModifierKeysState()));
}
bool UARRunUIAuthoringLibrary::DragWidget(UWidget* W,FVector2D From,FVector2D To,int32 Steps)
{
	if (!IsValid(W) || !FSlateApplication::IsInitialized()) return false;
	const auto& G=W->GetCachedGeometry(); auto& Slate=FSlateApplication::Get(); Steps=FMath::Max(1,Steps);
	auto Abs=[&](FVector2D L){return G.LocalToAbsolute(L);};
	FVector2D Last=Abs(From); Slate.SetCursorPos(Last);
	Slate.ProcessMouseMoveEvent(FPointerEvent(0,Last,Last,TSet<FKey>(),EKeys::Invalid,0,FModifierKeysState()));
	TSet<FKey> Pressed{EKeys::LeftMouseButton};
	const bool Down=Slate.ProcessMouseButtonDownEvent(nullptr,FPointerEvent(0,Last,Last,Pressed,EKeys::LeftMouseButton,0,FModifierKeysState()));
	for (int32 I=1;I<=Steps;++I)
	{
		const FVector2D P=Abs(FMath::Lerp(From,To,float(I)/Steps)); Slate.SetCursorPos(P);
		Slate.ProcessMouseMoveEvent(FPointerEvent(0,P,Last,Pressed,EKeys::Invalid,0,FModifierKeysState())); Last=P;
	}
	const bool Up=Slate.ProcessMouseButtonUpEvent(FPointerEvent(0,Last,Last,TSet<FKey>(),EKeys::LeftMouseButton,0,FModifierKeysState()));
	return Down && Up;
}
bool UARRunUIAuthoringLibrary::WheelWidget(UWidget* W,FVector2D Local,float Delta)
{
	if (!IsValid(W) || !FSlateApplication::IsInitialized()) return false;
	const auto P=W->GetCachedGeometry().LocalToAbsolute(Local); auto& Slate=FSlateApplication::Get(); Slate.SetCursorPos(P);
	Slate.ProcessMouseMoveEvent(FPointerEvent(0,P,P,TSet<FKey>(),EKeys::Invalid,0,FModifierKeysState()));
	return Slate.ProcessMouseWheelOrGestureEvent(FPointerEvent(0,P,P,TSet<FKey>(),EKeys::Invalid,Delta,FModifierKeysState()),nullptr);
}
bool UARRunUIAuthoringLibrary::PrepareCursorCapture()
{
	if (!FSlateApplication::IsInitialized()) return false;
	auto User=FSlateApplication::Get().GetCursorUser(); if (!User) return false;
	// Unattended/offscreen fixtures otherwise hide the cursor. This is editor-only;
	// runtime code never changes global cursor visibility or player input policy.
	User->SetCursorVisibility(true); FSlateApplication::Get().QueryCursor(); return true;
}
FVector2D UARRunUIAuthoringLibrary::GetPointerScreenPosition()
{
	return FSlateApplication::IsInitialized()?FVector2D(FSlateApplication::Get().GetCursorPos()):FVector2D::ZeroVector;
}
FVector4 UARRunUIAuthoringLibrary::GetPixelCursorPaintRect(AARPlayerCharacter* Player)
{
	const auto* UI=IsValid(Player)?Player->FindComponentByClass<UARRunUIComponent>():nullptr;
	auto* View=IsValid(Player) && Player->GetWorld()?Player->GetWorld()->GetGameViewport():nullptr;
	const auto Cursor=View?View->GetSoftwareCursorWidget(EMouseCursor::Default):nullptr;
	if (!UI || !Cursor || !UI->IsPixelCursorInstalled()) return FVector4(0,0,0,0);
	bool bMenu=false; const auto Style=UI->GetPixelCursorStyle(bMenu); if (!Style.Image) return FVector4(0,0,0,0);
	const auto& G=Cursor->GetCachedGeometry(); const auto Size=G.GetLocalSize();
	if (Size.X<=0 || Size.Y<=0) return FVector4(0,0,0,0);
	const FVector2D Native(Style.Image->GetSizeX(),Style.Image->GetSizeY());
	const FVector2D A=G.LocalToAbsolute(Size*.5-Style.Hotspot*Size/Native),B=G.LocalToAbsolute(Size*1.5-Style.Hotspot*Size/Native);
	return FVector4(A.X,A.Y,B.X-A.X,B.Y-A.Y);
}
bool UARRunUIAuthoringLibrary::ApplyApprovedLayouts()
{
	auto* Theme=LoadObject<UARRunUIStyle>(nullptr,TEXT("/Game/Game/UI/Styles/DA_RunUIStyle.DA_RunUIStyle")); if (!Theme) return false;
	for (bool bHUD:{false,true})
	{
		const FString Name=bHUD?TEXT("WBP_RunHUD"):TEXT("WBP_RunUIRoot"),Path=TEXT("/Game/Game/UI/Widgets/")+Name;
		auto* B=LoadObject<UWidgetBlueprint>(nullptr,*(Path+TEXT(".")+Name)); if (!B) return false;
		if (B->WidgetTree) B->WidgetTree->Rename(nullptr,GetTransientPackage(),REN_DontCreateRedirectors|REN_NonTransactional);
		B->WidgetTree=NewObject<UWidgetTree>(B,TEXT("WidgetTree"),RF_Transactional); B->WidgetVariableNameToGuidMap.Reset();
		if (bHUD) UARRunHUDWidget::BuildDefaultLayout(B->WidgetTree,Theme); else UARRunUIWidget::BuildDefaultLayout(B->WidgetTree,Theme);
		B->WidgetTree->ForEachWidget([B](UWidget* W){B->OnVariableAdded(W->GetFName());}); FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(B); FKismetEditorUtilities::CompileBlueprint(B);
		if (B->Status==BS_Error) return false;
		if (bHUD) CastChecked<UARRunHUDWidget>(B->GeneratedClass->GetDefaultObject())->Style=Theme; else CastChecked<UARRunUIWidget>(B->GeneratedClass->GetDefaultObject())->Style=Theme;
		B->MarkPackageDirty(); FSavePackageArgs Args; Args.TopLevelFlags=RF_Public|RF_Standalone;
		if (!UPackage::SavePackage(B->GetPackage(),B,*FPackageName::LongPackageNameToFilename(Path,FPackageName::GetAssetPackageExtension()),Args)) return false;
	}
	return true;
}

UARLoadoutItemInstance* UARRunUIAuthoringLibrary::GiveProbeRelic(AARPlayerCharacter* P,int32 Id,bool bActive,UTexture2D* Icon)
{
	if (!IsValid(P) || Id<1) return nullptr;
	auto* D=NewObject<UARItemDefinition>(P); D->ItemId=900000+Id; D->RuntimeBehaviorClass=UARLoadoutItemInstance::StaticClass();
	D->ItemTypeTag=bActive?ARGameplayTags::Item_Type_ActiveRelic:ARGameplayTags::Item_Type_PassiveRelic;
	D->DisplayName=FText::FromString(FString::Printf(TEXT("검사 %s %d"),bActive?TEXT("액티브"):TEXT("패시브"),Id));
	D->ShortDescription=FText::FromString(TEXT("실제 소유 목록과 화면 연결 검사")); D->Icon=Icon;
	if (bActive)
	{
		FARSkillDefinition Skill; Skill.SkillId=TEXT("ProbeActive"); Skill.InputMode=EARSkillInputMode::ActiveRelicSlot;
		Skill.SlotSkillIndex=1; Skill.SkillDisplayName=D->DisplayName; Skill.SkillIcon=Icon; Skill.ResourceCost.Mana=5;
		D->SkillDefinitions.Add(Skill);
	}
	const auto Request=P->GetLoadoutComponent()->BeginLoadoutAcquisition(D); if (!Request.Status.IsSuccess()) return nullptr;
	FARRequestStatus Status; return P->GetLoadoutComponent()->CommitLoadoutAcquisition(Request.Token,Status);
}

bool UARRunUIAuthoringLibrary::SetProbeRelicRules(UARLoadoutItemInstance* Item,int32 DiscardGold,bool bCannotDiscard)
{
	UARItemDefinition* D=Item?const_cast<UARItemDefinition*>(Item->GetItemDefinition()):nullptr;
	if (!D || D->IsAsset() || D->GetOuter()!=Item->GetItemOwner()) return false;  // GiveProbeRelic가 만든 정의(바깥 = 플레이어)만
	D->RelicRules.OnDiscarded.Gold=FMath::Max(0,DiscardGold); D->RelicRules.bCannotDiscard=bCannotDiscard;
	return true;
}

UWidget* UARRunUIAuthoringLibrary::FindNamedWidget(UUserWidget* Screen,FName Name) { return ARRunDesigner::Find(Screen,Name); }
bool UARRunUIAuthoringLibrary::ClickWidget(UWidget* Widget,FName ButtonName)
{
	if (!IsValid(Widget) || !FSlateApplication::IsInitialized()) return false;
	const auto& G=Widget->GetCachedGeometry(); const FVector2D P=G.LocalToAbsolute(G.GetLocalSize()*.5f);
	const FKey Button(ButtonName); TSet<FKey> Pressed; auto& Slate=FSlateApplication::Get();
	// The isolated test editor may create a persistent startup toast after PIE begins.
	// Close only notification windows, then route the click through the normal spatial hit test.
	TArray<TSharedRef<SWindow>> Toasts; FSlateNotificationManager::Get().GetWindows(Toasts);
	for (const auto& Toast:Toasts) Slate.RequestDestroyWindow(Toast);
	if (auto Window=Slate.FindWidgetWindow(Widget->TakeWidget())) Window->BringToFront(true);
	Slate.SetCursorPos(P);
	const auto Hit=Slate.LocateWindowUnderMouse(P,Slate.GetInteractiveTopLevelWindows()); FString Path;
	for (int32 I=0;I<Hit.Widgets.Num();++I) Path+=Hit.Widgets[I].Widget->GetTypeAsString()+TEXT("/");
	Slate.ProcessMouseMoveEvent(FPointerEvent(0,P,P,Pressed,EKeys::Invalid,0,FModifierKeysState()));
	Pressed.Add(Button); const bool Down=Slate.ProcessMouseButtonDownEvent(nullptr,FPointerEvent(0,P,P,Pressed,Button,0,FModifierKeysState()));
	Pressed.Reset(); const bool Up=Slate.ProcessMouseButtonUpEvent(FPointerEvent(0,P,P,Pressed,Button,0,FModifierKeysState()));
	if (!Down || !Up) UE_LOG(LogTemp,Warning,TEXT("Run UI click %s at %s cursor %s down%d up%d hit %s"),*Widget->GetName(),*P.ToString(),*FVector2D(Slate.GetCursorPos()).ToString(),Down,Up,*Path);
	return Down&&Up;
}

bool UARRunUIAuthoringLibrary::BuildWidgetAssets()
{
	auto* Theme=LoadObject<UARRunUIStyle>(nullptr,TEXT("/Game/Game/UI/Styles/DA_RunUIStyle.DA_RunUIStyle")); if (!Theme) return false;
	for (bool bHUD:{false,true})
	{
		const FString Name=bHUD?TEXT("WBP_RunHUD"):TEXT("WBP_RunUIRoot");
		const FString Path=TEXT("/Game/Game/UI/Widgets/")+Name;
		if (FPackageName::DoesPackageExist(Path))
		{
			// Add one required host without regenerating or moving existing Designer content.
			auto* Existing=LoadObject<UWidgetBlueprint>(nullptr,*(Path+TEXT(".")+Name));
			if (!bHUD || !Existing || !Existing->WidgetTree || Existing->WidgetTree->FindWidget(TEXT("ResourceSkillStrip"))) continue;
			auto* State=Existing->WidgetTree->FindWidget(TEXT("WeaponStateHost"));
			auto* Canvas=State?Cast<UCanvasPanel>(State->GetParent()):nullptr; if (!Canvas) return false;
			auto* Strip=Existing->WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),TEXT("ResourceSkillStrip"));
			Existing->OnVariableAdded(Strip->GetFName());
			auto* Slot=Canvas->AddChildToCanvas(Strip); Slot->SetPosition({500,297}); Slot->SetSize({50,43});
			FKismetEditorUtilities::CompileBlueprint(Existing); if (Existing->Status==BS_Error) return false;
			Existing->MarkPackageDirty(); FSavePackageArgs Args; Args.TopLevelFlags=RF_Public|RF_Standalone;
			if (!UPackage::SavePackage(Existing->GetPackage(),Existing,*FPackageName::LongPackageNameToFilename(Path,FPackageName::GetAssetPackageExtension()),Args)) return false;
			continue;
		}
		auto* Package=CreatePackage(*Path);
		auto* B=Cast<UWidgetBlueprint>(FKismetEditorUtilities::CreateBlueprint(bHUD?UARRunHUDWidget::StaticClass():UARRunUIWidget::StaticClass(),Package,FName(*Name),BPTYPE_Normal,UWidgetBlueprint::StaticClass(),UWidgetBlueprintGeneratedClass::StaticClass()));
		if (!B || !B->WidgetTree) return false;
		if (bHUD) UARRunHUDWidget::BuildDefaultLayout(B->WidgetTree,Theme); else UARRunUIWidget::BuildDefaultLayout(B->WidgetTree,Theme);
		FKismetEditorUtilities::CompileBlueprint(B); if (B->Status==BS_Error || !B->GeneratedClass) return false;
		if (bHUD) CastChecked<UARRunHUDWidget>(B->GeneratedClass->GetDefaultObject())->Style=Theme;
		else CastChecked<UARRunUIWidget>(B->GeneratedClass->GetDefaultObject())->Style=Theme;
		Package->MarkPackageDirty(); FSavePackageArgs Args; Args.TopLevelFlags=RF_Public|RF_Standalone;
		const FString File=FPackageName::LongPackageNameToFilename(Path,FPackageName::GetAssetPackageExtension());
		if (!UPackage::SavePackage(Package,B,*File,Args)) return false;
	}
	return true;
}
