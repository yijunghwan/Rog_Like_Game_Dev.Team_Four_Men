#include "Tests/WeaponReworkEditorTestLibrary.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Foundation/Blueprint/ARTimeBlueprintLibrary.h"
#include "UObject/UnrealType.h"
#include "UObject/UObjectIterator.h"
#include "Presentation/ARCombatPresentation.h"
#include "Acquisition/ARRunUIWidget.h"
#include "Components/AudioComponent.h"
#include "Presentation/ARImpactSlowMotionSubsystem.h"
#include "Presentation/ARImpactCameraModifier.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Camera/PlayerCameraManager.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "UObject/ObjectRedirector.h"
#include "ObjectTools.h"
#include "AssetToolsModule.h"
#include "IAssetTools.h"
#include "Settings/LevelEditorViewportSettings.h"
#include "Misc/PackageName.h"
#include "UObject/CoreRedirects.h"

bool UWeaponReworkEditorTestLibrary::CanUseKnight(UARLoadoutItemInstance* Instance)
{
    FGameplayTag Failure;
    return IsValid(Instance) && Instance->CanExecuteItemSkill(TEXT("KnightSwordsmanship"),Failure);
}
bool UWeaponReworkEditorTestLibrary::PrepareKnightForm(UARLoadoutItemInstance* Instance,int32 Stage)
{
    if (!IsValid(Instance) || Stage<0 || Stage>3) return false;
    auto* Combo=FindFProperty<FIntProperty>(Instance->GetClass(),TEXT("Combo"));
    auto* Deadline=FindFProperty<FNumericProperty>(Instance->GetClass(),TEXT("ComboDeadline"));
    if (!Combo || !Deadline || !Deadline->IsFloatingPoint()) return false;
    Combo->SetPropertyValue_InContainer(Instance,Stage);
    Deadline->SetFloatingPointPropertyValue(Deadline->ContainerPtrToValuePtr<void>(Instance),UARTimeBlueprintLibrary::GetTimeGroupSeconds(Instance,EARTimeGroup::Player)+30);
    if (auto* Charges=FindFProperty<FIntProperty>(Instance->GetClass(),TEXT("Charges"))) Charges->SetPropertyValue_InContainer(Instance,0);
    return true;
}
bool UWeaponReworkEditorTestLibrary::AudioCuePlaying(UObject* Context,FName CueId,bool& bUISound)
{
    bUISound=false;if (!IsValid(Context)) return false;
    const auto* Profile=LoadObject<UARCombatPresentationProfile>(nullptr,TEXT("/Game/Game/Foundation/Data/DA_CombatPresentation.DA_CombatPresentation"));
    const auto* Cue=Profile?Profile->Sounds.Find(CueId):nullptr;if (!Cue || !Cue->Sound) return false;
    for (TObjectIterator<UAudioComponent> It;It;++It)
        if (It->GetWorld()==Context->GetWorld() && It->Sound==Cue->Sound && It->IsPlaying()) { bUISound=It->bIsUISound;return true; }
    return false;
}
bool UWeaponReworkEditorTestLibrary::ClickRunUI(UARRunUIWidget* Screen)
{
    if (!IsValid(Screen)) return false;
    Screen->Dispatch(EARRunUIAction::Character);return true;
}
int32 UWeaponReworkEditorTestLibrary::AudioCueState(UObject* Context,FName CueId)
{
    bool UI=false;return AudioCuePlaying(Context,CueId,UI)?(UI?2:1):0;
}
void UWeaponReworkEditorTestLibrary::EmitPresentationTestHit(AActor* Execution,int32 Kind,EARDamageOutcome Outcome,int32 Damage)
{
    EmitDirectedPresentationTestHit(Execution,Kind,Outcome,Damage,FVector::ForwardVector);
}
void UWeaponReworkEditorTestLibrary::EmitDirectedPresentationTestHit(AActor* Execution,int32 Kind,EARDamageOutcome Outcome,int32 Damage,FVector Direction)
{
    FARCombatDamageResult Result;
    Result.Outcome=Outcome;Result.FinalDamage=Damage;
    if (IsValid(Execution)) {Result.HitContext.bHasTargetSpatialSnapshot=true;Result.HitContext.TargetLocationSnapshot=Execution->GetActorLocation();}
    UARCombatPresentationLibrary::ShowAttackHit(Execution,Result,Kind,Direction);
}
TArray<float> UWeaponReworkEditorTestLibrary::ImpactDebugState(UObject* Context)
{
    if (!IsValid(Context) || !Context->GetWorld()) return {};
    auto* World=Context->GetWorld();auto* Impact=World->GetSubsystem<UARImpactSlowMotionSubsystem>();
    uint64 NumberFrame=0;
    for (TActorIterator<AARCombatSpriteEffect> It(World);It;++It)
        if (It->IsDamageNumber()) NumberFrame=FMath::Max(NumberFrame,It->GetNumberReadyFrame());
    auto* Camera=UGameplayStatics::GetPlayerCameraManager(Context,0);
    auto* Shake=Camera?Cast<UARImpactCameraModifier>(Camera->FindCameraModifierByClass(UARImpactCameraModifier::StaticClass())):nullptr;
    return {float(GFrameCounter),float(Impact?Impact->GetQueuedFrame():0),float(Impact?Impact->GetAppliedFrame():0),float(NumberFrame),Impact&&Impact->IsImpactActive()?1.f:0.f,Shake?float(Shake->LastOffset.Size()):0.f};
}
bool UWeaponReworkEditorTestLibrary::QueueAttackImpactForTest(AActor* Player, float Duration, float Rate,
    float ShakeSeconds, float ShakeCentimeters)
{
    auto* World = IsValid(Player) ? Player->GetWorld() : nullptr;
    auto* Impact = World ? World->GetSubsystem<UARImpactSlowMotionSubsystem>() : nullptr;
    return Impact && Impact->QueueImpact(Duration, Rate, Player, ShakeSeconds, ShakeCentimeters);
}
bool UWeaponReworkEditorTestLibrary::CleanupLegacyCombatAssetRedirectors()
{
    // Narrowly owned migration workspace; never delete a real surviving asset.
    auto& Registry=FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
    TArray<FAssetData> Assets;Registry.GetAssetsByPath(TEXT("/Game/Game/Presentation"),Assets,true);
    TArray<UObject*> Redirectors;TSet<FName> Packages;
    for (const auto& Asset:Assets)
    {
        auto* Redirector=Cast<UObjectRedirector>(Asset.GetAsset());
        if (!Redirector) return false;
        Redirectors.Add(Redirector);Packages.Add(Asset.PackageName);
    }
    for (FName Package:Packages)
    {
        TArray<FName> Referencers;Registry.GetReferencers(Package,Referencers);
        for (FName Ref:Referencers) if (!Packages.Contains(Ref))
        { UE_LOG(LogTemp,Warning,TEXT("Combat asset redirector still referenced by %s"),*Ref.ToString());return false; }
    }
    return Redirectors.IsEmpty() || ObjectTools::DeleteObjects(Redirectors,false)==Redirectors.Num();
}
bool UWeaponReworkEditorTestLibrary::MoveLegacyCombatAssets(const TMap<FString,FString>& Paths)
{
    TArray<FAssetRenameData> Renames;
    for (const auto& Pair:Paths)
    {
        if (!Pair.Key.StartsWith(TEXT("/Game/Game/Presentation/")) ||
            !(Pair.Value.StartsWith(TEXT("/Game/Game/Objects/Items/Weapons/Excalibur/")) || Pair.Value.StartsWith(TEXT("/Game/Game/Art/")) || Pair.Value.StartsWith(TEXT("/Game/Game/Tests/")) || Pair.Value.StartsWith(TEXT("/Game/Game/Foundation/Data/")))) return false;
        if (FPackageName::DoesPackageExist(Pair.Value)) continue;
        auto* Asset=LoadObject<UObject>(nullptr,*Pair.Key);if (!Asset) return false;
        Renames.Emplace(Asset,FPackageName::GetLongPackagePath(Pair.Value),FPackageName::GetLongPackageAssetName(Pair.Value));
    }
    // The viewport's native CDO remembers opened worlds as soft map keys. It
    // triggers an unattended Cancel even after source/config paths are updated.
    // Keep every view, detach the cache only for RenameAssets, then re-key it.
    auto* Settings=GetMutableDefault<ULevelEditorViewportSettings>();
    auto* Property=FindFProperty<FMapProperty>(Settings->GetClass(),TEXT("EditorViews"));
    if (!Property) return false;
    void* Value=Property->ContainerPtrToValuePtr<void>(Settings);
    void* Snapshot=FMemory::Malloc(Property->GetSize(),Property->GetMinAlignment());
    Property->InitializeValue(Snapshot);Property->CopyCompleteValue(Snapshot,Value);Property->ClearValue(Value);
    const bool Result=Renames.IsEmpty() || FModuleManager::LoadModuleChecked<FAssetToolsModule>(TEXT("AssetTools")).Get().RenameAssets(Renames);
    Property->CopyCompleteValue(Value,Snapshot);Property->DestroyValue(Snapshot);FMemory::Free(Snapshot);
    if (Result) if (auto* Key=CastField<FSoftObjectProperty>(Property->KeyProp))
    {
        FScriptMapHelper Views(Property,Value);
        for (int32 I=0;I<Views.GetMaxIndex();++I) if (Views.IsValidIndex(I))
        {
            const auto Previous=Key->GetPropertyValue(Views.GetKeyPtr(I)).ToSoftObjectPath();
            if (const FString* Next=Paths.Find(Previous.GetLongPackageName()))
                Key->SetPropertyValue(Views.GetKeyPtr(I),FSoftObjectPtr(FSoftObjectPath(*Next+TEXT(".")+FPackageName::GetLongPackageAssetName(*Next))));
        }
        Views.Rehash();
    }
    return Result;
}
bool UWeaponReworkEditorTestLibrary::RegisterLegacyCombatAssetRedirects(const TMap<FString,FString>& Paths)
{
    TArray<FCoreRedirect> Redirects;
    for (const auto& Pair:Paths)
    {
        if (!Pair.Key.StartsWith(TEXT("/Game/Game/Presentation/")) || !Pair.Value.StartsWith(TEXT("/Game/Game/"))) return false;
        Redirects.Emplace(ECoreRedirectFlags::Type_Package,Pair.Key,Pair.Value);
    }
    return FCoreRedirects::AddRedirectList(Redirects,TEXT("CombatAssetMigration"));
}
