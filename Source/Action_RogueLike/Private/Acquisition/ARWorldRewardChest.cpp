#include "Acquisition/ARWorldRewardChest.h"
#include "Acquisition/ARRewardSessionComponent.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARAcquisitionLibrary.h"
#include "Acquisition/ARRewardAssetCache.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARInteractionComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/MapFacilityPresentation.h"
#include "Components/SphereComponent.h"
#include "Components/WidgetComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "PaperSpriteComponent.h"
#include "PaperFlipbookComponent.h"
#include "PaperFlipbook.h"
#include "Misc/Crc.h"
#include "Relics/ARRelicPresentation.h"

namespace ARWorldChest
{
struct FBinding { UARMapActorContextComponent* Context=nullptr; UARMapRuntimeComponent* Map=nullptr; };
FBinding Binding(AActor* Actor)
{
	FBinding Out; if (!IsValid(Actor)) return Out;
	if (auto* Selector=Cast<AARChestSelector>(Actor->GetOwner())) Actor=Selector;
	Out.Context=Actor->FindComponentByClass<UARMapActorContextComponent>();
	if (Out.Context) for (AActor* Owner=Actor;IsValid(Owner);Owner=Owner->GetOwner())
		if (auto* Map=Owner->FindComponentByClass<UARMapRuntimeComponent>()) { Out.Map=Map; break; }
	return Out;
}
bool Persist(AActor* Actor)
{
	const auto B=Binding(Actor); if (!B.Context) return true;
	FARMapFailure Failure;
	return B.Map && B.Map->RecordActorStateChanged(B.Context->Context,Failure);
}
bool Seed(AActor* Actor,const TCHAR* Purpose,int32& Value)
{
	const auto B=Binding(Actor);
	if (B.Context)
		return B.Map && B.Map->GetRoomRandomSeed(B.Context->Context,FName(*(B.Context->LogicalId.ToString()+TEXT("/")+Purpose)),Value);
	Value=FMath::Rand(); return true;
}
}

