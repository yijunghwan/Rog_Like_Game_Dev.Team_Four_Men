#include "Acquisition/ARPassiveSlotReward.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/MapFacilityPresentation.h"
#include "Components/SphereComponent.h"
#include "Components/WidgetComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"
#include "PaperSpriteComponent.h"

namespace ARPassiveSlot
{
UARMapRuntimeComponent* Map(AActor* Actor, UARMapActorContextComponent*& Context)
{
	Context = IsValid(Actor) ? Actor->FindComponentByClass<UARMapActorContextComponent>() : nullptr;
	if (!Context) return nullptr;
	for (AActor* Owner = Actor; IsValid(Owner); Owner = Owner->GetOwner())
		if (auto* M = Owner->FindComponentByClass<UARMapRuntimeComponent>()) return M;
	return nullptr;
}
}

AARPassiveSlotReward::AARPassiveSlotReward()
{
	PrimaryActorTick.bCanEverTick = true;
	InteractionPrompt = FText::FromString(TEXT("유물 칸 +3")); InteractionPriority = 5;
	InteractionVolume->InitSphereRadius(36);
	IconSprite = CreateDefaultSubobject<UPaperSpriteComponent>(TEXT("IconSprite"));
	IconSprite->SetupAttachment(RootComponent); IconSprite->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	IconSprite->SetCastShadow(false); IconSprite->SetCanEverAffectNavigation(false); IconSprite->TranslucencySortPriority = 1;
	Prompt = CreateDefaultSubobject<UWidgetComponent>(TEXT("InteractionPrompt")); Prompt->SetupAttachment(RootComponent);
	Prompt->SetWidgetSpace(EWidgetSpace::Screen); Prompt->SetWidgetClass(UMapInteractionPromptWidget::StaticClass());
	Prompt->SetDrawSize({40, 40}); Prompt->SetPivot({.5f, 1}); Prompt->SetCollisionEnabled(ECollisionEnabled::NoCollision); Prompt->SetVisibility(false);
}

void AARPassiveSlotReward::BeginPlay()
{
	Super::BeginPlay();
	InteractionPrompt = FText::FromString(FString::Printf(TEXT("유물 칸 +%d"), SlotAmount));
	IconSprite->SetSprite(Sprite);
	Prompt->InitWidget(); if (auto* Widget = Cast<UMapInteractionPromptWidget>(Prompt->GetUserWidgetObject())) Widget->SetFrames(PromptFrames);
	ApplyActive();
}

void AARPassiveSlotReward::UpdatePresentation()
{
	const auto* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0); const FRotator Rotation = Camera ? Camera->GetCameraRotation() : FRotator(-90, 0, 0);
	const FVector Right = Rotation.RotateVector(FVector::YAxisVector), Up = Rotation.RotateVector(FVector::ZAxisVector);
	const float Bob = FMath::RoundToFloat(FMath::Sin(Elapsed * 2.5f) * BobPixels); // 도트 단위로 끊어 흔든다
	const FVector At = GetActorLocation() + (Right * VisualOffsetPixels.X + Up * (VisualOffsetPixels.Y + Bob)) * 3.125f + FVector(0, 0, 3);
	IconSprite->SetWorldLocationAndRotation(At, FRotationMatrix::MakeFromXZ(Right, Up).ToQuat());
	Prompt->SetWorldLocation(GetActorLocation() + Up * PromptHeightPixels * 3.125f + FVector(0, 0, 5));
	bool bShowPrompt = false;
	if (auto* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerCharacter(this, 0)))
	{
		FText Ignored;
		bShowPrompt = CanInteract_Implementation(Player, Ignored);
	}
	Prompt->SetVisibility(bShowPrompt);
}

void AARPassiveSlotReward::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Elapsed += DeltaSeconds;
	UpdatePresentation();
}

bool AARPassiveSlotReward::CanInteract_Implementation(AARPlayerCharacter* Player, FText& Reason) const
{
	Reason = FText::GetEmpty();
	if (!Super::CanInteract_Implementation(Player, Reason) || bConsumed || !bActive || bCleaning) return false;
	if (!Player->GetHealthComponent() || Player->GetHealthComponent()->IsDead() || Player->IsGameplayInputBlocked() || !Player->GetStatsComponent()) return false;
	if (Player->GetUIManagerComponent() && Player->GetUIManagerComponent()->IsScreenOpen()) return false;
	UARMapActorContextComponent* Context = nullptr;
	const UARMapRuntimeComponent* M = ARPassiveSlot::Map(const_cast<AARPassiveSlotReward*>(this), Context);
	return !Context || (M && M->CanUseMapContext(Context->Context));
}

FARRequestStatus AARPassiveSlotReward::Interact_Implementation(AARPlayerCharacter* Player)
{
	FARRequestStatus Result; FText Error;
	if (!CanInteract_Implementation(Player, Error)) { Result.Result = EARRequestResult::Blocked; Result.Message = Error; return Result; }
	if (!Player->GetStatsComponent()->ApplyPermanentFlat(EARStatType::MaxPassiveRelicCount, float(SlotAmount)))
	{ Result.Result = EARRequestResult::Rejected; return Result; }
	bConsumed = true;
	Persist();
	ApplyActive();
	ReceiveClaimed(Player);
	Result.Result = EARRequestResult::Success;
	return Result;
}

bool AARPassiveSlotReward::Persist()
{
	UARMapActorContextComponent* Context = nullptr;
	UARMapRuntimeComponent* M = ARPassiveSlot::Map(this, Context);
	if (!Context) return true;
	FARMapFailure Failure;
	return M && M->RecordActorStateChanged(Context->Context, Failure);
}

void AARPassiveSlotReward::ApplyActive()
{
	const bool bOn = bActive && !bCleaning && !bConsumed;
	SetActorHiddenInGame(!bOn);
	SetActorEnableCollision(bOn);
	SetActorTickEnabled(bOn);
	if (Prompt && !bOn) Prompt->SetVisibility(false);
	if (bOn) UpdatePresentation();
}

bool AARPassiveSlotReward::CaptureMapActorState_Implementation(UObject* Outer, UARMapActorState*& State)
{
	if (!Outer) return false;
	auto* Saved = NewObject<UARMapActorState>(Outer);
	Saved->bConsumed = bConsumed; Saved->Transform = GetActorTransform();
	State = Saved; return true;
}

bool AARPassiveSlotReward::RestoreMapActorState_Implementation(UARMapActorState* State)
{
	if (!State || State->Version != 1) return false;
	bConsumed = State->bConsumed;
	ApplyActive();
	return true;
}

void AARPassiveSlotReward::SetMapActorActive_Implementation(bool bInActive) { bActive = bInActive; ApplyActive(); }
void AARPassiveSlotReward::BeginMapCleanup_Implementation(FName) { bCleaning = true; ApplyActive(); }

bool AARPassiveSlotReward::PrepareMapReward_Implementation(FName, UDataAsset* Config, UARMapActorState* State)
{
	if (Config) return false; // 이 BP의 칸 수 설정만 쓴다
	return State ? RestoreMapActorState_Implementation(State) : true;
}
