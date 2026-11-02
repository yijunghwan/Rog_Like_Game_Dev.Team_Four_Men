#include "ARRunUIAuthoringLibrary.h"
#include "Acquisition/ARRunUIWidget.h"
#include "Acquisition/ARRunHUDWidget.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Blueprint/WidgetTree.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Misc/PackageName.h"
#include "UObject/SavePackage.h"
#include "WidgetBlueprint.h"
#include "Framework/Application/SlateApplication.h"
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

FVector4 UARRunUIAuthoringLibrary::GetWidgetRect(UWidget* W)
{
	if (!IsValid(W)) return FVector4(); const auto& G=W->GetCachedGeometry(); const auto P=G.LocalToAbsolute(FVector2D::ZeroVector),Q=G.LocalToAbsolute(G.GetLocalSize()); return FVector4(P.X,P.Y,Q.X-P.X,Q.Y-P.Y);
}
UWidget* UARRunUIAuthoringLibrary::FindRewardButton(UUserWidget* W,int32 I,bool bReroll) { auto* Screen=Cast<UARRunUIWidget>(W); return Screen?Screen->RewardButton(I,bReroll):nullptr; }
bool UARRunUIAuthoringLibrary::MovePointer(UWidget* W,FVector2D LocalPosition)
{
	if (!IsValid(W) || !FSlateApplication::IsInitialized()) return false;
	const auto P=W->GetCachedGeometry().LocalToAbsolute(LocalPosition); auto& Slate=FSlateApplication::Get(); Slate.SetCursorPos(P);
	return Slate.ProcessMouseMoveEvent(FPointerEvent(0,P,P,TSet<FKey>(),EKeys::Invalid,0,FModifierKeysState()));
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

UWidget* UARRunUIAuthoringLibrary::FindNamedWidget(UUserWidget* Screen,FName Name) { return IsValid(Screen)?Screen->GetWidgetFromName(Name):nullptr; }
bool UARRunUIAuthoringLibrary::ClickWidget(UWidget* Widget,FName ButtonName)
{
	if (!IsValid(Widget) || !FSlateApplication::IsInitialized()) return false;
	const auto& G=Widget->GetCachedGeometry(); const FVector2D P=G.LocalToAbsolute(G.GetLocalSize()*.5f);
	const FKey Button(ButtonName); TSet<FKey> Pressed; auto& Slate=FSlateApplication::Get();
	Slate.ProcessMouseMoveEvent(FPointerEvent(0,P,P,Pressed,EKeys::Invalid,0,FModifierKeysState()));
	Pressed.Add(Button); const bool Down=Slate.ProcessMouseButtonDownEvent(nullptr,FPointerEvent(0,P,P,Pressed,Button,0,FModifierKeysState()));
	Pressed.Reset(); const bool Up=Slate.ProcessMouseButtonUpEvent(FPointerEvent(0,P,P,Pressed,Button,0,FModifierKeysState())); return Down&&Up;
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