AARRewardChest::AARRewardChest()
{
	PrimaryActorTick.bCanEverTick=true;
	InteractionPrompt=FText::FromString(TEXT("상자 열기")); InteractionPriority=5;
	InteractionVolume->InitSphereRadius(36);
	RewardSession=CreateDefaultSubobject<UARRewardSessionComponent>(TEXT("RewardSession"));
	ChestSprite=CreateDefaultSubobject<UPaperSpriteComponent>(TEXT("ChestSprite"));
	OpeningSprite=CreateDefaultSubobject<UPaperFlipbookComponent>(TEXT("OpeningSprite"));
	AppearanceBodySprite=CreateDefaultSubobject<UPaperFlipbookComponent>(TEXT("AppearanceBodySprite"));
	AppearanceEffectSprite=CreateDefaultSubobject<UPaperFlipbookComponent>(TEXT("AppearanceEffectSprite"));
	UMeshComponent* Visuals[]={ChestSprite,OpeningSprite,AppearanceBodySprite,AppearanceEffectSprite};
	for (UMeshComponent* Visual:Visuals)
	{
		Visual->SetupAttachment(RootComponent); Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Visual->SetCastShadow(false); Visual->SetCanEverAffectNavigation(false); Visual->TranslucencySortPriority=1;
	}
	OpeningSprite->SetLooping(false); OpeningSprite->SetVisibility(false);
	for (auto* Visual:{AppearanceBodySprite.Get(),AppearanceEffectSprite.Get()})
	{
		Visual->SetLooping(false);
		Visual->Stop();
		Visual->SetVisibility(false);
		Visual->PrimaryComponentTick.bStartWithTickEnabled=false;
	}
	AppearanceEffectSprite->TranslucencySortPriority=0;
	Prompt=CreateDefaultSubobject<UWidgetComponent>(TEXT("InteractionPrompt")); Prompt->SetupAttachment(RootComponent);
	Prompt->SetWidgetSpace(EWidgetSpace::Screen); Prompt->SetWidgetClass(UMapInteractionPromptWidget::StaticClass());
	Prompt->SetDrawSize({40,40}); Prompt->SetPivot({.5f,1}); Prompt->SetCollisionEnabled(ECollisionEnabled::NoCollision); Prompt->SetVisibility(false);
}
void AARRewardChest::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform); ChestSprite->SetSprite(ClosedSprite);
	if (VisualMaterial) { ChestSprite->SetMaterial(0,VisualMaterial); OpeningSprite->SetMaterial(0,VisualMaterial); }
	UpdatePresentation();
}
void AARRewardChest::BeginPlay()
{
	Super::BeginPlay(); RewardSession->OnSessionChanged.AddUniqueDynamic(this,&AARRewardChest::SessionChanged);
	if (!bSeedAssigned) bSeedAssigned=ARWorldChest::Seed(this,TEXT("Cards"),RewardSeed);
	AppearanceBodySprite->SetFlipbook(AppearanceBodyAnimation);
	AppearanceEffectSprite->SetFlipbook(AppearanceEffectAnimation);
	Prompt->InitWidget(); if (auto* Widget=Cast<UMapInteractionPromptWidget>(Prompt->GetUserWidgetObject())) Widget->SetFrames(PromptFrames);
	RefreshRewardAssets(); UpdatePresentation();
}
void AARRewardChest::RefreshRewardAssets()
{
	auto* Cache=GetWorld()?GetWorld()->GetSubsystem<UARRewardAssetCache>():nullptr;
	bAssetsReady=!Cache || Cache->Prepare(RewardSession->Settings);
}
bool AARRewardChest::IsConsumed() const { return RewardSession && RewardSession->GetSession().bCompleted; }
bool AARRewardChest::IsPromptVisible() const { return Prompt && Prompt->IsVisible(); }
bool AARRewardChest::CanInteract_Implementation(AARPlayerCharacter* Player,FText& Reason) const
{
	return !bOpening && CanOpenFor(Player,Reason);
}
bool AARRewardChest::CanOpenFor(AARPlayerCharacter* Player,FText& Reason) const
{
	Reason=FText::GetEmpty();
	if (!Super::CanInteract_Implementation(Player,Reason) || !bActive || bCleaning || bFinishing || !bSeedAssigned || !bAssetsReady
		|| !Player->GetHealthComponent() || Player->GetHealthComponent()->IsDead() || Player->IsGameplayInputBlocked()) return false;
	const auto Binding=ARWorldChest::Binding(const_cast<AARRewardChest*>(this));
	if (Binding.Context && (!Binding.Map || !Binding.Map->CanUseMapContext(Binding.Context->Context))) return false;
	const auto* UI=Player->FindComponentByClass<UARRunUIComponent>();
	if (!UI || !UI->bEnabled || Player->GetUIManagerComponent()->IsScreenOpen()) return false;
	const auto Value=RewardSession->GetSession();
	if (Value.bCompleted || Value.bOutcomeUncertain) return false;
	const auto* Interaction=Player->GetInteractionComponent();
	return Interaction && FVector::DistSquared2D(ARBody::Center(Player),GetActorLocation())<=FMath::Square(Interaction->InteractionRadius+InteractionVolume->GetScaledSphereRadius());
}
FARRequestStatus AARRewardChest::Interact_Implementation(AARPlayerCharacter* Player)
{
	FARRequestStatus Result; FText Error;
	if (!CanInteract_Implementation(Player,Error)) { Result.Result=EARRequestResult::Blocked; Result.Message=Error; return Result; }
	const bool First=!RewardSession->GetSession().SessionId.IsValid();
	if (First)
	{
		bOpening=true; OpeningElapsed=0; OpeningPlayer=Player;
		Player->GetUIManagerComponent()->OnScreenOpenRequested.AddUniqueDynamic(this,&AARRewardChest::OpeningScreenRequested);
		Player->GetHealthComponent()->OnDeath.AddUniqueDynamic(this,&AARRewardChest::OpeningPlayerDied);
	}
	if (!RewardSession->Open(Player,RewardSeed,Error)) { CancelOpening(); Result.Result=EARRequestResult::Rejected; Result.Message=Error; return Result; }
	if (bCleaning || IsActorBeingDestroyed() || (First && !bOpening)) { CancelOpening(); Result.Result=EARRequestResult::Blocked; return Result; }
	if (First) { Result.Result=EARRequestResult::Success; return Result; }
	auto* UI=Player->FindComponentByClass<UARRunUIComponent>();
	Result.Result=UI && UI->OpenReward(RewardSession,RewardSeed)?EARRequestResult::Success:EARRequestResult::Rejected;
	return Result;
}
void AARRewardChest::CancelOpening()
{
	if (auto* Player=OpeningPlayer.Get())
	{
		if (auto* UI=Player->GetUIManagerComponent()) UI->OnScreenOpenRequested.RemoveDynamic(this,&AARRewardChest::OpeningScreenRequested);
		if (auto* Health=Player->GetHealthComponent()) Health->OnDeath.RemoveDynamic(this,&AARRewardChest::OpeningPlayerDied);
	}
	OpeningPlayer.Reset(); bOpening=false;
	if (bOpened) OpeningElapsed=OpeningDuration();
	RewardSession->SetRequestsEnabled(bActive && !bCleaning && !bFinishing);
}
void AARRewardChest::FinishOpening()
{
	AARPlayerCharacter* Player=OpeningPlayer.Get(); CancelOpening();
	FText Reason; if (!CanInteract_Implementation(Player,Reason)) return;
	if (auto* UI=Player->FindComponentByClass<UARRunUIComponent>())
		if (!UI->OpenReward(RewardSession,RewardSeed)) UE_LOG(LogTemp,Warning,TEXT("상자 보상 화면을 열지 못했습니다. 다시 F로 열 수 있습니다: %s"),*GetPathName());
}
void AARRewardChest::OpeningScreenRequested(EARUIScreen,UObject*) { if (bOpening) CancelOpening(); }
void AARRewardChest::OpeningPlayerDied(AActor*,const FARCombatDamageResult&) { CancelOpening(); }
bool AARRewardChest::PersistState()
{
	if (auto* Selector=Cast<AARChestSelector>(GetOwner())) return Selector->ChildStateChanged();
	return ARWorldChest::Persist(this);
}
void AARRewardChest::SessionChanged()
{
	if (bCleaning || bRestoring) return;
	const auto Value=RewardSession->GetSession();
	const bool First=!bOpened && Value.SessionId.IsValid(),Completed=!bFinishing && Value.bCompleted;
	if (First)
	{
		bOpened=true; OpeningElapsed=0; OpeningSprite->SetFlipbook(OpeningAnimation);
		OpeningSprite->SetPlayRate(OpeningAnimation?OpeningAnimation->GetTotalDuration()/OpeningDuration():1);
		OpeningSprite->PlayFromStart(); if (bOpening) RewardSession->SetRequestsEnabled(false);
	}
	if (Completed) { bFinishing=true; CompletionElapsed=0; SetActorEnableCollision(false); Prompt->SetVisibility(false); }
	bRecorded=PersistState(); UpdatePresentation();
	if (First)
	{
		ReceiveFirstOpened();
		int32 BestTier=0; for (const auto& Card:Value.Cards) if (Card.Relic) BestTier=FMath::Max(BestTier,UARRelicPresentationLibrary::GetRelicTier(Card.Relic));
		if (auto* Presentation=GetWorld()?GetWorld()->GetSubsystem<UARRelicPresentationSubsystem>():nullptr) Presentation->NotifyChestOpened(this,BestTier);
	}
	if (Completed && !IsActorBeingDestroyed()) ReceiveConsumed();
}
void AARRewardChest::UpdatePresentation()
{
	const auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0); const FRotator Rotation=Camera?Camera->GetCameraRotation():FRotator(-90,0,0);
	const FVector Right=Rotation.RotateVector(FVector::YAxisVector),Up=Rotation.RotateVector(FVector::ZAxisVector);
	const FQuat Facing=FRotationMatrix::MakeFromXZ(Right,Up).ToQuat();
	const FVector At=GetActorLocation()+(Right*VisualOffsetPixels.X+Up*VisualOffsetPixels.Y)*3.125f+FVector(0,0,3);
	ChestSprite->SetWorldLocationAndRotation(At,Facing); OpeningSprite->SetWorldLocationAndRotation(At,Facing);
	Prompt->SetWorldLocation(GetActorLocation()+Up*PromptHeightPixels*3.125f+FVector(0,0,5));
	const bool Playing=bOpened && !bFinishing && OpeningAnimation && OpeningElapsed<OpeningDuration();
	ChestSprite->SetSprite(bOpened && OpenedSprite?OpenedSprite.Get():ClosedSprite.Get());
	const bool AppearingBody=UpdateAppearance(AppearanceBodySprite,At,Facing);
	UpdateAppearance(AppearanceEffectSprite,At,Facing);
	ChestSprite->SetVisibility(bActive && !Playing && !AppearingBody); OpeningSprite->SetVisibility(bActive && Playing);
	const float Alpha=bFinishing?1-FMath::Clamp(CompletionElapsed/FMath::Max(.05f,CompletionSeconds),0.f,1.f):1;
	ChestSprite->SetSpriteColor(FLinearColor(1,1,1,Alpha));
}
bool AARRewardChest::UpdateAppearance(UPaperFlipbookComponent* Component,const FVector& At,const FQuat& Facing) const
{
	const auto* Flipbook=Component->GetFlipbook();
	const bool bVisible=bActive && !bOpened && !bFinishing && !bRestoredForAppearance
		&& Flipbook && AppearanceElapsed<Flipbook->GetTotalDuration();
	if (bVisible)
	{
		Component->SetWorldLocationAndRotation(At,Facing);
		Component->SetPlaybackPosition(AppearanceElapsed,false);
	}
	Component->SetVisibility(bVisible);
	return bVisible;
}
void AARRewardChest::Tick(float Delta)
{
	Super::Tick(Delta); if (!bActive || bCleaning) return;
	AppearanceElapsed+=Delta;
	RefreshRewardAssets();
	if (bOpening)
	{
		FText Reason;
		if (!CanOpenFor(OpeningPlayer.Get(),Reason)) CancelOpening();
		else { OpeningElapsed+=Delta; if (OpeningElapsed>=OpeningDuration()) FinishOpening(); }
	}
	if (bFinishing)
	{
		CompletionElapsed+=Delta; RecordRetry-=Delta;
		if (!bRecorded && RecordRetry<=0) { bRecorded=PersistState(); RecordRetry=.25f; }
		if (bRecorded && CompletionElapsed>=FMath::Max(.05f,CompletionSeconds)) { Destroy(); return; }
	}
	UpdatePresentation();
	auto* Player=Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerCharacter(this,0));
	FText Reason;
	Prompt->SetVisibility(Player && CanInteract_Implementation(Player,Reason) && Player->GetInteractionComponent()->GetCurrentCandidate()==this);
}
void AARRewardChest::CloseOwnedScreen()
{
	auto* Player=Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerCharacter(this,0));
	if (Player && Player->GetUIManagerComponent()->GetCurrentContext()==RewardSession)
		if (auto* UI=Player->FindComponentByClass<UARRunUIComponent>()) UI->ForceClose();
}
void AARRewardChest::EndPlay(const EEndPlayReason::Type Reason)
{
	bCleaning=true; CancelOpening(); RewardSession->SetRequestsEnabled(false); CloseOwnedScreen(); RewardSession->OnSessionChanged.RemoveDynamic(this,&AARRewardChest::SessionChanged); Super::EndPlay(Reason);
}
bool AARRewardChest::CaptureMapActorState_Implementation(UObject* Outer,UARMapActorState*& State)
{
	if (!Outer) return false;
	auto* Saved=NewObject<UARRewardChestState>(Outer); RewardSession->Capture(Saved->Session,Saved->Settings);
	if (!Saved->Session.SessionId.IsValid()) Saved->Settings=RewardSession->Settings;
	Saved->Seed=RewardSeed; Saved->bConsumed=Saved->Session.bCompleted; Saved->Transform=GetActorTransform(); State=Saved; return true;
}
bool AARRewardChest::RestoreMapActorState_Implementation(UARMapActorState* State)
{
	const auto* Saved=Cast<UARRewardChestState>(State); if (!Saved || Saved->Version!=1 || bCleaning) return false;
	TGuardValue<bool> Restoring(bRestoring,true);
	if (Saved->Session.SessionId.IsValid() && !RewardSession->Restore(Saved->Session,Saved->Settings)) return false;
	RewardSession->Settings=Saved->Settings; AssignSeed(Saved->Seed); bOpened=Saved->Session.SessionId.IsValid();
	bRestoredForAppearance=true;
	bFinishing=Saved->Session.bCompleted; bRecorded=bFinishing; OpeningElapsed=OpeningDuration();
	CompletionElapsed=0; UpdatePresentation(); return true;
}
void AARRewardChest::SetMapActorActive_Implementation(bool Active)
{
	bActive=Active && !bCleaning; if (!bActive) CancelOpening(); RewardSession->SetRequestsEnabled(bActive && !bFinishing && !bOpening); SetActorHiddenInGame(!bActive); SetActorEnableCollision(bActive && !bFinishing);
	SetActorTickEnabled(bActive); OpeningSprite->SetComponentTickEnabled(bActive); if (!bActive) { Prompt->SetVisibility(false); CloseOwnedScreen(); } UpdatePresentation();
}
void AARRewardChest::BeginMapCleanup_Implementation(FName)
{ bCleaning=true; SetMapActorActive_Implementation(false); }
bool AARRewardChest::PrepareMapReward_Implementation(FName,UDataAsset* Config,UARMapActorState* State)
{
	if (Config) return false; // This BP's component details own the settings; unrelated map config is never silently ignored.
	if (State) return RestoreMapActorState_Implementation(State);
	bSeedAssigned=ARWorldChest::Seed(this,TEXT("Cards"),RewardSeed); return bSeedAssigned;
}

AARChestSelector::AARChestSelector()
{ PrimaryActorTick.bCanEverTick=false; SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root"))); }
AARRewardChest* AARChestSelector::GetChest() const
{ return IsValid(Chest) && !Chest->IsActorBeingDestroyed()?Chest.Get():nullptr; }
void AARChestSelector::BeginPlay()
{
	Super::BeginPlay();
	if (!bSelected && !SelectAndSpawn()) UE_LOG(LogTemp,Error,TEXT("Chest selector %s: 상자 후보/행운/원래 방 문맥을 확인하세요."),*GetPathName());
}
bool AARChestSelector::SelectAndSpawn()
{
	if (bSelected) return IsValid(Chest) || (LastChestState && LastChestState->bConsumed);
	if (!ARWorldChest::Seed(this,TEXT("ChestType"),Seed)) return false;
	const auto* Player=Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerCharacter(this,0));
	SelectionLuck=Player && Player->GetStatsComponent()?Player->GetStatsComponent()->GetFinalStat(EARStatType::Luck):0;
	TArray<FARWeightedChoice> Choices; TSet<FName> Ids;
	for (const auto& Candidate:Candidates)
	{
		if (Candidate.Selection.Id.IsNone() || Ids.Contains(Candidate.Selection.Id) || (!Candidate.bNoChest && Candidate.ChestClass.IsNull())) return false;
		Ids.Add(Candidate.Selection.Id); Choices.Add(Candidate.Selection);
	}
	TArray<double> Probabilities; FText Error;
	if (!UARAcquisitionLibrary::BuildLuckProbabilities(Choices,SelectionLuck,LuckPercentPerPoint,Probabilities,Error)) return false;
	FRandomStream Random(Seed); const int32 Index=UARAcquisitionLibrary::SelectWeighted(Probabilities,Random);
	if (!Candidates.IsValidIndex(Index)) return false;
	if (Candidates[Index].bNoChest) { MarkNoChest(); return true; } // 0.11.0.1: 상자 없음 — 빈 결과를 소비됨으로 저장
	SelectedClass=Candidates[Index].ChestClass; bSelected=true; bNoChestSelected=false;
	return SpawnSelected(nullptr);
}
void AARChestSelector::MarkNoChest()
{
	DestroyChild(); SelectedClass.Reset(); bSelected=true; bNoChestSelected=true;
	LastChestState=NewObject<UARRewardChestState>(this); LastChestState->bConsumed=true; LastChestState->Transform=GetActorTransform();
}
bool AARChestSelector::SpawnSelected(UARRewardChestState* Saved)
{
	if (Saved && Saved->bConsumed) return true;
	UClass* Class=SelectedClass.LoadSynchronous(); if (!Class || Class->HasAnyClassFlags(CLASS_Abstract)) return false;
	const FTransform At=Saved?Saved->Transform:GetActorTransform();
	Chest=GetWorld()->SpawnActorDeferred<AARRewardChest>(Class,At,this,nullptr,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Chest) return false;
	Chest->AssignSeed(int32(FCrc::StrCrc32(TEXT("Cards"),uint32(Seed))));
	if (Saved && !Chest->RestoreMapActorState_Implementation(Saved)) { DestroyChild(); return false; }
	UGameplayStatics::FinishSpawningActor(Chest,At);
	if (!IsValid(Chest) || Chest->IsActorBeingDestroyed()) { Chest=nullptr; return false; }
	Chest->SetMapActorActive_Implementation(bActive && !bCleaning);
	UARMapActorState* Snapshot=nullptr;
	if (!Chest->CaptureMapActorState_Implementation(this,Snapshot)) { DestroyChild(); return false; }
	LastChestState=Cast<UARRewardChestState>(Snapshot); return LastChestState!=nullptr;
}
bool AARChestSelector::ChildStateChanged()
{
	if (bCleaning || bRestoring || !IsValid(Chest)) return false;
	UARMapActorState* Saved=nullptr; if (!Chest->CaptureMapActorState_Implementation(this,Saved)) return false;
	LastChestState=Cast<UARRewardChestState>(Saved); return LastChestState && ARWorldChest::Persist(this);
}
bool AARChestSelector::CaptureMapActorState_Implementation(UObject* Outer,UARMapActorState*& State)
{
	if (!Outer || !bSelected) return false;
	if (IsValid(Chest) && !Chest->IsActorBeingDestroyed())
	{
		UARMapActorState* Snapshot=nullptr; if (!Chest->CaptureMapActorState_Implementation(this,Snapshot)) return false;
		LastChestState=Cast<UARRewardChestState>(Snapshot);
	}
	if (!LastChestState) return false;
	auto* Saved=NewObject<UARChestSelectorState>(Outer); Saved->SelectedClass=SelectedClass; Saved->bNoChest=bNoChestSelected; Saved->SelectionLuck=SelectionLuck; Saved->Seed=Seed;
	Saved->ChestState=DuplicateObject<UARRewardChestState>(LastChestState,Saved); Saved->bConsumed=LastChestState->bConsumed; Saved->Transform=GetActorTransform(); State=Saved; return true;
}
bool AARChestSelector::RestoreMapActorState_Implementation(UARMapActorState* State)
{
	const auto* Saved=Cast<UARChestSelectorState>(State);
	if (!Saved || Saved->Version!=1 || (Saved->SelectedClass.IsNull() && !Saved->bNoChest) || !Saved->ChestState || Saved->bConsumed!=Saved->ChestState->bConsumed || bCleaning) return false;
	TGuardValue<bool> Restoring(bRestoring,true); DestroyChild();
	SelectedClass=Saved->SelectedClass; SelectionLuck=Saved->SelectionLuck; Seed=Saved->Seed; bSelected=true; bNoChestSelected=Saved->bNoChest;
	LastChestState=DuplicateObject<UARRewardChestState>(Saved->ChestState,this); return SpawnSelected(LastChestState);
}
void AARChestSelector::SetMapActorActive_Implementation(bool Active)
{ bActive=Active && !bCleaning; SetActorHiddenInGame(!bActive); if (IsValid(Chest)) Chest->SetMapActorActive_Implementation(bActive); }
void AARChestSelector::DestroyChild()
{ if (IsValid(Chest)) { Chest->BeginMapCleanup_Implementation(TEXT("SelectorCleanup")); Chest->Destroy(); } Chest=nullptr; }
void AARChestSelector::BeginMapCleanup_Implementation(FName)
{ bCleaning=true; DestroyChild(); }
void AARChestSelector::EndPlay(const EEndPlayReason::Type Reason)
{ bCleaning=true; DestroyChild(); Super::EndPlay(Reason); }
bool AARChestSelector::PrepareMapReward_Implementation(FName,UDataAsset* Config,UARMapActorState* State)
{ return !Config && (State?RestoreMapActorState_Implementation(State):SelectAndSpawn()); }
